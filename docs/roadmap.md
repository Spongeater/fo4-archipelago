# Fallout 4 Archipelago: Roadmap (restart, base game first)

Nov 12, 2026 · @Lucas Renck

## Goals and design rules

The restart works if one real check runs end to end early (finishing a main quest sends its location) and every later feature is a table row plus, at most, one small new class. Each phase below ends in something you can test in game.

Rules, in priority order:

1. **Detectors are plug-ins.** Each way of noticing something (quest done, item picked up, enemy killed) is one small class behind a common interface, registered in one list. Adding a hook never touches the connection, queue or delivery code.
2. **Content is data.** A location or item is a row with a stable string key, a detection rule and a game reference. Adding a quest means adding a row.
3. **The DLL decides; the ESP and Papyrus react.** The DLL owns the Archipelago connection, counters, saved state and item delivery. The ESP holds records and gating conditions that read globals the DLL sets. Papyrus is only for state that lives in scripts (workshops, companions) and stays a thin shim that calls DLL native functions.
4. **One data source feeds both sides.** A JSON set in the repo generates the C++ tables and the apworld tables, so game references, AP IDs and logic cannot drift apart.
5. **IDs never move.** AP IDs come from an append-only registry. Game references are plugin name plus local form ID.
6. **Thin slices.** Detect, then send, then receive, then gate. A system can sit at v1 for several phases and be overhauled later (maturity table in the phase section).
7. **Fail soft.** A form that does not resolve (missing DLC, odd load order) is logged and skipped, never a crash.

Claude Code writes the code and the generators. Each phase gate is an in-game test recipe, which is the part you run.

## Architecture

&#91;embedded content: architecture · 3 groups, 9 parts\]

Checks flow right: detectors fill the saved queue and the client thread sends it. Items flow back left: the server hands them to delivery, which adds forms to the game or sets globals the ESP reads. Papyrus shims call into the DLL for the few things only scripts can see. One JSON set builds both the DLL tables and the apworld.

Threading: the client thread owns the Archipelago connection and nothing else touches it. It passes checks out and items in through queues, and the game thread drains the item queue through the F4SE task interface.

## Data model

Every check is one JSON row with a stable key. A build step turns the rows into a generated C++ header for the DLL and a generated Python module for the apworld, so adding content is a data edit.

```json
{
  "key": "mq.out_of_time",
  "name": "Out of Time",
  "kind": "location",
  "game": { "edid": "MQ102", "form": "Fallout4.esm:0x<local id from xEdit>" },
  "rule": { "kind": "quest_completed" },
  "logic": { "region": "commonwealth", "requires": [] },
  "dlc": "base"
}
```

| Field | Purpose |
| --- | --- |
| key | Stable name used by the DLL, the apworld and the registry. Never renamed. |
| ap\_id | Assigned once from the append-only registry (ids.json). Never reused or changed. |
| game.form | Plugin name plus local form ID, resolved at game-data-ready with TESDataHandler::LookupForm. A miss is logged and skipped. |
| rule | Names the detector and its parameters. |
| logic | Region and required item keys, read by the apworld only. |
| dlc | Lets whole tables be skipped when a master is not loaded. |

Detector kinds. Adding a row of an existing kind is data only; a new kind is one new class.

| Rule kind | How it is detected | Phase |
| --- | --- | --- |
| quest\_completed | Poll the quest's completed flag | 1 |
| quest\_stage | Poll current stage; later a SetStage hook or Papyrus OnStageSet | 5 |
| item\_acquired | Container-changed event on the player, filtered by a form list | 4 |
| actor\_killed | Death event, matched on base form (Swan) | 4 |
| kill\_count | Death event plus a saved counter and filter (Masshole, legendary kills) | 4 |
| level\_reached | Level-increase event | 4 |
| item\_equipped | Equip event (holotape games) | 4 |
| marker\_discovered | Papyrus shim over map-marker visibility | 4 |
| stat\_threshold | Papyrus tracked-stat event | 4 |
| counter | Quest-completed events from a form list plus a saved counter (radiant quests) | 5 |

IDs. The registry is the source of truth. Inside it, give base game and each DLC its own numeric block (for example 100,000 per block) so DLC additions are easy to read and never shift existing IDs.

Saved state (F4SE co-save): seed name, slot name, received-item index, sent-check set, counters. On load the DLL compares the saved seed to the server's and refuses to deliver items on a mismatch.

Slot data from the apworld carries the option values and a data version. The DLL stores it and exposes the options to detectors and to the ESP through globals.

## Roadmap

Phase 1 comes first by your choice: main-quest detection runs with no network, so the riskiest unknown (how quests actually finish in the engine) is settled before connection work starts.

&#91;embedded content: roadmap · 10 phases, 10 gates\]

Each diamond is the in-game test that closes a phase. Details for phases 0 to 3, and a scoped list for 4 to 9, are in the next section.

## Phase details

Phases 0 to 3 are specified in full because they come next. Later phases are scoped and get the same treatment when reached.

### Phase 0: Skeleton

- Repo layout: `plugin/` (DLL), `esp/` (ESP plus Papyrus sources), `data/` (JSON), `tools/` (generators, xEdit scripts), `apworld/`.
- DLL modules: `core` (entry point, F4SE listeners), `detect` (detector interface and registry), `state` (queues, co-save), `net` (Archipelago thread), `deliver` (item handling), `generated` (tables).
- Logging, an INI settings file, and a messaging listener that logs kPostLoad, kGameDataReady, kNewGame and kGameLoaded.
- An empty ESP deployed beside the DLL, so the pair is proven early.
- **Done when** both load and the log shows the game version (1.11.240 expected) and which DLC masters are present.

### Phase 1: Main-quest detection (log only, no network)

1. An xEdit script exports every QUST record to CSV: editor ID, plugin, local ID, name, start-enabled and run-once flags.
2. Hand-curate `main_quests.json`. For each quest, log what the game does when it finishes, then choose `quest_completed` (flag) or `quest_stage` (a specific stage).
3. Define the detector interface (start, on game loaded, stop; emits a check event with a key) and the registry.
4. QuestDetector polls once a second. A timer thread posts a task to the game thread through the F4SE task interface; the task compares each tracked quest's flags and stage with the last seen values and fires when a quest becomes completed. Polling comes first because CommonLibF4 defines the quest-change event type but exposes no event source for it, so there is nothing to attach to yet. The interface hides this, so the internals can be swapped later.
5. On game load, run a catch-up scan so quests finished earlier still fire. This is safe because the queue ignores duplicates.
6. CheckQueue: a de-duplicating set saved in the co-save. A log sink consumes it.

**Done when**, on a new game, each early main quest logs exactly once; the same holds after save, quit and reload; `setstage` from the console on an unfinished quest fires it; and a quest finished before the mod was installed fires on the catch-up scan.

### Phase 2: Connect and send checks

1. Add apclientpp as a submodule. Its events fire only inside `poll()`, and other threads must not touch the client, so one network thread owns it and talks to the game thread through two queues.
2. Connection state machine and INI settings (server, slot, password). Connect with items\_handling 7 (everything arrives from the server, including your own world's items) and slot data on.
3. Handlers: slot connected (store slot data, compare seed name), slot refused (log the reason), socket errors (retry with backoff).
4. Send the CheckQueue through LocationChecks. apclientpp only holds unsent checks in memory, so keep each queue entry until the server reports it checked.
5. Apworld v0 (see the apworld section): one game, main-quest locations, one filler item, goal set to the last main quest.
6. Local loop: generate a seed and run the Archipelago server on your machine; write the commands into the repo README.

**Done when** finishing a main quest shows its location as checked on the server; a quest finished while disconnected is sent on reconnect; and reloading a save causes no duplicate sends.

### Phase 3: Receive and deliver items

1. Item table: key, AP ID and a handler. Start with one handler type, add-form (caps, ammo).
2. Inbound items go into a queue. A game-thread task delivers them only when it is safe (not loading, no menu open, player alive) and waits otherwise.
3. Save the received-item index in the co-save. The server resends everything on reconnect, so skip anything below the index.
4. Show a HUD message per item, using the sender and item names from the data package.

**Done when** a filler item sent from a second slot arrives once, is still counted after reload, and is not duplicated after a reconnect.

### Phases 4 to 9, scoped

- **4 Simple detectors and two spikes.** Spike A: pick up a perk magazine and a bobblehead from the world, remove the item at once, and check whether the permanent bonus stays. The seven SPECIAL bobbleheads raise the base stat itself, so check the actual SPECIAL value as well as perks; the other 13 are skill bonuses. If it does, remove the perk (Actor::RemovePerk exists) and grant it again when the AP item arrives. Spike B: location discovery, through a Papyrus shim calling IsMapMarkerVisible on a marker list (plus a fast-travel check if FO4 has one), because CommonLibF4 does not lay out the map-marker data. Then the detectors: bobbleheads, magazines, level goals, Swan, kill counts, legendary kills, holotape games, discoveries, Pip-Boy stat thresholds.
- **5 Bulk quest data.** Side, misc, radiant counters, affinity quests. Same rule as phase 1: write the list by hand from the wiki and your own knowledge, then validate each entry against the game data (form ID, display name, completion stage). A review report lists quest records that are not on the list, so manager quests are skipped on purpose and real misc quests are not missed. Decide before starting whether the Unofficial Patch is a hard dependency. Triage quest bugs per quest, and record in each row which choices make it impossible (`dies_when`) for phase 7. For scale, the Fallout wiki counts 191 base-game quests.
- **6 ESP and gating.** Generate perk-rank conditions with an xEdit script (one global per perk, rank N requires the global to be at least N). Companion soft unlock. Story gates for Kellogg's key and the Courser chip, built both ways on one item (ESP stage patch, and a DLL veto on SetStage) before choosing. Legendary weapon items. Apworld regions and access rules. An item is marked progression only if the game really enforces it.
- **7 Quality of life.** Auto-send checks for dead quests from the `dies_when` rules, faction kick-out guard, legendary spawner, MCM connection panel.
- **8 Harden and release.** Apworld tests, a full seeded base-game run, co-save versioning, packaging and setup docs.
- **9 DLC.** One data set per DLC, companions, faction rules, ID blocks.

### System maturity

Each system ships thin and is overhauled when its phase arrives.

| System | v1 | Overhaul |
| --- | --- | --- |
| Quest detection | Polling, completed flag only (phase 1) | Stage rules, SetStage hook or Papyrus shim, counters (phase 5) |
| Check queue | De-duplicated set in the co-save (phase 1) | Entries cleared only when the server confirms (phase 2) |
| AP connection | One slot, INI settings, simple retry (phase 2) | MCM status and buttons, backoff, error display (phase 7) |
| Item delivery | Add-form filler only (phase 3) | Per-item handlers: weapons, perks, companions. Hold all items until Out of Time (MQ102) reaches stage 10: the player's inventory is wiped before that point, so anything given earlier is lost (phase 6) |
| Data pipeline | Hand-written JSON, generated DLL header (phase 1) | Apworld generated from the same JSON, drift check (phase 2), DLC blocks (phase 9) |
| Gating | None (phases 1 to 5) | ESP globals, perk conditions, story gates (phase 6) |
| Apworld logic | Flat, everything reachable (phase 2) | Regions and access rules (phase 6) |
| Persistence | Seed, slot, item index, sent set (phase 2) | Versioned records and migration (phase 8) |

## Archipelago options

The options live in the apworld and reach the DLL through slot data. Each DLC option is registered from the start and does nothing until phase 9.

**Goals.** A goal is an OptionSet, so any mix works: base game only, one DLC only, base game plus Far Harbor, or all of them. At least one is required. Each goal is an event location, and the seed is complete when every chosen goal has fired.

| Goal | Fires when | Notes |
| --- | --- | --- |
| Base game | The final quest of the chosen faction is complete | Faction comes from base\_game\_faction. The exact quest per faction is read from game data in phase 1. |
| Far Harbor | Close to Home is complete | Gets its own faction option when it is added. |
| Nuka-World | Power Play or Open Season is complete | Which one follows nuka\_world\_faction. Assumed: Raiders = Power Play, Minutemen = Open Season. |
| Vault-Tec Workshop | Lady Luck and Explore Vault 88 are both complete | Two quests, so the goal fires on the second one. |
| Automatron | Restoring Order is complete |  |

**Factions.** base\_game\_faction is Brotherhood, Institute, Railroad or Minutemen. nuka\_world\_faction is Raiders or Minutemen. All of these are one mechanism: locations carry an exclusive\_to tag, so Far Harbor's factions are data later, not new code.

**Location toggles.** Every location type except main quests gets a Toggle. The counted types (radiant quests, kills, legendary kills) also get a Range. The apworld rebuilds the location and filler pools from them.

**Exclusive faction quests.** One toggle for the three factions you did not pick. Off: no checks exist for them, so with Brotherhood there are no Institute quests, no Railroad quests except Road to Freedom, and no Minutemen quests past Old Guns. On: the checks exist. Each one holds an item like any other check, and is sent automatically the instant its quest becomes impossible. They are marked EXCLUDED so that no required item waits behind one.

**DeathLink.** A toggle, plus an amnesty Range: every N deaths sends one. A death caused by an incoming DeathLink never sends one back and never counts toward amnesty, which prevents echo loops.

**Cause strings.** The cause field comes from a random template in a JSON file in the mod folder, with defaults baked in.

| Placeholder | Filled with | Template is skipped when |
| --- | --- | --- |
| slotname | Your slot name | Never |
| level | Player level | Never |
| killer | Name of the actor that killed you | No killer (fall, radiation, splash) |
| location | Current location name | The cell has no named location |
| worldspace | Current worldspace | Never |
| randomslotname | A random other player slot on the server | Solo seed |
| randomservergame | The game of a random other slot | Solo seed |
| companionname | Current companion | No companion |

One rule covers every case: a template is only picked if all of its placeholders can be filled right now. If randomslotname and randomservergame appear in the same string, they come from the same slot. apclientpp has get\_players() and get\_player\_game() for this.

**Still to decide.** Soft or hard faction exclusion (soft: the player can still do the quests, no checks are sent; hard: the mod blocks them). Whether the DLC content set is separate from the goals, with goals required to be a subset. Whether incoming amnesty (ignore the first N received) is also wanted. Confirm the Nuka-World quest mapping above.

## Apworld plan

The apworld is a valid but minimal world from phase 2, and it grows by reading the same generated data as the DLL. Archipelago's world API takes a World class per game, options as a dataclass, and location and item name-to-ID tables; the layout below follows that.

- `__init__.py`: the World and WebWorld classes.
- `items.py`, `locations.py`: name-to-ID tables built from the generated data.
- `options.py`: the option dataclass.
- `rules.py`: regions and access rules (empty until phase 6).
- `data/`: generated from the repo's JSON. Never hand-edited.
- `test/`, `docs/`: tests and the game and setup pages.

How it grows:

| Phase | Apworld change |
| --- | --- |
| 2 | Game "Fallout 4", main-quest locations, one filler item, goal is the last main quest. Slot data carries a data version and the option values. |
| 3 | Item classification (filler, useful), caps and ammo pools, filler weights. |
| 4 and 5 | One include toggle per location category. Ranges for counted goals (radiant quests, legendary kills, level goal). |
| 6 | Regions and access rules. Progression items for story gates. A progressive-perk item per perk. Companion mode option. Legendary weapons as useful items. |
| 7 | Locations that can become impossible are excluded from holding progression, because the mod may send them early. |
| 8 | Test suite, packaging script, YAML template. |
| 9 | One include toggle per DLC. |

Logic rules:

- An item is progression only if the game enforces it. Anything the ESP gates must be in logic; anything logic requires must be enforced in game.
- The soft-unlock companion mode keeps companions useful rather than progression. The hard-gate mode makes them progression, because the affinity-quest locations then depend on them.
- If the end faction becomes a YAML option, the generator can remove dead locations up front. If it stays a free in-game choice, the auto-send rules cover it.

Tests, from phase 2: every location reachable with all items, fill succeeds, names and IDs unique, the registry has no changed or reused IDs, and regenerating the data produces no diff against what is committed.

## What is verified and what is not

I read the CommonLibF4 source (commit 7c8c6f8, 22 Sep 2026), the apclientpp source, and the Creation Kit wiki. Anything in the right-hand column is a test for Claude Code to run before relying on it.

| Topic | Confirmed | Still unverified, and the plan |
| --- | --- | --- |
| Quest change events | CommonLibF4 defines the quest event type (it includes a stage-change kind) but has no accessor for its event source. The stage events appear only as internal type IDs. | Poll in phase 1. Later options: Papyrus OnStageSet (documented on the CK wiki) or a hook on TESQuest::SetStage (the ID is in the library). |
| Quest completion flag | The quest flags include completed and failed, and the quest object holds its current stage. | Whether every main quest sets completed when it ends. Log each one in phase 1. |
| Ready-made event sources | Deaths (with killer), container changes, location cleared, level increase, perk point increase, game load, equip, activate, hit. | How to tell that a dying actor is legendary. Test with a real kill. |
| Map-marker discovery | The marker data type is only forward-declared. A marker-state event with a discovered flag exists but has no source accessor. Papyrus IsMapMarkerVisible is documented for FO4. | An older forum post (game unclear) reports IsMapMarkerVisible being true before discovery. The Skyrim wiki pairs it with CanFastTravelToMarker; whether FO4 has that call is unverified. Test in spike B. |
| Pip-Boy stat counters | The wiki lists FO4 stats (Locations Discovered, Quests Completed, main, side and misc counts, People Killed, and more) and documents RegisterForTrackedStatsEvent with a threshold. | Whether Game.QueryStat exists in FO4 (the page I found was the Skyrim one). |
| Pickup bonus for magazines and bobbleheads | You report FO4 grants these on pickup. Actor::AddPerk and RemovePerk exist in CommonLibF4. | Whether removing the item leaves the bonus, and whether RemovePerk undoes it cleanly. SPECIAL bobbleheads change the base stat, so compare stat values. Spike A in phase 4. |
| Papyrus bridge | The Papyrus interface hands the plugin the VM to bind native functions. Registration helpers exist for events that scripts register for and are saved with the game. | Not yet tried. |
| Co-save | The serialization interface is present (unique ID, save, load and revert callbacks, records). | Record layout and versioning are designed in phase 2. |
| apclientpp | Poll-driven. Events fire inside poll. Callers do their own threading. Unsent checks are queued in memory only. | Behavior on abrupt disconnects. Test in phase 2. |
| MCM text entry | I found no text-input control. A Nexus comment says a mod broke for lack of a text input menu. A third-party in-game panel is documented only for 1.10.163, not your 1.11.240. | Start with an INI file plus MCM status and buttons. Confirm in the MCM docs before building anything custom. |
| SetStage veto | Untested idea. | Quests could be left half-set, and other scripts may expect side effects. Prototype on one item in phase 6 before committing. |
| Address IDs on 1.11.240 | CommonLibF4 resolves IDs at runtime. | Every ID the plugin uses must fail soft with a log line. |

Known project risks: misc-quest bugs (the reason quests were cut last time), the Unofficial Patch changing quest behavior, and Mod Organizer keeping its own copy of an INI in its overwrite folder, which already hid live edits once. Write settings paths into the README and log which file was loaded.

## Open decisions

Each has a recommendation so work is not blocked while you decide.

- [x] **Bind each save to one slot and seed?** Recommended yes. The co-save stores the seed name and refuses delivery on a mismatch. Needed by phase 2.
- [x] **Unofficial Patch as a hard dependency?** Recommended yes, decided before phase 5, because it changes quest behavior and therefore the detection rules.
- [x] **Quest granularity.** Recommended: one location per quest completion, with a stage check only for quests that have no clean completion.
- [x] **Perk model.** If the item is "unlock perk X", the location should not be "take perk X". Pick something like "nth perk chosen" or level-based locations. Decided: the level-up perk menu holds placeholder perks that have no effect and only grant checks, as in the last attempt. The real perks arrive as progressive items.
- [x] **Companion default.** Recommended: soft unlock by default (item recruits the companion, or gives 250 caps if you already have them), hard gate as an option.
- [ ] **Story-gate method.** ESP stage patch or a DLL veto on SetStage. Decide after the phase 6 prototype.
- [x] **DLC from day one.** Recommended: reserve ID blocks and a per-DLC toggle now, content later.
- [x] **Goal.** The last main quest, a specific faction ending, or an option. Phase 2 uses the last main quest as a placeholder.

## Sources

- [CommonLibF4 source](https://github.com/libxse/commonlibf4), read at commit 7c8c6f8 (22 Sep 2026): event types, quest and flag structures, F4SE interfaces, form lookup.
- [apclientpp](https://github.com/black-sliver/apclientpp): connection, handlers, polling and threading notes.
- [Archipelago world API](https://github.com/ArchipelagoMW/Archipelago/blob/main/docs/world%20api.md): World, options and location structure.
- Creation Kit wiki: [OnStageSet](https://falloutck.uesp.net/wiki/OnStageSet_-_Quest), [remote event registration](https://falloutck.uesp.net/wiki/Remote_Papyrus_Event_Registration), [IsMapMarkerVisible](https://falloutck.uesp.net/wiki/IsMapMarkerVisible), [IncrementStat stat list](https://falloutck.uesp.net/wiki/IncrementStat_-_Game), [RegisterForTrackedStatsEvent](https://falloutck.uesp.net/wiki/RegisterForTrackedStatsEvent_-_Form).
- [Fallout 4 quests (Fallout wiki)](https://fallout.fandom.com/wiki/Fallout_4_quests): 191 base-game quests.
- Nexus: [Mod Configuration Menu](https://www.nexusmods.com/fallout4/mods/21497), [a comment on the lack of a text input menu](https://www.nexusmods.com/fallout4/mods/87074?tab=posts), [F4SE Menu Framework](https://www.nexusmods.com/fallout4/mods/105090).

Research date: 12 Nov 2026.
