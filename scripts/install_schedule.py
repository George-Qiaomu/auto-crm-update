#!/usr/bin/env python3
"""Install, check or remove the weekly launchd job (macOS, current user only).

    python3 scripts/install_schedule.py install ~/.member-crm/config.json
    python3 scripts/install_schedule.py status
    python3 scripts/install_schedule.py remove
"""

import argparse
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABEL = "local.member-crm.weekly"
PLIST = Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"
DOMAIN = f"gui/{os.getuid()}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["install", "status", "remove"])
    parser.add_argument("config", nargs="?", type=Path)
    args = parser.parse_args()
    if args.action == "install":
        config = args.config.expanduser().resolve()
        logs = config.parent / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        text = (ROOT / "scripts/launchd/member-crm-weekly.plist.template").read_text(encoding="utf-8")
        for key, value in {"__REPO__": ROOT, "__CONFIG__": config, "__LOGDIR__": logs, "__HOME__": Path.home()}.items():
            text = text.replace(key, str(value))
        subprocess.run(["launchctl", "bootout", DOMAIN, str(PLIST)], capture_output=True)
        PLIST.write_text(text, encoding="utf-8")
        subprocess.run(["launchctl", "bootstrap", DOMAIN, str(PLIST)], check=True)
        print(f"installed {PLIST}")
    elif args.action == "status":
        subprocess.run(["launchctl", "print", f"{DOMAIN}/{LABEL}"])
    else:
        subprocess.run(["launchctl", "bootout", DOMAIN, str(PLIST)])
        PLIST.unlink(missing_ok=True)
        print("removed")


if __name__ == "__main__":
    main()
