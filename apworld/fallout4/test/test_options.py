import re
import unittest
from dataclasses import fields

from Options import PerGameCommonOptions

from ..options import Fallout4Options
from .bases import Fallout4TestBase
from ..web_world import OPTION_GROUPS


class TestOptionGroups(unittest.TestCase):
    """Every Fallout 4 option sits in exactly one category of the Options Creator and the YAML template."""

    def own_options(self) -> dict[str, type]:
        common = {f.name for f in fields(PerGameCommonOptions)}  # Archipelago's own (accessibility, local items, ...)
        return {f.name: f.type for f in fields(Fallout4Options) if f.name not in common}

    def test_every_option_in_one_group(self):
        # Archipelago appends its own "Item & Location Options" group to the list when the world loads.
        grouped = [option for group in OPTION_GROUPS if group.name != "Item & Location Options" for option in group.options]
        self.assertEqual(len(grouped), len(set(grouped)), "an option is in two groups")
        missing = [name for name, option in self.own_options().items() if option not in grouped]
        self.assertEqual(missing, [], "options with no group")
        self.assertEqual(set(grouped), set(self.own_options().values()), "a group lists an option the game does not have")

    def test_descriptions_render(self):
        for name, option in self.own_options().items():
            doc = option.__doc__ or ""
            self.assertTrue(doc.strip(), f"{name}: no description")
            # The website reads descriptions as Markdown, where <word> is an HTML tag and disappears.
            self.assertEqual(re.findall(r"<[^>\n]*>", doc), [], f"{name}: angle brackets in the description")
            self.assertTrue(getattr(option, "display_name", ""), f"{name}: no display name")


class TestDeathLinkOffByDefault(Fallout4TestBase):
    def test_slot_data(self):
        data = self.world.fill_slot_data()
        self.assertFalse(data["death_link"])
        self.assertEqual(data["death_link_amnesty"], 1)


class TestDeathLinkOn(Fallout4TestBase):
    options = {"death_link": True, "death_link_amnesty": 3}

    def test_slot_data(self):
        data = self.world.fill_slot_data()
        self.assertTrue(data["death_link"])
        self.assertEqual(data["death_link_amnesty"], 3)
