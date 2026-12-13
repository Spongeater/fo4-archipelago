from collections.abc import Mapping
from typing import Any

from BaseClasses import ItemClassification, Region
from Options import OptionError
from worlds.AutoWorld import World

from . import items, locations, rules
from . import options as fo4_options  # renamed: World already has an attribute called options
from .data.generated import DATA_HASH, LOCATIONS
from .web_world import Fallout4WebWorld

REGION = "Commonwealth"  # the origin; every other place connects to it with no rule (gates live on locations)
GOAL_EVENTS = {"Base Game": "Base Game Ending"}  # goal -> event location name; DLC goals added later


class Fallout4World(World):
    """Fallout 4: survive the Commonwealth, find your son, choose a faction."""

    game = locations.GAME
    web = Fallout4WebWorld()
    options_dataclass = fo4_options.Fallout4Options
    options: fo4_options.Fallout4Options  # a colon, not "=": this is a type hint
    location_name_to_id = locations.LOCATION_NAME_TO_ID
    item_name_to_id = items.ITEM_NAME_TO_ID
    origin_region_name = REGION
    # Universal Tracker: it collects this item to find checks that are possible but out of logic ("glitched").
    glitches_item_name = rules.GLITCH_ITEM

    def generate_early(self) -> None:
        fo4_options.validate(self.options, self.player_name)

    @property
    def faction(self) -> str:
        return self.options.base_game_faction.current_key  # e.g. "brotherhood"

    def active_locations(self) -> list[dict]:
        categories = fo4_options.enabled_categories(self.options, locations.ALWAYS_ON)
        return locations.locations_for(self.faction, categories, fo4_options.category_limits(self.options),
                                       bool(self.options.other_faction_quests.value))

    def create_regions(self) -> None:
        # Regions are places (hints and trackers show them). They hold no rules; see rules.py.
        origin = Region(REGION, self.player, self.multiworld)
        self.multiworld.regions.append(origin)
        regions = {REGION: origin}
        for loc in self.active_locations():
            if loc["region"] not in regions:
                regions[loc["region"]] = Region(loc["region"], self.player, self.multiworld)
                self.multiworld.regions.append(regions[loc["region"]])
                origin.connect(regions[loc["region"]])
            regions[loc["region"]].add_locations({loc["name"]: loc["id"]}, locations.Fallout4Location)
        region = origin
        # "Reached Level N" events: logic-only locations holding a locked logic-only item of the same name.
        for level in self.event_levels():
            region.add_event(rules.level_event(level), rules.level_event(level),
                             location_type=locations.Fallout4Location, item_type=items.Fallout4Item)
        for goal in self.options.goals.value:
            # An event: no AP ID, holds a locked item that marks the goal as reached.
            region.add_event(GOAL_EVENTS[goal], f"{goal} Complete",
                             location_type=locations.Fallout4Location, item_type=items.Fallout4Item)

    def create_items(self) -> None:
        # Every location gets one item. First the items linked to active locations (collectibles), then
        # trap_percentage of the slots that are left are traps and the rest filler.
        active = self.active_locations()
        names = [items.LINKED[loc["key"]] for loc in active if loc["key"] in items.LINKED]
        names += items.UNLOCKS
        if self.options.unique_weapons.value:
            names += items.UNIQUE_WEAPONS
        if self.options.progressive_perks.value:
            packs = {"base"}  # DLC packs join when their content arrives (phase 9)
            for name, copies in items.PROGRESSIVE_PERKS.items():
                names += [name] * sum(n for pack, n in copies.items() if pack in packs)
        free = len(active) - len(names)
        if free < 0:
            raise OptionError(f"{self.player_name}: {len(names)} required items but only {len(active)} locations; "
                              "turn on more location types or turn off Progressive Perks")
        traps = round(free * self.options.trap_percentage.value / 100) if items.TRAPS else 0
        names += [items.pick(self.random, items.TRAPS) for _ in range(traps)]
        names += [self.get_filler_item_name() for _ in range(free - traps)]
        self.multiworld.itempool += [self.create_item(name) for name in names]

    def create_item(self, name: str) -> items.Fallout4Item:
        if name == rules.GLITCH_ITEM:  # only Universal Tracker asks for it; an event item with no ID
            return items.Fallout4Item(name, ItemClassification.progression, None, self.player)
        item = items.create(self.player, name)
        # A companion's check waits for their item (rules.py, recruit:), so companion items are progression.
        if name in items.COMPANIONS:
            item.classification = ItemClassification.progression
        return item

    def get_filler_item_name(self) -> str:
        return items.pick(self.random, items.FILLER)

    def event_levels(self) -> list[int]:
        # Every base-game row counts, not only active ones: an after: gate can name a row that is not a location.
        return rules.event_levels(loc["level"] for loc in LOCATIONS if loc["dlc"] == "base")

    def set_rules(self) -> None:
        hard = self.options.companion_mode.value == fo4_options.CompanionMode.option_hard
        logic = rules.Logic(self.player, {item.name for item in self.multiworld.itempool if item.player == self.player},
                            hard, self.event_levels(), self.faction)
        for loc in self.active_locations():
            self.multiworld.get_location(loc["name"], self.player).access_rule = logic.full(loc["key"])
        for level in self.event_levels():
            self.multiworld.get_location(rules.level_event(level), self.player).access_rule = logic.level_event_rule(level)
        goal_rules = [logic.full(loc["key"]) for loc in locations.goal_locations(self.faction)]
        for goal in self.options.goals.value:
            if goal in GOAL_EVENTS:
                self.multiworld.get_location(GOAL_EVENTS[goal], self.player).access_rule = \
                    lambda state: all(rule(state) for rule in goal_rules)
        needed = [f"{goal} Complete" for goal in self.options.goals.value]
        self.multiworld.completion_condition[self.player] = lambda state: state.has_all(needed, self.player)

    def fill_slot_data(self) -> Mapping[str, Any]:
        # The DLL reads this. goal_keys: every listed check must fire before it reports the goal.
        goal_keys = [loc["key"] for loc in locations.goal_locations(self.faction)]
        return {
            "data_hash": DATA_HASH,
            "goals": sorted(self.options.goals.value),
            "base_game_faction": self.faction,
            "goal_keys": goal_keys,
            "disguise_trap_names": bool(self.options.disguise_trap_names.value),
            "companion_mode": self.options.companion_mode.current_key,  # "soft" or "hard"
            "death_link": bool(self.options.death_link.value),
            "death_link_amnesty": self.options.death_link_amnesty.value,  # send every Nth death
        }
