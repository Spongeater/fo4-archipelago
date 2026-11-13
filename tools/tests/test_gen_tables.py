"""Tests for tools/gen_tables.py. Run: python -m unittest discover -s tools/tests"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gen_tables as gt  # noqa: E402


def row(key, rule, form="Fallout4.esm:0x01ED86", **extra):
    return {"key": key, "name": key.title(), "kind": "location", "game": {"edid": "MQ101", "form": form},
            "rule": rule, "dlc": "base", **extra}


class GenTablesTest(unittest.TestCase):
    def test_committed_header_is_current(self):
        # Regenerating from the committed JSON must give the committed header (no drift).
        expected = gt.render(gt.load_rows(gt.ROOT))
        self.assertEqual((gt.ROOT / gt.OUT).read_text(encoding="utf-8"), expected)

    def test_row_fields(self):
        text = gt.render([row("mq.a", {"kind": "quest_completed"}),
                          row("mq.b", {"kind": "quest_stage", "stage": 1100})])
        self.assertIn('{ "mq.a", "Mq.A", "quest_completed", "Fallout4.esm", 0x01ED86, "MQ101", -1, "base" },', text)
        self.assertIn('"quest_stage", "Fallout4.esm", 0x01ED86, "MQ101", 1100, "base" },', text)

    def test_rejects_bad_rows(self):
        with self.assertRaises(ValueError):
            gt.render([row("mq.a", {"kind": "no_such_detector"})])
        with self.assertRaises(ValueError):
            gt.render([row("mq.a", {"kind": "quest_completed"}, form=None)])
        with self.assertRaises(ValueError):
            gt.render([row("mq.a", {"kind": "quest_completed"}), row("mq.a", {"kind": "quest_completed"})])

    def test_escaping(self):
        text = gt.render([row('mq."q"', {"kind": "quest_completed"})])
        self.assertIn(r'"mq.\"q\""', text)


if __name__ == "__main__":
    unittest.main()
