"""Load the hand-written data rows. Shared by gen_tables.py and assign_ids.py.

Each JSON file is {"category": ..., "rows": [...]}. The file's category is copied onto every
row that has none, so a list does not repeat it per row.
"""

from __future__ import annotations

import json
from pathlib import Path

# Folders under data/ that hold location rows. Add a folder here when a new kind of list appears.
LOCATION_FOLDERS = ("quests", "collectibles", "achievements", "locations", "radiant", "perks", "companions", "weapons")
ITEM_FOLDERS = ("items",)


def _rows(root: Path, folders: tuple[str, ...]) -> list[dict]:
    out = []
    for folder in folders:
        for path in sorted((root / "data" / folder).glob("*.json")):
            doc = json.loads(path.read_text(encoding="utf-8"))
            category = doc.get("category")
            for row in doc["rows"]:
                # {**a, **b} merges two dicts; keys in b win, like GDScript's merge(..., true).
                out.append({"category": category, **row} if category and "category" not in row else row)
    return out


def location_rows(root: Path) -> list[dict]:
    return [r for r in _rows(root, LOCATION_FOLDERS) if r.get("kind") == "location"]


def item_rows(root: Path) -> list[dict]:
    return _rows(root, ITEM_FOLDERS)


def perk_rank_rows(root: Path) -> list[dict]:
    """data/perks/*.json: one location row per perk-chart slot (rank). game is the placeholder perk on the
    chart, real the hidden real rank; "perk" is the key of the Progressive item in data/items/perks.json."""
    return _rows(root, ("perks",))


def counter_sources(root: Path) -> list[dict]:
    """data/counter_sources/*.json: {"sources": [{"counter": key, "quests": [{"edid", "form", "stages"}]}]}.
    A counter counts completions of its quests; counter_reached rows fire when it reaches their count."""
    out = []
    for path in sorted((root / "data" / "counter_sources").glob("*.json")):
        out += json.loads(path.read_text(encoding="utf-8"))["sources"]
    return out


def spawn_pools(root: Path) -> list[dict]:
    """data/spawn_pools/*.json: {"pools": [{"pool": name, "keyword"?: {"edid", "form"}, "spawns": [{"edid", "form", "min_level"?}]}]}.
    A spawn_token item names one pool (handler.pool); each use picks one source, and only NPCs with the keyword spawn."""
    out = []
    for path in sorted((root / "data" / "spawn_pools").glob("*.json")):
        out += json.loads(path.read_text(encoding="utf-8"))["pools"]
    return out
