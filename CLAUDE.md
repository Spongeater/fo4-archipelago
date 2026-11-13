# Fallout 4 Archipelago (restart)

Archipelago (AP) multiworld integration for Fallout 4, base game first, DLC later.
Target game version: 1.11.240. Owner: Lucas (publishes apworlds as "Spongeater").

The full plan is `docs/roadmap.md`. Read it before starting any phase. If this file and the roadmap disagree, stop and ask.

## Components

1. **F4SE plugin (C++ DLL, CommonLibF4).** Owns the AP connection, detectors, counters, saved state and item delivery.
2. **ESP plugin.** Holds records and gating conditions that read globals the DLL sets (perk conditions, dialogue conditions). No logic of its own.
3. **Papyrus shim.** Thin. Only for state that lives in scripts (workshops, companions, map-marker visibility, OnStageSet, tracked stats). It calls DLL natives and holds no AP logic.
4. **Apworld (Python).** Options, item and location tables, rules, `fill_slot_data`, tests.

Allowed helpers: Workshop Framework, Unofficial Fallout 4 Patch (decision on it as a hard dependency is due before phase 5). Patching quest scripts is allowed when a quest would otherwise become impossible.

## Rules that must not drift

- The DLL is the single owner of AP state. Papyrus never talks to AP.
- **Data-driven.** Every check is a row with a stable string key, a detector kind and its parameters. Adding a quest, location or DLC item must be a data change, not a code change. New behavior = a new detector plug-in registered in the detector registry, not edits to existing ones.
- **Quest lists are hand-curated.** The xEdit export of QUST records is reference only: it includes manager quests (for example MinutemenCentral) that are not quests in the gameplay sense. A quest becomes a location only if it is on a hand-written list. Validate each entry against the game data (form ID, display name, completion stage) and produce a review report of quest records not on the list. Never generate locations from the dump.
- **One shared JSON** is the source for both the C++ header and the apworld tables. Generate, never hand-copy.
- **IDs.** The AP ID registry is append-only. Never renumber, never reuse. Reserve ID blocks per content pack (base game, each DLC).
- **Forms** are referenced as plugin name + local form ID and resolved with `TESDataHandler::LookupForm(rawFormID, modName)`. Never hard-code load-order-dependent IDs.
- **Saved state** goes in the F4SE co-save (`SerializationInterface`): seed name, slot name, received-item index, sent-check set, counters. A save is bound to one slot and seed; refuse delivery on a mismatch.
- **Threading.** apclientpp is poll-driven and events fire inside `poll()`. Queue results and apply them on the game thread with `TaskInterface::AddTask`. Unsent checks are only queued in memory by apclientpp, so persist them ourselves.
- Systems may start partial and be overhauled later. Keep the interface stable, replace the inside.

## Naming

- Use **Vault-Tec Workshop** for that DLC. Never "Vault 88 content".
- It is **Automatron**, not "Automotron".

## Options (apworld) in one paragraph

Goals are an OptionSet (base game, Far Harbor, Nuka-World, Vault-Tec Workshop, Automatron), at least one required, each an event location, seed complete when every chosen goal has fired. `base_game_faction` (Brotherhood, Institute, Railroad, Minutemen) and `nuka_world_faction` (Raiders, Minutemen) use one shared mechanism: locations carry an `exclusive_to` tag. Every location type except main quests is a Toggle (counted types also get a Range). Exclusive faction quests for the non-chosen factions are a toggle: off = no checks, on = checks exist, hold items, are EXCLUDED, and are sent automatically the instant they become impossible. DeathLink has amnesty (every N deaths sends one), a loop guard (deaths caused by an incoming DeathLink never send or count), and cause strings from a JSON template file with placeholders; a template is only picked if every placeholder can be filled right now. Details are in the roadmap's "Archipelago options" section.

## Verified vs unverified

Check the roadmap's "What is verified and what is not" table before building on an API. Known gaps in CommonLibF4 (commit 7c8c6f8):

- No event source for `TESQuestEvent`; quest detection starts as log-only polling of `currentStage` and quest flags.
- Map-marker data is only forward-declared; location discovery goes through a Papyrus shim.
- `TESTrackedStatsEvent` and `TravelMarkerStateChange` have no source.
- Unverified for FO4: whether picking up and removing a perk magazine or bobblehead keeps the bonus, and whether `RemovePerk` undoes it. SPECIAL bobbleheads change the base stat, so compare stat values. This is Spike A in phase 4.

Do not describe anything as working in-game unless it was run in-game. You cannot run Fallout 4. Say "builds and passes tests" or "needs an in-game test" instead.

## Workflow

- Work one roadmap phase at a time. Each phase has a "Done when" gate; stop at the gate and report what the user must test in-game.
- Before coding a phase, post a short plan and wait for approval.
- Phase order: 0 skeleton and build, 1 main-quest detection (log only), 2 connect and send, 3 receive and deliver items, 4 simple detectors and spikes, 5 bulk quests, 6 ESP and gating, 7 QOL, 8 harden and release, 9 DLC.
- Keep the apworld tests (WorldTestBase) passing; add a test with every new option.
- Reference clones live in `refs/` and are read-only: `refs/commonlibf4`, `refs/apclientpp`. Read them instead of guessing signatures.
- Keep commits small and scoped to one phase item. Do not add generated files by hand.

## About the user

Lucas knows GDScript, Papyrus, C# and Lua well and is new to writing C++ and Python. When a C++ or Python construct is non-obvious, add a one-line comment or note, and compare it to GDScript if it helps. Do not bury him in explanation, and do not change the architecture above to make code simpler.
