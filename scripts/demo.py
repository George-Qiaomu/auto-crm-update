"""Replay two synthetic sources in an isolated local CRM and print the result."""
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from sync import apply_local, plan


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def load(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def main():
    roster = load("roster.json")
    with TemporaryDirectory() as directory:
        db_path = Path(directory) / "demo.sqlite"
        for filename in ("workshop.json", "group-chat.json"):
            batch = plan(load(filename), roster)
            receipt = apply_local(batch["rows"], db_path)
            replay = apply_local(batch["rows"], db_path)
            print(f"{filename}  写入 {len(receipt['created'])} 条，"
                  f"待核对 {len(batch['review'])} 条，重跑新增 {len(replay['created'])} 条")
        with sqlite3.connect(db_path) as db:
            history = db.execute("SELECT observed_date, signals_json FROM crm_insights "
                                 "WHERE member_id = ? ORDER BY observed_date", ("demo-A",))
            print("\n成员 A · 轮值排班")
            for observed, signals in history:
                for signal in json.loads(signals):
                    if signal["topic"] == "轮值排班":
                        print(f"{observed}  {signal['status']}  {signal['summary']}")
    print("\n微信群回顾示例\n")
    print((EXAMPLES / "recap.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
