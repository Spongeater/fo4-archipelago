"""Evidence report for location logic, from the wiki pages cached by tools/wiki_scrape.py.

For every cached page (places, unique weapons, quests, bobbleheads; one section per group) it lists:
  - the quests the wiki's infobox links to the place, mapped to our quest keys where we have the quest;
  - sentences of the page that speak about access: "only accessible during ...", "cannot be entered until ...",
    Master/Expert locks, keys, places that close or turn hostile after a quest.
It decides nothing. The report (data/reports/wiki_logic_review.md) is read by a person, who writes any resulting
logic into the location rows by hand (logic.requires), with the evidence in logic.notes.

Use:  python tools/wiki_logic.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "dump" / "wiki" / "api"
REPORT = ROOT / "data" / "reports" / "wiki_logic_review.md"

# Sentences that may mean a place needs more than its region's level. Kept narrow: each pattern names access.
ACCESS = re.compile(
    r"only (?:be )?(?:accessible|accessed|available|entered|enterable|reachable|reached|opened|unlocked)"
    r"|(?:can ?not|can't|cannot) (?:be )?(?:enter|access|reach|open)"
    r"|(?:inaccessible|not accessible|sealed|blocked off|barred)"
    r"|(?:becomes?|is|are) (?:accessible|available|unlocked|open) (?:only )?(?:after|during|once|when)"
    r"|(?:until|before|unless) (?:the )?(?:player|Sole Survivor|quest)"
    r"|(?:during|after completing|upon completing|after finishing) (?:the quest )?\[\["
    r"|\b(?:Master|Expert)\b[^.]{0,40}\block"
    r"|\block(?:ed)?\b[^.]{0,40}\b(?:Master|Expert)\b"
    r"|requires? (?:a |the )?(?:key|password)"
    r"|\bkey\b[^.]{0,60}\b(?:found|obtained|carried|given|held)"
    r"|(?:turns?|become|becomes) hostile"
    r"|(?:destroyed|demolished) (?:during|after|by|in)"
    r"|(?:reward|rewarded|given|receives?|obtained|acquired|sold|carried|dropped|wielded|held) (?:by|from|for|during|after|upon|on)"
    r"|(?:can|may) (?:be )?(?:found|bought|purchased|looted)"
    r"|(?:located|found|sits|lies|rests|placed) (?:on|in|inside|at|near|under|behind|next to|atop)"
    r"|\b(?:terminal|safe|door)\b[^.]{0,40}\b(?:locked|password)",
    re.I)
SECTIONS_SKIPPED = {"Appearances", "Publications", "Gallery", "References", "Behind the Scenes", "Background",
                    "Companion Comments", "Fallout Shelter Online"}


def clean(text: str) -> str:
    """Wikitext to plain text, enough for a person to read: links to their labels, templates and markup out."""
    text = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", text, flags=re.S)
    text = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"'{2,}|<[^>]+>", "", text)
    return re.sub(r"\s+", " ", text).strip()


def sections(text: str):
    """(section title, body) pairs; text before the first heading is 'Intro'."""
    parts = re.split(r"^(==+)\s*(.*?)\s*\1\s*$", text, flags=re.M)
    yield "Intro", parts[0]
    for i in range(1, len(parts) - 2, 3):
        yield parts[i + 1], parts[i + 2]


def infobox_field(text: str, name: str) -> str:
    m = re.search(r"\n\|\s*" + re.escape(name) + r"\s*=(.*?)(?=\n\||\n\}\})", text, re.S)
    return m.group(1).strip() if m else ""


def link_targets(value: str) -> list[str]:
    """[[Target|Label]] -> Target, [[Target]] -> Target."""
    return [t.split("|")[0].strip() for t in re.findall(r"\[\[([^\]]+)\]\]", value)]


def normalize(name: str) -> str:
    name = re.sub(r"\s*\((?:Fallout 4|quest|FO4)\)\s*$", "", name, flags=re.I)
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def quest_keys(root: Path) -> dict[str, str]:
    """Normalized quest name -> our key (main, side, misc and companion quests)."""
    out = {}
    for path in (root / "data" / "quests").glob("*.json"):
        for row in json.loads(path.read_text(encoding="utf-8")).get("rows", []):
            out.setdefault(normalize(row["name"]), row["key"])
    return out


def all_rows(root: Path) -> dict[str, dict]:
    """Every check row by key (all data/**/*.json files with rows)."""
    rows = {}
    for path in (root / "data").rglob("*.json"):
        if "dump" in path.parts or "reports" in path.parts:
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        for row in doc.get("rows", []) if isinstance(doc, dict) else []:
            if isinstance(row, dict) and "key" in row:
                rows[row["key"]] = row
    return rows


def evidence(text: str) -> list[tuple[str, str]]:
    out = []
    for title, body in sections(text):
        if title in SECTIONS_SKIPPED:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+|\n\*+\s*|\n", body):
            if ACCESS.search(sentence):
                plain = clean(sentence)
                if len(plain) > 20:
                    out.append((title, plain))
    return out


def main() -> int:
    if not CACHE.exists():
        print("no cache: run tools/wiki_scrape.py first", file=sys.stderr)
        return 2
    quests = quest_keys(ROOT)
    rows = all_rows(ROOT)
    lines = ["# Wiki evidence for location logic", "",
             "Generated by tools/wiki_logic.py from the pages cached by tools/wiki_scrape.py (fallout.wiki).",
             "Evidence only: a person decides what becomes logic. `ours` = the quest is one of our checks.", ""]
    with_evidence = pages = 0
    for path in sorted(CACHE.glob("*/*.json"), key=lambda p: (p.parent.name, p.name)):
        if path.parent.name == "lists":
            continue  # list pages hold tables, not prose; read them directly
        pages += 1
        page = json.loads(path.read_text(encoding="utf-8"))
        text = page["text"] or ""
        keys = page["keys"]
        region = next((rows[k].get("logic", {}).get("region", "") for k in keys if k in rows), "")
        requires = sorted({r for k in keys if k in rows for r in rows[k].get("logic", {}).get("requires", [])})
        linked = link_targets(infobox_field(text, "quests"))
        mapped = [f"{q} (ours: {quests[normalize(q)]})" if normalize(q) in quests else q for q in linked]
        found = evidence(text) if page["fo4"] else []
        if found:
            with_evidence += 1
        lines.append(f"## {path.parent.name}: {page['asked']}" + ("" if page["fo4"] else " (no Fallout 4 page)"))
        lines.append(f"- page: {page['title']}; rows: {', '.join(keys)}; region: {region}; requires now: {requires or '-'}")
        if mapped:
            lines.append(f"- quests: {'; '.join(mapped)}")
        for title, sentence in found:
            lines.append(f"- [{title}] {sentence}")
        lines.append("")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"{pages} pages, {with_evidence} with access evidence. Report: {REPORT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
