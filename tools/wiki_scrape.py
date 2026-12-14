"""Fetch Fallout wiki (fallout.wiki) pages for our checks, as wikitext, for logic research.

The independent Fallout wiki has a MediaWiki API. This script asks it for the wikitext of the pages behind our
rows, 50 titles per request, one request per second, and caches every answer in data/dump/wiki/api/<group>/
(git-ignored, like the other saved wiki pages). Run it again and it only fetches what is not cached yet.

Groups (each row name becomes a page title; several title forms are tried, and only a Fallout 4 page with the
expected infobox is kept, so "Deliverer" ends on the weapon page and not on the gameplay overview):
    locations    data/locations/*.json   "X Discovered" / "X Cleared" / "X Workshop" -> "X"      Infobox location
    weapons      data/weapons/*.json     the weapon's name                                         Infobox weapon
    quests       data/quests/*.json      the quest's name (not main quests: their order is known)  Infobox quest
    bobbleheads  data/collectibles/bobbleheads.json  "X Bobblehead (Fallout 4)"                    any FO4 page
    magazines    data/collectibles/magazines.json    each series page                           any FO4 page
                 (its issue table is built by the wiki from the issue pages, so these are also fetched
                 rendered: "tables" = rows of cells, with each issue's location and form ID)
    lists        fixed list pages (magazines, achievements, unique weapons)                        any page
    far_harbor   every page linked from the wiki's Far Harbor lists (DLC_SOURCES): quests, places,
                 settlements, weapons, apparel, perks, characters, achievements      any FO4 or FO4FH page
                 (no rows exist yet, so the names come from the wiki; the list pages are cached in
                 dlc_sources/)

Use:  python tools/wiki_scrape.py [--refresh] [group ...]    (no group: all)
Then: python tools/wiki_logic.py                            evidence report from the cache
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://fallout.wiki/api.php"
CACHE = ROOT / "data" / "dump" / "wiki" / "api"
# A generic client name: no user or project details leave this machine.
USER_AGENT = "FO4-AP-logic-research/1.0 (one-off research script, 1 request/s)"
BATCH = 50           # the API's limit of titles per query for normal users
DELAY_SECONDS = 1.0  # between requests; the wiki is run by volunteers
SUFFIXES = (" Discovered", " Cleared", " Workshop")
LIST_PAGES = ["Fallout 4 Magazines", "Fallout 4 Achievements and Trophies", "Fallout 4 Unique Weapons"]


def rows_of(root: Path, pattern: str) -> list[dict]:
    rows = []
    for path in sorted(root.glob(pattern)):
        rows += json.loads(path.read_text(encoding="utf-8")).get("rows", [])
    return rows


def location_names(root: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for row in rows_of(root, "data/locations/*.json"):
        name = row["name"]
        for suffix in SUFFIXES:
            if name.endswith(suffix):
                out.setdefault(name[: -len(suffix)], []).append(row["key"])
                break  # counted rows ("Locations Cleared 12") name no place
    return out


def named(pattern: str, skip_prefix: str = "") -> Callable[[Path], dict[str, list[str]]]:
    def names(root: Path) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for row in rows_of(root, pattern):
            if not (skip_prefix and row["key"].startswith(skip_prefix)):
                out.setdefault(row["name"], []).append(row["key"])
        return out
    return names


def bobblehead_names(root: Path) -> dict[str, list[str]]:
    return {f"{row['name']} (Fallout 4)": [row["key"]] for row in rows_of(root, "data/collectibles/bobbleheads.json")}


def magazine_series(root: Path) -> dict[str, list[str]]:
    """Series name (the in-game item name, e.g. "Astoundingly Awesome Tales") -> its issue rows."""
    out: dict[str, list[str]] = {}
    for row in rows_of(root, "data/collectibles/magazines.json"):
        out.setdefault(row["game"]["name"], []).append(row["key"])
    return out


def list_names(root: Path) -> dict[str, list[str]]:
    return {title: [] for title in LIST_PAGES}


# DLC group -> (list page, section heading or None for the whole page, sub-headings kept or None for all).
# The section is everything under that heading down to the next heading of the same level or higher.
DLC_SOURCES: dict[str, list[tuple[str, str | None]]] = {
    "far_harbor": [("Fallout 4 Quests", "''Far Harbor''"), ("Far Harbor Locations", None),
                   ("Category:Far Harbor marked locations", None), ("Category:Far Harbor settlements", None),
                   ("Category:Far Harbor achievements and trophies", None),
                   ("Far Harbor (add-on)", "Characters"), ("Far Harbor (add-on)", "Locations"),
                   ("Far Harbor (add-on)", "Apparel"), ("Far Harbor (add-on)", "Weapons"),
                   ("Far Harbor (add-on)", "Ammunition"), ("Far Harbor (add-on)", "Quests"),
                   ("Far Harbor (add-on)", "Perks"), ("Far Harbor (add-on)", "Achievements and Trophies")],
}
LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")  # [[Target#part|text]] -> Target


def section(text: str, heading: str | None) -> str:
    """The wikitext under a heading (any level), down to the next heading of that level or higher."""
    if heading is None:
        return text
    m = re.search(r"^(=+)\s*" + re.escape(heading) + r"\s*\1\s*$", text, re.M)
    if not m:
        raise ValueError(f"no section {heading!r}")
    level = len(m.group(1))
    end = re.compile(r"^={1,%d}[^=].*?=+\s*$" % level, re.M).search(text, m.end())
    return text[m.end():end.start() if end else len(text)]


def category_page(title: str) -> dict:
    """A category's member pages, written as a page of [[links]] so it reads like any list page."""
    members: list[str] = []
    params = {"action": "query", "list": "categorymembers", "cmtitle": title, "cmlimit": "500", "cmtype": "page",
              "format": "json", "formatversion": "2"}
    while True:
        req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as response:
            answer = json.loads(response.read().decode("utf-8"))
        time.sleep(DELAY_SECONDS)
        members += [m["title"] for m in answer.get("query", {}).get("categorymembers", [])]
        if "continue" not in answer:
            break
        params.update(answer["continue"])  # the API pages long lists; "continue" says where the next part starts
    print(f"  {title}: {len(members)} pages")
    return {"title": title, "text": "\n".join(f"[[{m}]]" for m in members)}


def dlc_names(group: str) -> Callable[[Path], dict[str, list[str]]]:
    """Every page linked from the DLC's list pages (fetched once into dlc_sources/)."""
    def names(root: Path) -> dict[str, list[str]]:
        (CACHE / "dlc_sources").mkdir(parents=True, exist_ok=True)
        out: dict[str, list[str]] = {}
        for title, heading in DLC_SOURCES[group]:
            path = cache_file("dlc_sources", title)
            if not path.exists():
                page = category_page(title) if title.startswith("Category:") else fetch_all([title])[title]
                path.write_text(json.dumps(page, ensure_ascii=False, indent=1), encoding="utf-8")
            text = json.loads(path.read_text(encoding="utf-8"))["text"] or ""
            for target in LINK.findall(section(text, heading)):
                target = target.strip()
                if target and not re.match(r"(?i)(file|image|category|wikipedia|nukapedia):", target):
                    out.setdefault(target[0].upper() + target[1:], [])
        return out
    return names


# group -> (names, title forms to try for a name, the infobox the page must have or None for any FO4 page)
GROUPS: dict[str, tuple[Callable[[Path], dict[str, list[str]]], Callable[[str], list[str]], str | None]] = {
    "locations": (location_names, lambda n: [n, f"{n} (Fallout 4)", f"{n} (location)", f"{n} (settlement)"], "location"),
    "weapons": (named("data/weapons/*.json"), lambda n: [n, f"{n} (Fallout 4)", f"{n} (weapon)"], "weapon"),
    "quests": (named("data/quests/*.json", skip_prefix="mq."), lambda n: [n, f"{n} (quest)", f"{n} (Fallout 4)"], "quest"),
    "bobbleheads": (bobblehead_names, lambda n: [n, n.replace(" (Fallout 4)", "")], None),
    "magazines": (magazine_series, lambda n: [f"{n} (Fallout 4)", n, n.replace("&", "and"),
                                              f"{n.replace(' and ', ' & ')} (Fallout 4)",
                                              f"{n.removeprefix('The ')} (Fallout 4)"], None),
    "lists": (list_names, lambda n: [n], ""),
    "far_harbor": (dlc_names("far_harbor"), lambda n: [n], None),
}
# The infobox "games" field the pages of a group must list (default: the base game). DLC pages say FO4FH etc.
GAMES = {"far_harbor": r"\bFO4(FH)?\b"}


RENDERED = {"magazines"}  # groups whose pages are also fetched rendered, for tables the wiki builds itself


def cache_file(group: str, title: str) -> Path:
    return CACHE / group / (re.sub(r'[<>:"/\\|?*]', "_", title) + ".json")


def fetch(titles: list[str]) -> dict:
    """One API query: the latest wikitext of up to BATCH pages, following redirects."""
    params = {"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main", "format": "json",
              "formatversion": "2", "redirects": "1", "titles": "|".join(titles)}
    req = urllib.request.Request(API, data=urllib.parse.urlencode(params).encode(), headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def rendered_tables(title: str) -> list[list[str]]:
    """The page as the wiki renders it, reduced to its table rows (each a list of plain-text cells)."""
    params = {"action": "parse", "page": title, "prop": "text", "format": "json", "formatversion": "2"}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as response:
        page = json.loads(response.read().decode("utf-8"))["parse"]["text"]
    time.sleep(DELAY_SECONDS)
    rows = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)
        rows.append([re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in cells])
    return rows


def wikitext_of(page: dict) -> str | None:
    revisions = page.get("revisions") or []
    return revisions[0]["slots"]["main"]["content"] if revisions else None


def page_fits(text: str | None, infobox: str | None, games: str = r"\bFO4\b") -> bool:
    """A Fallout 4 page with the expected infobox (None: any infobox that lists FO4; "": any page at all)."""
    if not text:
        return False
    if infobox == "":
        return True
    if re.search(r"\{\{\s*(disambig|disambiguation)", text, re.I):
        return False
    if infobox and not re.search(r"\{\{\s*Infobox " + infobox + r"\b", text, re.I):
        return False
    m = re.search(r"\|\s*games\s*=([^\n|]*)", text)
    return bool(m and re.search(games, m.group(1)))


def fetch_all(titles: list[str]) -> dict[str, dict]:
    """title asked -> {"title": final page title, "text": wikitext or None}."""
    result: dict[str, dict] = {}
    for start in range(0, len(titles), BATCH):
        chunk = titles[start:start + BATCH]
        query = fetch(chunk).get("query", {})
        # The API reports how each asked title was changed: normalized (case, underscores), then redirected.
        renamed = {n["from"]: n["to"] for n in query.get("normalized", [])}
        redirected = {r["from"]: r["to"] for r in query.get("redirects", [])}
        pages = {p["title"]: p for p in query.get("pages", [])}
        for asked in chunk:
            final = redirected.get(renamed.get(asked, asked), renamed.get(asked, asked))
            page = pages.get(final, {})
            result[asked] = {"title": final, "text": None if page.get("missing") else wikitext_of(page)}
        print(f"  fetched {start + len(chunk)}/{len(titles)}")
        time.sleep(DELAY_SECONDS)
    return result


def scrape(group: str, refresh: bool) -> list[str]:
    """Fetch one group; returns the names without a fitting page."""
    names_of, forms, infobox = GROUPS[group]
    games = GAMES.get(group, r"\bFO4\b")
    names = names_of(ROOT)
    (CACHE / group).mkdir(parents=True, exist_ok=True)
    todo = [n for n in sorted(names) if refresh or not cache_file(group, n).exists()]
    print(f"{group}: {len(names)} pages, {len(todo)} to fetch")
    chosen: dict[str, dict] = {}
    pending = {n: forms(n) for n in todo}
    while pending:  # one round per title form: the first form for all, then the next form for the misses
        asks = {n: candidates[0] for n, candidates in pending.items()}
        got = fetch_all(sorted(set(asks.values())))
        nxt = {}
        for n, title in asks.items():
            if page_fits(got[title]["text"], infobox, games):
                chosen[n] = got[title]
            elif len(pending[n]) > 1:
                nxt[n] = pending[n][1:]
            else:
                chosen[n] = {"title": title, "text": None}
        pending = nxt
    for n, page in chosen.items():
        record = {"asked": n, "keys": names[n], "title": page["title"], "text": page["text"],
                  "fo4": page_fits(page["text"], infobox, games)}
        if group in RENDERED and record["fo4"]:
            record["tables"] = rendered_tables(page["title"])
        cache_file(group, n).write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    return sorted(n for n in names if not json.loads(cache_file(group, n).read_text(encoding="utf-8"))["fo4"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="fetch every page again")
    parser.add_argument("groups", nargs="*", help=f"groups to fetch: {', '.join(GROUPS)} (default: all)")
    args = parser.parse_args()
    unknown = [g for g in args.groups if g not in GROUPS]
    if unknown:
        parser.error(f"unknown group(s): {', '.join(unknown)}")
    for group in args.groups or list(GROUPS):
        missing = scrape(group, args.refresh)
        print(f"{group}: {len(missing)} without a page" + (": " + ", ".join(missing) if missing else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
