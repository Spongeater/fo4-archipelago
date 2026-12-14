# esp

`FO4Archipelago.esp` (records and gating conditions, no logic) and later the Papyrus shim sources.

The ESP is authored in FO4Edit and committed as a binary. Phase 0 version: empty, full ESP (not ESL-flagged), master `Fallout4.esm`.

## DLC ESPs

`FO4Archipelago.esp` masters only `Fallout4.esm`, so it works without any DLC. Anything that has to point into a
DLC lives in a small ESL-flagged ESP for that DLC (`FO4Archipelago - Far Harbor.esp`, `FO4Archipelago -
Nuka-World.esp`, ...), mastering `Fallout4.esm`, the DLC and `FO4Archipelago.esp`. The release's FOMOD installs
each one only when its DLC is active.

The Apply scripts copy the winning version of a record, which can carry a DLC's edits (for example a perk's Next
Perk pointing at a DLC rank). **After running any Apply script, run `FO4AP_SplitDLC`**: it moves those references
into the DLC ESPs and puts `Fallout4.esm`'s values back. Running it when there is nothing to move changes nothing.
`python -m unittest tools.tests.test_esp_story` and `tools/package.py` both refuse DLC masters on the main ESP.

### DLC perk ranks

A DLC that adds ranks to vanilla perks (Far Harbor: Action Boy/Girl 3, Critical Banker 4, Lone Wanderer 4,
Strong Back 5, Rad Resistant 4, Scrapper 3, Night Person 3) gets slot placeholders in `FO4Archipelago.esp` like
the base ranks, but with Playable = False: without the DLC the chart is unchanged. The DLC's ESP turns them on,
links them into the perk's chain, raises the rank counts and hides the real DLC ranks. `FO4AP_ApplyPerkSlots`
does all of it from `FO4AP_perk_slots.tsv` (lines whose target is the DLC ESP); load the DLC ESP before running it,
then run `FO4AP_SplitDLC`.
