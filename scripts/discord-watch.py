#!/usr/bin/env python3
"""Event-based Discord watch for the communication officer.

Polls a few channels and DM channels over the Discord REST API and prints ONE line per human message
worth acting on, so a Claude Code Monitor can turn each line into an event. Read-only: it never posts.

Setup (once):
  1. Copy scripts/discord-watch.config.example.json to scripts/discord-watch.config.json (gitignored)
     and fill in your own ids. The ids stay out of the repository.
  2. Put the bot token in the environment variable DISCORD_TOKEN (on Windows the user environment is
     read as a fallback). The token is never printed and never written to a file.

Run:  python -I scripts/discord-watch.py            (polls until stopped)
      python -I scripts/discord-watch.py --once      (one pass, then exit; for tests)
      python -I scripts/discord-watch.py --config PATH --cursors PATH

The first run starts at "now" (no backlog flood). The cursor file keeps the last seen message id per channel.
Only ONE reader per cursor file: two watchers on the same file would each swallow half of the events.
"""
import argparse, json, os, sys, time, urllib.request

API = "https://discord.com/api/v10"
UA = "DiscordBot (local, 1.0)"   # Discord refuses REST calls without a User-Agent


def now_snowflake():
    return str((int(time.time() * 1000) - 1420070400000) << 22)


def load_token():
    tok = os.environ.get("DISCORD_TOKEN")
    if tok:
        return tok
    try:   # Windows: the user environment, when the shell did not inherit it
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            return winreg.QueryValueEx(k, "DISCORD_TOKEN")[0]
    except Exception:
        sys.exit("discord-watch: DISCORD_TOKEN is not set")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--config", default=os.path.join(here, "discord-watch.config.json"))
    ap.add_argument("--cursors", default=os.path.join(here, "discord-watch.cursors.json"))
    ap.add_argument("--once", action="store_true", help="one pass over all channels, then exit")
    ap.add_argument("--delay", type=float, default=3.0, help="seconds between two channel reads (rate limit)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    try:
        cfg = json.load(open(a.config, encoding="utf-8"))
    except FileNotFoundError:
        sys.exit(f"discord-watch: config not found: {a.config} (copy discord-watch.config.example.json)")
    bot = cfg["bot_user_id"]                       # our own posts are skipped
    vip = {cfg["robert_user_id"]: "ROBERT ", cfg["sergeant_d_user_id"]: "SERGEANT-D "}
    chans = {cid: (c["name"], c.get("mode", "all")) for cid, c in cfg["channels"].items()}
    tok = load_token()
    hdr = {"Authorization": "Bot " + tok, "User-Agent": UA}

    def get(path):
        return json.load(urllib.request.urlopen(urllib.request.Request(API + path, headers=hdr), timeout=20))

    # DM channels are created-or-fetched per user (idempotent); the bot cannot list them
    for name, uid in cfg.get("dm_users", {}).items():
        try:
            req = urllib.request.Request(API + "/users/@me/channels", data=json.dumps({"recipient_id": uid}).encode(),
                                         headers=dict(hdr, **{"Content-Type": "application/json"}), method="POST")
            chans[json.load(urllib.request.urlopen(req, timeout=20))["id"]] = (name, "all")
        except Exception as e:
            print(f"discord-watch: DM with {name} not opened: {e}", file=sys.stderr)
    for cid, name in cfg.get("dm_channels", {}).items():
        chans.setdefault(cid, (name, "all"))

    try:
        cur = json.load(open(a.cursors))
    except Exception:
        cur = {}
    for c in chans:
        cur.setdefault(c, now_snowflake())
    json.dump(cur, open(a.cursors, "w"))

    while True:
        for c, (name, mode) in list(chans.items()):
            try:
                msgs = sorted(get(f"/channels/{c}/messages?limit=50&after={cur[c]}"), key=lambda m: int(m["id"]))
                for m in msgs:
                    au = m["author"]
                    if au.get("bot") or au["id"] == bot:
                        continue
                    text = m.get("content", "")
                    att = [x["filename"] for x in m.get("attachments", [])]
                    mention = bot in [u["id"] for u in m.get("mentions", [])]
                    # "focus" channels are busy dev channels: only the VIPs, mentions of the bot, files or questions
                    if mode == "focus" and not (au["id"] in vip or mention or att or "?" in text):
                        continue
                    ref = (m.get("message_reference") or {}).get("message_id", "")
                    print(f"{vip.get(au['id'], '')}#{name} {m['id']} {au.get('username')}{' ->' + ref if ref else ''}"
                          f"{' @bot' if mention else ''}{' [att:' + ','.join(att) + ']' if att else ''}: {text[:300]!r}", flush=True)
                if msgs:
                    cur[c] = msgs[-1]["id"]
                    json.dump(cur, open(a.cursors, "w"))
            except Exception as e:   # one bad channel or a network blip must not stop the others
                print(f"discord-watch: {name}: {e}", file=sys.stderr)
            time.sleep(a.delay)
        if a.once:
            return
        time.sleep(90)


if __name__ == "__main__":
    main()
