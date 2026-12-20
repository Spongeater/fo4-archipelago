from ..data.generated import LOCATIONS
from ..options import CATEGORY_CHOICES, CATEGORY_TOGGLES, PACK_CATEGORY_TOGGLES, PACK_ENDINGS
from .bases import Fallout4TestBase

ACHIEVEMENTS = {"Born Survivor (Level 5)", "Commonwealth Citizen (Level 10)",
                "Unstoppable Wanderer (Level 25)", "Legend of the Wastes (Level 50)",
                "Masshole (Kill 300 People)", "Animal Control (Kill 300 Creatures)",
                "...The Harder They Fall (Kill 5 Giant Creatures)", "Future Retro",
                "Armed and Dangerous (Make 50 Weapon Mods)", "Fix-Er-Upper (Make 100 Armor Mods)",
                "RobCo's Worst Nightmare (Hack 50 Terminals)", "Scavver (Collect 1000 Junk Items)",
                "Wasteland D.I.Y. (Build 100 Objects)", "What's Yours Is Mine (Pick 50 Locks)",
                "Prankster's Return (Reverse-Pickpocket a Live Grenade)", "Lovable (Max Affinity With a Companion)"}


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


STARTER_LOCATIONS = {"Sanctuary Discovered", "Red Rocket Truck Stop Discovered", "Concord Discovered",
                     "Vault 111 Discovered", "Diamond City Discovered"}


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
            own = PACK_CATEGORY_TOGGLES.get(loc["dlc"])
            switches = own if own is not None else {**CATEGORY_TOGGLES, **CATEGORY_CHOICES}
            endings = PACK_ENDINGS[loc["dlc"]][1].values() if loc["dlc"] in PACK_ENDINGS else ()
            self.assertIn(loc["category"], {"main_quest", *switches, *endings}, loc["key"])  # each pack's rows have a switch


class TestTouchdownOffByDefault(Fallout4TestBase):
    def test_absent(self):
        self.assertNotIn("Touchdown!", location_names(self))


class TestTouchdownOn(Fallout4TestBase):
    options = {"touchdown": True}

    def test_present(self):
        self.assertIn("Touchdown!", location_names(self))


def legendary(test: Fallout4TestBase) -> set[str]:
    return {n for n in location_names(test) if n.startswith("Legendary Kill ")}


class TestLegendaryDefault(Fallout4TestBase):
    def test_ten(self):
        self.assertEqual(legendary(self), {f"Legendary Kill {k}" for k in range(1, 11)})


class TestLegendaryCount(Fallout4TestBase):
    options = {"legendary_kill_count": 50}

    def test_fifty(self):
        self.assertEqual(len(legendary(self)), 50)


class TestLegendaryMin(Fallout4TestBase):
    options = {"legendary_kill_count": 1}

    def test_one(self):
        self.assertEqual(legendary(self), {"Legendary Kill 1"})


class TestLegendaryOff(Fallout4TestBase):
    options = {"legendary_kills": False, "legendary_kill_count": 50}

    def test_none(self):
        self.assertFalse(legendary(self))


def workshops(test: Fallout4TestBase) -> set[str]:
    return {loc["name"] for loc in test.world.active_locations() if loc["category"] == "workshop"}


class TestWorkshopsOn(Fallout4TestBase):
    def test_thirty(self):
        names = workshops(self)
        self.assertEqual(len(names), 30)
        self.assertIn("Sanctuary Hills Workshop", names)


class TestWorkshopsOff(Fallout4TestBase):
    options = {"workshops": False}

    def test_none(self):
        self.assertFalse(workshops(self))
        self.assertNotIn("Sanctuary Hills Workshop", location_names(self))


def cleared(test: Fallout4TestBase) -> tuple[int, int]:
    cats = [loc["category"] for loc in test.world.active_locations()]
    return cats.count("location_cleared"), cats.count("location_cleared_count")


class TestClearedDefault(Fallout4TestBase):
    def test_per_location(self):
        # 160 rows (NH&M Freight Depot removed); Ticonderoga Cleared needs Boston After Dark, so it is Railroad-only like that quest.
        self.assertEqual(cleared(self), (159, 0))
        self.assertIn("Corvega Assembly Plant Cleared", location_names(self))
        self.assertNotIn("Ticonderoga Cleared", location_names(self))
        self.assertNotIn("NH&M Freight Depot Cleared", location_names(self))
        self.assertNotIn("NH&M Freight Depot Discovered", location_names(self))


class TestClearedRailroad(Fallout4TestBase):
    options = {"base_game_faction": "railroad"}

    def test_ticonderoga(self):
        self.assertEqual(cleared(self), (160, 0))
        self.assertIn("Ticonderoga Cleared", location_names(self))


class TestClearedCounted(Fallout4TestBase):
    options = {"cleared_locations": "counted", "cleared_location_count": 35}

    def test_counted(self):
        self.assertEqual(cleared(self), (0, 35))
        self.assertIn("Locations Cleared 35", location_names(self))
        self.assertNotIn("Locations Cleared 36", location_names(self))


class TestClearedDisabled(Fallout4TestBase):
    options = {"cleared_locations": "disabled"}

    def test_none(self):
        self.assertEqual(cleared(self), (0, 0))



class TestSideQuestsDefault(Fallout4TestBase):
    options = {"base_game_faction": "brotherhood"}

    def test_shared_and_own(self):
        n = location_names(self)
        self.assertLessEqual({"Kid in a Fridge", "The Silver Shroud", "A Loose End", "In Sheep's Clothing"}, n)
        self.assertNotIn("Boston After Dark", n)  # Railroad, other_faction_quests off


class TestSideQuestsInstitute(Fallout4TestBase):
    options = {"base_game_faction": "institute", "other_faction_quests": True}

    def test_exclusions(self):
        n = location_names(self)
        self.assertNotIn("In Sheep's Clothing", n)
        self.assertIn("Boston After Dark", n)
        self.assertNotIn("To the Mattresses", n)


class TestSideQuestsOff(Fallout4TestBase):
    options = {"side_quests": False}

    def test_none(self):
        self.assertNotIn("Kid in a Fridge", location_names(self))



class TestMiscQuestsOn(Fallout4TestBase):
    def test_present(self):
        cats = [loc["category"] for loc in self.world.active_locations()]
        self.assertEqual(cats.count("misc_quest"), 33)  # 27 shared quests + 6 bottle messages; The Sight is Minutemen-only by default
        self.assertIn("Message in a Bottle - X Marks the Spot", location_names(self))


class TestMiscQuestsOff(Fallout4TestBase):
    options = {"misc_quests": False}

    def test_none(self):
        self.assertNotIn("Gun Run", location_names(self))



class TestCompanionQuestsOn(Fallout4TestBase):
    def test_present(self):
        cats = [loc["category"] for loc in self.world.active_locations()]
        self.assertEqual(cats.count("companion_quest"), 4)
        self.assertIn("Long Time Coming", location_names(self))


class TestCompanionQuestsOff(Fallout4TestBase):
    options = {"companion_quests": False}

    def test_none(self):
        self.assertNotIn("Benign Intervention", location_names(self))


def radiant(test: Fallout4TestBase, kind: str) -> set[str]:
    return {loc["name"] for loc in test.world.active_locations() if loc["category"] == f"radiant_{kind}"}


class TestRadiantDefaults(Fallout4TestBase):
    options = {"base_game_faction": "brotherhood"}

    def test_own_faction_and_misc(self):
        self.assertEqual(radiant(self, "brotherhood"), {f"Brotherhood Radiant {k}" for k in range(1, 6)})
        self.assertEqual(len(radiant(self, "misc")), 5)
        self.assertFalse(radiant(self, "railroad"))  # other_faction_quests off


class TestRadiantCountsAndOtherFactions(Fallout4TestBase):
    options = {"base_game_faction": "brotherhood", "other_faction_quests": True,
               "minutemen_radiant_count": 10, "railroad_radiants": False}

    def test_counts(self):
        self.assertEqual(len(radiant(self, "minutemen")), 10)
        self.assertEqual(len(radiant(self, "institute")), 5)
        self.assertFalse(radiant(self, "railroad"))
