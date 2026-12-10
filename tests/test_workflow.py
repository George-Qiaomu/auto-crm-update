import json
import sqlite3
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from board import build, render
from chat import read_events
from sync import apply_local, plan
from transcript import read_transcript
from weekly import latest_slot, run as weekly_run
from extract import pin_messages


def fixture(name):
    return json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))


def text(name):
    return (ROOT / "examples" / name).read_text(encoding="utf-8")


class InputLaneTests(unittest.TestCase):
    def test_transcript_becomes_workshop_messages(self):
        messages = read_transcript(text("workshop-asr.csv"), fixture("workshop-speakers.json"))
        self.assertEqual(messages, fixture("workshop.json")["messages"])

    def test_wechat_events_become_group_messages(self):
        events = text("wechat-tail.jsonl").splitlines()
        read = read_events(events, fixture("wechat-cursor.json"))
        self.assertEqual(read["messages"], fixture("group-chat.json")["messages"])
        self.assertEqual(read["skipped"], {"kind:sticker": 1, "from_me": 1})
        self.assertEqual(read["advance_to"], 45)

    def test_wechat_events_before_cursor_or_from_other_chat_fail(self):
        events = text("wechat-tail.jsonl").splitlines()
        with self.assertRaises(ValueError):
            read_events(events, {"chat": "demo-group@chatroom", "last_local_id": 42})
        with self.assertRaises(ValueError):
            read_events(events, {"chat": "other@chatroom", "last_local_id": 0})


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workshop = fixture("workshop.json")
        self.roster = fixture("roster.json")
        self.directory = tempfile.TemporaryDirectory()
        self.db = Path(self.directory.name) / "demo.sqlite"

    def tearDown(self):
        self.directory.cleanup()

    def load_month(self):
        for name in ("workshop.json", "group-chat.json"):
            apply_local(plan(fixture(name), self.roster)["rows"], self.db)

    def test_unmapped_member_and_replay(self):
        result = plan(self.workshop, self.roster)
        self.assertEqual(result["ready"], 3)
        self.assertEqual(result["review"][0]["reason"], "member_missing_or_ambiguous")
        rows = result["rows"]
        self.assertEqual(len(apply_local(rows, self.db)["created"]), 3)
        self.assertEqual(len(apply_local(rows, self.db)["unchanged"]), 3)
        corrected = deepcopy(rows[0])
        corrected["member_id"] = "changed"
        self.assertEqual(apply_local([corrected], self.db)["conflict"], [corrected["key"]])

    def test_follows_joins_threads_across_sources(self):
        self.load_month()
        with sqlite3.connect(self.db) as connection:
            stored = connection.execute("SELECT signals_json FROM crm_insights WHERE "
                                        "member_id = 'demo-A' ORDER BY observed_date, rowid")
            threads = {}
            for (signals,) in stored:
                for signal in json.loads(signals):
                    threads.setdefault(signal["thread"], []).append(signal["status"])
        self.assertEqual(sorted(threads.values()), [["active", "resolved"], ["active", "trying"]])

    def test_follows_must_point_to_same_members_record(self):
        apply_local(plan(self.workshop, self.roster)["rows"], self.db)
        chat = fixture("group-chat.json")
        chat["candidates"][1]["signals"][0]["follows"]["anchor"] = "00:04:48@L3"
        outcome = apply_local(plan(chat, self.roster)["rows"], self.db)
        self.assertIn("follows_other_member", [item["reason"] for item in outcome["review"]])

    def test_closing_a_thread_needs_follows(self):
        chat = fixture("group-chat.json")
        del chat["candidates"][1]["signals"][0]["follows"]
        review = plan(chat, self.roster)["review"]
        self.assertEqual(review[0]["reason"], "closing_signal_needs_follows")

    def test_tag_outside_the_fixed_list_is_held(self):
        self.workshop["candidates"][1]["signals"][0]["tags"] = ["匿名卡片"]
        review = plan(self.workshop, self.roster)["review"]
        self.assertIn("unknown_tag:匿名卡片", [item["reason"] for item in review])

    def test_model_cannot_rewrite_the_source_to_fit_its_quote(self):
        original = deepcopy(self.workshop["messages"])
        self.workshop["candidates"][0]["signals"][0]["quote"] = "新老师都不愿意说自己遇到了什么困难。"
        self.workshop["messages"][0]["text"] = "新老师都不愿意说自己遇到了什么困难。"
        self.assertTrue(pin_messages(self.workshop, original))
        review = plan(self.workshop, self.roster)["review"]
        self.assertIn("quote_missing_from_source", [item["reason"] for item in review])

    def test_incorrect_quote_is_held(self):
        self.workshop["candidates"][0]["signals"][0]["quote"] = "未出现的原话"
        review = plan(self.workshop, self.roster)["review"]
        self.assertIn("quote_missing_from_source", [item["reason"] for item in review])

    def test_board_changes_with_the_date(self):
        self.load_month()
        march = build(self.db, "2026-03-10")
        self.assertEqual([(i["need_member"], i["offer_member"]) for i in march["intros"]],
                         [("demo-A", "demo-B")])
        self.assertEqual(march["followups"], [])
        may = build(self.db, "2026-05-10")
        self.assertEqual([(i["need_member"], i["offer_member"]) for i in may["intros"]],
                         [("demo-C", "demo-B")])
        self.assertEqual({(f["member"], f["topic"]) for f in may["followups"]},
                         {("demo-A", "先写卡片再说"), ("demo-C", "复盘太安静")})
        self.assertEqual([t["tag"] for t in may["topics"]], ["复盘"])

    def test_published_board_matches_code(self):
        self.load_month()
        self.assertEqual(render(build(self.db, "2026-05-10"), fixture("members.json")), text("board.md"))

    def test_recap_matches_both_speakers(self):
        paragraphs = text("recap.txt").strip().split("\n\n")
        for label, quote in zip(paragraphs[1::2], paragraphs[2::2]):
            author = "wxid_demo_" + label.split()[-1].lower()
            self.assertTrue(any(m["author"] == author and quote in m["text"]
                                for m in self.workshop["messages"]))
        self.assertEqual(len(paragraphs), 5)


class WeeklyTests(unittest.TestCase):
    def test_slot_is_the_last_wednesday_10pm(self):
        from datetime import datetime
        self.assertEqual(latest_slot(datetime(2026, 12, 9, 22, 30)), datetime(2026, 12, 9, 22, 0))
        self.assertEqual(latest_slot(datetime(2026, 12, 9, 21, 59)), datetime(2026, 12, 2, 22, 0))
        self.assertEqual(latest_slot(datetime(2026, 12, 14, 9, 0)), datetime(2026, 12, 9, 22, 0))

    def test_missed_slot_runs_once_then_waits(self):
        from datetime import datetime
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            (d / "cursor.json").write_text(text("wechat-cursor.json"), encoding="utf-8")
            config = {"chat": "demo-group@chatroom", "roster": str(ROOT / "examples/roster.json"),
                      "crm": str(d / "crm.sqlite"), "cursor": str(d / "cursor.json"),
                      "state": str(d / "state.json"), "reports": str(d / "reports")}
            apply_local(plan(fixture("workshop.json"), fixture("roster.json"))["rows"], d / "crm.sqlite")
            events = text("wechat-tail.jsonl").splitlines()
            read = lambda since: [e for e in events if json.loads(e)["message"]["id"]["local_id"] > since]
            extract = lambda source, messages, roster, crm: fixture("group-chat.json")
            # Mac was off on Wednesday night; it comes back on Thursday morning.
            thursday = datetime(2026, 12, 10, 8, 0).astimezone()
            first = weekly_run(config, thursday, read, extract)
            self.assertEqual((first["status"], first["new_messages"], first["written"]), ("done", 3, 2))
            self.assertEqual(json.loads((d / "cursor.json").read_text())["last_local_id"], 45)
            self.assertEqual(weekly_run(config, thursday.replace(hour=9), read, extract)["status"], "not_due")

    def test_failed_extraction_keeps_the_cursor(self):
        from datetime import datetime
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            (d / "cursor.json").write_text(text("wechat-cursor.json"), encoding="utf-8")
            config = {"chat": "demo-group@chatroom", "roster": str(ROOT / "examples/roster.json"),
                      "crm": str(d / "crm.sqlite"), "cursor": str(d / "cursor.json"),
                      "state": str(d / "state.json"), "reports": str(d / "reports")}
            events = text("wechat-tail.jsonl").splitlines()
            read = lambda since: [e for e in events if json.loads(e)["message"]["id"]["local_id"] > since]
            def broken(*_):
                raise RuntimeError("codex offline")
            with self.assertRaises(RuntimeError):
                weekly_run(config, datetime(2026, 12, 9, 22, 0).astimezone(), read, broken)
            self.assertEqual(json.loads((d / "cursor.json").read_text())["last_local_id"], 40)
            self.assertIn("codex offline", json.loads((d / "state.json").read_text())["last_error"])
