"""Tests for tools/validate_forms.py. Run: python -m unittest discover -s tools/tests"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import validate_forms as vc  # noqa: E402

DUMP = [
    vc.DumpObject("MISC", "Fallout4.esm", "178B5A", "BobbleHead_Luck", "Luck Bobblehead", ["BobbleheadKeyword"]),
    vc.DumpObject("BOOK", "Fallout4.esm", "092A83", "PerkMagGunsAndBullets01", "Guns and Bullets", ["PerkMagKeyword"],
                  'Flags=00001; Teaches=PerkMagGunsAndBullets "Guns and Bullets" [PERK:00092A82]; Text Offset='),
    vc.DumpObject("PERK", "Fallout4.esm", "092A82", "PerkMagGunsAndBullets", "Guns and Bullets", []),
    vc.DumpObject("PERK", "Fallout4.esm", "061686", "PerkBobbleheadSneak", "Sneak Bobblehead", []),
    vc.DumpObject("PERK", "Fallout4.esm", "04A09F", "Gunslinger01", "Gunslinger", [], "Trait=False; Level=0; Num Ranks=5; Playable=True; Hidden=False"),
    vc.DumpObject("PERK", "Fallout4.esm", "20AEE9", "CourserGunslinger01", "Gunslinger", [], "Trait=False; Level=0; Num Ranks=5; Playable=False; Hidden=False"),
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



class ValidateCollectibleItemsTest(unittest.TestCase):
    def item(self, edid, form, **handler):
        return {"key": "k", "handler": {"kind": "collectible", "edid": edid, "form": form, **handler}}

    def test_magazine_perk_must_be_the_taught_one(self):
        ok = self.item("PerkMagGunsAndBullets01", "Fallout4.esm:0x092A83",
                       perk="Fallout4.esm:0x092A82", perk_edid="PerkMagGunsAndBullets")
        self.assertEqual(vc.check_item(ok, BY_EDID).status, "ok")
        wrong = self.item("PerkMagGunsAndBullets01", "Fallout4.esm:0x092A83",
                          perk="Fallout4.esm:0x061686", perk_edid="PerkBobbleheadSneak")
        self.assertEqual(vc.check_item(wrong, BY_EDID).status, "error")

    def test_perk_form_must_match_its_edid(self):
        bad = self.item("BobbleHead_Luck", "Fallout4.esm:0x178B5A", perk="Fallout4.esm:0x092A82", perk_edid="PerkBobbleheadSneak")
        self.assertEqual(vc.check_item(bad, BY_EDID).status, "error")
        missing = self.item("BobbleHead_Luck", "Fallout4.esm:0x178B5A", perk="Fallout4.esm:0x061686", perk_edid="NoSuchPerk")
        self.assertEqual(vc.check_item(missing, BY_EDID).status, "error")

    def test_stat_bobblehead(self):
        self.assertEqual(vc.check_item(self.item("BobbleHead_Luck", "Fallout4.esm:0x178B5A", actor_value="Luck"), BY_EDID).status, "ok")



class ValidatePerkSlotsTest(unittest.TestCase):
    def slot(self, edid, form, slot_edid="FO4AP_Slot_Gunslinger1", slot_form="FO4Archipelago.esp:0x00B001"):
        return {"key": "k", "real": {"edid": edid, "form": form, "name": "Gunslinger"},
                "game": {"edid": slot_edid, "form": slot_form}}

    def statuses(self, row, by_edid=None):
        return [r.status for r in vc.check_rank(row, by_edid or BY_EDID)]

    def test_playable_rank_and_missing_slot(self):
        # The placeholder does not exist until the xEdit script ran: a warning, not an error.
        self.assertEqual(self.statuses(self.slot("Gunslinger01", "Fallout4.esm:0x04A09F")), ["ok", "warn"])

    def test_errors(self):
        self.assertEqual(self.statuses(self.slot("Gunslinger01", "Fallout4.esm:0x000001"))[0], "error")
        self.assertEqual(self.statuses(self.slot("CourserGunslinger01", "Fallout4.esm:0x20AEE9"))[0], "error")
        self.assertEqual(self.statuses(self.slot("NoSuchPerk", "Fallout4.esm:0x04A09F"))[0], "error")

    def test_hidden_by_our_esp_and_slot_present(self):
        hidden = vc.DumpObject("PERK", "Fallout4.esm", "04A09F", "Gunslinger01", "Gunslinger", [],
                               "Trait=False; Level=0; Num Ranks=5; Playable=False; Hidden=False", "FO4Archipelago.esp")
        slot = vc.DumpObject("PERK", "FO4Archipelago.esp", "00B001", "FO4AP_Slot_Gunslinger1", "Gunslinger", [])
        by_edid = {"gunslinger01": [hidden], "fo4ap_slot_gunslinger1": [slot]}
        self.assertEqual(self.statuses(self.slot("Gunslinger01", "Fallout4.esm:0x04A09F"), by_edid), ["ok", "ok"])
        moved = self.slot("Gunslinger01", "Fallout4.esm:0x04A09F", slot_form="FO4Archipelago.esp:0x00B002")
        self.assertEqual(self.statuses(moved, by_edid), ["ok", "error"])

    def test_hidden_by_a_dlc_split_esp(self):
        # Perks a DLC also edits are hidden by the split ESP, which then wins (8h).
        hidden = vc.DumpObject("PERK", "Fallout4.esm", "1D2494", "MysteriousStranger03", "Mysterious Stranger", [],
                               "Trait=False; Level=41; Num Ranks=4; Playable=False; Hidden=False", "FO4Archipelago - Nuka-World.esp")
        other = vc.DumpObject("PERK", "Fallout4.esm", "1D2494", "MysteriousStranger03", "Mysterious Stranger", [],
                              "Trait=False; Level=41; Num Ranks=4; Playable=False; Hidden=False", "SomeOtherMod.esp")
        row = self.slot("MysteriousStranger03", "Fallout4.esm:0x1D2494")
        row["real"]["name"] = "Mysterious Stranger"
        self.assertEqual(self.statuses(row, {"mysteriousstranger03": [hidden]})[0], "ok")
        self.assertEqual(self.statuses(row, {"mysteriousstranger03": [other]})[0], "error")


if __name__ == "__main__":
    unittest.main()
