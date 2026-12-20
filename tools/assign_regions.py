"""Put every location in a region of data/regions/regions.tsv, from where it is in the game.

Usage (from the repo root):
    python tools/assign_regions.py           # report only: data/reports/region_review.md + region_map.json
    python tools/assign_regions.py --write   # also write logic.region into the location rows

Inputs:
    data/regions/regions.tsv     region names and levels (hand-made)
    data/regions/anchors.tsv     how places map to regions (exact locations/worldspaces, marker anchors)
    data/regions/overrides.tsv   optional: location key -> region, for anything the rules get wrong
    data/logic/quest_logic.tsv   quests (hand-reviewed): key -> place and requirements; wins over everything else
    data/dump/FO4AP_placement.tsv  from tools/xedit/FO4AP_ExportPlacement.pas (cells, markers, doors, placed refs)
    data/dump/FO4AP_objects.tsv    location records and their parents

A location's place: its placed references (map markers, workshops, collectibles, unique weapons, NPCs), or for a
location record (cleared checks) its cells. Interiors are followed through their doors to the outside. Then:
an exact rule (the most specific location record, or the worldspace) wins; otherwise the nearest marker anchor in
the Commonwealth decides. Locations without a place (kill counts, perks, ...) go to DEFAULT_REGION.
--write also copies each quest's requirements from the quest table into logic.requires.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import datafiles  # tools/datafiles.py

ROOT = Path(__file__).resolve().parent.parent
PLACEMENT = Path("data/dump/FO4AP_placement.tsv")
OBJECTS = Path("data/dump/FO4AP_objects.tsv")
REPORT = Path("data/reports/region_review.md")
MAP_DATA = Path("data/reports/region_map.json")
CELL_SIZE = 4096  # units per exterior cell
QUEST_TABLE = Path("data/logic/quest_logic.tsv")
DEFAULT_REGION = "Commonwealth"  # level 1: anything with no place in the world
PREWAR_REGION = "The Year 2077"  # the intro's worldspace; unreachable once Out of Time starts
BASE_PLUGINS = {"fallout4.esm"}  # DLC places wait for phase 9
PLACE_FREE_RULES = {"quest_completed", "quest_stage", "quest_stage_done", "perk_owned", "kill_count", "level_reached",
                    "stat_threshold", "counter_reached", "script_flag"}  # no single place in the world


def read_tsv(path: Path) -> list[dict]:
    lines = [l for l in path.read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def read_dump(path: Path) -> list[dict]:
    raw = path.read_bytes().decode("utf-8-sig", errors="replace")
    return list(csv.DictReader(io.StringIO(raw, newline=""), delimiter="\t", quoting=csv.QUOTE_NONE))


class World:
    """The placement export, indexed."""

    def __init__(self, root: Path):
        rows = read_dump(root / PLACEMENT)
        self.cells = {}                  # (plugin, id) -> row
        self.doors_in_cell = defaultdict(list)  # cell key -> door rows
        self.doors = {}                  # (plugin, id) -> door row
        self.markers = {}                # name -> (x, y) of the Commonwealth marker
        self.placed = defaultdict(list)  # location key -> placed rows
        self.cells_of_location = defaultdict(list)
        for r in rows:
            k = (r["plugin"].lower(), r["local_id"].upper())
            if r["kind"] == "CELL":
                self.cells[k] = r
                if r["location"]:
                    self.cells_of_location[r["location"]].append(r)
            elif r["kind"] == "DOOR":
                self.doors[k] = r
                self.doors_in_cell[(r["cell_plugin"].lower(), r["cell_id"].upper())].append(r)
            elif r["kind"] == "MARKER" and r["worldspace"] == "Commonwealth" and r["name"]:
                self.markers.setdefault(r["name"], (float(r["pos_x"]), float(r["pos_y"])))
            elif r["kind"] == "PLACED":
                self.placed[r["extra"]].append(r)
        self.parent = {}
        for o in read_dump(root / OBJECTS):
            if o["signature"] == "LCTN":
                m = re.search(r"Parent=(\S+)", o["data"])
                self.parent[o["edid"]] = m.group(1) if m else ""

    def lineage(self, location: str) -> list[str]:
        out, seen = [], set()
        while location and location not in seen:
            out.append(location)
            seen.add(location)
            location = self.parent.get(location, "")
        return out

    def outside(self, cell_key, depth=0, seen=None):
        """An exterior (worldspace, x, y) reached from an interior cell through its doors, or None."""
        seen = seen or set()
        if depth > 6 or cell_key in seen:
            return None
        seen.add(cell_key)
        for door in self.doors_in_cell.get(cell_key, []):
            dest = door["extra"].split(":")
            if len(dest) != 2:
                continue
            target = self.doors.get((dest[0].lower(), dest[1].upper()))
            if not target:
                continue
            if target["interior"] == "0":
                return target["worldspace"], float(target["pos_x"] or 0), float(target["pos_y"] or 0)
            found = self.outside((target["cell_plugin"].lower(), target["cell_id"].upper()), depth + 1, seen)
            if found:
                return found
        return None


class Rules:
    def __init__(self, root: Path, world: World):
        self.levels = {r["region"]: r["level"] for r in read_tsv(root / "data/regions/regions.tsv")}
        self.by_location, self.by_worldspace, self.anchors = {}, {}, []
        for a in read_tsv(root / "data/regions/anchors.tsv"):
            if a["region"] not in self.levels:
                raise SystemExit(f"anchors.tsv: region {a['region']!r} is not in regions.tsv")
            if a["kind"] == "location":
                self.by_location[a["value"]] = a["region"]
            elif a["kind"] == "worldspace":
                self.by_worldspace[a["value"]] = a["region"]
            elif a["kind"] == "marker":
                if a["value"] not in world.markers:
                    raise SystemExit(f"anchors.tsv: no Commonwealth map marker named {a['value']!r}")
                self.anchors.append((a["region"], a["value"], world.markers[a["value"]]))
        overrides = root / "data/regions/overrides.tsv"
        self.overrides = {r["key"]: r["region"] for r in read_tsv(overrides)} if overrides.exists() else {}
        # The quest table decides a quest's place; same syntax as overrides (region or @marker).
        self.quests = {r["key"]: r for r in read_tsv(root / QUEST_TABLE)}
        self.overrides.update({k: r["place"] for k, r in self.quests.items()})
        for key, target in self.overrides.items():
            if target.startswith("@") and target[1:] not in world.markers:
                raise SystemExit(f"overrides.tsv: {key}: no Commonwealth map marker named {target[1:]!r}")
            if not target.startswith("@") and target not in self.levels:
                raise SystemExit(f"overrides.tsv: {key}: region {target!r} is not in regions.tsv")

    def exact(self, world: World, location: str, worldspace: str):
        for loc in world.lineage(location):  # most specific first
            if loc in self.by_location:
                return self.by_location[loc], f"location {loc}"
        if worldspace in self.by_worldspace:
            return self.by_worldspace[worldspace], f"worldspace {worldspace}"
        return None

    def nearest(self, x: float, y: float):
        region, name, _ = min(self.anchors, key=lambda a: math.dist((x, y), a[2]))
        return region, f"nearest anchor {name}"


def place_of(world: World, ref: dict):
    """(worldspace, x, y, location) of a placed reference, following interiors outside."""
    location = ref["location"]
    if ref["interior"] == "0":
        return ref["worldspace"], float(ref["pos_x"] or 0), float(ref["pos_y"] or 0), location
    out = world.outside((ref["cell_plugin"].lower(), ref["cell_id"].upper()))
    if out:
        return out[0], out[1], out[2], location
    return None, None, None, location


def place_of_location(world: World, edid: str):
    """For a location record: its exterior cells' centre, else an interior cell's way outside."""
    cells = [c for loc in [edid] + [l for l, p in world.parent.items() if p == edid] for c in world.cells_of_location.get(loc, [])]
    ext = [c for c in cells if c["interior"] == "0" and c["grid_x"] not in ("", None)]
    if ext:
        xs = [(int(c["grid_x"]) + 0.5) * CELL_SIZE for c in ext]
        ys = [(int(c["grid_y"]) + 0.5) * CELL_SIZE for c in ext]
        return ext[0]["worldspace"], sum(xs) / len(xs), sum(ys) / len(ys), edid
    for c in cells:
        out = world.outside((c["plugin"].lower(), c["local_id"].upper()))
        if out:
            return out[0], out[1], out[2], edid
    return None, None, None, edid


def assign(root: Path):
    world = World(root)
    rules = Rules(root, world)
    results, unplaced, dlc = [], [], []
    for row in datafiles.location_rows(root):
        key, rule = row["key"], row["rule"]["kind"]
        if row.get("dlc", "base") != "base":
            dlc.append(key)
            continue
        if key in rules.overrides:
            target = rules.overrides[key]
            if target.startswith("@"):  # placed at a map marker; the anchors decide the region
                x, y = world.markers[target[1:]]
                region, how = rules.nearest(x, y)
                results.append({"key": key, "name": row["name"], "region": region, "how": f"override at {target[1:]}, {how}",
                                "x": x, "y": y, "ws": "Commonwealth"})
            else:
                results.append({"key": key, "name": row["name"], "region": target, "how": "override"})
            continue
        if rule == "location_cleared":
            places = [place_of_location(world, row["game"].get("edid", ""))]
        else:
            places = [place_of(world, r) for r in world.placed.get(key, []) if r["plugin"].lower() in BASE_PLUGINS]
        found = []
        for ws, x, y, location in places:
            hit = rules.exact(world, location, ws or "")
            if hit:
                found.append((hit[0], hit[1], x, y, ws or ""))
            elif ws == "Commonwealth" and x is not None:
                region, how = rules.nearest(x, y)
                found.append((region, how, x, y, ws))
        if not found:
            results.append({"key": key, "name": row["name"], "region": DEFAULT_REGION, "how": "no place", "unplaced": True})
            reason = "no place in the world (quest, perk, kill count, ...)" if rule in PLACE_FREE_RULES else "place not found"
            unplaced.append({"key": key, "name": row["name"], "rule": rule, "reason": reason})
            continue
        # Copies in the pre-war intro cannot be reached afterwards: ignore them when there is another copy.
        later = [f for f in found if f[0] != PREWAR_REGION]
        found = later or found
        regions = Counter(f[0] for f in found)
        region = regions.most_common(1)[0][0]
        first = next(f for f in found if f[0] == region)
        results.append({"key": key, "name": row["name"], "region": region, "how": first[1],
                        "x": first[2], "y": first[3], "ws": first[4], "other_regions": sorted(set(regions) - {region})})
    return world, rules, results, unplaced, dlc


def write_report(root, rules, results, unplaced, dlc):
    by_region = Counter(r["region"] for r in results if not r.get("unplaced"))
    lines = ["# Region review", "", f"{len(results) - len(unplaced)} placed, {len(unplaced)} without a place, {len(dlc)} DLC (phase 9).", "",
             "## Locations per region", "", "| Region | Level | Locations |", "| --- | --- | --- |"]
    lines += [f"| {reg} | {rules.levels.get(reg, '')} | {by_region.get(reg, 0)} |" for reg in rules.levels]
    split = [r for r in results if r.get("other_regions")]
    lines += ["", "## Copies in more than one region", "",
              "A collectible or weapon with copies in several regions; the region of most copies was taken.", ""]
    lines += [f"- {r['name']} ({r['key']}): {r['region']}; also {', '.join(r['other_regions'])}" for r in split] or ["- none"]
    lines += ["", "## Without a place", "", "| Key | Name | Rule | Reason |", "| --- | --- | --- | --- |"]
    lines += [f"| {u['key']} | {u['name']} | {u['rule']} | {u['reason']} |" for u in unplaced]
    (root / REPORT).parent.mkdir(parents=True, exist_ok=True)
    (root / REPORT).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def write_map(root, world, rules, results):
    data = {"regions": [{"name": n, "level": l} for n, l in rules.levels.items()],
            "anchors": [{"region": r, "name": n, "x": p[0], "y": p[1]} for r, n, p in rules.anchors],
            "markers": [{"name": n, "x": p[0], "y": p[1]} for n, p in world.markers.items()],
            "locations": [{k: r[k] for k in ("key", "name", "region", "how", "x", "y", "ws") if k in r}
                          for r in results if not r.get("unplaced")]}
    (root / MAP_DATA).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8", newline="\n")


def quest_requires(text: str) -> list[str]:
    """The quest table's requires cell -> logic.requires: one entry per comma-separated part ("a|b" stays one entry)."""
    return [part.strip() for part in text.split(",") if part.strip()]


def write_regions(root, results, quests):
    by_key = {r["key"]: r["region"] for r in results}
    requires = {k: quest_requires(r["requires"]) for k, r in quests.items()}
    changed = 0
    for folder in datafiles.LOCATION_FOLDERS:
        for path in sorted((root / "data" / folder).glob("*.json")):
            doc = json.loads(path.read_text(encoding="utf-8"))
            dirty = False
            for row in doc["rows"]:
                logic = row.setdefault("logic", {"region": DEFAULT_REGION, "requires": []})
                new = dict(logic)
                if row.get("key") in by_key:
                    new["region"] = by_key[row["key"]]
                if row.get("key") in requires:
                    new["requires"] = requires[row["key"]]
                if new != logic:
                    row["logic"] = new
                    dirty = True
                    changed += 1
            if dirty:
                path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return changed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true", help="write logic.region (and quest requires) into the location rows")
    ap.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = ap.parse_args()
    world, rules, results, unplaced, dlc = assign(args.root)
    write_report(args.root, rules, results, unplaced, dlc)
    write_map(args.root, world, rules, results)
    print(f"{len(results) - len(unplaced)} placed, {len(unplaced)} without a place, {len(dlc)} DLC. Report: {REPORT}")
    for reg, n in Counter(r["region"] for r in results).most_common():
        print(f"  {reg}: {n}")
    if args.write:
        print(f"updated the logic of {write_regions(args.root, results, rules.quests)} location row(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
