#!/usr/bin/env python3
"""Turn new WeChat group messages into batch messages, and keep the cursor.

Reading is done by a local read-only WeChat reader that emits one JSON event per
line (for example `wechat-cli tail <群ID>@chatroom --since-local-id N --jsonl`).
This script only converts its output:

- anchor = message.id.server_id_str (stable across devices)
- author = message.sender_wxid (stable; nicknames change)
- date   = message.time_iso, local time
- skipped: the operator's own messages and non-text kinds (stickers, images ...)

The cursor is the last `local_id` seen. local_id is device-local, so a new
machine or reinstall needs a new cursor; anchors stay the same. Run `advance`
only after the CRM write was read back, so a failed run never skips messages.
The reader returns a page at a time: repeat until no new events come back.
"""

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path


KEEP_KINDS = {"text", "quote"}


def read_events(lines, cursor):
    chat, last = cursor.get("chat"), cursor.get("last_local_id", 0)
    messages, skipped = [], {}
    for line in lines:
        if not line.strip():
            continue
        message = json.loads(line).get("message")
        if not isinstance(message, dict):
            continue
        ident = message["id"]
        if chat and ident["talker"] != chat:
            raise ValueError(f"event from another chat: {ident['talker']}")
        if ident["local_id"] <= last:
            raise ValueError("event at or before the cursor; read with --since-local-id")
        last = ident["local_id"]
        reason = ("from_me" if message.get("is_from_me")
                  else None if message.get("kind") in KEEP_KINDS else f"kind:{message.get('kind')}")
        if reason:
            skipped[reason] = skipped.get(reason, 0) + 1
            continue
        day = message["time_iso"][:10]
        if date.fromisoformat(day).isoformat() != day:
            raise ValueError(f"bad time_iso on {ident['server_id_str']}")
        messages.append({"anchor": ident["server_id_str"], "author": message["sender_wxid"],
                         "date": day, "text": message["text"]})
    return {"messages": messages, "skipped": skipped, "advance_to": last}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    read = commands.add_parser("read", help="Convert reader events (stdin or file) after the cursor")
    read.add_argument("events", nargs="?", type=Path, help="JSONL events; default stdin")
    read.add_argument("--cursor", type=Path, required=True)
    advance = commands.add_parser("advance", help="Move the cursor after a verified CRM write")
    advance.add_argument("--cursor", type=Path, required=True)
    advance.add_argument("--to", type=int, required=True, help="advance_to from the read")
    args = parser.parse_args()
    try:
        cursor = json.loads(args.cursor.read_text(encoding="utf-8")) if args.cursor.exists() else {}
        if args.command == "read":
            text = args.events.read_text(encoding="utf-8") if args.events else sys.stdin.read()
            print(json.dumps(read_events(text.splitlines(), cursor), ensure_ascii=False, indent=2))
        else:
            os.umask(0o077)
            cursor["last_local_id"] = args.to
            args.cursor.write_text(json.dumps(cursor, ensure_ascii=False) + "\n", encoding="utf-8")
    except (KeyError, OSError, ValueError) as error:
        parser.exit(1, f"{type(error).__name__}: {error}\n")


if __name__ == "__main__":
    main()
