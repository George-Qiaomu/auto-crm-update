#!/usr/bin/env python3
"""Ask Codex to extract member signals from messages, and save the whole run.

The model gets SKILL.md, the batch format, the messages, the roster and the
member's earlier CRM records (so it can link updates with `follows`). It must
answer with one batch JSON object. Nothing it returns is trusted: sync.py checks
every candidate before anything is written.
"""

import argparse
import json
import re
import sqlite3
import subprocess
import tempfile
from contextlib import closing
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def prior_records(db_path):
    if not db_path or not Path(db_path).exists():
        return []
    records = []
    with closing(sqlite3.connect(db_path)) as db:
        for member, observed, source_json, signals_json in db.execute(
                "SELECT member_id, observed_date, source_json, signals_json FROM crm_insights "
                "ORDER BY observed_date, rowid"):
            source = json.loads(source_json)
            for signal in json.loads(signals_json):
                records.append({"member_id": member, "date": observed, "source": source["id"],
                                "anchor": source["anchor"], **{k: signal[k] for k in
                                ("kind", "status", "topic", "summary", "tags") if k in signal}})
    return records


def build_prompt(source, messages, roster, prior):
    return f"""你在执行仓库里的 member-insights-crm Skill。先读 SKILL.md 和 references/batch.md，按其中规则工作。

任务：从下面这批发言中提取成员线索，输出一个批次 JSON（格式见 references/batch.md）。
- source 固定为：{json.dumps(source, ensure_ascii=False)}
- messages 原样放进批次，不要改写。
- 每条发言一个 candidate。是本人的想尝试、卡点或愿意提供的帮助才写 signals；寒暄、附和用 "omit"；说话人没确认（author 以 unmapped: 开头）或归属不清用 "review" 并写 reason。
- quote 必须逐字摘自该条发言。
- 如果是在更新下面「已有记录」里同一位成员的旧议题，写 follows（source、anchor、topic 照抄旧记录），状态改成 resolved / withdrawn / trying 时尤其要写。
- tags 只能从这个固定列表里选 1–3 个：{json.dumps(roster.get('tags', []), ensure_ascii=False)}。引荐和话题靠共同标签配对，列表外的标签会被脚本拦下。

成员对应（来源作者 ID → CRM 成员 ID）：
{json.dumps(roster["members"], ensure_ascii=False)}

已有记录：
{json.dumps(prior, ensure_ascii=False, indent=1)}

messages：
{json.dumps(messages, ensure_ascii=False, indent=1)}

只输出这个 JSON 对象本身，不要解释，不要代码块。"""


def parse_batch(text):
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fenced:
        text = fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1])


def pin_messages(batch, messages):
    """Quotes are checked against `messages`, so they must be the input, never the model's copy."""
    changed = batch.get("messages") != messages
    batch["messages"] = messages
    return changed


def run_codex(prompt, timeout=900):
    with tempfile.TemporaryDirectory() as directory:
        out = Path(directory) / "last.txt"
        completed = subprocess.run(
            ["codex", "exec", "--skip-git-repo-check", "-s", "read-only", "-C", str(ROOT),
             "-o", str(out), "-"],
            input=prompt, text=True, capture_output=True, timeout=timeout)
        if completed.returncode != 0 or not out.exists():
            raise RuntimeError(f"codex exec failed ({completed.returncode}): {completed.stderr[-800:]}")
        return out.read_text(encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("messages", type=Path, help="JSON array of messages (from transcript.py or chat.py)")
    parser.add_argument("roster", type=Path)
    parser.add_argument("--kind", required=True, choices=["workshop", "group_chat", "survey"])
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--crm", type=Path, help="Local CRM to read earlier records from")
    parser.add_argument("--save-run", type=Path, help="Folder to keep prompt, raw answer and batch")
    parser.add_argument("--out", type=Path, required=True, help="Where to write the batch JSON")
    args = parser.parse_args()
    roster = json.loads(args.roster.read_text(encoding="utf-8"))
    messages = json.loads(args.messages.read_text(encoding="utf-8"))
    if isinstance(messages, dict):
        messages = messages["messages"]
    source = {"scope": roster["scope"], "kind": args.kind, "id": args.source_id}
    prompt = build_prompt(source, messages, roster, prior_records(args.crm))
    raw = run_codex(prompt)
    batch = parse_batch(raw)
    if pin_messages(batch, messages):
        print("note: the model changed the messages; the original input was put back before checking")
    args.out.write_text(json.dumps(batch, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.save_run:
        args.save_run.mkdir(parents=True, exist_ok=True)
        (args.save_run / "prompt.md").write_text(prompt + "\n", encoding="utf-8")
        (args.save_run / "codex-answer.txt").write_text(raw, encoding="utf-8")
    print(f"wrote {args.out}: {len(batch.get('candidates', []))} candidates")


if __name__ == "__main__":
    main()
