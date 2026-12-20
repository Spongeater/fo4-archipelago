"""Validate the hand-curated quest lists against the FO4Edit dump.

Usage (from the repo root):
    python tools/validate_quests.py            # check and write the review report
    python tools/validate_quests.py --write    # also fill confirmed edid/form into the list files

Inputs:
    data/quests/*.json      hand-written lists (the only source of locations)
    data/counter_sources/*.json  quests that feed counters (radiant quests), checked the same way
    data/dump/FO4AP_quests.tsv    from tools/xedit/FO4AP_ExportQuests.pas (reference only, git-ignored)
    data/dump/FO4AP_stages.tsv
Output:
    data/reports/quest_review.md

The dump is never turned into locations. --write only fills game.edid and game.form
on rows that are already on a list and matched exactly one record.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Content packs (data/packs.json): dlc tag -> the plugins that own its records, and the packs players may choose.
_PACKS = json.loads((ROOT / "data" / "packs.json").read_text(encoding="utf-8"))["packs"]
PACK_MASTERS = {p["key"]: p["masters"] for p in _PACKS}
AVAILABLE_PACKS = {p["key"] for p in _PACKS if p["available"]}
QUEST_RULES = {"quest_completed", "quest_stage", "quest_stage_done"}  # rule kinds whose form is a QUST


# @dataclass generates __init__ etc. from the annotated fields, like a GDScript class with exported vars.
@dataclass
class DumpQuest:
    plugin: str
    local_id: str  # 6 hex digits, upper case
    edid: str
    name: str
    winning_plugin: str
    dnam: str
    complete_stages: list[int] = field(default_factory=list)
    fail_stages: list[int] = field(default_factory=list)
    stages: set[int] = field(default_factory=set)  # every stage the record has
    shutdown_stages: set[int] = field(default_factory=set)  # stages flagged Shut Down: they run on every Stop()

    @property
    def form(self) -> str:
        return f"{self.plugin}:0x{self.local_id}"

    def dnam_field(self, name: str) -> str:
        # dnam looks like "Flags=00000000101; Priority=70; ...; Type=Main Quest"
        for part in self.dnam.split(";"):
            k, _, v = part.strip().partition("=")
            if k == name:
                return v
        return ""

    @property
    def start_enabled(self) -> bool:
        return has_flag(self.dnam_field("Flags"), 0, "start game enabled")

    @property
    def run_once(self) -> bool:
        return has_flag(self.dnam_field("Flags"), 8, "run once")

    @property
    def quest_type(self) -> str:
        return self.dnam_field("Type")


def has_flag(value: str, bit: int, name: str) -> bool:
    """FO4Edit writes flags either as a bit string (first character = bit 0) or as names."""
    v = value.strip()
    if v and set(v) <= {"0", "1"}:
        return len(v) > bit and v[bit] == "1"
    return name in v.lower()


# Log entry (QSDT) flag bits.
LOG_COMPLETE_BIT, LOG_FAIL_BIT = 0, 1
# Stage (INDX) flag bits. A Shut Down stage runs whenever the quest stops, also when a radiant quest stops itself
# right after starting, so it is never proof the quest was done (1.0.0 counted Minutemen radiants that way).
STAGE_SHUTDOWN_BIT = 2


def stage_flags(indx: str) -> str:
    """The Flags= part of the export's indx column ("Stage Index=500; Flags=001; Unknown=26")."""
    m = re.search(r"Flags=([^;]*)", indx)
    return m.group(1).strip() if m else ""


@dataclass
class RowResult:
    key: str
    name: str
    status: str  # ok, error, ambiguous
    matched_by: str = ""
    quest: DumpQuest | None = None
    messages: list[str] = field(default_factory=list)
    candidates: list[DumpQuest] = field(default_factory=list)


def normalize_name(name: str) -> str:
    """Compare names loosely: case, dash and apostrophe styles, a trailing ' (Faction)' tag."""
    s = name.strip().lower()
    s = re.sub(r"\s*\([^)]*\)\s*$", "", s)  # "The Nuclear Option (Railroad)" -> "the nuclear option"
    s = re.sub(r"[‘’`]", "'", s)
    s = re.sub(r"\s*[–—-]\s*", "-", s)
    return re.sub(r"\s+", " ", s)


def read_tsv(path: Path) -> list[dict[str, str]]:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")  # FO4Edit may save ANSI
    return list(csv.DictReader(text.splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE))


def load_dump(dump_dir: Path) -> list[DumpQuest]:
    quests: dict[tuple[str, str], DumpQuest] = {}
    for r in read_tsv(dump_dir / "FO4AP_quests.tsv"):
        q = DumpQuest(r["plugin"], r["local_id"].upper().zfill(6), r["edid"], r["name"],
                      r["winning_plugin"], r.get("dnam", ""))
        quests[(q.plugin.lower(), q.local_id)] = q
    for r in read_tsv(dump_dir / "FO4AP_stages.tsv"):
        q = quests.get((r["plugin"].lower(), r["local_id"].upper().zfill(6)))
        if q is None or not r["stage"].strip().lstrip("-").isdigit():
            continue
        stage = int(r["stage"])
        q.stages.add(stage)
        if has_flag(stage_flags(r.get("indx", "")), STAGE_SHUTDOWN_BIT, "shut down stage"):
            q.shutdown_stages.add(stage)
        flags = r.get("log_flags", "")
        if has_flag(flags, LOG_COMPLETE_BIT, "complete quest") and stage not in q.complete_stages:
            q.complete_stages.append(stage)
        if has_flag(flags, LOG_FAIL_BIT, "fail quest") and stage not in q.fail_stages:
            q.fail_stages.append(stage)
    for q in quests.values():
        q.complete_stages.sort()
        q.fail_stages.sort()
    return list(quests.values())


def parse_form(form: str) -> tuple[str, str]:
    plugin, _, local = form.rpartition(":")
    return plugin, local.lower().removeprefix("0x").upper().zfill(6)


def validate_row(row: dict, dump: list[DumpQuest]) -> RowResult:
    game = row.get("game", {})
    masters = PACK_MASTERS.get(row.get("dlc", "base"), ["Fallout4.esm"])
    plugin = " or ".join(masters)  # for messages
    res = RowResult(row["key"], row["name"], "ok")
    in_plugin = [q for q in dump if q.plugin.lower() in {m.lower() for m in masters}]

    if game.get("form"):
        p, local = parse_form(game["form"])
        hits = [q for q in dump if q.plugin.lower() == p.lower() and q.local_id == local]
        res.matched_by = "form"
    elif game.get("edid"):
        hits = [q for q in in_plugin if q.edid.lower() == game["edid"].lower()]
        res.matched_by = "edid"
    else:
        want = normalize_name(row["name"])
        hits = [q for q in in_plugin if q.name and normalize_name(q.name) == want]
        res.matched_by = "name"

    if not hits:
        res.status = "error"
        res.messages.append(f"no {plugin} QUST record matches by {res.matched_by}")
        return res
    if len(hits) > 1:
        res.status = "ambiguous"
        res.candidates = hits
        res.messages.append(f"{len(hits)} records match by {res.matched_by}; set game.edid")
        return res

    q = res.quest = hits[0]
    if game.get("edid") and q.edid.lower() != game["edid"].lower():
        res.status = "error"
        res.messages.append(f"edid mismatch: list {game['edid']}, game {q.edid}")
    if game.get("form") and parse_form(game["form"]) != (q.plugin, q.local_id):
        res.status = "error"
        res.messages.append(f"form mismatch: list {game['form']}, game {q.form}")
    # alternatives have no name; a part_of row is one stage of a listed quest and has a name of its own
    if q.name and row["name"] and not row.get("part_of") and normalize_name(q.name) != normalize_name(row["name"]):
        res.messages.append(f"name differs: list '{row['name']}', game '{q.name}'")
    if not q.name:
        res.messages.append("record has no display name (hidden quest)")
    kind = row["rule"]["kind"]
    if kind == "quest_completed" and not q.complete_stages:
        res.messages.append("no stage with a Complete Quest log entry; may need quest_stage")
    if kind == "quest_completed" and not q.run_once:
        res.messages.append("not run-once: the completed flag can reset; consider quest_stage_done")
    if kind == "quest_stage_done":
        missing = [s for s in row["rule"].get("stages", []) if s not in q.stages]
        if missing:
            res.status = "error"
            res.messages.append(f"stage(s) {missing} not on the quest (stages: {sorted(q.stages)})")
        shutdown = [s for s in row["rule"].get("stages", []) if s in q.shutdown_stages]
        if shutdown:
            res.status = "error"
            res.messages.append(f"stage(s) {shutdown} are Shut Down stages (they run on every Stop()); "
                                "use the stage that sets them, e.g. the turn-in stage")
        fails = [s for s in row["rule"].get("stages", []) if s in q.fail_stages]
        if fails:
            res.messages.append(f"stage(s) {fails} also carry a Fail Quest log entry")
    return res


def load_lists(quest_dir: Path) -> dict[Path, dict]:
    return {p: json.loads(p.read_text(encoding="utf-8")) for p in sorted(quest_dir.glob("*.json"))}


def write_back(lists: dict[Path, dict], results: dict[str, RowResult]) -> int:
    changed = 0
    for path, doc in lists.items():
        dirty = False
        for row in doc["rows"]:
            res = results.get(row["key"])
            if not res or res.status != "ok" or not res.quest:
                continue
            game = row.setdefault("game", {})
            if game.get("edid") != res.quest.edid or game.get("form") != res.quest.form:
                game["edid"], game["form"] = res.quest.edid, res.quest.form
                dirty = True
                changed += 1
        if dirty:
            path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return changed


def yes(flag: bool) -> str:
    return "yes" if flag else ""


def stages_str(stages: list[int]) -> str:
    return ", ".join(str(s) for s in stages) or "-"


def render_report(results: list[RowResult], unlisted: list[DumpQuest], plugins: list[str]) -> str:
    out = ["# Quest review", "",
           "Generated by `tools/validate_quests.py` from `data/dump/`. Do not edit.", "",
           "## Listed quests", "",
           "| Status | Key | List name | Matched by | EDID | Form | Game name | Type | Start enabled | Run once | Complete stages | Fail stages | Winning plugin | Notes |",
           "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in results:
        q = r.quest
        notes = "; ".join(r.messages)
        if r.candidates:
            notes += " — candidates: " + ", ".join(f"{c.edid} ({c.form})" for c in r.candidates)
        cells = [r.status, f"`{r.key}`", r.name, r.matched_by]
        if q:
            cells += [q.edid, f"`{q.form}`", q.name, q.quest_type, yes(q.start_enabled), yes(q.run_once),
                      stages_str(q.complete_stages), stages_str(q.fail_stages), q.winning_plugin]
        else:
            cells += [""] * 9
        cells.append(notes.replace("|", "\\|"))
        out.append("| " + " | ".join(cells) + " |")
    out += ["", f"## Quest records not on any list ({', '.join(plugins)})", "",
            "Named records first. Unnamed ones are usually managers or scene quests, but check.", "",
            "| EDID | Form | Name | Type | Start enabled | Complete stages | Winning plugin |",
            "| --- | --- | --- | --- | --- | --- | --- |"]
    for q in sorted(unlisted, key=lambda q: (q.name == "", q.quest_type, q.edid.lower())):
        out.append(f"| {q.edid} | `{q.form}` | {q.name.replace('|', '/')} | {q.quest_type} | {yes(q.start_enabled)} | "
                   f"{stages_str(q.complete_stages)} | {q.winning_plugin} |")
    return "\n".join(out) + "\n"


def run(root: Path, write: bool) -> int:
    dump_dir = root / "data" / "dump"
    if not (dump_dir / "FO4AP_quests.tsv").exists():
        print(f"missing {dump_dir / 'FO4AP_quests.tsv'}; run tools/xedit/FO4AP_ExportQuests.pas first", file=sys.stderr)
        return 2
    dump = load_dump(dump_dir)
    lists = load_lists(root / "data" / "quests")
    rows = [row for doc in lists.values() for row in doc["rows"]]

    keys = [r["key"] for r in rows]
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    if dupes:
        print("duplicate keys: " + ", ".join(dupes), file=sys.stderr)
        return 1

    # Counter sources (data/counter_sources/): each quest is checked like a quest_stage_done row.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import datafiles  # tools/datafiles.py
    for source in datafiles.counter_sources(root):
        for q in source["quests"]:
            rows.append({"key": f"{source['counter']}:{q['edid']}", "name": q.get("name", ""), "dlc": "base",
                         "game": {"edid": q["edid"], "form": q["form"]},
                         "rule": {"kind": "quest_stage_done", "stages": q["stages"]}})

    # Achievements that fire on a quest stage or a quest's script flag. Several may share one quest (the DLCs'
    # init quests), so they are validated but left out of the one-row-per-record check, like alternatives.
    alt_keys: set[str] = set()
    for doc in load_lists(root / "data" / "achievements").values():
        for row in doc["rows"]:
            if row["rule"]["kind"] in QUEST_RULES | {"script_flag"}:
                alt_keys.add(row["key"])
                rows.append(row)

    # Alternatives (other triggers for the same check) usually point at quests that are also rows
    # of their own, so they are validated but left out of the one-row-per-record check.
    for row in list(rows):
        for i, a in enumerate(row.get("alternatives", [])):
            if a["rule"]["kind"] in QUEST_RULES:
                key = f"{row['key']}:alt{i}"
                alt_keys.add(key)
                rows.append({"key": key, "name": "", "dlc": row.get("dlc", "base"), "game": a["game"], "rule": a["rule"]})

    results = [validate_row(r, dump) for r in rows]
    by_key = {r.key: r for r in results}

    # Two rows on one record is a mistake, unless the second says it is part_of the first (one stage of a
    # quest that is a check too, like each of DiMA's memories in Best Left Forgotten).
    part_of = {row["key"]: row["part_of"] for row in rows if row.get("part_of")}
    for key, parent in part_of.items():
        if parent not in by_key or not by_key[key].quest or by_key[parent].quest is None or by_key[parent].quest.form != by_key[key].quest.form:
            by_key[key].status = "error"
            by_key[key].messages.append(f"part_of {parent!r} is not a listed row on the same record")
    seen: dict[str, str] = {}
    for r in results:
        if r.quest and r.key not in alt_keys and r.key not in part_of:
            if r.quest.form in seen:
                r.status = "error"
                r.messages.append(f"same record as {seen[r.quest.form]}")
            seen.setdefault(r.quest.form, r.key)

    # Review every pack that has rows or may be chosen, so a DLC's missing quests show up while its list is written.
    packs = {r.get("dlc", "base") for r in rows} | AVAILABLE_PACKS
    plugins = sorted({m for pack in packs for m in PACK_MASTERS.get(pack, ["Fallout4.esm"])})
    listed = {r.quest.form for r in results if r.quest}
    listed |= {c.form for r in results for c in r.candidates}
    unlisted = [q for q in dump if q.plugin in plugins and q.form not in listed]

    report = root / "data" / "reports" / "quest_review.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render_report(results, unlisted, plugins), encoding="utf-8", newline="\n")

    counts = {s: sum(r.status == s for r in results) for s in ("ok", "ambiguous", "error")}
    print(f"{len(results)} rows: {counts['ok']} ok, {counts['ambiguous']} ambiguous, {counts['error']} error; "
          f"{len(unlisted)} unlisted records. Report: {report.relative_to(root)}")
    for r in results:
        if r.status != "ok":
            print(f"  {r.status:9} {r.key}: {'; '.join(r.messages)}")

    if write:
        print(f"filled edid/form on {write_back(lists, by_key)} rows")
    return 0 if counts["ambiguous"] == 0 and counts["error"] == 0 else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true", help="fill confirmed edid/form into the list files")
    ap.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = ap.parse_args()
    sys.exit(run(args.root, args.write))
