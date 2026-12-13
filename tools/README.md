# tools

Generators (JSON to C++ header and apworld tables) and FO4Edit scripts (phase 1+).

`package.py` builds a release into `build/release/` (see the main README, Release).

`wiki_scrape.py` fetches the Fallout wiki (fallout.wiki) page of every place a location row names, through the
wiki's MediaWiki API (50 pages per request, 1 request per second), into `data/dump/wiki/api/` (git-ignored).
`wiki_logic.py` reads that cache and writes `data/reports/wiki_logic_review.md`: per place, the quests the wiki links
to it and the sentences about access (quest-only areas, locks, keys). It decides nothing; logic that comes of it
is written into `logic.requires` by hand, with the evidence in `logic.notes`.
