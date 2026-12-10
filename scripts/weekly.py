#!/usr/bin/env python3
"""Weekly CRM update: new group messages → Codex extraction → checks → CRM → board.

Runs at most once per scheduled slot (default Wednesday 22:00, local time).
It is safe to call often: when the latest slot already succeeded it exits at once.
launchd calls it at the slot, at every login and every hour, so a Mac that was
asleep, switched off or offline catches up at the next chance. The chat cursor
only moves after the CRM write was read back, so a failed run loses nothing and
the next call retries.

Config (JSON): chat, roster, crm, cursor, state, reports, and optional
schedule {"weekday": 2, "hour": 22, "minute": 0} (Monday = 0) and
reader (command list, default ["wechat-cli", "tail"]).
"""

import argparse
import fcntl
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from board import build, render
from chat import read_events
from extract import build_prompt, parse_batch, pin_messages, prior_records, run_codex
from sync import apply_local, plan


def latest_slot(now, weekday=2, hour=22, minute=0):
    slot = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    slot -= timedelta(days=(now.weekday() - weekday) % 7)
    if slot > now:
        slot -= timedelta(days=7)
    return slot


def load_json(path, default):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save_json(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def wechat_reader(command, chat):
    def read(since):
        completed = subprocess.run([*command, chat, "--since-local-id", str(since), "--jsonl"],
                                   capture_output=True, text=True, timeout=300,
                                   env={**os.environ, "WECHAT_CLI_STRICT_READ_ONLY": "1"})
        if completed.returncode != 0:
            raise RuntimeError(f"reader failed: {completed.stderr[-500:]}")
        return completed.stdout.splitlines()
    return read


def codex_extractor(source, messages, roster, crm):
    batch = parse_batch(run_codex(build_prompt(source, messages, roster, prior_records(crm))))
    pin_messages(batch, messages)
    return batch


def read_new(read, cursor, max_pages=100):
    """Page through the reader until nothing new comes back."""
    messages, skipped, last = [], {}, cursor.get("last_local_id", 0)
    for _ in range(max_pages):
        page = read_events(read(last), {**cursor, "last_local_id": last})
        if page["advance_to"] == last:
            break
        messages += page["messages"]
        for reason, count in page["skipped"].items():
            skipped[reason] = skipped.get(reason, 0) + count
        last = page["advance_to"]
    return messages, skipped, last


def run(config, now, read, extract, force=False):
    schedule = config.get("schedule", {})
    slot = latest_slot(now, schedule.get("weekday", 2), schedule.get("hour", 22), schedule.get("minute", 0))
    state = load_json(config["state"], {})
    if not force and state.get("last_success", "") >= slot.isoformat():
        return {"status": "not_due", "slot": slot.isoformat()}
    roster = load_json(config["roster"], None)
    cursor = load_json(config["cursor"], {"chat": config["chat"], "last_local_id": 0})
    try:
        messages, skipped, last = read_new(read, cursor)
        summary = {"slot": slot.isoformat(), "new_messages": len(messages), "skipped": skipped}
        if messages:
            source = {"scope": roster["scope"], "kind": "group_chat", "id": config["chat"]}
            batch = extract(source, messages, roster, config["crm"])
            pin_messages(batch, messages)
            checked = plan(batch, roster)
            applied = apply_local(checked["rows"], config["crm"])
            summary.update({"written": len(applied["created"]), "unchanged": len(applied["unchanged"]),
                            "review": checked["review"] + applied["review"],
                            "conflict": applied["conflict"], "omitted": checked["omitted"]})
        save_json(config["cursor"], {**cursor, "last_local_id": last})
        board = render(build(config["crm"], now.date().isoformat()), roster.get("names", {}))
        report = Path(config["reports"]) / f"{now.date().isoformat()}.md"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(f"# CRM 周更新 · {now:%Y-%m-%d %H:%M}\n\n```json\n"
                          f"{json.dumps(summary, ensure_ascii=False, indent=2)}\n```\n\n{board}", encoding="utf-8")
        save_json(config["state"], {**state, "last_success": now.isoformat(), "last_report": str(report),
                                    "last_error": None})
        return {"status": "done", "report": str(report), **summary}
    except Exception as error:
        save_json(config["state"], {**state, "last_error": f"{now.isoformat()} {type(error).__name__}: {error}"})
        raise


def notify(text):
    subprocess.run(["osascript", "-e", f'display notification "{text}" with title "成员 CRM"'],
                   capture_output=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("config", type=Path)
    parser.add_argument("--force", action="store_true", help="Run even if this slot already succeeded")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    lock = open(Path(config["state"]).with_suffix(".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("another run is in progress")
        return
    read = wechat_reader(config.get("reader", ["wechat-cli", "tail"]), config["chat"])
    try:
        result = run(config, datetime.now().astimezone(), read, codex_extractor, args.force)
    except Exception as error:
        notify(f"周更新失败，下次会重试：{type(error).__name__}")
        raise
    if result["status"] == "done":
        notify(f"周更新完成：新消息 {result['new_messages']} 条，写入 {result.get('written', 0)} 条")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
