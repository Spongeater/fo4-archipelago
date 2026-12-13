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
