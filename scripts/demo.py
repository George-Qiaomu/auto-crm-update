"""Replay the synthetic month in an isolated local CRM and print every stage."""
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from board import build, render
from chat import read_events
from sync import apply_local, plan
from transcript import read_transcript


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
AS_OF = "2026-05-10"


def load(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def text(name):
    return (EXAMPLES / name).read_text(encoding="utf-8")


def main():
    roster = load("roster.json")
    names = load("members.json")

    print("① 工作坊：语音转写 CSV → 已确认说话人的发言")
    spoken = read_transcript(text("workshop-asr.csv"), load("workshop-speakers.json"))
    for message in spoken:
        print(f"   {message['anchor']}  {message['author']}")
    print("② 微信群：只读读取工具输出的新事件 → 发言")
    cursor = load("wechat-cursor.json")
    read = read_events(text("wechat-tail.jsonl").splitlines(), cursor)
    print(f"   游标 local_id {cursor['last_local_id']} 之后：保留 {len(read['messages'])} 条，"
          f"跳过 {sum(read['skipped'].values())} 条 {read['skipped']}，写入成功后游标移到 {read['advance_to']}")

    with TemporaryDirectory() as directory:
        db_path = Path(directory) / "demo.sqlite"
        print("③ 提取结果经脚本校验后写入 CRM")
        for filename in ("workshop.json", "group-chat.json"):
            batch = plan(load(filename), roster)
            receipt = apply_local(batch["rows"], db_path)
            replay = apply_local(batch["rows"], db_path)
            print(f"   {filename}  写入 {len(receipt['created'])} 条，"
                  f"待核对 {len(batch['review']) + len(receipt['review'])} 条，"
                  f"跳过 {batch['omitted']} 条，重跑新增 {len(replay['created'])} 条")

        print("\n成员 A 的两条议题线")
        with sqlite3.connect(db_path) as db:
            history = db.execute("SELECT observed_date, signals_json FROM crm_insights "
                                 "WHERE member_id = 'demo-A' ORDER BY observed_date, rowid")
            for observed, signals in history:
                for signal in json.loads(signals):
                    print(f"   {observed}  {signal['topic']:<6} {signal['status']:<9} {signal['summary']}")

        print()
        print(render(build(db_path, AS_OF), names))
    print("微信群回顾示例\n")
    print(text("recap.txt"))


if __name__ == "__main__":
    main()
