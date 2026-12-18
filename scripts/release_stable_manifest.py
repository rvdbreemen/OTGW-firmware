#!/usr/bin/env python3
"""Stable release manifest step of /release-2x (TASK-3247, follow-up of TASK-3240, ADR-321).

Writes releases/<tag>/ (manifest.json, app.bin, fs.bin) and channels.json for a STABLE tag into a local directory that stands
for the Pages branch, then re-reads everything: every image must exist and its size and sha256 must equal the manifest, and
channels.json must name this release as the newest stable one. The beta script (beta_publish.py step 3b) runs the same gate
for the beta channel.

This script never pushes. It does not call git and does not touch the network; pushing the Pages branch is a hard stop that
needs Robert's explicit yes for that one action (/release-2x step 4b).

Exit codes: 0 = written and verified (or verified), 2 = refused (the reason is printed).

  python scripts/release_stable_manifest.py --pages-dir <dir> --tag v2.0.0 --githash <hex> --app <app.ino.bin> \
         --fs <littlefs.bin> --partition-layout safeboot3 [--needs-usb-from <version>] [--slug owner/repo]
  python scripts/release_stable_manifest.py --pages-dir <dir> --tag v2.0.0 --verify-only
"""
import argparse
import importlib.util
import re
import sys
from pathlib import Path

STABLE_TAG = re.compile(r"^v(\d+\.\d+\.\d+)$")
GITHASH = re.compile(r"^[0-9a-f]{7,40}$")


class Refuse(Exception):
    pass


def _release_manifest():
    if "release_manifest" in sys.modules:
        return sys.modules["release_manifest"]
    path = Path(__file__).resolve().parent / "release_manifest.py"
    spec = importlib.util.spec_from_file_location("release_manifest", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["release_manifest"] = mod
    spec.loader.exec_module(mod)
    return mod


def _stable_version(tag):
    m = STABLE_TAG.match(tag or "")
    if not m:
        raise Refuse(f"tag {tag!r} is not a stable release tag (vMAJOR.MINOR.PATCH, no prerelease or build suffix)")
    return m.group(1)


def run(args):
    version = _stable_version(args.tag)
    pages = Path(args.pages_dir)
    if not pages.is_dir():
        raise Refuse(f"--pages-dir {pages} is not a directory (a local checkout of the Pages branch)")
    rmod = _release_manifest()
    try:
        if args.verify_only:
            man = rmod.verify_published(pages, args.tag)
            print(f"verified {args.tag} in {pages}: {len(man['files'])} images re-read, sha256 and size equal the manifest, "
                  f"channels.json names it as the newest stable")
            return man
        for need in ("githash", "app", "fs", "partition_layout"):
            if not getattr(args, need):
                raise Refuse(f"--{need.replace('_', '-')} is required to publish")
        if not GITHASH.match(args.githash):
            raise Refuse(f"githash {args.githash!r} is not 7 to 40 lowercase hex")
        man = rmod.publish(pages, version=version, githash=args.githash, channel="stable",
                           release_url=f"https://github.com/{args.slug}/releases/tag/{args.tag}",
                           partition_layout=args.partition_layout, needs_usb_from=args.needs_usb_from,
                           app_path=args.app, fs_path=args.fs,
                           i18n_packs=rmod.read_remote_packs(Path(__file__).resolve().parent.parent, args.githash))   # TASK-3566
    except rmod.ManifestError as e:
        raise Refuse(f"Pages manifest refused: {e}") from None
    print(f"written and verified {args.tag} in {pages}: {len(man['files'])} images re-read, sha256 and size equal the "
          f"manifest, channels.json names it as the newest stable; nothing was pushed")
    return man


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pages-dir", required=True, help="local checkout of the Pages branch (never pushed by this script)")
    ap.add_argument("--tag", required=True, help="stable tag, for example v2.0.0")
    ap.add_argument("--githash", help="short or full git hash of the release commit (lowercase hex)")
    ap.add_argument("--app", help="the app image (OTGW-firmware-esp32-combo-<semver>+<githash>.ino.bin)")
    ap.add_argument("--fs", help="the filesystem image (...littlefs.bin)")
    ap.add_argument("--partition-layout", help="partition table the images need, for example safeboot3")
    ap.add_argument("--needs-usb-from", default=None, help="oldest version that can take this release over WiFi; older units need USB")
    ap.add_argument("--slug", default="rvdbreemen/OTGW-firmware", help="GitHub owner/repo for the release_url")
    ap.add_argument("--verify-only", action="store_true", help="only re-read an already published tag and run the gate")
    args = ap.parse_args(argv)
    try:
        run(args)
    except Refuse as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
