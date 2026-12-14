"""Tests for tools/validate_quests.py. Run: python -m unittest discover -s tools/tests"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import validate_quests as vq  # noqa: E402

QUESTS_TSV = """plugin\tlocal_id\tedid\tname\twinning_plugin\tdnam
Fallout4.esm\t01ED86\tMQ101\t\tFallout4.esm\tFlags=1; Type=Misc
Fallout4.esm\t01ED87\tMQ102\tOut of Time\tUnofficial Fallout 4 Patch.esp\t
Fallout4.esm\t000A01\tBoS302\tThe Nuclear Option\tFallout4.esm\t
Fallout4.esm\t000A02\tRR303\tThe Nuclear Option\tFallout4.esm\t
Fallout4.esm\t000A03\tInst301\tMankind—Redefined\tFallout4.esm\t
Fallout4.esm\t000B00\tMinutemenCentral\t\tFallout4.esm\t
"""
STAGES_TSV = """plugin\tlocal_id\tedid\tstage\tindx\tlog_entry\tlog_flags
Fallout4.esm\t01ED86\tMQ101\t10\t\t0\t
Fallout4.esm\t01ED86\tMQ101\t1000\t\t0\t1
Fallout4.esm\t01ED87\tMQ102\t200\t\t0\t11
Fallout4.esm\t01ED87\tMQ102\t300\t\t0\tComplete Quest
"""


def row(key, name, edid=None, form=None):
    return {"key": key, "name": name, "kind": "location", "game": {"edid": edid, "form": form},
            "rule": {"kind": "quest_completed"}, "logic": {}, "exclusive_to": [], "dlc": "base"}


class ValidateQuestsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "data" / "dump").mkdir(parents=True)
        (self.root / "data" / "quests").mkdir(parents=True)
        (self.root / "data" / "dump" / "FO4AP_quests.tsv").write_text(QUESTS_TSV, encoding="utf-8")
        (self.root / "data" / "dump" / "FO4AP_stages.tsv").write_text(STAGES_TSV, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def write_list(self, rows):
        path = self.root / "data" / "quests" / "main_quests.json"
        path.write_text(json.dumps({"rows": rows}), encoding="utf-8")
        return path

    def test_normalize_name(self):
        self.assertEqual(vq.normalize_name("Mankind - Redefined"), vq.normalize_name("Mankind—Redefined"))
        self.assertEqual(vq.normalize_name("The Nuclear Option (Railroad)"), "the nuclear option")
        self.assertEqual(vq.normalize_name("Rockets’ Red Glare"), "rockets' red glare")

    def test_bit_string_flags(self):
        self.assertTrue(vq.has_flag("1", 0, "complete quest"))
        self.assertFalse(vq.has_flag("01", 0, "complete quest"))
        self.assertTrue(vq.has_flag("01", 1, "fail quest"))
        self.assertFalse(vq.has_flag("0" * 64, 0, "complete quest"))
        self.assertTrue(vq.has_flag("00000000101", 8, "run once"))
        self.assertTrue(vq.has_flag("Complete Quest", 0, "complete quest"))  # name form still works

    def test_shutdown_stage_is_an_error(self):
        # MinRecruit-style quest: 450 is the turn-in, 500 the Shut Down stage (INDX flags bit 2).
        stages = STAGES_TSV + ("Fallout4.esm\t01ED87\tMQ102\t450\tStage Index=450; Flags=000; Unknown=26\t0\t1\n"
                               "Fallout4.esm\t01ED87\tMQ102\t500\tStage Index=500; Flags=001; Unknown=26\t0\t1\n")
        (self.root / "data" / "dump" / "FO4AP_stages.tsv").write_text(stages, encoding="utf-8")
        dump = vq.load_dump(self.root / "data" / "dump")
        r = row("sq.a", "Out of Time", form="Fallout4.esm:0x01ED87")
        r["rule"] = {"kind": "quest_stage_done", "stages": [500]}
        res = vq.validate_row(r, dump)
        self.assertEqual(res.status, "error")
        self.assertTrue(any("Shut Down" in m for m in res.messages))
        r["rule"] = {"kind": "quest_stage_done", "stages": [450]}
        self.assertNotEqual(vq.validate_row(r, dump).status, "error")

    def test_match_by_form_edid_and_name(self):
        dump = vq.load_dump(self.root / "data" / "dump")
        by_form = vq.validate_row(row("mq.a", "War Never Changes", "MQ101", "Fallout4.esm:0x01ED86"), dump)
        self.assertEqual((by_form.status, by_form.quest.complete_stages), ("ok", [1000]))
        by_edid = vq.validate_row(row("mq.b", "Out of Time", "mq102"), dump)
        self.assertEqual((by_edid.status, by_edid.quest.fail_stages, by_edid.quest.complete_stages), ("ok", [200], [200, 300]))
        by_name = vq.validate_row(row("mq.c", "Mankind - Redefined"), dump)
        self.assertEqual((by_name.status, by_name.quest.edid), ("ok", "Inst301"))

    def test_ambiguous_name_and_mismatch(self):
        dump = vq.load_dump(self.root / "data" / "dump")
        amb = vq.validate_row(row("mq.n", "The Nuclear Option (Railroad)"), dump)
        self.assertEqual((amb.status, len(amb.candidates)), ("ambiguous", 2))
        bad = vq.validate_row(row("mq.x", "Out of Time", "MQ102", "Fallout4.esm:0x000001"), dump)
        self.assertEqual(bad.status, "error")
        missing = vq.validate_row(row("mq.y", "No Such Quest"), dump)
        self.assertEqual(missing.status, "error")

    def test_run_writes_report_and_fills_only_listed_rows(self):
        path = self.write_list([row("mq.a", "War Never Changes", "MQ101"), row("mq.b", "Out of Time")])
        self.assertEqual(vq.run(self.root, write=True), 0)
        rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
        self.assertEqual(rows[1]["game"], {"edid": "MQ102", "form": "Fallout4.esm:0x01ED87"})
        self.assertEqual(len(rows), 2)  # nothing added from the dump
        report = (self.root / "data" / "reports" / "quest_review.md").read_text(encoding="utf-8")
        self.assertIn("MinutemenCentral", report)  # unlisted record reported
        self.assertNotIn("| MQ101 | `Fallout4.esm:0x01ED86` |  |", report.split("not on any list")[1])

    def test_duplicate_record_is_error(self):
        self.write_list([row("mq.a", "Out of Time"), row("mq.b", "Out of Time", "MQ102")])
        self.assertEqual(vq.run(self.root, write=False), 1)

    def test_alternatives_are_validated_but_may_share_a_record(self):
        alt = {"rule": {"kind": "quest_stage_done", "stages": [200]}, "game": {"edid": "MQ102", "form": "Fallout4.esm:0x01ED87"}}
        a = {**row("mq.a", "War Never Changes", "MQ101"), "alternatives": [alt]}
        self.write_list([a, row("mq.b", "Out of Time", "MQ102")])
        self.assertEqual(vq.run(self.root, write=False), 0)  # MQ102 is a row and an alternative: fine
        bad = {**alt, "rule": {"kind": "quest_stage_done", "stages": [999]}}
        self.write_list([{**a, "alternatives": [bad]}, row("mq.b", "Out of Time", "MQ102")])
        self.assertEqual(vq.run(self.root, write=False), 1)  # stage 999 is not on MQ102

    def test_part_of_may_share_its_parents_record(self):
        part = {**row("mq.b", "Memory 1", "MQ102"), "part_of": "mq.a"}
        self.write_list([row("mq.a", "Out of Time", "MQ102"), part])
        self.assertEqual(vq.run(self.root, write=False), 0)  # a named stage of a listed quest: fine
        self.write_list([row("mq.a", "War Never Changes", "MQ101"), part])
        self.assertEqual(vq.run(self.root, write=False), 1)  # its parent is on another record


if __name__ == "__main__":
    unittest.main()
