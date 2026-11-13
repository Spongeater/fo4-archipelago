"""Tests for the AP ID registry. Run: python -m unittest discover -s tools/tests"""

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import assign_ids as ai  # noqa: E402


def committed_registry():
    """data/ids.json as of git HEAD, or None if it is not committed yet."""
    try:
        out = subprocess.run(["git", "show", "HEAD:data/ids.json"], cwd=ai.ROOT,
                             capture_output=True, check=True, text=True, encoding="utf-8")
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    return json.loads(out.stdout)


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.reg = ai.load_registry(ai.ROOT)

    def test_every_key_has_an_id(self):
        rows = ai.load_rows(ai.ROOT)
        missing = [r["key"] for r in rows
                   if r["key"] not in self.reg[ai.SECTIONS[r["kind"]]]]
        self.assertEqual(missing, [], "run python tools/assign_ids.py")

    def test_ids_unique_and_in_block(self):
        rows = {r["key"]: r for r in ai.load_rows(ai.ROOT)}
        for section in ("locations", "items"):
            ids = list(self.reg[section].values()) + list(self.reg["retired"][section].values())
            self.assertEqual(len(ids), len(set(ids)), f"duplicate {section} IDs")
            for key, i in self.reg[section].items():
                if key in rows:
                    start = ai.BLOCKS[rows[key].get("dlc", "base")]
                    self.assertTrue(start < i < start + ai.BLOCK_SIZE, f"{key}={i} outside its block")

    def test_append_only_against_head(self):
        old = committed_registry()
        if old is None:
            self.skipTest("data/ids.json not committed yet")
        for section in ("locations", "items"):
            now_all = {**self.reg[section], **self.reg["retired"][section]}
            old_all = {**old[section], **old["retired"][section]}
            for key, i in old_all.items():
                self.assertEqual(now_all.get(key), i, f"{section} {key}: ID changed or removed")
        self.assertEqual({k: v for k, v in old["blocks"].items()},
                         {k: v for k, v in ai.BLOCKS.items() if k in old["blocks"]}, "a block moved")

    def test_assign_uses_next_free_and_skips_retired(self):
        reg = {"locations": {"a": 1}, "items": {}, "retired": {"locations": {"old": 2}, "items": {}}}
        added = ai.assign(reg, [{"key": "b", "kind": "location", "dlc": "base"},
                                {"key": "fh", "kind": "location", "dlc": "far_harbor"},
                                {"key": "old", "kind": "location", "dlc": "base"}])
        self.assertEqual(added, ["b", "fh"])
        self.assertEqual(reg["locations"], {"a": 1, "b": 3, "fh": 300_001})


if __name__ == "__main__":
    unittest.main()
