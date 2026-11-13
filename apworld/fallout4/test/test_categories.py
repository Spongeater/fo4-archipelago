from ..data.generated import LOCATIONS
from ..options import CATEGORY_TOGGLES
from .bases import Fallout4TestBase

ACHIEVEMENTS = {"Born Survivor (Level 5)", "Commonwealth Citizen (Level 10)",
                "Unstoppable Wanderer (Level 25)", "Legend of the Wastes (Level 50)",
                "Masshole (Kill 300 People)", "Animal Control (Kill 300 Creatures)",
                "...The Harder They Fall (Kill 5 Giant Creatures)", "Future Retro"}


def location_names(test: Fallout4TestBase) -> set[str]:
    return {loc.name for loc in test.multiworld.get_locations(test.player) if loc.address is not None}


class TestAchievementsOn(Fallout4TestBase):
    def test_present_by_default(self):
        self.assertLessEqual(ACHIEVEMENTS, location_names(self))


class TestAchievementsOff(Fallout4TestBase):
    options = {"achievements": False}

    def test_absent_but_swan_stays(self):
        names = location_names(self)
        self.assertFalse(ACHIEVEMENTS & names)
        self.assertIn("Kill Swan", names)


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


class TestUniqueKillsOff(Fallout4TestBase):
    options = {"unique_kills": False}

    def test_swan_absent_achievements_stay(self):
        names = location_names(self)
        self.assertNotIn("Kill Swan", names)
        self.assertLessEqual(ACHIEVEMENTS, names)


STARTER_LOCATIONS = {"Sanctuary", "Red Rocket Truck Stop", "Concord", "Vault 111", "Diamond City"}


class TestLocationsOn(Fallout4TestBase):
    def test_present_by_default(self):
        self.assertLessEqual(STARTER_LOCATIONS, location_names(self))


class TestLocationsOff(Fallout4TestBase):
    options = {"location_discovery": False}

    def test_absent(self):
        self.assertFalse(STARTER_LOCATIONS & location_names(self))


class TestCategoryTable(Fallout4TestBase):
    run_default_tests = False

    def test_every_category_is_main_or_toggled(self):
        for loc in LOCATIONS:
            self.assertIn(loc["category"], {"main_quest", *CATEGORY_TOGGLES}, loc["key"])
