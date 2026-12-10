#!/usr/bin/env python3
"""Build the operator's next-step board from the local CRM.

The board is part of the CRM and is for the operator to read. It lists:
- follow-ups: open threads with no new evidence for a while, plus a question to ask
- introductions: open needs (not ones already being tried) and another member's
  offer that share a tag, one row per pair of members
- topics: tags where three or more members have open threads
Nothing here is sent. The operator decides what to say in the group or the next workshop.
"""

import argparse
import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import date
from pathlib import Path


OPEN = {"active", "trying"}
NEEDS = {"problem", "interest"}
STATUS_LABEL = {"active": "待推进", "trying": "正在尝试", "resolved": "已解决", "withdrawn": "已撤回"}
KIND_LABEL = {"problem": "卡点", "interest": "想尝试", "offer": "能提供"}
QUESTION = {
    ("interest", "trying"): "在试的{topic}，现在效果怎么样？有新的卡点吗？",
    ("problem", "trying"): "{topic}正在用新办法处理，进展怎么样？",
    ("interest", "active"): "之前提到的{topic}，后来有进展吗？",
    ("problem", "active"): "{topic}现在还卡着吗？",
}


def label(item):
    return STATUS_LABEL["trying"] if item["status"] == "trying" else KIND_LABEL[item["kind"]]


def load_threads(db_path, as_of):
    """Return the latest state of every thread, using evidence up to `as_of`."""
    threads = {}
    with closing(sqlite3.connect(db_path)) as db:
        rows = db.execute("SELECT member_id, observed_date, source_json, signals_json "
                          "FROM crm_insights ORDER BY observed_date, rowid")
        for member, observed, source_json, signals_json in rows:
            if observed > as_of:
                continue
            source = json.loads(source_json)
            for signal in json.loads(signals_json):
                ref = f"{source['id']}#{source['anchor']}"
                thread = signal.get("thread") or f"{ref}/{signal['topic']}"
                threads[thread] = {**signal, "member": member, "date": observed,
                                   "evidence": ref, "thread": thread}
    return list(threads.values())


def build(db_path, as_of, stale_days=21, topic_min=3):
    today = date.fromisoformat(as_of)
    live = [item for item in load_threads(db_path, as_of) if item["status"] in OPEN]
    needs = [item for item in live if item["kind"] in NEEDS]
    offers = [item for item in live if item["kind"] == "offer"]
    followups = []
    for item in needs:
        quiet = (today - date.fromisoformat(item["date"])).days
        if quiet >= stale_days:
            question = QUESTION[(item["kind"], item["status"])].format(topic=f"「{item['topic']}」")
            followups.append({**item, "quiet_days": quiet, "question": question})
    pairs = defaultdict(lambda: {"needs": [], "offers": [], "tags": set()})
    for need in needs:
        if need["status"] == "trying":
            continue
        for offer in offers:
            shared = set(need["tags"]) & set(offer["tags"])
            if shared and need["member"] != offer["member"]:
                pair = pairs[(need["member"], offer["member"])]
                pair["needs"] += [need] if need not in pair["needs"] else []
                pair["offers"] += [offer] if offer not in pair["offers"] else []
                pair["tags"] |= shared
    intros = [{"need_member": need_member, "offer_member": offer_member, **pair,
               "tags": sorted(pair["tags"])}
              for (need_member, offer_member), pair in pairs.items()]
    by_tag = defaultdict(list)
    for item in live:
        for tag in item["tags"]:
            by_tag[tag].append(item)
    topics = [{"tag": tag, "items": items} for tag, items in sorted(by_tag.items())
              if len({item["member"] for item in items}) >= topic_min]
    return {"as_of": as_of, "followups": followups, "intros": intros, "topics": topics}


def render(board, names=None):
    names = names or {}
    who = lambda member: names.get(member, member)
    lines = [f"# 下一步看板 · 截至 {board['as_of']}", "",
             "供运营者参考，决定下次工作坊或群里说什么。看板不发送任何消息。", "",
             "## 跟进追问", ""]
    if board["followups"]:
        lines += ["| 成员 | 议题 | 当前状态 | 最近证据 | 可以问 |", "| --- | --- | --- | --- | --- |"]
        for item in board["followups"]:
            lines.append(f"| {who(item['member'])} | {item['topic']} | {STATUS_LABEL[item['status']]}："
                         f"{item['summary']} | {item['date']} · {item['evidence']}（{item['quiet_days']} 天无更新） "
                         f"| {item['question']} |")
    else:
        lines.append("暂无。")
    lines += ["", "## 引荐建议", ""]
    if board["intros"]:
        lines += ["| 有需要 | 可能帮上忙 | 共同标签 | 发出前确认 |", "| --- | --- | --- | --- |"]
        cite = lambda items: "；".join(f"{item['summary']}（{item['evidence']}）" for item in items)
        for pair in board["intros"]:
            lines.append(f"| {who(pair['need_member'])}：{cite(pair['needs'])} "
                         f"| {who(pair['offer_member'])}：{cite(pair['offers'])} "
                         f"| {'、'.join(pair['tags'])} | 双方是否仍需要、仍愿意 |")
    else:
        lines.append("暂无。")
    lines += ["", "## 下次可以聊的话题", ""]
    if board["topics"]:
        for topic in board["topics"]:
            parts = "；".join(f"{who(item['member'])} · {label(item)}「{item['topic']}」"
                             for item in topic["items"])
            lines.append(f"- **{topic['tag']}**：{parts}")
    else:
        lines.append("暂无。")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sqlite", type=Path)
    parser.add_argument("--as-of", default=date.today().isoformat(), help="YYYY-MM-DD, default today")
    parser.add_argument("--stale-days", type=int, default=21)
    parser.add_argument("--names", type=Path, help="Optional JSON mapping member IDs to display names")
    args = parser.parse_args()
    try:
        names = json.loads(args.names.read_text(encoding="utf-8")) if args.names else {}
        print(render(build(args.sqlite, args.as_of, args.stale_days), names), end="")
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{type(error).__name__}: {error}\n")


if __name__ == "__main__":
    main()
