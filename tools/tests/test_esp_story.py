"""FO4Archipelago.esp after the xEdit scripts in tools/xedit (phases 6d, 6h and 7).

Reads the saved plugin (tools/plugin_file.py). The lists below mirror the gates in the xEdit scripts.
"""

import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # tools/ on the import path
import plugin_file  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
ESP = ROOT / "esp" / "FO4Archipelago.esp"
GET_ITEM_COUNT = 47   # condition function index of GetItemCount
PLAYER_REF = 0x14
RUN_ON_REFERENCE = 2

AGITATOR, GREEN_PAINT, SHROUD_TOKEN = 0x09A5D1, 0x01D95C, 0x03450A
# (record type, Fallout4.esm local ID, item): a GetItemCount(item) >= 1 on PlayerRef condition must be there.
INFO_GATES = [("INFO", 0x02A510, SHROUD_TOKEN),  # Kent: "There she is! ... The Silver Shroud costume herself."
              ("INFO", 0x15D2D9, AGITATOR),      # Ingram's greeting after Mass Fusion (Spoils of War)
              ("INFO", 0x162A3F, AGITATOR),      # "I was able to keep the Institute from getting ... the Agitator."
              ("INFO", 0x192E39, AGITATOR)]      # "Doctor Filmore..." (Institute's Mass Fusion)
FAR_HARBOR_ESP = ROOT / "esp" / "FO4Archipelago - Far Harbor.esp"
LOCKET, TURBINE_CODE = 0x01C702, 0x034DF6        # DLCCoast.esm
LOCKET_INFOS = (0x01D269, 0x01D215, 0x048D3C)    # Avery's greeting, telling Allen Lee, confronting DiMA
TURBINE_TERMINAL, TURBINE_ENTRY = 0x01FEC5, 4    # Turbine 003: the kill switch entry's Item ID
WALL_MESSAGE = 0x01DB75                          # Painting the Town: the Wall's menu
# (recipe, junk it needed, our component)
RELAY = [(0x0CEA7A, 0x1ACC8E, 0x00C001), (0x0CEA6F, 0x154AD2, 0x00C002), (0x0CEA7B, 0x154AD3, 0x00C003)]


def conditions(subs: list[tuple[str, bytes]]) -> list[dict]:
    out = []
    for kind, data in subs:
        if kind != "CTDA":
            continue
        ctype, value, function, param1, _param2, run_on, reference = struct.unpack_from("<B3xfH2xIIII", data)
        out.append({"type": ctype, "value": value, "function": function, "param1": param1, "run_on": run_on,
                    "reference": reference})
    return out


def is_gate(cond: dict, item_form_id: int) -> bool:
    return (cond["function"] == GET_ITEM_COUNT and cond["param1"] == item_form_id and cond["type"] & 0xE0 == 0x60
            and cond["value"] == 1.0 and cond["run_on"] == RUN_ON_REFERENCE and cond["reference"] == PLAYER_REF)


class StoryGatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.esp = plugin_file.Plugin(ESP)

    def subrecords(self, kind: str, local_id: int) -> list[tuple[str, bytes]]:
        subs = self.esp.records.get((kind, self.esp.form_id("Fallout4.esm", local_id)))
        self.assertIsNotNone(subs, f"{kind} {local_id:06X}: no override in the ESP; run FO4AP_ApplyStoryGates")
        return subs

    def test_dialogue_gates(self):
        for kind, local_id, item in INFO_GATES:
            conds = conditions(self.subrecords(kind, local_id))
            gate = self.esp.form_id("Fallout4.esm", item)
            self.assertTrue(is_gate(conds[-1], gate), f"{kind} {local_id:06X}: last condition is not the gate")
            # The condition before the gate joins it with AND (bit 0 of type = OR).
            self.assertEqual(conds[-2]["type"] & 1, 0, f"{kind} {local_id:06X}: OR flag left before the gate")

    def test_every_wall_colour_needs_green_paint(self):
        subs = self.subrecords("MESG", WALL_MESSAGE)
        buttons, current = [], None
        for kind, data in subs:  # each menu button starts with its text (ITXT); its conditions follow
            if kind == "ITXT":
                current = []
                buttons.append(current)
            elif kind == "CTDA" and current is not None:
                current.append((kind, data))
        self.assertEqual(len(buttons), 3 + 1)  # green, blue, yellow, and leave
        green = self.esp.form_id("Fallout4.esm", GREEN_PAINT)
        painted = [b for b in buttons if b]
        self.assertEqual(len(painted), 3)
        for button in painted:
            self.assertTrue(any(is_gate(c, green) for c in conditions(button)))


class FarHarborGatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.esp = plugin_file.Plugin(FAR_HARBOR_ESP)

    def subrecords(self, kind: str, local_id: int) -> list[tuple[str, bytes]]:
        subs = self.esp.records.get((kind, self.esp.form_id("DLCCoast.esm", local_id)))
        self.assertIsNotNone(subs, f"{kind} {local_id:06X}: no override in {FAR_HARBOR_ESP.name}; "
                                   "run FO4AP_ApplyStoryGates")
        return subs

    def check_gate(self, conds: list[dict], item: int, what: str):
        self.assertTrue(is_gate(conds[-1], self.esp.form_id("DLCCoast.esm", item)), f"{what}: last condition is not the gate")
        self.assertEqual(conds[-2]["type"] & 1, 0, f"{what}: OR flag left before the gate")

    def test_locket_lines(self):
        for local_id in LOCKET_INFOS:
            with self.subTest(info=f"{local_id:06X}"):
                self.check_gate(conditions(self.subrecords("INFO", local_id)), LOCKET, f"INFO {local_id:06X}")

    def test_kill_switch_needs_the_code(self):
        # Each menu item is ITXT (text), ..., ITID (its ID), then its conditions.
        entry, current = [], None
        for kind, data in self.subrecords("TERM", TURBINE_TERMINAL):
            if kind == "ITXT":
                current = None
            elif kind == "ITID":
                current = int.from_bytes(data, "little")
            elif kind == "CTDA" and current == TURBINE_ENTRY:
                entry.append((kind, data))
        self.check_gate(conditions(entry), TURBINE_CODE, "Turbine 003 kill switch")


class RelayComponentsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.esp = plugin_file.Plugin(ESP)
        cls.own = len(cls.esp.masters) << 24  # our own records' top byte

    def test_components_are_weightless(self):
        for _, _, local in RELAY:
            rec = self.esp.records.get(("MISC", self.own | local))
            self.assertIsNotNone(rec, f"{local:06X}: missing; run FO4AP_CreateRelayComponents")
            data = dict(rec)
            value, weight = struct.unpack_from("<if", data["DATA"])
            self.assertEqual((value, weight), (0, 0.0))
            self.assertNotIn("CVPA", data)  # cannot be scrapped into junk
            self.assertTrue(data["FULL"].startswith(b"AP: "))

    def test_recipes_use_the_components(self):
        for recipe, junk, local in RELAY:
            fvpa = dict(self.esp.record("COBJ", "Fallout4.esm", recipe))["FVPA"]
            parts = dict(struct.unpack_from("<II", fvpa, i) for i in range(0, len(fvpa), 8))
            self.assertEqual(parts.get(self.own | local), 1, f"{recipe:06X}: needs one component")
            self.assertNotIn(self.esp.form_id("Fallout4.esm", junk), parts, f"{recipe:06X}: still needs the junk")



class Phase7RecordsTest(unittest.TestCase):
    """FO4AP_CreateTokens (7b) and FO4AP_CreateGlobals (7d)."""

    @classmethod
    def setUpClass(cls):
        cls.esp = plugin_file.Plugin(ESP)
        cls.own = len(cls.esp.masters) << 24

    def record(self, kind: str, local: int, script: str) -> dict:
        rec = self.esp.records.get((kind, self.own | local))
        self.assertIsNotNone(rec, f"{kind} {local:06X}: missing; run {script}")
        return dict(rec)

    def test_legendary_spawner_token(self):
        data = self.record("ALCH", 0x00C010, "FO4AP_CreateTokens")
        self.assertEqual(data["EDID"], b"FO4AP_LegendarySpawnerToken\0")
        self.assertEqual(data["FULL"], b"Legendary Spawner Token\0")
        self.assertEqual(struct.unpack("<f", data["DATA"])[0], 0.0)             # weight
        value, flags = struct.unpack_from("<iI", data["ENIT"])
        self.assertEqual((value, flags), (0, 0))
        self.assertNotIn("KWDA", data)                                          # no keywords (not food, not a chem)
        self.assertEqual(data["EFIT"], bytes(12))                               # magnitude, area, duration all 0

    def test_both_companions_global(self):
        data = self.record("GLOB", 0x00C020, "FO4AP_CreateGlobals")
        self.assertEqual(data["EDID"], b"FO4AP_BothCompanions\0")
        self.assertEqual(struct.unpack("<f", data["FLTV"])[0], 0.0)             # off until the item arrives

# Masters the ESP may have. A DLC master means an Apply script copied a DLC's edit: run tools/xedit/FO4AP_SplitDLC.pas.
# Anything else (a Creation Club file, a patch) means xEdit added every loaded plugin on save: run Clean Masters.
ALLOWED_MASTERS = ["Fallout4.esm"]


class MastersTest(unittest.TestCase):
    def test_only_allowed_masters(self):
        masters = plugin_file.Plugin(ESP).masters
        self.assertEqual([m for m in masters if m not in ALLOWED_MASTERS], [], "run Clean Masters in FO4Edit")
        self.assertEqual(masters[0], "Fallout4.esm")


class DlcEspTest(unittest.TestCase):
    """The DLC ESPs made by tools/xedit/FO4AP_SplitDLC.pas: each masters exactly Fallout4.esm, its DLC and our ESP,
    is ESL-flagged, and holds only overrides (an ESL-flagged plugin with new records would need ESL form IDs)."""

    def test_dlc_esps(self):
        sys.path.insert(0, str(ESP.parent.parent / "tools"))
        import package  # noqa: E402  (DLC_PLUGINS: the one list of DLC ESPs)
        for path in sorted(ESP.parent.glob("FO4Archipelago - *.esp")):
            with self.subTest(esp=path.name):
                self.assertIn(path.name, package.DLC_PLUGINS)
                plugin = plugin_file.Plugin(path)
                self.assertEqual(package.esp_problems(path.name, plugin.masters), [])
                flags = int.from_bytes(path.read_bytes()[8:12], "little")
                self.assertTrue(flags & 0x200, "not ESL-flagged")
                own = [hex(fid) for (_, fid) in plugin.records if fid >> 24 >= len(plugin.masters)]
                self.assertEqual(own, [], "a DLC ESP may only override records")


if __name__ == "__main__":
    unittest.main()
