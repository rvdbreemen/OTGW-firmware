#!/usr/bin/env python3
"""Every beta draft carries the capture tools as loose release assets (Robert, 2026-12-10, relayed by the coordinator:
"Make sure to always include the capture script in every beta release asset, so people can easily use it.").

Until now the capture tools shipped only inside the flash zip (beta.584 has 5 assets and none is a capture file). scripts/beta_publish.py
now uploads capture-mqtt-debug.bat, capture-mqtt-debug.sh, capture-mqtt-debug-macos.sh, otgw_capture.py, the scripts/<name>.py modules
otgw_capture.py imports (sat_log_to_csv.py) and the vendored paho wheel next to the zip, lists them in SHA256SUMS and refuses a draft
that lacks one. Each loose file is the member of the same name in the flash zip (what was built and soaked) and equals the file in the
release commit: text after CRLF to LF (the zip is built from a Windows checkout), the wheel byte for byte.

Runs the real script against the fake gh and the throw-away repo of tests/test_beta_publish.py. Red on the old script:

    git show HEAD:scripts/beta_publish.py > old.py ; BETA_PUBLISH_SCRIPT=old.py python tests/test_beta_publish_capture.py
"""
import hashlib
import io
import sys
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_beta_publish as tb  # noqa: E402
from test_beta_publish import Base, World, bp, sh, CAPTURE_SRC, CAPTURE_NAMES, WHEEL_NAME, WHEEL_BYTES  # noqa: E402


def zip_members(path):
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist()}


def rewrite_zip(w, drop=(), replace=None):
    """Rewrite the flash zip of the world: leave out some members, change the bytes of others."""
    path = w.build / w.names["zip"]
    members = zip_members(path)
    for n in drop:
        del members[n]
    members.update(replace or {})
    with zipfile.ZipFile(path, "w") as z:
        for n, data in members.items():
            z.writestr(n, data)


def member_of(name):
    return f"vendor/{name}" if name == WHEEL_NAME else name


def commit_change(w, edits=(), removes=()):
    """Commit a change under scripts/ on top of the release commit and push it; returns the new commit."""
    for rel, data in edits:
        p = w.repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    for rel in removes:
        sh(w.repo, "git", "rm", "-q", rel)
    sh(w.repo, "git", "add", "."), sh(w.repo, "git", "commit", "-qm", "change under scripts/")
    sh(w.repo, "git", "push", "-q", "origin", "dev")
    return sh(w.repo, "git", "rev-parse", "HEAD")


class LooseCaptureAssets(Base):
    def test_the_draft_carries_the_capture_tools_next_to_the_zip(self):
        w = World(self)
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 0, out + err)
        create = next(a for a in w.state()["log"] if a[:2] == ["release", "create"])
        given = {Path(x).name for x in create}
        self.assertTrue(set(CAPTURE_NAMES) <= given, f"missing from the upload: {set(CAPTURE_NAMES) - given}")
        members = zip_members(w.build / w.names["zip"])
        for name in CAPTURE_NAMES:
            loose = (w.scratch / "capture" / name).read_bytes()
            self.assertEqual(loose, members[member_of(name)], f"{name}: the upload is the flash zip member")
        self.assertIn(b"\r\n", (w.scratch / "capture" / "capture-mqtt-debug.bat").read_bytes(), "the Windows build's CRLF is kept")
        self.assertNotEqual(members["capture-mqtt-debug.bat"], CAPTURE_SRC["capture-mqtt-debug.bat"], "the world models a CRLF zip member")
        self.assertEqual((w.scratch / "capture" / WHEEL_NAME).read_bytes(), WHEEL_BYTES, "the wheel is binary: no line-ending change")

    def test_sha256sums_lists_every_loose_capture_asset_with_the_zip_member_hash(self):
        w = World(self)
        self.assertEqual(w.run("--dry-run")[0], 0)
        listed = dict(reversed(line.split("  ")) for line in (w.scratch / "SHA256SUMS").read_text().splitlines())
        members = zip_members(w.build / w.names["zip"])
        for name in CAPTURE_NAMES:
            self.assertEqual(listed[name], hashlib.sha256(members[member_of(name)]).hexdigest(), name)
        self.assertEqual(len(listed), 4 + len(CAPTURE_NAMES))

    def test_the_loose_names_do_not_trip_the_1x_flash_tool_rule(self):
        self.assertEqual(bp.loose_asset_violations(CAPTURE_NAMES), [])

    def test_a_published_beta_has_them_and_the_redownload_matches(self):
        w = World(self)
        w.two_dry_runs_on_record()
        rc, out, err = w.run("--yes-publish")
        self.assertEqual(rc, 0, out + err)
        (r,) = w.state()["releases"]
        self.assertTrue(set(CAPTURE_NAMES) <= set(r["assets"]), sorted(r["assets"]))
        self.assertEqual(len(r["assets"]), 5 + len(CAPTURE_NAMES))
        self.assertIn(f"capture   : {len(CAPTURE_NAMES)} loose assets", out)
        for name in CAPTURE_NAMES:
            self.assertRegex(out, rf"[0-9a-f]{{64}}  {name.replace('.', chr(92) + '.')}")

    def test_a_draft_that_lacks_a_loose_asset_is_refused(self):
        w = World(self)
        w.state(drop_asset_named="otgw_capture.py")
        self.refused(w, "missing ['otgw_capture.py']", "--dry-run")


class Gates(Base):
    """Every refusal happens before a draft or a tag exists (Base.refused checks that)."""

    def test_a_flash_zip_without_a_capture_member_is_refused(self):
        for name in CAPTURE_NAMES:
            with self.subTest(name):
                w = World(self)
                rewrite_zip(w, drop=[member_of(name)])
                self.refused(w, f"flash zip lacks {member_of(name)}", "--dry-run")

    def test_a_zip_member_that_differs_from_the_release_commit_is_refused(self):
        w = World(self)
        rewrite_zip(w, replace={"otgw_capture.py": b"import sat_log_to_csv\nprint('another capture')\n"})
        self.refused(w, "differs from scripts/otgw_capture.py", "--dry-run")

    def test_the_wheel_is_compared_byte_for_byte(self):
        w = World(self)
        rewrite_zip(w, replace={f"vendor/{WHEEL_NAME}": WHEEL_BYTES.replace(b"\r\n", b"\n")})
        self.refused(w, f"differs from scripts/vendor/{WHEEL_NAME}", "--dry-run")

    def test_a_shell_launcher_with_crlf_is_refused(self):
        w = World(self)
        rewrite_zip(w, replace={"capture-mqtt-debug.sh": CAPTURE_SRC["capture-mqtt-debug.sh"].replace(b"\n", b"\r\n")})
        self.refused(w, "CRLF line endings", "--dry-run")

    def test_a_capture_tool_missing_in_the_release_commit_is_refused(self):
        w = World(self)
        rel = commit_change(w, removes=["scripts/capture-mqtt-debug.sh"])
        self.refused(w, "scripts/capture-mqtt-debug.sh is not in the release commit", "--dry-run", commit=rel)

    def test_a_module_the_capture_tool_imports_joins_the_set(self):
        """otgw_capture.py gains `import unrelated_tool`: the set grows with it, and the zip must carry the module."""
        w = World(self)
        tools = bp.Tools(w.repo, [sys.executable, str(tb.FAKE_GH)], bp.REPO_SLUG)
        self.assertEqual([e[0] for e in bp.capture_entries(tools, w.rel)],
                         ["capture-mqtt-debug.bat", "capture-mqtt-debug.sh", "capture-mqtt-debug-macos.sh", "otgw_capture.py",
                          "sat_log_to_csv.py", WHEEL_NAME])
        grown = CAPTURE_SRC["otgw_capture.py"] + b"import unrelated_tool\n"
        rel = commit_change(w, edits=[("scripts/otgw_capture.py", grown)])
        self.assertIn("unrelated_tool.py", [e[0] for e in bp.capture_entries(tools, rel)])
        rewrite_zip(w, replace={"otgw_capture.py": tb.as_built_on_windows("otgw_capture.py", grown)})
        self.refused(w, "flash zip lacks unrelated_tool.py", "--dry-run", commit=rel)

    def test_a_release_commit_without_the_wheel_is_refused(self):
        w = World(self)
        rel = commit_change(w, removes=[f"scripts/vendor/{WHEEL_NAME}"])
        self.refused(w, "no scripts/vendor/paho_mqtt", "--dry-run", commit=rel)


if __name__ == "__main__":
    unittest.main(verbosity=2)
