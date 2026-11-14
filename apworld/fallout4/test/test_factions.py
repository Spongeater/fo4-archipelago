from ..data.generated import LOCATIONS
from ..locations import locations_for
from .bases import Fallout4TestBase

FACTIONS = ("brotherhood", "institute", "railroad", "minutemen")
GOAL_KEYS = {
    "brotherhood": ["mq.a_new_dawn"],
    "institute": ["mq.nuclear_family"],
    "railroad": ["mq.the_nuclear_option_railroad"],
    "minutemen": ["mq.the_nuclear_option_minutemen"],
}


class TestBrotherhood(Fallout4TestBase):
    options = {"base_game_faction": "brotherhood"}

    def test_only_own_faction_locations(self):
        names = {loc.name for loc in self.multiworld.get_locations(self.player) if loc.address is not None}
        self.assertIn("A New Dawn", names)
        self.assertIn("Fire Support", names)
        self.assertNotIn("Nuclear Family", names)
        self.assertNotIn("Precipice of War", names)
        self.assertIn("Banished from the Institute", names)

    def test_slot_data(self):
        data = self.world.fill_slot_data()
        self.assertEqual(data["goal_keys"], GOAL_KEYS["brotherhood"])
        self.assertEqual(data["goals"], ["Base Game"])


class TestInstitute(Fallout4TestBase):
    options = {"base_game_faction": "institute"}

    def test_goal_and_exclusions(self):
        names = {loc.name for loc in self.multiworld.get_locations(self.player) if loc.address is not None}
        self.assertIn("Nuclear Family", names)
        self.assertIn("Synth Retention", names)
        self.assertNotIn("Banished from the Institute", names)
        self.assertEqual(self.world.fill_slot_data()["goal_keys"], GOAL_KEYS["institute"])


class TestRailroad(Fallout4TestBase):
    options = {"base_game_faction": "railroad"}

    def test_goal(self):
        self.assertEqual(self.world.fill_slot_data()["goal_keys"], GOAL_KEYS["railroad"])


class TestMinutemen(Fallout4TestBase):
    options = {"base_game_faction": "minutemen"}

    def test_goal(self):
        self.assertEqual(self.world.fill_slot_data()["goal_keys"], GOAL_KEYS["minutemen"])


class TestTables(Fallout4TestBase):
    def test_every_faction_has_one_goal_and_counts_match(self):
        for faction in FACTIONS:
            self.assertEqual(len([l for l in LOCATIONS if faction in l["goal_for"]]), 1, faction)
            self.assertGreater(len(locations_for(faction)), 11, faction)

    def test_names_and_ids_unique(self):
        names = [l["name"] for l in LOCATIONS]
        ids = [l["id"] for l in LOCATIONS]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(ids), len(set(ids)))


def names(test: Fallout4TestBase) -> set[str]:
    return {loc.name for loc in test.multiworld.get_locations(test.player) if loc.address is not None}


class TestOtherFactionQuestsOff(Fallout4TestBase):
    options = {"base_game_faction": "railroad"}

    def test_only_own_and_shared(self):
        n = names(self)
        self.assertIn("When Freedom Calls", n)  # main story for everyone
        self.assertNotIn("Reveille", n)
        self.assertNotIn("The First Step", n)


class TestOtherFactionQuestsOn(Fallout4TestBase):
    options = {"base_game_faction": "railroad", "other_faction_quests": True}

    def test_completable_ones_added(self):
        n = names(self)
        self.assertLessEqual({"Reveille", "Show No Mercy", "The First Step", "With Our Powers Combined"}, n)
        self.assertNotIn("From Within", n)  # beyond Show No Mercy
        self.assertNotIn("Form Ranks", n)
        self.assertNotIn("Nuclear Family", n)


class TestOtherFactionQuestsBrotherhood(Fallout4TestBase):
    options = {"base_game_faction": "brotherhood", "other_faction_quests": True}

    def test_limits(self):
        n = names(self)
        self.assertLessEqual({"Mankind - Redefined", "Tradecraft"}, n)
        self.assertNotIn("Mass Fusion", n)
        self.assertNotIn("With Our Powers Combined", n)


class TestOtherFactionQuestsMinutemen(Fallout4TestBase):
    options = {"base_game_faction": "minutemen", "other_faction_quests": True}

    def test_institute_all_but_nuclear_family(self):
        n = names(self)
        self.assertLessEqual({"Airship Down", "End of the Line", "Powering Up"}, n)
        self.assertNotIn("Nuclear Family", n)
