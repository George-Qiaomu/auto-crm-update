#!/usr/bin/env python3
"""Check an evidence batch and optionally append it to a local SQLite CRM."""

import argparse
import hashlib
import json
import os
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path


SOURCE_KINDS = {"workshop", "group_chat", "survey"}
SIGNAL_KINDS = {"interest", "problem", "offer"}
SIGNAL_STATUSES = {"active", "resolved", "withdrawn"}


def json_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def required_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return value.strip()


def by_anchor(entries, label):
    if not isinstance(entries, list):
        raise ValueError(f"{label} must be an array")
    index = {}
    for entry in entries:
        anchor = required_text(entry["anchor"], f"{label}.anchor")
        if anchor in index:
            raise ValueError(f"Duplicate anchor in {label}: {anchor}")
        index[anchor] = entry
    return index


def read_signals(candidate, text):
    signals = candidate.get("signals")
    if not isinstance(signals, list) or not signals:
        raise ValueError("no_signals")
    clean_signals = []
    topics = set()
    for signal in signals:
        if not isinstance(signal, dict):
            raise ValueError("invalid_signal")
        kind = signal.get("kind")
        status = signal.get("status")
        if kind not in SIGNAL_KINDS or status not in SIGNAL_STATUSES:
            raise ValueError("invalid_signal_type_or_status")
        quote = required_text(signal.get("quote"), "quote")
        if quote not in text:
            raise ValueError("quote_missing_from_source")
        topic = required_text(signal.get("topic"), "topic")
        if (kind, topic) in topics:
            raise ValueError("duplicate_topic_in_turn")
        topics.add((kind, topic))
        clean_signals.append({
            "kind": kind,
            "status": status,
            "topic": topic,
            "summary": required_text(signal.get("summary"), "summary"),
        })
    return sorted(clean_signals, key=lambda item: (item["kind"], item["topic"]))


def make_row(source, anchor, candidate, message, members):
    if message is None:
        raise ValueError("missing_source_anchor")
    author = required_text(message.get("author"), "message.author")
    if author != candidate.get("author"):
        raise ValueError("author_mismatch")
    member_ids = members.get(author, [])
    if len(member_ids) != 1:
        raise ValueError("member_missing_or_ambiguous")
    raw_date = required_text(message.get("date"), "message.date")
    try:
        observed_date = date.fromisoformat(raw_date).isoformat()
    except ValueError as error:
        raise ValueError("invalid_source_date") from error
    if observed_date != raw_date:
        raise ValueError("invalid_source_date")
    signals = read_signals(candidate, required_text(message.get("text"), "message.text"))
    key_basis = [source["scope"], source["kind"], source["id"], anchor]
    key = hashlib.sha256(json_text(key_basis).encode("utf-8")).hexdigest()
    return {
        "key": key,
        "member_id": member_ids[0],
        "source": {**source, "anchor": anchor},
        "date": observed_date,
        "signals": signals,
    }


def plan(batch, roster):
    source = {field: required_text(batch["source"].get(field), field)
              for field in ("scope", "kind", "id")}
    if source["kind"] not in SOURCE_KINDS or source["scope"] != roster.get("scope"):
        raise ValueError("Source kind or roster scope is invalid")
    members = roster["members"]
    if not isinstance(members, dict):
        raise ValueError("roster.members must be an object")
    for member_ids in members.values():
        if not isinstance(member_ids, list) or any(
            not isinstance(item, str) or not item.strip() or item != item.strip()
            for item in member_ids
        ):
            raise ValueError("Roster values must be arrays of member record IDs")
    messages = by_anchor(batch["messages"], "messages")
    candidates = by_anchor(batch["candidates"], "candidates")
    result = {"rows": [], "review": [], "omitted": 0}
    for anchor, candidate in candidates.items():
        disposition = candidate.get("disposition")
        if disposition == "omit":
            result["omitted"] += 1
            continue
        if disposition != "ready":
            reason = candidate.get("reason") or "needs_review"
            result["review"].append({"anchor": anchor, "reason": reason})
            continue
        try:
            row = make_row(source, anchor, candidate, messages.get(anchor), members)
        except (ValueError, TypeError) as error:
            result["review"].append({"anchor": anchor, "reason": str(error)})
            continue
        result["rows"].append(row)
    result["ready"] = len(result["rows"])
    return result


def apply_local(rows, path):
    outcomes = {"created": [], "unchanged": [], "conflict": []}
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS crm_insights (
            key TEXT PRIMARY KEY,
            member_id TEXT NOT NULL,
            observed_date TEXT NOT NULL,
            source_json TEXT NOT NULL,
            signals_json TEXT NOT NULL
        )""")
        for row in rows:
            key = row["key"]
            values = (row["member_id"], row["date"], json_text(row["source"]),
                      json_text(row["signals"]))
            insert = db.execute("INSERT INTO crm_insights VALUES (?, ?, ?, ?, ?) "
                                "ON CONFLICT(key) DO NOTHING", (key, *values))
            readback = db.execute("SELECT member_id, observed_date, source_json, signals_json "
                                  "FROM crm_insights WHERE key = ?", (key,)).fetchone()
            if insert.rowcount == 1:
                if readback != values:
                    raise RuntimeError(f"Readback failed for {key}")
                outcomes["created"].append(key)
            elif readback == values:
                outcomes["unchanged"].append(key)
            else:
                outcomes["conflict"].append(key)
    return outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("roster", type=Path)
    parser.add_argument("--sqlite", type=Path, help="Append rows to this local CRM and read them back")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        batch = json.loads(args.batch.read_text(encoding="utf-8"))
        roster = json.loads(args.roster.read_text(encoding="utf-8"))
        result = plan(batch, roster)
        if args.sqlite is not None:
            result["applied"] = apply_local(result["rows"], args.sqlite)
    except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{type(error).__name__}: {error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
