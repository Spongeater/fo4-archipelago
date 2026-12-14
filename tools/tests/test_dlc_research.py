"""Tests for the DLC research helpers (tools/wiki_scrape.py's DLC sources and tools/dlc_research.py)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import dlc_research as dr  # noqa: E402
import wiki_scrape as ws  # noqa: E402

PAGE = """intro [[Not This]]
==Quests==
===''Far Harbor''===
[[Far From Home]] and [[Walk in the Park|the park]] and [[Hull Breach#Notes|Hull]] [[File:x.png]]
====Sub====
[[Kept Too]]
===''Nuka-World''===
[[The Gauntlet]]
==Notes==
"""


class SectionTest(unittest.TestCase):
    def test_section_stops_at_same_level(self):
        text = ws.section(PAGE, "''Far Harbor''")
        self.assertIn("Far From Home", text)
        self.assertIn("Kept Too", text)  # a deeper heading stays inside
        self.assertNotIn("Gauntlet", text)
        self.assertNotIn("Not This", text)
        with self.assertRaises(ValueError):
            ws.section(PAGE, "No Such Heading")

    def test_links(self):
        targets = ws.LINK.findall(ws.section(PAGE, "''Far Harbor''"))
        self.assertEqual(targets, ["Far From Home", "Walk in the Park", "Hull Breach", "File:x.png", "Kept Too"])

    def test_dlc_games(self):
        page = "{{Infobox quest\n|games        =FO4FH\n}}"
        self.assertFalse(ws.page_fits(page, "quest"))  # base-game groups keep FO4 only
        self.assertTrue(ws.page_fits(page, "quest", ws.GAMES["far_harbor"]))


class ResearchTest(unittest.TestCase):
    def test_fields(self):
        text = "{{Infobox quest\n|edid         =DLC03MQ01\n|formid       ={{DLC ID|001b3f}}\n|previous     ='''[[Getting a Clue]]'''\n}}"
        self.assertEqual(dr.field_of(text, "edid"), "DLC03MQ01")
        self.assertEqual(dr.local_id(dr.field_of(text, "formid")), "001B3F")
        self.assertEqual(dr.plain(dr.field_of(text, "previous")), "Getting a Clue")
        self.assertEqual(dr.infobox(text), "quest")
        self.assertEqual(dr.local_id(""), "")


if __name__ == "__main__":
    unittest.main()
