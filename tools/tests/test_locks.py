"""Door locks (data/esp/locks.json): the generated xEdit table, and that no entrance of a locked area is missed."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # tools/ on the import path
import assign_regions as ar  # noqa: E402
import gen_tables as gt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
BASE_PLUGINS = {"fallout4.esm"}  # DLC entrances (Automatron's Fort Hagen trapdoor) wait for phase 9


def load_areas() -> list[dict]:
    return json.loads((ROOT / gt.LOCKS_FILE).read_text(encoding="utf-8"))["areas"]


def form_key(form: str) -> tuple[str, str]:
    plugin, _, local = form.rpartition(":")
    return plugin.lower(), f"{int(local, 16):06X}"


class RenderLocksTest(unittest.TestCase):
    def test_fort_hagen_rows(self):
        text = gt.render_locks(load_areas())
        rows = [line.split("\t") for line in text.splitlines() if not line.startswith("#")]
        self.assertIn(["Fallout4.esm", "0C38BF", "Master", "Fallout4.esm", "0F7EEC", "Hatch (into FortHagen01)"], rows)
        self.assertIn(["Fallout4.esm", "130DEC", "Master", "Fallout4.esm", "0F7EEC", "Door (into FortHagen01)"], rows)
        self.assertEqual(len(rows), 2)

    def test_bad_level_rejected(self):
        area = {"name": "X", "locks": [{"door": "Fallout4.esm:0x1", "level": "Impossible", "key": "Fallout4.esm:0x2"}]}
        with self.assertRaises(ValueError):
            gt.render_locks([area])

    def test_key_is_kelloggs(self):
        for area in load_areas():
            for lock in area["locks"]:
                self.assertEqual(form_key(lock["key"]), ("fallout4.esm", "0F7EEC"))  # DmndKelloggKey
                self.assertEqual(lock["level"], "Master")


@unittest.skipUnless((ROOT / ar.PLACEMENT).exists() and (ROOT / ar.OBJECTS).exists(),
                     "needs the placement and object exports in data/dump (git-ignored)")
class EntrancesCoveredTest(unittest.TestCase):
    """Every exterior door of the base game that leads into the area's interiors is locked or exempt."""

    @classmethod
    def setUpClass(cls):
        cls.world = ar.World(ROOT)

    def entrances(self, location: str) -> set[tuple[str, str]]:
        out = set()
        for (plugin, local), door in self.world.doors.items():
            if door["interior"] != "0" or plugin not in BASE_PLUGINS:
                continue
            dest_plugin, _, dest_local = door["extra"].partition(":")
            target = self.world.doors.get((dest_plugin.lower(), dest_local.upper()))
            if not target or target["interior"] == "0":
                continue
            cell = self.world.cells.get((target["cell_plugin"].lower(), target["cell_id"].upper()), {})
            if location in self.world.lineage(cell.get("location", "")):
                out.add((plugin, local))
        return out

    def test_every_entrance_locked_or_exempt(self):
        for area in load_areas():
            listed = {form_key(x["door"]) for x in area["locks"] + area.get("exempt", [])}
            found = self.entrances(area["location"])
            self.assertTrue(found, f"{area['name']}: no entrances found; is the export current?")
            self.assertEqual(found - listed, set(), f"{area['name']}: entrances neither locked nor exempt")
            self.assertEqual(listed - found, set(), f"{area['name']}: listed doors that are not entrances")

    def test_fort_hagen_entrances(self):
        found = self.entrances("FortHagenLocation")
        self.assertEqual(found, {("fallout4.esm", "0C38BF"), ("fallout4.esm", "130DEC"), ("fallout4.esm", "16852C")})


if __name__ == "__main__":
    unittest.main()
