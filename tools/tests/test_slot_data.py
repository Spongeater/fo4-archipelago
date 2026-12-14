"""The slot-data contract (data/slot_data.json) against what the DLL actually reads.

The apworld side (it sends exactly these keys and types) is tested in apworld/fallout4/test/test_slot_data.py.
"""

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gen_tables as gt  # noqa: E402

# a_slotData.value("key", default)  and  a_slotData["key"].get<T>()
VALUE_READ = re.compile(r'a_slotData\.value\("(\w+)",\s*(std::vector<std::string>\{[^}]*\}|std::string\{[^}]*\}|true|false|-?\d+)\s*\)')
INDEX_READ = re.compile(r'a_slotData\["(\w+)"\]\.get<([^>]+>?)>')


def cpp_type(default: str) -> str:
    """The contract type a C++ default value stands for."""
    default = default.strip()
    if default in ("true", "false"):
        return "bool"
    if re.fullmatch(r"-?\d+", default):
        return "int"
    if default.startswith("std::vector<std::string>"):  # a list default, e.g. std::vector<std::string>{ "base" }
        return "list[str]"
    if default.startswith("std::string"):
        return "str"
    if default == "std::vector<std::string>":
        return "list[str]"
    raise ValueError(f"cannot tell the type of the C++ default {default!r}; extend cpp_type()")


def dll_reads() -> dict[str, set[str]]:
    """key -> the types the DLL reads it as, from every source file."""
    reads: dict[str, set[str]] = {}
    for path in (ROOT / "plugin" / "src").rglob("*.cpp"):
        text = path.read_text(encoding="utf-8")
        for key, default in VALUE_READ.findall(text):
            reads.setdefault(key, set()).add(cpp_type(default))
        for key, t in INDEX_READ.findall(text):
            reads.setdefault(key, set()).add(cpp_type(t))
    return reads


class SlotDataContractTest(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((ROOT / gt.SLOT_DATA_FILE).read_text(encoding="utf-8"))
        self.types = gt.read_slot_data(self.doc)

    def test_dll_reads_only_contract_keys(self):
        reads = dll_reads()
        self.assertTrue(reads, "found no slot-data reads; did the C++ variable name change from a_slotData?")
        for key, types in reads.items():
            with self.subTest(key=key):
                self.assertIn(key, self.types, f"the DLL reads {key}, which is not in {gt.SLOT_DATA_FILE}")
                self.assertTrue(self.doc["keys"][key]["dll"], f"{key} is read by the DLL; mark it \"dll\": true")
                self.assertEqual(types, {self.types[key]}, f"{key}: the DLL reads it as {types}")

    def test_dll_keys_are_read(self):
        reads = dll_reads()
        for key, entry in self.doc["keys"].items():
            if entry["dll"]:
                self.assertIn(key, reads, f"{key} is marked \"dll\": true but the DLL never reads it")

    def test_every_read_is_understood(self):
        # A read written some other way (another default type, another accessor) must not slip past the scan.
        any_read = re.compile(r'a_slotData(?:\.value\(|\[|\.contains\()"(\w+)"')
        typed = dll_reads()
        for path in (ROOT / "plugin" / "src").rglob("*.cpp"):
            for key in any_read.findall(path.read_text(encoding="utf-8")):
                self.assertIn(key, typed, f"{path.name} reads {key} in a way this test cannot type; extend VALUE_READ or INDEX_READ")

    def test_contract_shape(self):
        for bad in ({}, {"keys": {}}, {"keys": {"x": {"type": "float", "dll": True}}}, {"keys": {"x": {"type": "int"}}}):
            with self.assertRaises(ValueError):
                gt.read_slot_data(bad)
        self.assertEqual(cpp_type("std::string{ \"soft\" }"), "str")


if __name__ == "__main__":
    unittest.main()
