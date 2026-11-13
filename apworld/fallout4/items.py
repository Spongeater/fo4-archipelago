from BaseClasses import Item, ItemClassification

from .data.generated import ITEMS
from .locations import GAME

ITEM_NAME_TO_ID = {it["name"]: it["id"] for it in ITEMS}
CLASSIFICATION = {it["name"]: ItemClassification[it["classification"]] for it in ITEMS}
FILLER_NAME = "Caps"


class Fallout4Item(Item):
    game = GAME


def create(player: int, name: str) -> Fallout4Item:
    return Fallout4Item(name, CLASSIFICATION[name], ITEM_NAME_TO_ID[name], player)
