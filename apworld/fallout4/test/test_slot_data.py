"""fill_slot_data sends exactly the keys in data/slot_data.json, with the types listed there.

The DLL side (it reads only contract keys, with the same types) is tested in tools/tests/test_slot_data.py.
"""

from ..data.generated import SLOT_DATA
from .bases import Fallout4TestBase

PY_TYPES = {"bool": bool, "int": int, "str": str}


def check_slot_data(test: Fallout4TestBase) -> None:
    data = test.world.fill_slot_data()
    test.assertEqual(set(data), set(SLOT_DATA), "slot data keys differ from data/slot_data.json")
    for key, kind in SLOT_DATA.items():
        with test.subTest(key=key):
            value = data[key]
            if kind == "list[str]":
                test.assertIsInstance(value, list)
                test.assertTrue(all(isinstance(v, str) for v in value), f"{key}: {value!r}")
            else:
                # type() not isinstance(): a bool is an int in Python, but the DLL reads them differently.
                test.assertIs(type(value), PY_TYPES[kind], f"{key}: {value!r} is {type(value).__name__}, not {kind}")


class TestSlotDataDefaults(Fallout4TestBase):
    def test_contract(self):
        check_slot_data(self)


class TestSlotDataEverythingSet(Fallout4TestBase):
    options = {"base_game_faction": "railroad", "companion_mode": "hard", "disguise_trap_names": False,
               "death_link": True, "death_link_amnesty": 20}

    def test_contract(self):
        check_slot_data(self)
        data = self.world.fill_slot_data()
        self.assertEqual(data["base_game_faction"], "railroad")
        self.assertEqual(data["companion_mode"], "hard")
        self.assertTrue(data["goal_keys"])
