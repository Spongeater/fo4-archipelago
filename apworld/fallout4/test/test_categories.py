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


class TestCollectiblesOn(Fallout4TestBase):
    def test_counts(self):
        cats = [loc["category"] for loc in self.world.active_locations()]
        self.assertEqual(cats.count("bobblehead"), 20)
        self.assertEqual(cats.count("perk_magazine"), 119)
        self.assertIn("Luck Bobblehead", location_names(self))
        self.assertIn("You're SPECIAL!", location_names(self))


class TestCollectiblesOff(Fallout4TestBase):
    options = {"bobbleheads": False, "perk_magazines": False}

    def test_absent(self):
        cats = {loc["category"] for loc in self.world.active_locations()}
        self.assertFalse({"bobblehead", "perk_magazine"} & cats)
        self.assertNotIn("Luck Bobblehead", location_names(self))


KILLS = {"Masshole (Kill 300 People)", "Animal Control (Kill 300 Creatures)",
         "...The Harder They Fall (Kill 5 Giant Creatures)"}


class TestKillsOn(Fallout4TestBase):
    def test_present_by_default(self):
        self.assertLessEqual(KILLS | {"Kill Swan"}, location_names(self))


class TestKillsOff(Fallout4TestBase):
    options = {"kill_goals": False, "unique_kills": False}

    def test_absent(self):
        self.assertFalse((KILLS | {"Kill Swan"}) & location_names(self))


class TestCategoryTable(Fallout4TestBase):
    run_default_tests = False

    def test_every_category_is_main_or_toggled(self):
        for loc in LOCATIONS:
            self.assertIn(loc["category"], {"main_quest", *CATEGORY_TOGGLES}, loc["key"])
