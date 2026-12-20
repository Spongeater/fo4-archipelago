"""Validate the hand-curated collectible and kill lists against the FO4Edit object dump.

Usage (from the repo root):
    python tools/validate_forms.py            # check and write the review report
    python tools/validate_forms.py --write    # also fill confirmed game.form and game.name into the list files

Inputs:
    data/collectibles/*.json, data/achievements/*.json   hand-written lists (the only source of these locations)
    data/items/*.json               item rows: handler.form must be the record handler.edid names (checked only)
    data/dump/FO4AP_objects.tsv     from tools/xedit/FO4AP_ExportObjects.pas (reference only, git-ignored)
Output:
    data/reports/form_review.md

Rows whose rule points at game forms are checked; the rule kind decides the record type
(item_acquired: BOOK, MISC or KEYM, kill_count: RACE, actor_killed: NPC_, item_equipped: NOTE,
marker_discovered: REFR, a placed map marker).
Each row is matched by game.edid, and each entry in game.also by its own edid. game.also means
"any of these": copies of one collectible, or every race a kill count accepts.
Errors: no record, several records, wrong record type or plugin.
Warnings: the record's in-game name differs from game.name (the record changed since it was filled),
or the expected keyword is missing. Row names are free text (for example wiki issue titles). The report also lists records that carry
a collectible keyword but are on no list, so nothing is missed by accident. The dump never adds rows.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DUMP = Path("data/dump/FO4AP_objects.tsv")
REPORT = Path("data/reports/form_review.md")
LIST_FOLDERS = ("collectibles", "achievements", "locations", "companions", "weapons")
DLC_PLUGIN = {"base": "Fallout4.esm"}  # dlc tag -> plugin that owns its records
# Rule kind -> record types its forms must be. Rows with other rule kinds have no forms to check.
RULE_SIGNATURES = {"item_acquired": {"BOOK", "MISC", "KEYM"}, "kill_count": {"RACE"}, "actor_killed": {"NPC_"},
                   "item_equipped": {"NOTE"}, "marker_discovered": {"REFR"},
                   "workshop_owned": {"REFR"}, "location_cleared": {"LCTN"}, "perk_owned": {"PERK"},
                   "companion_active": {"NPC_"}, "item_named": {"LVLI", "WEAP"}}
# Item handler kind -> record types its form may be (data/items/*.json, matched by handler.edid).
HANDLER_SIGNATURES = {"add_form": {"MISC", "ALCH", "WEAP", "BOOK", "AMMO", "ARMO", "KEYM"},
                      "spawn_actor": {"LVLN", "NPC_"}, "force_weather": {"WTHR"}, "collectible": {"MISC", "BOOK"},
                      "story_item": {"MISC", "KEYM", "BOOK"}, "token_item": {"MISC"}, "spawn_token": {"ALCH"}, "set_global": {"GLOB"}, "progressive_perk": {"PERK"}, "recruit_companion": {"NPC_"},
                      "spawn_unique": {"LVLI", "WEAP"}}
# Records this project creates itself (perk globals, by FO4AP_ApplyPerkGates.pas): missing from an older
# export is a warning, not an error.
OWN_PLUGIN = "fo4archipelago.esp"
# The mod's own plugins: the main ESP and its per-DLC split ESPs ("FO4Archipelago - Far Harbor.esp", ...),
# which carry the overrides of records a DLC also edits (8h DLC split).
def is_own_plugin(name: str) -> bool:
    name = name.lower()
    return name == OWN_PLUGIN or (name.startswith("fo4archipelago - ") and name.endswith(".esp"))


# Category -> keyword its records are expected to carry. Also used to find unlisted records.
CATEGORY_KEYWORD = {"bobblehead": "BobbleheadKeyword", "perk_magazine": "PerkMagKeyword"}


@dataclass
class DumpObject:
    signature: str
    plugin: str
    local_id: str
    edid: str
    name: str
    keywords: list[str]
    data: str = ""  # the export's free-form data column, e.g. a BOOK's "Teaches=EDID "Name" [PERK:00092A82]"
    winning: str = ""  # plugin whose copy won (the data column comes from it)

    @property
    def form(self) -> str:
        return f"{self.plugin}:0x{self.local_id}"


@dataclass
class Result:
    key: str
    status: str  # "ok", "warn" or "error"
    message: str
    record: DumpObject | None = None


def load_dump(path: Path) -> list[DumpObject]:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")  # FO4Edit saves in the Windows ANSI code page
    # QUOTE_NONE: names contain quotes that are not CSV quoting.
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter="\t", quoting=csv.QUOTE_NONE)
    return [DumpObject(r["signature"], r["plugin"], r["local_id"].upper(), r["edid"], r["name"],
                       [k for k in (r["keywords"] or "").split(",") if k], r.get("data") or "",
                       r.get("winning_plugin") or "") for r in reader]


def load_lists(root: Path) -> dict[Path, dict]:
    return {p: json.loads(p.read_text(encoding="utf-8"))
            for folder in LIST_FOLDERS for p in sorted((root / "data" / folder).glob("*.json"))}


def form_key(form: str) -> str:
    return "form:" + form.lower()


def check_row(row: dict, category: str, by_edid: dict[str, list[DumpObject]]) -> Result:
    key, edid = row["key"], row.get("game", {}).get("edid", "")
    form = row.get("game", {}).get("form", "")
    # Some records have no editor ID (many map markers); those rows name the form instead.
    lookup, what = (edid.lower(), f"editor ID {edid!r}") if edid else (form_key(form), f"form {form!r}")
    matches = by_edid.get(lookup, []) if (edid or form) else []
    if not matches:
        return Result(key, "error", f"no record with {what}")
    if len(matches) > 1:
        return Result(key, "error", f"{len(matches)} records with {what}")
    rec = matches[0]
    wanted = RULE_SIGNATURES.get(row.get("rule", {}).get("kind"), set())
    if rec.signature not in wanted:
        return Result(key, "error", f"{edid} is a {rec.signature}, expected {' or '.join(sorted(wanted))}")
    plugin = DLC_PLUGIN.get(row.get("dlc", "base"))
    if plugin and rec.plugin.lower() != plugin.lower():
        return Result(key, "error", f"{edid} is in {rec.plugin}, expected {plugin}", rec)

    notes = []
    saved = row.get("game", {}).get("name")
    if saved is not None and saved != rec.name:
        notes.append(f"in-game name is now {rec.name!r}, list says {saved!r}")
    keyword = CATEGORY_KEYWORD.get(category)
    if keyword and keyword not in rec.keywords:
        notes.append(f"no {keyword}")
    return Result(key, "warn" if notes else "ok", "; ".join(notes), rec)


def check_item(row: dict, by_edid: dict[str, list[DumpObject]]) -> Result:
    """An item row's handler.form must be the record handler.edid names, of a type its handler can use."""
    key, handler = row["key"], row.get("handler", {})
    edid, form = handler.get("edid", ""), handler.get("form", "")
    if not edid:
        return Result(key, "warn", "handler.edid missing; form not checked")
    matches = by_edid.get(edid.lower(), [])
    if not matches and form.lower().startswith(OWN_PLUGIN + ":"):
        return Result(key, "warn", f"{edid} not in the export yet (created by an xEdit script; re-export after running it)")
    if not matches and edid.lower().startswith("ammo") and handler.get("kind") == "add_form":
        return Result(key, "warn", f"{edid} not in the export (AMMO was added to FO4AP_ExportObjects in 8h; re-export)")
    if len(matches) != 1:
        return Result(key, "error", f"{len(matches)} records with editor ID {edid!r}")
    rec = matches[0]
    if form_key(form) != form_key(rec.form):
        return Result(key, "error", f"{edid} is {rec.form}, row says {form}", rec)
    wanted = HANDLER_SIGNATURES.get(handler.get("kind"), set())
    if rec.signature not in wanted:
        return Result(key, "error", f"{edid} is a {rec.signature}, {handler.get('kind')} needs {' or '.join(sorted(wanted))}", rec)
    if handler.get("perk"):
        return check_perk(key, handler, rec, by_edid)
    if handler.get("ammo"):
        return check_ammo(key, handler, rec, by_edid)
    return Result(key, "ok", "", rec)


def check_ammo(key: str, handler: dict, rec: DumpObject, by_edid: dict[str, list[DumpObject]]) -> Result:
    """A unique weapon's handler.ammo must be the AMMO record handler.ammo_edid names."""
    edid = handler.get("ammo_edid", "")
    ammo = [o for o in by_edid.get(edid.lower(), []) if o.signature == "AMMO"]
    if not ammo:
        return Result(key, "warn", f"AMMO {edid!r} not in the export (AMMO was added to FO4AP_ExportObjects in 8h; re-export)", rec)
    if form_key(handler["ammo"]) != form_key(ammo[0].form):
        return Result(key, "error", f"{edid} is {ammo[0].form}, row says {handler['ammo']}", rec)
    return Result(key, "ok", "", rec)


def check_perk(key: str, handler: dict, rec: DumpObject, by_edid: dict[str, list[DumpObject]]) -> Result:
    """A collectible's handler.perk must be the PERK handler.perk_edid names; a magazine's must be the perk it teaches."""
    perk_edid = handler.get("perk_edid", "")
    perks = [o for o in by_edid.get(perk_edid.lower(), []) if o.signature == "PERK"]
    if len(perks) != 1:
        return Result(key, "error", f"{len(perks)} PERK records with editor ID {perk_edid!r}", rec)
    if form_key(handler["perk"]) != form_key(perks[0].form):
        return Result(key, "error", f"{perk_edid} is {perks[0].form}, row says {handler['perk']}", rec)
    if rec.signature == "BOOK" and f"Teaches={perks[0].edid} " not in rec.data:
        return Result(key, "error", f"{rec.edid} does not teach {perk_edid}", rec)
    return Result(key, "ok", "", rec)


def check_real_rank(key: str, real: dict, by_edid: dict[str, list[DumpObject]]) -> Result:
    """real must be the PERK real.edid names, on the chart in the base game (playable, unless our ESP hid it)."""
    matches = [o for o in by_edid.get(real.get("edid", "").lower(), []) if o.signature == "PERK"]
    if len(matches) != 1:
        return Result(key, "error", f"{len(matches)} PERK records with editor ID {real.get('edid')!r}")
    rec = matches[0]
    if form_key(real.get("form", "")) != form_key(rec.form):
        return Result(key, "error", f"{rec.edid} is {rec.form}, row says {real.get('form')}", rec)
    if "Playable=True" not in rec.data and not is_own_plugin(rec.winning):
        return Result(key, "error", f"{rec.edid} is not playable (not on the perk chart)", rec)
    if real.get("name") is not None and real["name"] != rec.name:
        return Result(key, "warn", f"in-game name is now {rec.name!r}, list says {real['name']!r}", rec)
    return Result(key, "ok", "", rec)


def check_slot(key: str, slot: dict, by_edid: dict[str, list[DumpObject]]) -> Result:
    """A placeholder in FO4Archipelago.esp; it only exists once FO4AP_ApplyPerkSlots.pas has run (missing = warning)."""
    slots = [o for o in by_edid.get(slot.get("edid", "").lower(), []) if o.signature == "PERK"]
    if not slots:
        return Result(key, "warn", f"{slot.get('edid')} not in the export yet (created by FO4AP_ApplyPerkSlots.pas)")
    if len(slots) > 1 or form_key(slot.get("form", "")) != form_key(slots[0].form):
        return Result(key, "error", f"{slot.get('edid')} is not at {slot.get('form')}")
    return Result(key, "ok", "", slots[0])


def check_unique(row: dict, by_form: dict[str, DumpObject]) -> list[Result]:
    """A unique weapon item: its in-game name must be what the game shows (the list's override name, or the
    weapon's own name), and every mod list (FLST) and mod (OMOD) must exist."""
    key, handler = row["key"], row["handler"]
    results = []
    rec = by_form.get(form_key(handler.get("form", "")))
    if rec is not None:
        override = (rec.data.split("OverrideName=", 1)[1].split(";", 1)[0].strip() if "OverrideName=" in rec.data else "")
        expected = override or rec.name
        if rec.signature == "LVLI" and not override:
            first = rec.data.split("First=", 1)[1] if "First=" in rec.data else ""
            expected = first.split(" \"", 1)[1].split("\"", 1)[0] if ' "' in first else ""
        if handler.get("name") != expected:
            results.append(Result(key, "error", f"in-game name is {expected!r}, row says {handler.get('name')!r}", rec))
    for field, wanted in (("mod_list", "FLST"), ("mods", "OMOD")):
        forms = handler.get(field) or []
        for form in [forms] if isinstance(forms, str) else forms:
            mod = by_form.get(form_key(form))
            if mod is None or mod.signature != wanted:
                results.append(Result(key, "error", f"{field} {form} is not a {wanted} in the export"))
    return results


def check_rank(row: dict, by_edid: dict[str, list[DumpObject]]) -> list[Result]:
    """A perk-chart slot (data/perks): its real rank(s) and its placeholder(s). Gendered perks have a second
    chain: real.female and game.also."""
    key, real, game = row["key"], row.get("real", {}), row.get("game", {})
    results = [check_real_rank(key, real, by_edid)]
    if real.get("female"):
        results.append(check_real_rank(f"{key} (female)", real["female"], by_edid))
    results.append(check_slot(f"{key} (slot)", game, by_edid))
    for extra in game.get("also", []):
        results.append(check_slot(f"{key} (slot {extra.get('edid')})", extra, by_edid))
    return results


def unlisted(objects: list[DumpObject], listed: set[str]) -> list[DumpObject]:
    """Collectibles (by keyword) and placed map markers (REFR) that no list names."""
    keywords = set(CATEGORY_KEYWORD.values())
    def on_list(o: DumpObject) -> bool:
        return (bool(o.edid) and o.edid.lower() in listed) or form_key(o.form) in listed
    return [o for o in objects if (keywords & set(o.keywords) or o.signature == "REFR") and not on_list(o)]


def render_report(results: list[Result], extra: list[DumpObject]) -> str:
    counts = {s: sum(r.status == s for r in results) for s in ("ok", "warn", "error")}
    lines = ["# Form review", "",
             f"{len(results)} rows: {counts['ok']} ok, {counts['warn']} warnings, {counts['error']} errors.", "",
             "## Rows that need a look", "", "| Key | Status | Note |", "| --- | --- | --- |"]
    lines += [f"| {r.key} | {r.status} | {r.message} |" for r in results if r.status != "ok"] or ["| (none) | | |"]
    lines += ["", "## Records on no list", "",
              "Records with a bobblehead or perk-magazine keyword, and placed map markers, that no list names.",
              "DLC and Creation Club records are expected here until their phase. Base-game markers here were",
              "left out on purpose (not on the wiki's marked-locations list) or still need a decision.", "",
              "| Type | Plugin | Form | Editor ID | Name |", "| --- | --- | --- | --- | --- |"]
    lines += [f"| {o.signature} | {o.plugin} | 0x{o.local_id} | {o.edid} | {o.name} |"
              for o in sorted(extra, key=lambda o: (o.plugin.lower(), o.edid))] or ["| (none) | | | | |"]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true", help="fill game.form on rows that matched")
    ap.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = ap.parse_args()

    dump_path = args.root / DUMP
    if not dump_path.exists():
        print(f"{DUMP} not found; run tools/xedit/FO4AP_ExportObjects.pas in FO4Edit first", file=sys.stderr)
        return 1
    objects = load_dump(dump_path)
    by_edid: dict[str, list[DumpObject]] = {}
    for o in objects:
        if o.edid:
            by_edid.setdefault(o.edid.lower(), []).append(o)
        by_edid.setdefault(form_key(o.form), []).append(o)

    lists = load_lists(args.root)
    results, listed = [], set()
    for path, doc in lists.items():
        changed = False
        # Each alternative (another rule kind that fires the same check) is checked like a row of its own.
        # The copies share their game dicts with the file, so --write still fills the right entry.
        for row in [t for top in doc["rows"] for t in
                    [top, *({**top, "rule": a["rule"], "game": a.get("game", {}), "dlc": a.get("dlc", top.get("dlc", "base"))} for a in top.get("alternatives", []))]]:
            if row.get("rule", {}).get("kind") not in RULE_SIGNATURES:
                continue  # e.g. level_reached or quest_stage: no form this tool checks
            # game.also: extra records (copies of the same collectible) that fire the same check.
            for entry in [row["game"], *row["game"].get("also", [])]:
                if entry.get("edid"):
                    listed.add(entry["edid"].lower())
                if entry.get("form"):
                    listed.add(form_key(entry["form"]))
                res = check_row({**row, "game": entry}, row.get("category") or doc.get("category", ""), by_edid)
                if entry is not row["game"]:
                    res.key = f"{row['key']} (also {entry.get('edid')})"
                results.append(res)
                if args.write and res.status != "error":
                    for field, value in (("form", res.record.form), ("name", res.record.name)):
                        if entry.get(field) != value:
                            entry[field] = value
                            changed = True
        if changed:
            path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # Item rows (data/items): forms are written by hand, so they are only checked, never filled.
    by_form = {form_key(o.form): o for o in objects}
    for path in sorted((args.root / "data" / "items").glob("*.json")):
        for row in json.loads(path.read_text(encoding="utf-8"))["rows"]:
            results.append(check_item(row, by_edid))
            if row.get("handler", {}).get("kind") == "spawn_unique":
                results += check_unique(row, by_form)

    # Perk-chart slots (data/perks): checked only.
    for path in sorted((args.root / "data" / "perks").glob("*.json")):
        for row in json.loads(path.read_text(encoding="utf-8"))["rows"]:
            results += check_rank(row, by_edid)

    extra = unlisted(objects, listed)
    report = args.root / REPORT
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render_report(results, extra), encoding="utf-8", newline="\n")

    for r in results:
        if r.status != "ok":
            print(f"  {r.status:5} {r.key}: {r.message}")
    errors = sum(r.status == "error" for r in results)
    print(f"{len(results)} rows: {sum(r.status == 'ok' for r in results)} ok, "
          f"{sum(r.status == 'warn' for r in results)} warnings, {errors} errors; "
          f"{len(extra)} unlisted records. Report: {REPORT}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
