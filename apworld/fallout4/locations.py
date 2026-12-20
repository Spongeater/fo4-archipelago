from BaseClasses import Location

from .data.generated import LOCATIONS

GAME = "Fallout 4"

# Every location the game can ever have, so the data package never changes with options.
LOCATION_NAME_TO_ID = {loc["name"]: loc["id"] for loc in LOCATIONS}


class Fallout4Location(Location):
    game = GAME


ALWAYS_ON = {"main_quest"}  # categories with no option; every other category has a Toggle
BASE_ONLY = frozenset({"base"})  # content packs (data/packs.json) when no DLC is chosen
ALL_FACTIONS = "all"  # goal_for value: a goal row whatever the pack's faction option is


def faction_allows(loc: dict, faction: str, other_faction_quests: bool) -> bool:
    """exclusive_to: the factions whose playthrough always has this quest (empty: every playthrough).
    other_factions: further factions that can also complete it; included only with other_faction_quests on.
    Quests no other faction can complete are never in the world."""
    if not loc["exclusive_to"] or faction in loc["exclusive_to"]:
        return True
    return other_faction_quests and faction in loc["other_factions"]


def locations_for(faction: str, categories: set = ALWAYS_ON, limits: dict[str, int] | None = None,
                  other_faction_quests: bool = False, packs: frozenset[str] = BASE_ONLY) -> list[dict]:
    """Locations of the content packs in the seed, in the enabled categories, that the chosen faction can complete
    (see faction_allows). categories holds plain category names (on for every pack, like main_quest) and
    (pack, category) pairs (on for that pack only: each DLC has its own toggles). limits caps counted
    categories: category -> highest tier kept."""
    limits = limits or {}
    return [loc for loc in LOCATIONS
            if loc["dlc"] in packs and (loc["category"] in categories or (loc["dlc"], loc["category"]) in categories)
            and faction_allows(loc, faction, other_faction_quests)
            and loc["tier"] <= limits.get(loc["category"], loc["tier"])]


def goal_locations(pack: str, faction: str, endings: frozenset[str] | set[str] = frozenset()) -> list[dict]:
    """The quest(s) that end a content pack. faction: the value of the pack's faction option (base_game_faction
    for the base game), or "all" for a pack without one. endings: categories the goal needs as well."""
    return [loc for loc in LOCATIONS
            if loc["dlc"] == pack and (faction in loc["goal_for"] or ALL_FACTIONS in loc["goal_for"]
                                       or loc["category"] in endings)]
