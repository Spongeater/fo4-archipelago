from BaseClasses import Location

from .data.generated import LOCATIONS

GAME = "Fallout 4"

# Every location the game can ever have, so the data package never changes with options.
LOCATION_NAME_TO_ID = {loc["name"]: loc["id"] for loc in LOCATIONS}


class Fallout4Location(Location):
    game = GAME


ALWAYS_ON = {"main_quest"}  # categories with no option; every other category has a Toggle


def faction_allows(loc: dict, faction: str, other_faction_quests: bool) -> bool:
    """exclusive_to: the factions whose playthrough always has this quest (empty: every playthrough).
    other_factions: further factions that can also complete it; included only with other_faction_quests on.
    Quests no other faction can complete are never in the world."""
    if not loc["exclusive_to"] or faction in loc["exclusive_to"]:
        return True
    return other_faction_quests and faction in loc["other_factions"]


def locations_for(faction: str, categories: set[str] = ALWAYS_ON, limits: dict[str, int] | None = None,
                  other_faction_quests: bool = False) -> list[dict]:
    """Locations in the enabled categories that the chosen faction can complete (see faction_allows).
    limits caps counted categories: category -> highest tier kept."""
    limits = limits or {}
    return [loc for loc in LOCATIONS
            if loc["category"] in categories and faction_allows(loc, faction, other_faction_quests)
            and loc["tier"] <= limits.get(loc["category"], loc["tier"])]


def goal_locations(faction: str) -> list[dict]:
    """The quest(s) that end the base game for this faction."""
    return [loc for loc in LOCATIONS if faction in loc["goal_for"]]
