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


class DlcEspTest(unittest.TestCase):
    def test_same_list_as_xedit_script(self):
        pas = (ROOT / "tools/xedit/FO4AP_SplitDLC.pas").read_text(encoding="utf-8")
        pairs = dict((esp, dlc) for dlc, esp in re.findall(r"dlcFiles\.Add\('([^']+)'\);\s*dlcEsps\.Add\('([^']+)'\)", pas))
        self.assertEqual(pairs, pk.DLC_PLUGINS)

    def test_esp_problems(self):
        self.assertEqual(pk.esp_problems("FO4Archipelago.esp", ["Fallout4.esm"]), [])
        self.assertEqual(len(pk.esp_problems("FO4Archipelago.esp", ["Fallout4.esm", "DLCCoast.esm"])), 1)
        fh = "FO4Archipelago - Far Harbor.esp"
        self.assertEqual(pk.esp_problems(fh, ["Fallout4.esm", "DLCCoast.esm", "FO4Archipelago.esp"]), [])
        self.assertEqual(len(pk.esp_problems(fh, ["Fallout4.esm", "FO4Archipelago.esp"])), 1)
        self.assertEqual(len(pk.esp_problems(fh, ["Fallout4.esm", "DLCCoast.esm", "DLCNukaWorld.esm", "FO4Archipelago.esp"])), 1)
        self.assertEqual(len(pk.esp_problems("Other.esp", ["Fallout4.esm"])), 1)

    def test_fomod(self):
        import xml.dom.minidom
        config = pk.fomod_config(["FO4Archipelago - Far Harbor.esp"])
        xml.dom.minidom.parseString(config)  # well-formed
        xml.dom.minidom.parseString(pk.fomod_config([]))
        xml.dom.minidom.parseString(pk.fomod_info("1.0.0"))
        self.assertIn('file="DLCCoast.esm" state="Active"', config)
        self.assertIn('source="DLC/FO4Archipelago - Far Harbor.esp"', config)
        self.assertNotIn("conditionalFileInstalls", pk.fomod_config([]))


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

    def test_tag_version(self):
        self.assertEqual(pk.tag_version("v1.0.0"), "1.0.0")
        self.assertEqual(pk.tag_version("1.0.0-beta1"), "1.0.0-beta1")

    def test_committed_pex(self):
        # Publish after a compile, then restore on a machine without the compiler (the release workflow).
        with tempfile.TemporaryDirectory() as tmp:
            src, out, committed, ci = (Path(tmp, n) for n in ("psc", "out", "committed", "ci"))
            src.mkdir()
            out.mkdir()
            (src / "A.psc").write_bytes(b"Scriptname A\r\n")
            self.assertFalse(pk.papyrus.publish(src, out, committed))  # A.pex not compiled yet
            pex = pk.papyrus.PEX_MAGIC + bytes(12) + b"\x00\x00" + b"\x05\x00FO4AP\x05\x00build" + b"compiled"
            (out / "A.pex").write_bytes(pex)  # a header that is already scrubbed, so the copy is identical
            self.assertTrue(pk.papyrus.publish(src, out, committed))
            self.assertEqual(pk.papyrus.committed_is_current(src, committed), [])
            (src / "A.psc").write_bytes(b"Scriptname A\n")  # line endings alone do not count as a change
            self.assertEqual(pk.papyrus.restore(src, ci, committed), [])
            self.assertEqual((ci / "A.pex").read_bytes(), pex)
            (src / "A.psc").write_bytes(b"Scriptname A\nEvent OnInit()\n")
            self.assertTrue(pk.papyrus.committed_is_current(src, committed))
            (src / "A.psc").write_bytes(b"Scriptname A\n")
            (src / "B.psc").write_text("Scriptname B")  # a new script nobody compiled
            self.assertTrue(pk.papyrus.restore(src, Path(tmp, "ci2"), committed))
            self.assertFalse(Path(tmp, "ci2").exists())

    def test_pex_header_scrubbed(self):
        def wstr(t):
            return len(t).to_bytes(2, "little") + t
        header = pk.papyrus.PEX_MAGIC + bytes([3, 9, 2, 0]) + bytes(8)
        rest = b"\x01\x02body"
        data = header + wstr(b"C:\\x\\A.psc") + wstr(b"SomeUser") + wstr(b"SOME-PC") + rest
        clean = pk.papyrus.scrub_header(data)
        self.assertNotIn(b"SomeUser", clean)
        self.assertNotIn(b"SOME-PC", clean)
        self.assertEqual(clean, header + wstr(b"C:\\x\\A.psc") + wstr(b"FO4AP") + wstr(b"build") + rest)
        with self.assertRaises(ValueError):
            pk.papyrus.scrub_header(b"nope" + data[4:])


if __name__ == "__main__":
    unittest.main()
