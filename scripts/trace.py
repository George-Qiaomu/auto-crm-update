#!/usr/bin/env python3
"""Follow one simulated message from the transcript into the CRM, step by step.

Then show the same member's later group message joining the same topic thread,
and two lines the checks stop: a quote the extractor reworded, and a speaker
nobody confirmed. All data is simulated.
"""

import json
import sqlite3
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from sync import apply_local, plan
from transcript import read_transcript


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
ANCHOR = "00:04:10@L2"


def load(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def show(value):
    return json.dumps(value, ensure_ascii=False, indent=2).replace("\n", "\n     ")


def one(batch, anchor):
    """The batch cut down to one message and its candidate."""
    single = deepcopy(batch)
    single["messages"] = [m for m in batch["messages"] if m["anchor"] == anchor]
    single["candidates"] = [c for c in batch["candidates"] if c["anchor"] == anchor]
    return single


def checks(batch, roster):
    message, candidate = batch["messages"][0], batch["candidates"][0]
    members = roster["members"].get(message["author"], [])
    signal = candidate["signals"][0]
    return [
        ("定位存在于原文", candidate["anchor"] == message["anchor"]),
        ("提取结果的说话人与原文一致", candidate["author"] == message["author"]),
        ("说话人只对应一位成员", len(members) == 1),
        ("原话逐字出现在原文里", signal["quote"] in message["text"]),
        ("类型和状态在允许范围内", signal["kind"] in {"interest", "problem", "offer"}
         and signal["status"] in {"active", "trying", "resolved", "withdrawn"}),
    ]


def print_checks(batch, roster):
    for label, passed in checks(batch, roster):
        print(f"     {'✓' if passed else '✗'} {label}")


def main():
    roster = load("roster.json")
    workshop = load("workshop.json")
    csv_text = (EXAMPLES / "workshop-asr.csv").read_text(encoding="utf-8")
    line = csv_text.splitlines()[1]

    print("① 输入：会后转写的一行（说话人还是匿名标签）")
    print(f"     {line}")

    print("\n② 运营者确认 SPEAKER_00 是成员 A 后，整理成一条发言")
    spoken = read_transcript(csv_text, load("workshop-speakers.json"))
    message = next(m for m in spoken if m["anchor"] == ANCHOR)
    print(f"     {show(message)}")

    print("\n③ Skill 提取：这句话说明成员 A 卡在哪里")
    single = one(workshop, ANCHOR)
    print(f"     {show(single['candidates'][0]['signals'][0])}")

    print("\n④ 脚本检查")
    print_checks(single, roster)
    result = plan(single, roster)
    print(f"     结论：可写入 {result['ready']} 条，待核对 {len(result['review'])} 条")

    with TemporaryDirectory() as directory:
        db_path = Path(directory) / "crm.sqlite"
        print("\n⑤ 写入 CRM 并读回（入库的只有摘要、成员、状态、日期和定位，不存原话全文）")
        receipt = apply_local(result["rows"], db_path)
        with sqlite3.connect(db_path) as db:
            row = db.execute("SELECT member_id, observed_date, source_json, signals_json "
                             "FROM crm_insights").fetchone()
        stored = {"member_id": row[0], "observed_date": row[1],
                  "source": json.loads(row[2]), "signals": json.loads(row[3])}
        print(f"     新建 {len(receipt['created'])} 行，读回内容：\n     {show(stored)}")
        again = apply_local(result["rows"], db_path)
        print(f"     同一句再跑一次：新增 {len(again['created'])} 行，未变 {len(again['unchanged'])} 行")

        print("\n⑥ 一个月后，A 在群里说问题解决了。新记录指向三月那条，接在同一条议题线上")
        rest = plan(one(workshop, "00:05:23@L4"), roster)
        apply_local(rest["rows"], db_path)
        chat = load("group-chat.json")
        april = one(chat, "7300000000000000701")
        apply_local(plan(april, roster)["rows"], db_path)
        with sqlite3.connect(db_path) as db:
            rows = db.execute("SELECT observed_date, signals_json FROM crm_insights "
                              "ORDER BY observed_date, rowid").fetchall()
        for observed, signals in rows:
            for signal in json.loads(signals):
                if signal["topic"] == "复盘时新人不开口":
                    print(f"     {observed}  {signal['status']:<9} {signal['summary']}")

    print("\n⑦ 检查拦下的两种情况")
    reworded = deepcopy(single)
    reworded["candidates"][0]["signals"][0]["quote"] = "新老师都不愿意说自己遇到了什么困难。"
    print("   a. 提取时把原话改写了（原文里没有这句）")
    print_checks(reworded, roster)
    print(f"     结论：{plan(reworded, roster)['review']}")
    print("   b. 说话人没人确认（SPEAKER_02）")
    unconfirmed = one(workshop, "00:06:00@L5")
    print_checks(unconfirmed, roster)
    print(f"     结论：{plan(unconfirmed, roster)['review']}")


if __name__ == "__main__":
    main()
