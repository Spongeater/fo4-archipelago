# tools

Generators (JSON to C++ header and apworld tables) and FO4Edit scripts (phase 1+).

`package.py` builds a release into `build/release/` (see docs/development.md, Release).

`wiki_scrape.py` fetches Fallout wiki (fallout.wiki) pages for our rows through the wiki's MediaWiki API (50 pages
per request, 1 request per second) into `data/dump/wiki/api/<group>/` (git-ignored). Groups: locations, weapons,
quests, bobbleheads, magazines (series pages, also fetched rendered for their issue tables: location and form ID
per issue) and lists. `python tools/wiki_scrape.py weapons` fetches one group; `--refresh` fetches again.
`wiki_logic.py` reads that cache and writes `data/reports/wiki_logic_review.md`: per place, the quests the wiki links
to it and the sentences about access (quest-only areas, locks, keys). It decides nothing; logic that comes of it
is written into `logic.requires` by hand, with the evidence in `logic.notes`.
DLC groups (`far_harbor`) have no rows to start from: they fetch every page linked from the wiki's lists and
categories for that DLC (`DLC_SOURCES`). `dlc_research.py far_harbor` then writes
`data/reports/far_harbor_research.md`: each quest page against its dump record (EDID, name, complete and fail
stages), the main quest links, the DLC's quest records no page points at, its map markers and workshops, and the
other pages by infobox. Reference only: the DLC's lists are still written by hand.
