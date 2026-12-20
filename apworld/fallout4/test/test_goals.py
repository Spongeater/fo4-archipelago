import unittest
from types import SimpleNamespace  # a plain object with the given attributes, like a GDScript Dictionary with dots
from unittest.mock import patch

from Options import OptionError

from .. import items, locations
from ..data.generated import PACKS
from ..options import DLC_PACKS, GOAL_PACKS, included_packs
from .bases import Fallout4TestBase


class TestDefaultGoal(Fallout4TestBase):
    def test_goal_event_exists(self):
        event = self.multiworld.get_location("Base Game Ending", self.player)
        self.assertIsNone(event.address)
        self.assertEqual(event.item.name, "Base Game Complete")

    def test_beatable(self):
        # The goal needs story items now: not from the start, but with everything collected.
        self.assertBeatable(False)
        self.collect_all_but([])
        self.assertBeatable(True)


class TestUnimplementedGoalsRejected(Fallout4TestBase):
    auto_construct = False  # build inside the test so the expected error can be caught
    run_default_tests = False

    def test_dlc_goal_rejected(self):
        self.options = {"goals": ["Base Game", "Nuka-World"]}
        with self.assertRaises(OptionError):
            self.world_setup()

    def test_empty_goals_rejected(self):
        self.options = {"goals": []}
        with self.assertRaises(OptionError):
            self.world_setup()

    def test_unavailable_dlc_content_rejected(self):
        self.options = {"dlc_content": ["Nuka-World"]}
        with self.assertRaises(OptionError):
            self.world_setup()


class TestContentPacksDefault(Fallout4TestBase):
    def test_base_only(self):
        self.assertEqual(self.world.packs, frozenset({"base"}))
        self.assertEqual(self.world.fill_slot_data()["content_packs"], ["base"])
        self.assertEqual({loc["dlc"] for loc in self.world.active_locations()}, {"base"})


class TestContentPackHelpers(unittest.TestCase):
    """The pack rules on made-up rows, since no DLC has content yet."""

    def test_every_pack_has_an_option_value(self):
        self.assertEqual({p["key"] for p in PACKS}, {"base"} | {p["key"] for p in DLC_PACKS.values()})
        self.assertIn("Far Harbor", GOAL_PACKS)
        self.assertNotIn("Creation Club", GOAL_PACKS)  # content only, no goal
        self.assertTrue(GOAL_PACKS["Base Game"]["available"])

    def test_goal_adds_its_pack(self):
        options = SimpleNamespace(dlc_content=SimpleNamespace(value={"Creation Club"}),
                                  goals=SimpleNamespace(value={"Base Game", "Far Harbor"}))
        self.assertEqual(included_packs(options), {"base", "creation_club", "far_harbor"})

    def test_rows_filtered_by_pack(self):
        rows = [loc("mq.a", "base", goal_for=["brotherhood"]), loc("fh.a", "far_harbor"),
                loc("fh.end", "far_harbor", goal_for=["all"]), loc("nw.end", "nuka_world", goal_for=["raiders"])]
        with patch.object(locations, "LOCATIONS", rows):
            self.assertEqual(keys(locations.locations_for("brotherhood")), ["mq.a"])
            self.assertEqual(keys(locations.locations_for("brotherhood", packs=frozenset({"base", "far_harbor"}))),
                             ["mq.a", "fh.a", "fh.end"])
            self.assertEqual(keys(locations.goal_locations("base", "brotherhood")), ["mq.a"])
            self.assertEqual(keys(locations.goal_locations("base", "institute")), [])
            self.assertEqual(keys(locations.goal_locations("far_harbor", "all")), ["fh.end"])
            self.assertEqual(keys(locations.goal_locations("nuka_world", "raiders")), ["nw.end"])
            self.assertEqual(keys(locations.goal_locations("nuka_world", "minutemen")), [])

    def test_items_filtered_by_pack(self):
        with patch.dict(items.PACK, {"Fake Far Harbor Filler": "far_harbor"}):
            base = next(iter(items.FILLER))  # any base-game filler item
            weights = {base: 2, "Fake Far Harbor Filler": 1}
            self.assertEqual(items.in_packs(weights, frozenset({"base"})), {base: 2})
            self.assertEqual(items.in_packs(list(weights), frozenset({"base", "far_harbor"})), list(weights))


def loc(key: str, pack: str, goal_for=()) -> dict:
    return {"key": key, "dlc": pack, "category": "main_quest", "exclusive_to": [], "other_factions": [], "tier": 0,
            "goal_for": list(goal_for)}


def keys(rows: list[dict]) -> list[str]:
    return [r["key"] for r in rows]


FAR_HARBOR_GOAL = "Far Harbor Ending"


class TestFarHarborGoal(Fallout4TestBase):
    options = {"goals": ["Base Game", "Far Harbor"]}

    def test_far_harbor_included(self):
        self.assertEqual(self.world.packs, frozenset({"base", "far_harbor"}))
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertIn("Close to Home", names)
        self.assertIn("Blood Tide", names)
        self.assertIn("Search and Destroy", names)  # the default faction is the Brotherhood
        self.assertNotIn("Forbidden Knowledge", names)  # Institute only, unless Other Faction Quests

    def test_goal_event_and_slot_data(self):
        event = self.multiworld.get_location(FAR_HARBOR_GOAL, self.player)
        self.assertEqual(event.item.name, "Far Harbor Complete")
        data = self.world.fill_slot_data()
        self.assertIn("fh.close_to_home", data["goal_keys"])
        self.assertEqual(data["content_packs"], ["base", "far_harbor"])

    def test_goal_needs_close_to_home(self):
        self.collect_all_but([])
        self.assertTrue(self.multiworld.get_location(FAR_HARBOR_GOAL, self.player).can_reach(self.multiworld.state))
        self.assertBeatable(True)


class TestFarHarborContentOnly(Fallout4TestBase):
    options = {"dlc_content": ["Far Harbor"]}

    def test_checks_without_goal(self):
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertIn("Walk in the Park", names)
        self.assertNotIn(FAR_HARBOR_GOAL, names)
        self.assertNotIn("fh.close_to_home", self.world.fill_slot_data()["goal_keys"])


class TestFarHarborRadiants(Fallout4TestBase):
    options = {"dlc_content": ["Far Harbor"], "far_harbor_radiant_count": 3}

    def test_count(self):
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertEqual(sorted(n for n in names if n.startswith("Far Harbor Radiant")),
                         ["Far Harbor Radiant 1", "Far Harbor Radiant 2", "Far Harbor Radiant 3"])


class TestNoFarHarborRadiantsWithoutTheDLC(Fallout4TestBase):
    options = {"far_harbor_radiant_count": 10}  # the option is on, but Far Harbor is not in the seed

    def test_none(self):
        self.assertFalse([loc for loc in self.multiworld.get_locations(self.player) if loc.name.startswith("Far Harbor")])


class TestFarHarborLocations(Fallout4TestBase):
    options = {"dlc_content": ["Far Harbor"], "cleared_locations": "per_location"}

    def test_location_types(self):
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        for name in ("Acadia Discovered", "Dalton Farm Workshop", "Rayburn Point Cleared",
                     "Islander's Almanac: Recipe Roundup", "Push Back the Fog (3 Far Harbor Workshops)",
                     "DiMA's Memory 4 (0Z-7A4K)", "DiMA's Memory 5 (0Y-8K7D)"):
            self.assertIn(name, names)


class TestFarHarborLocationsFollowToggles(Fallout4TestBase):
    options = {"dlc_content": ["Far Harbor"], "far_harbor_workshops": False, "far_harbor_location_discovery": False,
               "far_harbor_almanac": False}

    def test_toggled_off(self):
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertNotIn("Dalton Farm Workshop", names)
        self.assertNotIn("Acadia Discovered", names)
        self.assertNotIn("Islander's Almanac: Recipe Roundup", names)
        self.assertIn("DiMA's Memory 1 (0V-9AX0)", names)  # part of the main quest: always on


class TestFarHarborItems(Fallout4TestBase):
    options = {"dlc_content": ["Far Harbor"]}

    def test_items_in_pool(self):
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        for name in ("Lucky Eddy", "Old Reliable", "Companion: Old Longfellow", "Islander's Almanac: Pincer Dodge"):
            self.assertIn(name, pool)
        locations = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertIn("Old Reliable", locations)
        self.assertIn("Companion: Old Longfellow", locations)
        self.assertNotIn("Lucky Eddy", locations)  # only on the destroy-Acadia path: an item only


class TestNoFarHarborItemsWithoutTheDLC(Fallout4TestBase):
    def test_none(self):
        from ..items import PACK
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        self.assertFalse([name for name in pool if PACK.get(name) == "far_harbor"])


class FarHarborReachableBase(Fallout4TestBase):
    """With every item, every Far Harbor check of the seed can be reached: no requires chain is broken."""
    run_default_tests = False
    options = {"goals": ["Base Game", "Far Harbor"], "other_faction_quests": True,
               "cleared_locations": "per_location", "far_harbor_radiant_count": 10}

    def test_all_reachable(self):
        if type(self) is FarHarborReachableBase:
            return
        from ..locations import LOCATIONS
        BY_NAME = {loc["name"]: loc for loc in LOCATIONS}
        self.collect_all_but([])
        state = self.multiworld.state
        unreachable = [loc.name for loc in self.multiworld.get_locations(self.player)
                       if loc.address is not None and BY_NAME.get(loc.name, {}).get("dlc") == "far_harbor"
                       and not loc.can_reach(state)]
        self.assertEqual(unreachable, [])
        self.assertBeatable(True)


class TestFarHarborReachableBrotherhood(FarHarborReachableBase):
    options = {**FarHarborReachableBase.options, "base_game_faction": "brotherhood"}


class TestFarHarborReachableInstitute(FarHarborReachableBase):
    options = {**FarHarborReachableBase.options, "base_game_faction": "institute"}


class TestFarHarborReachableRailroad(FarHarborReachableBase):
    options = {**FarHarborReachableBase.options, "base_game_faction": "railroad"}


class TestFarHarborReachableMinutemen(FarHarborReachableBase):
    options = {**FarHarborReachableBase.options, "base_game_faction": "minutemen"}


class TestFarHarborPerkRanks(Fallout4TestBase):
    options = {"dlc_content": ["Far Harbor"]}

    def test_extra_rank_slot_and_copy(self):
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertIn("Strong Back Rank 5", names)
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        self.assertEqual(pool.count("Progressive Strong Back"), 5)  # 4 base ranks + Far Harbor's


class TestNoFarHarborPerkRanksWithoutTheDLC(Fallout4TestBase):
    def test_base_ranks_only(self):
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertNotIn("Strong Back Rank 5", names)
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        self.assertEqual(pool.count("Progressive Strong Back"), 4)


class TestBaseSideQuestsButNotFarHarbors(Fallout4TestBase):
    """Each content pack has its own toggles: side quests on for the base game, off for Far Harbor."""
    options = {"dlc_content": ["Far Harbor"], "side_quests": True, "far_harbor_side_quests": False,
               "unique_weapons": True, "far_harbor_unique_weapons": False}

    def test_split(self):
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertIn("Kid in a Fridge", names)       # base side quest
        self.assertNotIn("Blood Tide", names)         # Far Harbor side quest
        self.assertIn("Walk in the Park", names)      # Far Harbor main quests are always on
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        self.assertIn("Kellogg's Pistol", pool)
        self.assertNotIn("Old Reliable", pool)        # Far Harbor weapons follow their own toggle


class TestFarHarborSideQuestsButNotBases(Fallout4TestBase):
    options = {"dlc_content": ["Far Harbor"], "side_quests": False, "far_harbor_side_quests": True,
               "progressive_perks": False, "far_harbor_perk_ranks": True}

    def test_split(self):
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertNotIn("Kid in a Fridge", names)
        self.assertIn("Blood Tide", names)
        self.assertIn("Strong Back Rank 5", names)
        self.assertNotIn("Strong Back Rank 1", names)
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        self.assertEqual(pool.count("Progressive Strong Back"), 1)  # only Far Harbor's rank


class TestFarHarborStoryItems(Fallout4TestBase):
    options = {"goals": ["Far Harbor"]}
    ITEMS = ("Avery's Locket", "Wind Turbine Code", "Nuclear Launch Key")

    def reach(self, name):
        return self.multiworld.get_location(name, self.player).can_reach(self.multiworld.state)

    def test_items_and_locations(self):
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        for name in self.ITEMS:
            self.assertEqual(pool.count(name), 1)
            self.assertIn(name, names)

    def test_locket_blocks_the_goal(self):
        self.collect_all_but(["Avery's Locket"])
        for name in ("The Way Life Should Be", "Reformation", "Close to Home", FAR_HARBOR_GOAL):
            self.assertFalse(self.reach(name), name)
        self.assertTrue(self.reach("Avery's Locket"))  # the pickup itself needs no item of ours
        self.collect_by_name("Avery's Locket")
        self.assertTrue(self.reach(FAR_HARBOR_GOAL))

    def test_cleansing_needs_the_code_or_the_key(self):
        self.collect_all_but(["Wind Turbine Code", "Nuclear Launch Key"])
        self.assertFalse(self.reach("Cleansing the Land"))
        self.assertTrue(self.reach("Close to Home"))
        self.collect_by_name("Nuclear Launch Key")
        self.assertTrue(self.reach("Cleansing the Land"))

    def test_no_endings_by_default(self):
        self.assertEqual(self.world.fill_slot_data()["goal_keys"], ["fh.close_to_home"])
        self.assertFalse([loc for loc in self.multiworld.get_locations(self.player) if loc.name.endswith(" Destroyed")])


class TestFarHarborStoryItemsOff(Fallout4TestBase):
    options = {"goals": ["Far Harbor"], "far_harbor_story_items": False, "story_items": True}

    def test_off(self):
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        self.assertNotIn("Avery's Locket", pool)
        self.assertIn("Green Paint", pool)  # the base game's keep their own toggle


class TestFarHarborEndings(Fallout4TestBase):
    options = {"goals": ["Far Harbor"], "far_harbor_endings": ["Far Harbor", "Acadia", "Children of Atom"]}

    def test_goal_needs_every_ending(self):
        self.assertEqual(set(self.world.fill_slot_data()["goal_keys"]),
                         {"fh.close_to_home", "fh.destroyed_far_harbor", "fh.destroyed_acadia",
                          "fh.destroyed_children_of_atom"})
        for item in TestFarHarborStoryItems.ITEMS:
            with self.subTest(item=item):
                self.multiworld.state = type(self.multiworld.state)(self.multiworld)  # start again with nothing
                self.collect_all_but([item, "Far Harbor Complete"])
                self.assertFalse(self.multiworld.get_location(FAR_HARBOR_GOAL, self.player)
                                 .can_reach(self.multiworld.state))
        self.collect_by_name(TestFarHarborStoryItems.ITEMS[-1])
        self.assertTrue(self.multiworld.get_location(FAR_HARBOR_GOAL, self.player).can_reach(self.multiworld.state))


class TestOneFarHarborEnding(Fallout4TestBase):
    options = {"goals": ["Far Harbor"], "far_harbor_endings": ["Acadia"]}

    def test_only_the_picked_one(self):
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertIn("Acadia Destroyed", names)
        self.assertNotIn("Far Harbor Destroyed", names)
        self.assertEqual(sorted(self.world.fill_slot_data()["goal_keys"]), ["fh.close_to_home", "fh.destroyed_acadia"])


class TestFarHarborEndingsWithoutTheGoal(Fallout4TestBase):
    options = {"dlc_content": ["Far Harbor"], "far_harbor_endings": ["Acadia"]}

    def test_checks_only(self):
        self.assertIn("Acadia Destroyed", {loc.name for loc in self.multiworld.get_locations(self.player)})
        self.assertNotIn("fh.destroyed_acadia", self.world.fill_slot_data()["goal_keys"])


class TestFarHarborEndingsWithoutTheDLC(Fallout4TestBase):
    options = {"far_harbor_endings": ["Acadia"]}

    def test_nothing(self):
        self.assertNotIn("Acadia Destroyed", {loc.name for loc in self.multiworld.get_locations(self.player)})


WASTELAND = {"Trapper (Build Every Cage Type)", "Docile (5 Tamed Creatures in a Settlement)", "Instigator (Spectated Arena Fight)"}
CONTRAPTIONS = {"Show Off (Display a Weapon, Armor and Power Armor)", "Time Out (Assign a Settler to a Pillory)",
                "Mass Production (Build 100 Items With Builders)"}


class TestWorkshopDLC(Fallout4TestBase):
    options = {"dlc_content": ["Wasteland Workshop", "Contraptions Workshop"], "achievements": False}

    def test_their_own_toggles(self):
        # The base game's achievements are off; each DLC follows its own option.
        names = {loc.name for loc in self.world.get_locations()}
        self.assertLessEqual(WASTELAND | CONTRAPTIONS, names)
        self.assertNotIn("Lovable (Max Affinity With a Companion)", names)
        self.assertEqual(self.world.fill_slot_data()["content_packs"], ["base", "contraptions_workshop", "wasteland_workshop"])

    def test_docile_needs_both_perks(self):
        self.collect_all_but(["Progressive Animal Friend"])
        self.assertFalse(self.can_reach_location("Docile (5 Tamed Creatures in a Settlement)"))
        self.collect(self.get_items_by_name("Progressive Animal Friend")[:1])
        self.assertTrue(self.can_reach_location("Docile (5 Tamed Creatures in a Settlement)"))


class TestWorkshopDLCOneOff(Fallout4TestBase):
    options = {"dlc_content": ["Wasteland Workshop", "Contraptions Workshop"], "wasteland_workshop_achievements": False}

    def test_only_contraptions(self):
        names = {loc.name for loc in self.world.get_locations()}
        self.assertFalse(WASTELAND & names)
        self.assertLessEqual(CONTRAPTIONS, names)


class TestWorkshopDLCNotIncluded(Fallout4TestBase):
    def test_none(self):
        self.assertFalse((WASTELAND | CONTRAPTIONS) & {loc.name for loc in self.world.get_locations()})


VAULT_TEC_QUESTS = {"Vault-Tec Calling", "Better Living Underground", "A Model Citizen", "Explore Vault 88",
                    "Power to the People", "The Watering Hole", "Vision of the Future", "Lady Luck"}
VAULT_TEC_EXTRAS = {"Oversight (Become the Overseer of Vault 88)", "Vault Dweller (Settler With a Vault 88 Suit and Pip-Boy)",
                    "Vault 88 Discovered", "University Point Pharmacy Discovered", "Vault 88 Workshop"}


class TestVaultTecGoal(Fallout4TestBase):
    options = {"goals": ["Vault-Tec Workshop"]}  # the only goal

    def test_goal(self):
        names = {loc.name for loc in self.world.get_locations()}
        self.assertLessEqual(VAULT_TEC_QUESTS | VAULT_TEC_EXTRAS, names)
        data = self.world.fill_slot_data()
        self.assertEqual(set(data["goal_keys"]), {"vt.explore_vault_88", "vt.lady_luck"})
        self.assertEqual(data["content_packs"], ["base", "vault_tec_workshop"])
        self.collect_all_but([])
        self.assertBeatable(True)

    def test_needs_level_20(self):
        # Level 10 on the way to 20 waits for a way into Kellogg's house.
        self.collect_all_but(["Kellogg's House Key", "Progressive Locksmith", *(f"Reached Level {n}" for n in range(1, 51))])
        self.assertFalse(self.can_reach_location("Vault-Tec Calling"))


class TestVaultTecContentOnly(Fallout4TestBase):
    options = {"dlc_content": ["Vault-Tec Workshop"], "vault_tec_achievements": False, "vault_tec_location_discovery": False,
               "vault_tec_workshop": False}

    def test_quests_only(self):
        names = {loc.name for loc in self.world.get_locations()}
        self.assertLessEqual(VAULT_TEC_QUESTS, names)
        self.assertFalse(VAULT_TEC_EXTRAS & names)
        self.assertNotIn("vt.lady_luck", self.world.fill_slot_data()["goal_keys"])


CONTROL_BOARDS = ["North Sector Control Board", "East Sector Control Board", "North-East Sector Control Board"]
VAULT_TEC_GOAL = "Vault-Tec Workshop Ending"


class TestControlBoards(Fallout4TestBase):
    options = {"goals": ["Vault-Tec Workshop"], "story_items": False}  # the base game's toggle does not matter

    def test_explore_vault_88_needs_every_board(self):
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        for board in CONTROL_BOARDS:
            with self.subTest(board=board):
                self.assertEqual(pool.count(board), 1)
                self.multiworld.state = type(self.multiworld.state)(self.multiworld)  # start again with nothing
                self.collect_all_but([board, "Vault-Tec Workshop Complete"])
                self.assertFalse(self.can_reach_location("Explore Vault 88"))
                self.assertFalse(self.can_reach_location(VAULT_TEC_GOAL))
                self.assertTrue(self.can_reach_location("Lady Luck"))
                self.assertTrue(self.can_reach_location(board))  # finding a board never needs another one
                self.collect_by_name(board)
                self.assertTrue(self.can_reach_location(VAULT_TEC_GOAL))


class TestControlBoardsOff(Fallout4TestBase):
    options = {"goals": ["Vault-Tec Workshop"], "vault_tec_control_boards": False}

    def test_off(self):
        names = {item.name for item in self.multiworld.itempool} | {loc.name for loc in self.world.get_locations()}
        self.assertFalse(set(CONTROL_BOARDS) & names)
        self.collect_all_but([])
        self.assertTrue(self.can_reach_location("Explore Vault 88"))


class TestEachDLCAlone(Fallout4TestBase):
    """Every available DLC as the only extra pack, as content and (if it has one) as the only goal, for every
    faction: all locations can be reached and the seed can be finished."""
    auto_construct = False  # the test builds each world itself
    run_default_tests = False

    def check(self, options: dict, pack: str) -> None:
        self.options = options
        self.world_setup()
        self.assertEqual(self.world.packs, frozenset({"base", pack}))
        self.collect_all_but([])
        unreachable = [loc.name for loc in self.multiworld.get_locations(self.player)
                       if not loc.can_reach(self.multiworld.state)]
        self.assertEqual(unreachable, [])
        self.assertBeatable(True)

    def test_alone(self):
        available = [p for p in PACKS if p["available"] and p["key"] != "base"]
        self.assertGreaterEqual(len(available), 4)
        for pack in available:
            for faction in ("brotherhood", "institute", "railroad", "minutemen"):
                common = {"base_game_faction": faction, "other_faction_quests": True, "companion_mode": "hard"}
                with self.subTest(pack=pack["key"], faction=faction, goal=False):
                    self.check({**common, "dlc_content": [pack["name"]]}, pack["key"])
                if pack["goal"]:
                    with self.subTest(pack=pack["key"], faction=faction, goal=True):
                        self.check({**common, "goals": [pack["goal"]]}, pack["key"])
