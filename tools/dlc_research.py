"""Research report for a DLC: the wiki's pages for it (tools/wiki_scrape.py <group>) cross-checked with the xEdit dumps.

Use:  python tools/wiki_scrape.py far_harbor
      python tools/dlc_research.py far_harbor        -> data/reports/far_harbor_research.md (git-ignored)

Reference only, like the other dumps: lists are still written by hand. The report has
- every quest page: type, EDID and form ID from the wiki, the dump record they point at, and whether the two agree
  (name, EDID), with the record's complete and fail stages, and the previous / next quest;
- the main quest chain as the wiki links it (previous -> leads to), to find the endings;
- quest records of the DLC's plugins that no wiki quest page points at (manager quests, cut content, misses);
- the map markers and workshops of the DLC's plugins (FO4AP_objects.tsv), and whether the wiki has a place page;
- the other pages by infobox (locations, characters, weapons, apparel, perks, ...), with EDID and form ID if given.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import validate_quests as vq  # tools/: the dump loader (quests with their complete and fail stages)

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "dump" / "wiki" / "api"
PACKS = {p["key"]: p for p in json.loads((ROOT / "data" / "packs.json").read_text(encoding="utf-8"))["packs"]}


def field_of(text: str, name: str) -> str:
    """An infobox field's raw value ("" if absent)."""
    m = re.search(r"^\|\s*" + re.escape(name) + r"\s*=(.*)$", text, re.M)
    return m.group(1).strip() if m else ""


def plain(value: str) -> str:
    """Wikitext to plain text: links to their text, templates and markup dropped."""
    value = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", value)
    value = re.sub(r"<br\s*/?>", "; ", value)
    value = re.sub(r"\{\{[^{}]*\}\}", "", value)
    return re.sub(r"'''?|<[^>]+>", "", value).strip()


def local_id(formid: str) -> str:
    """'{{DLC ID|001b3f}}' or 'xx001B3F' -> '001B3F' ('' if none)."""
    m = re.search(r"([0-9A-Fa-f]{6})\s*(?:\}\}|$)", formid)
    return m.group(1).upper() if m else ""


def pages(group: str) -> list[dict]:
    out = []
    for path in sorted((CACHE / group).glob("*.json")):
        page = json.loads(path.read_text(encoding="utf-8"))
        if page.get("fo4") and page.get("text"):
            out.append(page)
    return out


def infobox(text: str) -> str:
    m = re.search(r"\{\{\s*Infobox ([\w ]+?)\s*(?:\||\n)", text)
    return m.group(1).strip().lower() if m else "(none)"


def quest_section(pages_: list[dict], masters: list[str], dump: list[vq.DumpQuest]) -> tuple[list[str], set[str]]:
    by_id = {(q.plugin.lower(), q.local_id): q for q in dump}
    lines = ["## Quests (wiki pages)", "",
             "| Wiki page | Type | EDID (wiki) | Form | Dump EDID | Dump name | Complete | Fail | Previous | Leads to | Location | Check |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    matched: set[str] = set()
    quests = [p for p in pages_ if infobox(p["text"]) == "quest"]
    for p in sorted(quests, key=lambda p: (field_of(p["text"], "type"), p["title"])):
        t = p["text"]
        edid, lid = field_of(t, "edid"), local_id(field_of(t, "formid"))
        q = next((by_id.get((m.lower(), lid)) for m in masters if (m.lower(), lid) in by_id), None) if lid else None
        if q is None and edid:
            q = next((x for x in dump if x.plugin.lower() in {m.lower() for m in masters}
                      and x.edid.lower() == edid.lower()), None)
        notes = []
        if q is None:
            notes.append("NO DUMP RECORD")
        else:
            matched.add(q.form)
            if edid and q.edid.lower() != edid.lower():
                notes.append(f"EDID differs")
            if vq.normalize_name(q.name) != vq.normalize_name(p["title"].split(" (")[0]):
                notes.append("name differs")
            if not q.complete_stages:
                notes.append("no complete stage")
        cells = [p["title"], field_of(t, "type"), edid, f"{q.plugin}:0x{q.local_id}" if q else lid,
                 q.edid if q else "", q.name if q else "", vq.stages_str(q.complete_stages) if q else "",
                 vq.stages_str(q.fail_stages) if q else "", plain(field_of(t, "previous")),
                 plain(field_of(t, "leads to")), plain(field_of(t, "location")), "; ".join(notes) or "ok"]
        lines.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
    return lines + [""], matched


def main_chain(pages_: list[dict]) -> list[str]:
    """Main quests with what the wiki says comes before and after, to read the endings off."""
    lines = ["## Main quest links", "", "| Quest | Previous | Leads to |", "| --- | --- | --- |"]
    for p in sorted((p for p in pages_ if infobox(p["text"]) == "quest" and field_of(p["text"], "type").lower() == "main"),
                    key=lambda p: p["title"]):
        lines.append(f"| {p['title']} | {plain(field_of(p['text'], 'previous'))} | {plain(field_of(p['text'], 'leads to'))} |")
    return lines + [""]


def unmatched_section(dump: list[vq.DumpQuest], masters: list[str], matched: set[str]) -> list[str]:
    lines = ["## Quest records no wiki quest page points at", "",
             "Manager quests, dialogue, scenes and cut content are expected here; look for real quests.", "",
             "| Form | EDID | Name | Type | Complete | Winning plugin |", "| --- | --- | --- | --- | --- | --- |"]
    own = {m.lower() for m in masters}
    for q in sorted((q for q in dump if q.plugin.lower() in own and q.form not in matched), key=lambda q: q.edid.lower()):
        lines.append(f"| {q.form} | {q.edid} | {q.name} | {q.dnam_field('Type')} | {vq.stages_str(q.complete_stages)} | {q.winning_plugin} |")
    return lines + [""]


def markers_section(pages_: list[dict], masters: list[str]) -> list[str]:
    """Placed map markers and workshops (REFR rows of the objects export) of the pack's plugins."""
    places = {vq.normalize_name(re.sub(r" \((location|settlement|Fallout 4|Far Harbor)\)$", "", p["title"]))
              for p in pages_ if infobox(p["text"]) == "location"}
    own = {m.lower() for m in masters}
    rows = []
    for r in vq.read_tsv(ROOT / "data" / "dump" / "FO4AP_objects.tsv"):
        if r["signature"] != "REFR" or r["plugin"].lower() not in own:
            continue
        kind = "workshop" if "workshopscript" in r.get("scripts", "").lower() else "marker" if "Map Marker" in r.get("data", "") else "other"
        rows.append((r["name"] or "", kind, f"{r['plugin']}:0x{r['local_id']}", r["edid"],
                     "yes" if vq.normalize_name(r["name"] or "") in places else ""))
    lines = [f"## Map markers and workshops in the dump ({len(rows)})", "",
             "| Name | Kind | Form | EDID | Wiki place page |", "| --- | --- | --- | --- | --- |"]
    lines += [f"| {' | '.join(r)} |" for r in sorted(rows)]
    return lines + [""]


def other_pages(pages_: list[dict]) -> list[str]:
    lines = ["## Other pages by infobox", ""]
    by_box: dict[str, list[dict]] = {}
    for p in pages_:
        box = infobox(p["text"])
        if box != "quest":
            by_box.setdefault(box, []).append(p)
    for box in sorted(by_box):
        lines += [f"### {box} ({len(by_box[box])})", "", "| Page | EDID | Form | Type |", "| --- | --- | --- | --- |"]
        for p in sorted(by_box[box], key=lambda p: p["title"]):
            t = p["text"]
            kind = plain(field_of(t, "type") or field_of(t, "location type") or field_of(t, "weapon type"))
            lines.append(f"| {p['title']} | {field_of(t, 'edid')} | {local_id(field_of(t, 'formid') or field_of(t, 'baseid'))} | {kind} |")
        lines.append("")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pack", help="content pack key from data/packs.json, e.g. far_harbor (also the wiki_scrape group)")
    args = parser.parse_args()
    if args.pack not in PACKS:
        parser.error(f"unknown pack; one of {', '.join(PACKS)}")
    masters = PACKS[args.pack]["masters"]
    pages_ = pages(args.pack)
    if not pages_:
        parser.error(f"no cached pages; run python tools/wiki_scrape.py {args.pack}")
    dump = vq.load_dump(ROOT / "data" / "dump")
    quests, matched = quest_section(pages_, masters, dump)
    lines = [f"# {PACKS[args.pack]['name']} research", "",
             f"{len(pages_)} wiki pages; dump plugins {', '.join(masters)}. Reference only: lists are written by hand.", ""]
    lines += (quests + main_chain(pages_) + unmatched_section(dump, masters, matched) + markers_section(pages_, masters)
              + other_pages(pages_))
    out = ROOT / "data" / "reports" / f"{args.pack}_research.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {out.relative_to(ROOT)}: {sum(1 for p in pages_ if infobox(p['text']) == 'quest')} quest pages, "
          f"{len(matched)} matched to dump records")
    return 0


if __name__ == "__main__":
    sys.exit(main())
