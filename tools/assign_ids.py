"""Assign Archipelago IDs to new location and item keys in data/ids.json.

Usage (from the repo root):
    python tools/assign_ids.py          # add IDs for keys that have none yet
    python tools/assign_ids.py --check  # exit 1 if any key is missing an ID

The registry is append-only: an ID, once given, never changes and is never reused.
Keys that leave the data keep their ID (they are reported, not deleted). To retire one,
move it by hand from "locations"/"items" into "retired"; its number stays taken.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = Path("data/ids.json")
BLOCK_SIZE = 100_000

# Content pack -> first ID of its block. Append new packs; never move a block.
BLOCKS = {
    "base": 0,
    "automatron": 100_000,
    "wasteland_workshop": 200_000,
    "far_harbor": 300_000,
    "contraptions_workshop": 400_000,
    "vault_tec_workshop": 500_000,
    "nuka_world": 600_000,
    "creation_club": 700_000,
}
SECTIONS = {"location": "locations", "item": "items"}


def load_rows(root: Path) -> list[dict]:
    rows = []
    for folder in ("quests", "items"):
        for path in sorted((root / "data" / folder).glob("*.json")):
            rows += json.loads(path.read_text(encoding="utf-8"))["rows"]
    return rows


def load_registry(root: Path) -> dict:
    path = root / REGISTRY
    if not path.exists():
        return {"locations": {}, "items": {}, "retired": {"locations": {}, "items": {}}}
    return json.loads(path.read_text(encoding="utf-8"))


def taken_ids(reg: dict, section: str) -> set[int]:
    return set(reg[section].values()) | set(reg["retired"][section].values())


def assign(reg: dict, rows: list[dict]) -> list[str]:
    """Give each row without an ID the next free ID in its pack's block. Returns the new keys."""
    added = []
    for row in rows:
        section = SECTIONS[row["kind"]]
        if row["key"] in reg[section] or row["key"] in reg["retired"][section]:
            continue
        pack = row.get("dlc", "base")
        if pack not in BLOCKS:
            raise ValueError(f"{row['key']}: unknown content pack {pack!r}")
        start = BLOCKS[pack]
        in_block = [i for i in taken_ids(reg, section) if start < i < start + BLOCK_SIZE]
        new_id = max(in_block, default=start) + 1  # ID 0 of each block is never used
        if new_id >= start + BLOCK_SIZE:
            raise ValueError(f"block {pack!r} is full")
        reg[section][row["key"]] = new_id
        added.append(row["key"])
    return added


def save_registry(root: Path, reg: dict) -> None:
    doc = {
        "_comment": "Append-only AP ID registry. Never change or reuse an ID. Edit with tools/assign_ids.py.",
        "blocks": BLOCKS,
        "locations": dict(sorted(reg["locations"].items(), key=lambda kv: kv[1])),
        "items": dict(sorted(reg["items"].items(), key=lambda kv: kv[1])),
        "retired": reg["retired"],
    }
    (root / REGISTRY).write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="fail if any key has no ID")
    ap.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = ap.parse_args()

    rows = load_rows(args.root)
    reg = load_registry(args.root)
    added = assign(reg, rows)
    if args.check:
        if added:
            print("keys without an ID: " + ", ".join(added), file=sys.stderr)
            return 1
        return 0
    if added:
        save_registry(args.root, reg)
        print(f"assigned {len(added)} IDs: " + ", ".join(f"{k}={reg[SECTIONS[r['kind']]][k]}" for r in rows for k in [r['key']] if k in added))
    data_keys = {r["key"] for r in rows}
    unused = [k for s in SECTIONS.values() for k in reg[s] if k not in data_keys]
    if unused:
        print("registered but not in data (kept): " + ", ".join(unused))
    return 0


if __name__ == "__main__":
    sys.exit(main())
