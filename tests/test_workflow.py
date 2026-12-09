import json
import sqlite3
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from sync import apply_local, plan


def fixture(name):
    return json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workshop = fixture("workshop.json")
        self.roster = fixture("roster.json")

    def test_unmapped_member_and_replay(self):
        result = plan(self.workshop, self.roster)
        self.assertEqual(result["ready"], 3)
        self.assertEqual(result["review"][0]["reason"], "member_missing_or_ambiguous")
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "demo.sqlite"
            rows = result["rows"]
            self.assertEqual(len(apply_local(rows, db)["created"]), 3)
            self.assertEqual(len(apply_local(rows, db)["unchanged"]), 3)
            corrected = deepcopy(rows[0])
            corrected["member_id"] = "changed"
            self.assertEqual(apply_local([corrected], db)["conflict"], [corrected["key"]])
            april = plan(fixture("group-chat.json"), self.roster)
            apply_local(april["rows"], db)
            with sqlite3.connect(db) as connection:
                stored = connection.execute("SELECT signals_json FROM crm_insights WHERE "
                                            "member_id = 'demo-A' ORDER BY observed_date")
                statuses = [s["status"] for row in stored for s in json.loads(row[0])
                            if s["topic"] == "轮值排班"]
            self.assertEqual(statuses, ["active", "resolved"])

    def test_incorrect_quote_is_held(self):
        self.workshop["candidates"][0]["signals"][0]["quote"] = "未出现的原话"
        review = plan(self.workshop, self.roster)["review"]
        self.assertIn("quote_missing_from_source", [item["reason"] for item in review])

    def test_recap_matches_both_speakers(self):
        paragraphs = (ROOT / "examples/recap.txt").read_text(encoding="utf-8").strip().split("\n\n")
        for label, quote in zip(paragraphs[1::2], paragraphs[2::2]):
            author = label.split()[-1].lower()
            self.assertTrue(any(m["author"] == author and quote in m["text"]
                                for m in self.workshop["messages"]))
        self.assertEqual(len(paragraphs), 5)
