from ..data.generated import LOCATIONS
from ..rules import GLITCH_ITEM, KELLOGG_KEY, LOCKSMITH, RELAY_COMPONENTS, level_event
from .bases import Fallout4TestBase

CHIP = "Courser Chip"


def first_in(region: str, category: str = "location") -> str:
    """Name of a location of that category in that region (data-driven, so the test survives data edits)."""
    return next(loc["name"] for loc in LOCATIONS if loc["region"] == region and loc["category"] == category)


class LogicTestBase(Fallout4TestBase):
    def reach(self, name: str) -> bool:
        self.multiworld.state.sweep_for_advancements()  # collect the level events reachable so far
        return self.can_reach_location(name)

    def collect_glitch(self) -> None:
        self.collect(self.world.create_item(GLITCH_ITEM))


class TestLevelChain(LogicTestBase):
    def test_start(self):
        self.assertTrue(self.reach(first_in("Sanctuary Hills")))  # level 1: open from the start
        self.assertTrue(self.reach(level_event(5)))               # below the first anchor (10)
        self.assertFalse(self.reach(level_event(10)))             # needs Kellogg's key
        self.assertFalse(self.reach(first_in("Boston")))          # a level 10 region

    def test_kellogg_key_anchor(self):
        self.collect_by_name(KELLOGG_KEY)
        self.assertTrue(self.reach(level_event(10)))
        self.assertTrue(self.reach(level_event(20)))  # between anchors: only the level below
        self.assertTrue(self.reach(first_in("Boston")))
        self.assertFalse(self.reach(level_event(25)))  # needs the Courser Chip
        self.assertFalse(self.reach(first_in("Boston Airport")))  # a level 25 region

    def test_locksmith_anchor(self):
        self.collect(self.get_items_by_name(LOCKSMITH)[:2])
        self.assertFalse(self.reach(level_event(10)))
        self.collect(self.get_items_by_name(LOCKSMITH)[2:3])
        self.assertTrue(self.reach(level_event(10)))  # the third rank opens Master locks

    def test_courser_chip_anchor(self):
        self.collect_by_name([KELLOGG_KEY, CHIP])
        self.assertTrue(self.reach(level_event(25)))
        self.assertTrue(self.reach(first_in("Boston Airport")))
        self.assertFalse(self.reach(level_event(30)))  # needs all three relay components

    def test_relay_anchor(self):
        self.collect_by_name([KELLOGG_KEY, CHIP, *RELAY_COMPONENTS[:2]])
        self.assertFalse(self.reach(level_event(30)))
        self.assertFalse(self.reach("The Molecular Level"))
        self.collect_by_name(RELAY_COMPONENTS[2])
        self.assertTrue(self.reach(level_event(30)))
        self.assertTrue(self.reach(level_event(50)))  # no anchor above 30

    def test_chain_needs_lower_levels(self):
        self.collect_by_name(CHIP)  # the chip alone does not skip level 10
        self.assertFalse(self.reach(level_event(25)))

    def test_level_check_uses_the_chain(self):
        level_10 = next(loc["name"] for loc in LOCATIONS if loc["category"] == "achievement" and loc["level"] == 10 and loc["dlc"] == "base")
        self.assertFalse(self.reach(level_10))
        self.collect_by_name(KELLOGG_KEY)
        self.assertTrue(self.reach(level_10))


class TestGlitchedLogic(LogicTestBase):
    def test_glitch_item_name(self):
        self.assertEqual(self.world.glitches_item_name, GLITCH_ITEM)
        item = self.world.create_item(GLITCH_ITEM)
        self.assertIsNone(item.code)
        self.assertTrue(item.advancement)
        self.assertNotIn(GLITCH_ITEM, {i.name for i in self.multiworld.itempool})

    def test_glitch_skips_region_levels_only(self):
        self.collect_glitch()
        self.assertTrue(self.reach(first_in("Boston")))
        self.assertTrue(self.reach(first_in("The Glowing Sea")))
        self.assertFalse(self.reach(level_event(10)))  # the events themselves are not glitched
        self.assertFalse(self.reach("Getting a Clue"))  # story gates still need their items
        perk = next(loc["name"] for loc in LOCATIONS if loc["category"] == "perk_rank" and loc["level"] >= 10 and loc["dlc"] == "base")
        self.assertFalse(self.reach(perk))  # a perk slot cannot be taken below its level
        level_10 = next(loc["name"] for loc in LOCATIONS if loc["category"] == "achievement" and loc["level"] == 10 and loc["dlc"] == "base")
        self.assertFalse(self.reach(level_10))


class TestStoryGates(LogicTestBase):
    def test_getting_a_clue_needs_the_key(self):
        self.collect_all_but([KELLOGG_KEY, LOCKSMITH])
        self.assertFalse(self.reach("Getting a Clue"))
        self.assertFalse(self.reach("Reunions"))
        self.collect_by_name(KELLOGG_KEY)
        self.assertTrue(self.reach("Getting a Clue"))
        self.assertTrue(self.reach("Reunions"))

    def test_molecular_level_needs_the_chip(self):
        self.collect_all_but(CHIP)
        self.assertFalse(self.reach("The Molecular Level"))
        self.assertFalse(self.reach("Institutionalized"))  # after: chains through
        self.collect_by_name(CHIP)
        self.assertTrue(self.reach("The Molecular Level"))
        self.assertTrue(self.reach("Institutionalized"))

    def test_glowing_sea_has_no_level(self):
        self.collect_all_but([])
        self.assertTrue(self.reach("The Glowing Sea"))
        glowing = self.multiworld.get_location("The Glowing Sea", self.player)
        self.assertEqual(glowing.parent_region.name, "The Glowing Sea")

    def test_regions_are_places(self):
        self.assertEqual(self.multiworld.get_location("Getting a Clue", self.player).parent_region.name, "Diamond City")
        self.assertEqual(self.multiworld.get_location("Reunions", self.player).parent_region.name, "Western Commonwealth")
        names = {r.name for r in self.multiworld.get_regions(self.player)}
        self.assertIn("The Institute", names)
        self.assertNotIn("After Kellogg", names)


class TestNewStoryItems(LogicTestBase):
    GATES = (("Green Paint", "Painting the Town"), ("Silver Shroud Costume", "The Silver Shroud"),
             ("FLL3 Turbopump Bearings", "Last Voyage of the U.S.S. Constitution"))

    def test_item_gates(self):
        self.collect_all_but([item for item, _ in self.GATES])
        for _, quest in self.GATES:
            self.assertFalse(self.reach(quest), quest)
        for item, quest in self.GATES:
            self.collect_by_name(item)
            self.assertTrue(self.reach(quest), quest)

    def test_pickups_do_not_need_their_own_item(self):
        self.collect_all_but(["Beryllium Agitator", "Silver Shroud Costume"])
        self.assertTrue(self.reach("Beryllium Agitator"))
        self.assertTrue(self.reach("Silver Shroud Costume"))

    def test_relay_pickups_open_early(self):
        self.collect_by_name(KELLOGG_KEY)
        self.assertTrue(self.reach("Molecular Relay Component: Sensor Module"))  # rare junk: anywhere, level 1


class TestStoryItemsOff(LogicTestBase):
    options = {"story_items": False}

    def test_vanilla_key_opens_level_10(self):
        # No key in the pool: the game hands it out, so the anchor holds from the start.
        self.assertNotIn(KELLOGG_KEY, {i.name for i in self.multiworld.itempool})
        self.assertTrue(self.reach(level_event(10)))
        self.assertTrue(self.reach(level_event(25)))


class TestCompanionLogicSoft(LogicTestBase):
    def test_check_needs_item_or_glitch(self):
        piper = "Companion: Piper"
        self.collect_by_name(KELLOGG_KEY)  # Diamond City's level
        self.assertFalse(self.reach(piper))
        self.collect_glitch()
        self.assertTrue(self.reach(piper))  # soft: she can join the normal way

    def test_companion_quest_ungated(self):
        self.collect_all_but(["Companion: Cait"])
        self.assertTrue(self.reach("Benign Intervention"))


class TestCompanionLogicHard(LogicTestBase):
    options = {"companion_mode": "hard"}

    def test_check_needs_item(self):
        piper = "Companion: Piper"
        self.collect_by_name(KELLOGG_KEY)
        self.collect_glitch()
        self.assertFalse(self.reach(piper))  # hard: no other way to keep her
        self.collect_by_name(piper)
        self.assertTrue(self.reach(piper))

    def test_companion_quest_needs_item(self):
        self.collect_all_but(["Companion: Cait"])
        self.assertFalse(self.reach("Benign Intervention"))
        self.collect_by_name("Companion: Cait")
        self.assertTrue(self.reach("Benign Intervention"))

    def test_lovable_needs_any_companion(self):
        lovable = next(loc["name"] for loc in LOCATIONS if loc["key"] == "ach.lovable")
        self.collect_all_but([i for i in self.world.item_name_to_id if i.startswith("Companion: ")])
        self.assertFalse(self.reach(lovable))
        self.collect_by_name("Companion: Dogmeat")
        self.assertTrue(self.reach(lovable))


class TestFactionChains(LogicTestBase):
    options = {"base_game_faction": "brotherhood"}

    def test_in_sheeps_clothing_needs_a_nuclear_option_start(self):
        self.collect_all_but(["Beryllium Agitator"])
        self.assertTrue(self.reach("In Sheep's Clothing"))  # Minutemen's Nuclear Option can start without it
        self.assertFalse(self.reach("Spoils of War"))
        self.assertFalse(self.reach("A New Dawn"))
        self.collect_by_name("Beryllium Agitator")
        self.assertTrue(self.reach("A New Dawn"))


class TestWikiLocationGates(LogicTestBase):
    """Location gates from the wiki (tools/wiki_logic.py): places a quest or a key opens."""

    def test_fort_hagen_interior_needs_kelloggs_key(self):
        self.collect_all_but([KELLOGG_KEY, LOCKSMITH])
        self.assertTrue(self.reach("Fort Hagen Discovered"))  # the outside is open
        self.assertFalse(self.reach("Fort Hagen Cleared"))     # the doors in are locked (ESP, phase 6h)
        self.collect_by_name(KELLOGG_KEY)
        self.assertTrue(self.reach("Fort Hagen Cleared"))

    def test_institute_needs_the_relay(self):
        self.collect_all_but([RELAY_COMPONENTS[0]])
        self.assertFalse(self.reach("The Institute Discovered"))
        self.collect_by_name(RELAY_COMPONENTS[0])
        self.assertTrue(self.reach("The Institute Discovered"))

    def test_via_is_faction_aware(self):
        from ..rules import Logic, never
        minutemen = Logic(self.player, set(), False, [], "minutemen")
        brotherhood = Logic(self.player, set(), False, [], "brotherhood")
        self.assertIs(minutemen.token("via:mq.spoils_of_war"), never)       # Brotherhood-only quest
        self.assertIsNot(brotherhood.token("via:mq.spoils_of_war"), never)  # its normal rule
        self.assertIsNot(minutemen.token("via:mq.mass_fusion"), never)      # Minutemen can do it (other_factions)
        self.assertIsNot(minutemen.token("after:mq.spoils_of_war"), never)  # after: stays faction-blind


class TestWikiGatesPerFaction(LogicTestBase):
    """Each faction keeps a way in to the per-faction gates (via: alternatives), with everything collected."""
    gated = ["Boston Airport Workshop", "Mass Fusion Executive Suite Discovered", "Mass Fusion Building Cleared",
             "Bunker Hill Workshop"]

    def test_every_faction_reaches_them(self):
        for faction in ("brotherhood", "institute", "railroad", "minutemen"):
            with self.subTest(faction=faction):
                self.world_setup()  # a fresh multiworld per faction
                self.options = {"base_game_faction": faction}
                self.world_setup()
                self.collect_all_but([])
                for name in self.gated:
                    self.assertTrue(self.reach(name), f"{name} unreachable for {faction}")

    def test_waypoint_echo_is_brotherhood_only(self):
        self.options = {"base_game_faction": "minutemen"}
        self.world_setup()
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertNotIn("Waypoint Echo Discovered", names)
        self.options = {"base_game_faction": "brotherhood"}
        self.world_setup()
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertIn("Waypoint Echo Discovered", names)


class TestPerkGates(LogicTestBase):
    """perk:<Perk>:<rank> gates (locks, terminals, Pickpocket) from the wiki."""

    def test_master_lock_needs_three_locksmith(self):
        self.collect_all_but([LOCKSMITH])
        self.assertFalse(self.reach("Cryolator"))  # Vault 111 display case, Master lock
        self.collect(self.get_items_by_name(LOCKSMITH)[:2])
        self.assertFalse(self.reach("Cryolator"))
        self.collect(self.get_items_by_name(LOCKSMITH)[2:3])
        self.assertTrue(self.reach("Cryolator"))

    def test_advanced_lock_or_terminal(self):
        self.collect_all_but([LOCKSMITH, "Progressive Hacker"])
        self.assertFalse(self.reach("Grognak's Axe"))
        self.collect(self.get_items_by_name("Progressive Hacker")[:1])  # the Advanced terminal opens the case too
        self.assertTrue(self.reach("Grognak's Axe"))

    def test_pickpocket_rank_two(self):
        name = next(loc["name"] for loc in LOCATIONS if loc["key"] == "ach.pranksters_return")
        self.collect_all_but(["Progressive Pickpocket"])
        self.collect(self.get_items_by_name("Progressive Pickpocket")[:1])
        self.assertFalse(self.reach(name))
        self.collect(self.get_items_by_name("Progressive Pickpocket")[1:2])
        self.assertTrue(self.reach(name))

    def test_perk_items_gated_on_are_progression(self):
        from BaseClasses import ItemClassification
        for perk in ("Locksmith", "Hacker", "Local Leader", "Pickpocket"):
            item = self.world.create_item(f"Progressive {perk}")
            self.assertTrue(item.classification & ItemClassification.progression, perk)


class TestPerkGatesWithoutPerkItems(LogicTestBase):
    options = {"progressive_perks": False}

    def test_lock_gate_is_open(self):
        self.collect_all_but([])  # no Locksmith items exist: the player takes the perk the normal way
        self.assertTrue(self.reach("Cryolator"))


class TestOtherFactionWeaponStaysReachable(LogicTestBase):
    """An excluded other-faction row with via: gates is still reachable (via: acts like after: there)."""
    options = {"base_game_faction": "brotherhood", "other_faction_quests": True}

    def test_final_judgment(self):
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertIn("Final Judgment", names)  # Institute/Railroad/Minutemen weapon, excluded here
        self.collect_all_but([])
        self.assertTrue(self.reach("Final Judgment"))


class TestWikiQuestOrder(LogicTestBase):
    options = {"base_game_faction": "institute"}

    def test_plugging_a_leak_after_mankind_redefined(self):
        from ..rules import BY_KEY
        self.assertEqual(BY_KEY["sq.plugging_a_leak"]["requires"], ["after:mq.mankind_redefined"])
        self.assertIn("after:sq.emogene_takes_a_lover", BY_KEY["sq.the_secret_of_cabot_house"]["requires"])


class TestNoAgitatorForMinutemen(LogicTestBase):
    """Only Mass Fusion and Spoils of War give the Beryllium Agitator, and the Minutemen ending has neither."""
    options = {"base_game_faction": "minutemen", "other_faction_quests": True}

    def test_neither_item_nor_location(self):
        self.assertNotIn("Beryllium Agitator", {i.name for i in self.multiworld.itempool})
        self.assertNotIn("Beryllium Agitator", {loc.name for loc in self.multiworld.get_locations(self.player)})


class TestAgitatorForInstitute(LogicTestBase):
    options = {"base_game_faction": "institute"}

    def test_both(self):
        self.assertIn("Beryllium Agitator", {i.name for i in self.multiworld.itempool})
        self.assertIn("Beryllium Agitator", {loc.name for loc in self.multiworld.get_locations(self.player)})
