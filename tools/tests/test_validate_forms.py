"""Tests for tools/validate_forms.py. Run: python -m unittest discover -s tools/tests"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import validate_forms as vc  # noqa: E402

DUMP = [
    vc.DumpObject("MISC", "Fallout4.esm", "178B5A", "BobbleHead_Luck", "Luck Bobblehead", ["BobbleheadKeyword"]),
    vc.DumpObject("BOOK", "Fallout4.esm", "092A83", "PerkMagGunsAndBullets01", "Guns and Bullets", ["PerkMagKeyword"]),
    vc.DumpObject("BOOK", "DLCCoast.esm", "04EF8B", "DLC03_PerkMagIslandersAlmanac01", "Islander's Almanac", ["PerkMagKeyword"]),
    vc.DumpObject("RACE", "Fallout4.esm", "013746", "HumanRace", "Human", []),
    vc.DumpObject("MISC", "Fallout4.esm", "000001", "Dupe", "A", []),
    vc.DumpObject("MISC", "Fallout4.esm", "000002", "Dupe", "B", []),
]
BY_EDID = {}
for o in DUMP:
    BY_EDID.setdefault(o.edid.lower(), []).append(o)


def row(edid, name, dlc="base", game_name=None, rule="item_acquired"):
    game = {"edid": edid} if game_name is None else {"edid": edid, "name": game_name}
    return {"key": "k", "name": name, "game": game, "dlc": dlc, "rule": {"kind": rule}}


class ValidateCollectiblesTest(unittest.TestCase):
    def test_ok_and_form(self):
        res = vc.check_row(row("BobbleHead_Luck", "Luck Bobblehead"), "bobblehead", BY_EDID)
        self.assertEqual(res.status, "ok")
        self.assertEqual(res.record.form, "Fallout4.esm:0x178B5A")

    def test_row_name_is_free_text(self):
        res = vc.check_row(row("PerkMagGunsAndBullets01", "Guns & Bullets: The Future of Hunting?"), "perk_magazine", BY_EDID)
        self.assertEqual(res.status, "ok")

    def test_warnings(self):
        changed = row("BobbleHead_Luck", "Luck Bobblehead", game_name="Old Name")
        self.assertEqual(vc.check_row(changed, "bobblehead", BY_EDID).status, "warn")
        self.assertEqual(vc.check_row(row("BobbleHead_Luck", "Luck Bobblehead"), "perk_magazine", BY_EDID).status, "warn")

    def test_errors(self):
        self.assertEqual(vc.check_row(row("Nope", "X"), "bobblehead", BY_EDID).status, "error")
        self.assertEqual(vc.check_row(row("Dupe", "A"), "bobblehead", BY_EDID).status, "error")
        self.assertEqual(vc.check_row(row("DLC03_PerkMagIslandersAlmanac01", "Islander's Almanac"), "perk_magazine",
                                      BY_EDID).status, "error")  # base row pointing at a DLC record

    def test_record_type_follows_rule(self):
        self.assertEqual(vc.check_row(row("HumanRace", "Masshole", rule="kill_count"), "kill_goal", BY_EDID).status, "ok")
        self.assertEqual(vc.check_row(row("HumanRace", "Masshole"), "kill_goal", BY_EDID).status, "error")
        self.assertEqual(vc.check_row(row("BobbleHead_Luck", "X", rule="kill_count"), "kill_goal", BY_EDID).status, "error")

    def test_match_by_form_without_edid(self):
        r = row("", "Luck Bobblehead")
        r["game"]["form"] = "Fallout4.esm:0x178B5A"
        local = {**BY_EDID, vc.form_key("Fallout4.esm:0x178B5A"): [DUMP[0]]}
        self.assertEqual(vc.check_row(r, "bobblehead", local).status, "ok")
        self.assertEqual(vc.check_row(row("", "X"), "bobblehead", local).status, "error")

    def test_unlisted(self):
        extra = vc.unlisted(DUMP, {"bobblehead_luck", "perkmaggunsandbullets01"})
        self.assertEqual([o.edid for o in extra], ["DLC03_PerkMagIslandersAlmanac01"])


if __name__ == "__main__":
    unittest.main()
