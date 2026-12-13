"""Fetch the Fallout wiki (fallout.wiki) pages of every location check, as wikitext, for logic research.

The independent Fallout wiki has a MediaWiki API. This script asks it for the wikitext of each place our
location rows name (data/locations/*.json: "X Discovered", "X Cleared", "X Workshop" -> page "X"), 50 pages per
request, one request per second, and caches every answer in data/dump/wiki/api/ (git-ignored, like the other
saved wiki pages). A page that is not a Fallout 4 page (a disambiguation, or another game's place of the same
name) is tried again as "X (Fallout 4)". Run it again and it only fetches what is not cached yet.

Use:  python tools/wiki_scrape.py            fetch what is missing
      python tools/wiki_scrape.py --refresh  fetch everything again
Then: python tools/wiki_logic.py             evidence report from the cache
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://fallout.wiki/api.php"
CACHE = ROOT / "data" / "dump" / "wiki" / "api"
# A generic client name: no user or project details leave this machine.
USER_AGENT = "FO4-AP-logic-research/1.0 (one-off research script, 1 request/s)"
BATCH = 50          # the API's limit of titles per query for normal users
DELAY_SECONDS = 1.0  # between requests; the wiki is run by volunteers
SUFFIXES = (" Discovered", " Cleared", " Workshop")


def place_names(root: Path) -> dict[str, list[str]]:
    """Wiki title guess -> the location keys that point at it."""
    out: dict[str, list[str]] = {}
    for path in sorted((root / "data" / "locations").glob("*.json")):
        for row in json.loads(path.read_text(encoding="utf-8")).get("rows", []):
            name = row["name"]
            for suffix in SUFFIXES:
                if name.endswith(suffix):
                    name = name[: -len(suffix)]
                    break
            else:
                continue  # counted rows ("Locations Cleared 12") name no place
            out.setdefault(name, []).append(row["key"])
    return out


def cache_file(title: str) -> Path:
    return CACHE / (re.sub(r'[<>:"/\\|?*]', "_", title) + ".json")


def fetch(titles: list[str]) -> dict:
    """One API query: the latest wikitext of up to BATCH pages, following redirects."""
    params = {"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main", "format": "json",
              "formatversion": "2", "redirects": "1", "titles": "|".join(titles)}
    req = urllib.request.Request(API, data=urllib.parse.urlencode(params).encode(), headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def wikitext_of(page: dict) -> str | None:
    revisions = page.get("revisions") or []
    return revisions[0]["slots"]["main"]["content"] if revisions else None


def is_fo4_page(text: str) -> bool:
    """A Fallout 4 location page: its infobox lists FO4 among its games. Disambiguations are not."""
    if re.search(r"\{\{\s*(disambig|disambiguation)", text, re.I):
        return False
    m = re.search(r"\|\s*games\s*=([^\n|]*)", text)
    return bool(m and re.search(r"\bFO4\b", m.group(1)))


def fetch_all(titles: list[str]) -> dict[str, dict]:
    """title asked -> {"title": final page title, "text": wikitext or None}."""
    result: dict[str, dict] = {}
    for start in range(0, len(titles), BATCH):
        chunk = titles[start:start + BATCH]
        data = fetch(chunk)
        query = data.get("query", {})
        # The API reports how each asked title was changed: normalized (case, underscores), then redirected.
        renamed = {n["from"]: n["to"] for n in query.get("normalized", [])}
        redirected = {r["from"]: r["to"] for r in query.get("redirects", [])}
        pages = {p["title"]: p for p in query.get("pages", [])}
        for asked in chunk:
            final = renamed.get(asked, asked)
            final = redirected.get(final, final)
            page = pages.get(final, {})
            result[asked] = {"title": final, "text": None if page.get("missing") else wikitext_of(page)}
        print(f"  fetched {start + len(chunk)}/{len(titles)}")
        time.sleep(DELAY_SECONDS)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="fetch every page again")
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)

    names = place_names(ROOT)
    todo = [n for n in sorted(names) if args.refresh or not cache_file(n).exists()]
    print(f"{len(names)} places, {len(todo)} to fetch")
    first = fetch_all(todo) if todo else {}

    # Second try for pages that are not Fallout 4 location pages.
    retry = {n: f"{n} (Fallout 4)" for n, got in first.items() if not (got["text"] and is_fo4_page(got["text"]))}
    second = fetch_all(sorted(retry.values())) if retry else {}

    for name, got in first.items():
        alt = second.get(retry.get(name, ""), {})
        chosen = alt if alt.get("text") and is_fo4_page(alt["text"]) else got
        record = {"asked": name, "keys": names[name], "title": chosen["title"], "text": chosen["text"],
                  "fo4": bool(chosen["text"] and is_fo4_page(chosen["text"]))}
        cache_file(name).write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")

    missing = [n for n in names if not json.loads(cache_file(n).read_text(encoding="utf-8"))["fo4"]]
    print(f"cached {len(names) - len(missing)} Fallout 4 pages; {len(missing)} without one:")
    for n in sorted(missing):
        print(f"  {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
