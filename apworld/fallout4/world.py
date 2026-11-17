from collections.abc import Mapping
from typing import Any

from BaseClasses import ItemClassification, Region
from Options import OptionError
from worlds.AutoWorld import World

from . import items, locations
from . import options as fo4_options  # renamed: World already has an attribute called options
from .data.generated import DATA_HASH
from .web_world import Fallout4WebWorld

REGION = "Commonwealth"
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
        # v0 logic is flat: one region, everything reachable (regions arrive in phase 6).
        region = Region(REGION, self.player, self.multiworld)
        self.multiworld.regions.append(region)
        region.add_locations({loc["name"]: loc["id"] for loc in self.active_locations()},
                             locations.Fallout4Location)
        for goal in self.options.goals.value:
            # An event: no AP ID, holds a locked item that marks the goal as reached.
            region.add_event(GOAL_EVENTS[goal], f"{goal} Complete",
                             location_type=locations.Fallout4Location, item_type=items.Fallout4Item)

    def create_items(self) -> None:
        # Every location gets one item. First the items linked to active locations (collectibles), then
        # trap_percentage of the slots that are left are traps and the rest filler.
        active = self.active_locations()
        names = [items.LINKED[loc["key"]] for loc in active if loc["key"] in items.LINKED]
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
        item = items.create(self.player, name)
        # Hard companion mode: a companion only stays once their item arrives, so their checks depend on it.
        if name in items.COMPANIONS and self.options.companion_mode.value == fo4_options.CompanionMode.option_hard:
            item.classification = ItemClassification.progression
        return item

    def get_filler_item_name(self) -> str:
        return items.pick(self.random, items.FILLER)

    def set_rules(self) -> None:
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
        }
