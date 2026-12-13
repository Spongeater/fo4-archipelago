"""tools/package.py: its file list matches xmake.lua's install list, and its checks catch what they should."""

import os
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import package as pk  # noqa: E402

# add_installfiles("src/(pattern)", { prefixdir = "dest" })   or without the prefixdir table
INSTALL = re.compile(r'add_installfiles\("([^"(]*)/\(([^)]+)\)"(?:,\s*\{\s*prefixdir\s*=\s*"([^"]*)"\s*\})?\)')


class LayoutTest(unittest.TestCase):
    def test_matches_xmake_install(self):
        text = (ROOT / "xmake.lua").read_text(encoding="utf-8")
        xmake = {pk.Entry(src, pattern, dest or "") for src, pattern, dest in INSTALL.findall(text)}
        self.assertTrue(xmake, "found no add_installfiles in xmake.lua")
        self.assertEqual(set(pk.LAYOUT), xmake, "tools/package.py LAYOUT and xmake.lua add_installfiles differ")


class DocsTest(unittest.TestCase):
    def test_player_readme(self):
        text = pk.player_readme(ROOT, "9.9.9")
        self.assertTrue(text.startswith("# Fallout 4 Archipelago 9.9.9"))
        self.assertEqual(text.count("\n# "), 0, "only the title is a top-level heading")
        for heading in ("## Fallout 4 setup guide", "## Fallout 4\n", "## Credits"):
            self.assertIn(heading, text)

    def test_license_is_gpl3(self):
        text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("GNU GENERAL PUBLIC LICENSE", text)
        self.assertIn("Version 3, 29 June 2007", text)


class ChecksTest(unittest.TestCase):
    def test_masters(self):
        self.assertEqual(pk.stray_masters(["Fallout4.esm"]), [])
        self.assertEqual(pk.stray_masters(["FALLOUT4.ESM", "DLCCoast.esm"]), ["DLCCoast.esm"])

    def test_stale_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            psc, pex = Path(tmp, "psc"), Path(tmp, "pex")
            psc.mkdir()
            pex.mkdir()
            for name in ("A", "B", "C"):
                (psc / f"{name}.psc").write_text("x")
            (pex / "A.pex").write_text("x")  # newer than A.psc
            (pex / "B.pex").write_text("x")
            old = time.time() - 100
            os.utime(pex / "B.pex", (old, old))  # older than B.psc
            problems = pk.stale_scripts(psc, pex)
            self.assertEqual(len(problems), 2)
            self.assertTrue(any("B.pex is older" in p for p in problems))
            self.assertTrue(any("C.psc has no compiled" in p for p in problems))

    def test_newest_skips_pycache(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.txt").write_text("x")
            cache = Path(tmp, "__pycache__")
            cache.mkdir()
            Path(cache, "b.pyc").write_text("x")
            later = time.time() + 100
            os.utime(cache / "b.pyc", (later, later))
            _, which = pk.newest([Path(tmp)])
            self.assertEqual(which.name, "a.txt")

    def test_version_and_hash(self):
        self.assertRegex(pk.read_version(ROOT), r"^\d+\.\d+\.\d+")
        self.assertEqual(pk.read_version(ROOT), pk.apworld_version(ROOT), "xmake.lua and archipelago.json versions differ")
        self.assertRegex(pk.data_hash(ROOT), r"^[0-9a-f]{12}$")


if __name__ == "__main__":
    unittest.main()
