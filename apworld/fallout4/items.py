from random import Random

from BaseClasses import Item, ItemClassification

from .data.generated import ITEMS
from .locations import GAME

ITEM_NAME_TO_ID = {it["name"]: it["id"] for it in ITEMS}
CLASSIFICATION = {it["name"]: ItemClassification[it["classification"]] for it in ITEMS}

# Content pack of each item (data/packs.json). A seed only gets items of the packs it includes.
PACK = {it["name"]: it["dlc"] for it in ITEMS}
# Random picks are weighted by each row's "weight" (data/items/*.json). Rows with weight 0 are never picked.
FILLER = {it["name"]: it["weight"] for it in ITEMS if it["classification"] == "filler" and it["weight"] > 0}
TRAPS = {it["name"]: it["weight"] for it in ITEMS if it["classification"] == "trap" and it["weight"] > 0}
# Linked items (bobbleheads, perk magazines): location key -> item name. One copy goes in the pool for each
# active linked location, because picking that collectible up no longer gives its bonus in the game.
LINKED = {it["link"]: it["name"] for it in ITEMS if it["link"]}
# Progressive perk items: name -> {content pack: copies}. One copy per perk rank of the packs in the seed.
PROGRESSIVE_PERKS = {it["name"]: it["copies"] for it in ITEMS if it["category"] == "progressive_perk"}
COMPANIONS = {it["name"] for it in ITEMS if it["category"] == "companion"}
# Unique weapons: one of each in the pool when Unique Weapons is on, whether or not they are also checks.
UNIQUE_WEAPONS = [it["name"] for it in ITEMS if it["category"] == "unique_weapon"]
# Unlocks (Best Friends): one of each, always in the pool.
UNLOCKS = [it["name"] for it in ITEMS if it["category"] == "unlock"]


class Fallout4Item(Item):
    game = GAME


def create(player: int, name: str) -> Fallout4Item:
    return Fallout4Item(name, CLASSIFICATION[name], ITEM_NAME_TO_ID[name], player)


def in_packs(names, packs: frozenset[str]):
    """The names (a list, or a {name: weight} dict) whose item belongs to one of the packs, same type back."""
    if isinstance(names, dict):
        return {name: w for name, w in names.items() if PACK[name] in packs}
    return [name for name in names if PACK[name] in packs]


def pick(random: Random, weighted: dict[str, int]) -> str:
    # random.choices draws with the given weights, like GDScript's RandomNumberGenerator.rand_weighted.
    return random.choices(list(weighted), weights=list(weighted.values()))[0]
