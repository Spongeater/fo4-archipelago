from BaseClasses import Location

from .data.generated import LOCATIONS

GAME = "Fallout 4"

# Every location the game can ever have, so the data package never changes with options.
LOCATION_NAME_TO_ID = {loc["name"]: loc["id"] for loc in LOCATIONS}


class Fallout4Location(Location):
    game = GAME


ALWAYS_ON = {"main_quest"}  # categories with no option; every other category has a Toggle


def locations_for(faction: str, categories: set[str] = ALWAYS_ON) -> list[dict]:
    """Locations in the enabled categories: shared ones plus those exclusive to the chosen faction
    (exclusive quests toggle: off)."""
    return [loc for loc in LOCATIONS
            if loc["category"] in categories and (not loc["exclusive_to"] or faction in loc["exclusive_to"])]


def goal_locations(faction: str) -> list[dict]:
    """The quest(s) that end the base game for this faction."""
    return [loc for loc in LOCATIONS if faction in loc["goal_for"]]
