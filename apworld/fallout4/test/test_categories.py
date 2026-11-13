from ..data.generated import LOCATIONS
from ..options import CATEGORY_TOGGLES
from .bases import Fallout4TestBase

LEVEL_GOALS = {"Born Survivor (Level 5)", "Commonwealth Citizen (Level 10)",
               "Unstoppable Wanderer (Level 25)", "Legend of the Wastes (Level 50)"}


def location_names(test: Fallout4TestBase) -> set[str]:
    return {loc.name for loc in test.multiworld.get_locations(test.player) if loc.address is not None}


class TestLevelGoalsOn(Fallout4TestBase):
    def test_level_goals_present_by_default(self):
        self.assertLessEqual(LEVEL_GOALS, location_names(self))


class TestLevelGoalsOff(Fallout4TestBase):
    options = {"level_goals": False}

    def test_level_goals_absent(self):
        self.assertFalse(LEVEL_GOALS & location_names(self))


class TestCategoryTable(Fallout4TestBase):
    run_default_tests = False

    def test_every_category_is_main_or_toggled(self):
        for loc in LOCATIONS:
            self.assertIn(loc["category"], {"main_quest", *CATEGORY_TOGGLES}, loc["key"])
