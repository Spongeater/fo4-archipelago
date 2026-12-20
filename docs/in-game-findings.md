# In-game findings

Facts confirmed by running the game (runtime 1.11.240, F4SE 0.7.9, UFO4P loaded). Each entry names the test that showed it. Anything not here is still unverified; see the roadmap's "What is verified and what is not" table.

## F4SE messages (phase 0 and 1, 12 Nov 2026)

- `kGameDataReady` passes `data = 1` (a bool in the pointer).
- `kGameLoaded` fires once, at the main menu after data loads. It does **not** fire per save.
- Loading a save sends `kPreLoadGame` then `kPostLoadGame`. The co-save load callback runs between them.
- `kNewGame` fires when a new game starts.
- Messages arrive on various threads, not one fixed game thread.
- Tasks posted with `TaskInterface::AddTask` also ran on varying thread IDs (after a new game: many IDs; after a save load: the startup thread). Tasks never overlapped in our logs. Before item delivery (phase 3) relies on "runs on the main thread", verify what F4SE guarantees here.

## Quest flags, `TESQuest::data.flags` at runtime (phase 1)

| Bit | Meaning (observed) | Evidence |
| --- | --- | --- |
| 0x0001 | Running | Set while MQ101 runs; cleared when it finishes (0xAD01 -> 0x0D02). Cleared on Reveille when skipped. |
| 0x0002 | **Completed** | Set exactly when MQ101 (stage 1000), MQ102 (stage 65) and MQ103 (setstage) completed. |
| 0x0020 | Probably "shown in Pip-Boy/HUD" | Set on quests while active (0x8501 -> 0xAD21 when MQ102 shows). |
| 0x0100 | Run once (matches the record flag) | Present from the start on run-once quests. |

Completion fires while the quest may still run: MQ102 went to 0xA523 (running + completed).

## Detection results (phase 1)

- `quest_completed` detects MQ101 to MQ206, Min00, BoS100, BoS101 and RR101 on a live game and on a catch-up scan.
- **Non-run-once quests can end with flags 0x0000.** MinRecruit00 (The First Step) sat at stage 500 with flags 0x0000 on a save where it was done, so `quest_completed` never fires for it. Min02 (Taking Independence) and MinDefendCastle (Defend the Castle) are also not run-once and are at risk.
- Shattered (MQ203) ends at stage 1100 with flags 0x0D00 (no completed bit). `quest_stage` 1100 fired on a later save.
- Co-save `FOAP/CHKS` v1 round-trips: 2 checks saved, quit, relaunch, 2 loaded, no duplicate CHECK lines.

## Connect and send (phase 2 gate, 12 Nov 2026)

Local MultiServer 0.6.8, apworld installed as a `.apworld` in the stock Launcher.

- New game: War Never Changes, Out of Time and Jewel of the Commonwealth were each sent once and confirmed by the server.
- Server stopped, Unlikely Valentine finished offline, server restarted: on reconnect the server confirmed 3, the DLL resent the 4th (`resending 4 known checks`, `sent 1 check(s)`).
- Quit and reload: `resending 4 known checks`, no `sent` line (all already confirmed).
- Same save against a new seed: `this save belongs to seed … Not sending checks.`
- With no scheme in `sServer`, apclientpp tries `wss://` first. Against a plain local server that fails (`TLS handshake failed` in our log, `400 Bad Request` in the server's), and `ws://` connects about 3 s later. Harmless.
- The connection opens at plugin load, before the main menu. Binding is checked only once a save or new game is ready.

## Receive and deliver (phase 3, 12 Nov 2026)

- On load of a bound save with index 0, the 4 items already on the server were delivered (5 per tick), each once.
- `/send Lucas Caps` from the server console: delivered once; sender shows as "Server", location "Cheat Console".
- Delivery waited while `PauseMenu` and `PipboyMenu` were open and went through on close.
- Reload: `Co-save: loaded 6 received items`, no redelivery. Server restart and reconnect: no redelivery.
- Confirmed by the user: caps went up 25 per delivery and a HUD message showed for each.
- Delivery tasks ran on several different thread IDs (the startup thread and others), like quest polls. `AddObjectToContainer` from those tasks caused no crash.
- `LocationChecks` for a location that is not in the seed (another faction's quest) is silently ignored by the server, so the DLL now filters sends to the seed's missing locations.

## Spike A: collectible bonuses (phase 4, 12 Nov 2026)

Console test by the user (placeatme, pick up, removeitem, removeperk).

- SPECIAL bobblehead (Luck): base Luck went 5 -> 6 on pickup and stayed 6 after the bobblehead was removed.
- Skill bobbleheads: the perk stays after the item is removed (same as SPECIAL).
- Perk magazine: the perk stays after the item is removed; `player.removeperk` takes it away.
- Not yet tested: `removeperk` on a skill-bobblehead perk, and undoing a SPECIAL bobblehead (it changes the base value, not a perk).

Consequence: the bonus is granted by the pickup itself, so a later "give the bonus as an AP item" design must remove it on pickup and grant it on receipt (phase 6).

## Spike 6c-0: undoing collectible bonuses (phase 6, 16 Nov 2026)

Console test by the user.

- Skill bobblehead: `player.removeperk` on its perk (`PerkBobbleheadSmallGuns`) removes it, and it stays removed after a save and load.
- SPECIAL bobblehead: `player.setav luck <old value>` sets the base value back, and it holds after a save and load.
- Magazine whose issues share one perk (Guns and Bullets): `player.removeperk` removes every rank, not one.
- `player.additem` of a bobblehead does not give its bonus, but the Pip-Boy "Bobbleheads collected" stat still goes up.

## 6c first run (16 Nov 2026)

- `Actor::RemovePerk` from the DLL works on the player, but `GetPerkRank` still reports the old rank right after the call; the removal shows a little later (`player.hasperk` was 0 afterwards). Perk changes must be verified on a later tick.
- SPECIAL strip and grant through `SetBaseActorValue` work at once (Luck 5 -> 4 on pickup, 4 -> 5 on receipt).
- `TESContainerChangedEvent` for a pickup: the reference is 0 for a dropped item picked up again, and the reference of the placed world object for an original (Perception Bobblehead: 0x00180A2F). The `uniqueID` stays with an inventory copy through drops, containers and a save and load (a delivered copy kept 21); an original picked up gets a new one. Delivered copies are told apart by it.
- Picking up a dropped bobblehead runs the game's bonus script again (+1 SPECIAL), so bonuses are stripped on every pickup, not only the first.

## Perk slots spike (phase 6e/6f, 17 Nov 2026, Gunslinger)

- The perk chart places a perk by its own condition `GetBaseValue(<SPECIAL>) >= <row>` (Gunslinger: Agility 1); nothing else refers to it. Ranks are chained by Next Perk (NNAM) in a ring (rank 5 -> rank 1); each rank's level is in DATA.
- A new PERK copied from the real rank (FO4AP_ApplyPerkSlots.pas) sits in the original's spot with its name, description and requirements. Setting the original to Playable = False removes it from the chart cleanly.
- The copy shows the generic Vault Boy (thumbs up) instead of the perk's animation.
- Taking the slot sends the check; the real rank granted by AddPerk works as normal and survives a save and load.
- Setting the placeholder's FNAM to the vanilla clip (`Components\VaultBoys\Perks\PerkClip_4a09f.swf`, the same path format as Fallout4.esm's own `...\Isodoped.swf`) does not change the chart: it still shows the generic Vault Boy. The chart finds clips some other way (likely by the perk's own form ID, which is load-order dependent for an ESP). Left generic for now.

## Phase 4a gate (13 Nov 2026)

Fresh seed, unbound save at level 3.

- Catch-up on load: `ItemAcquired: catch-up scan, player holds 0 of 141`, `LevelReached: ... level 3`. After reload: holds 3 of 141, level 11, no duplicate checks.
- `item_acquired` fired once each for a perk magazine, a bobblehead and You're SPECIAL! (it does enter the inventory).
- `LevelIncrease` fires once per level, even for several levels gained at once (3 -> 11 sent 4..11); level 5 and 10 checks fired.
- Delivery waited for `ExamineMenu` (the pick-up/inspect screen for collectibles) and `PipboyMenu`.

## Phase 4b gate: kills (13 Nov 2026)

- `TESDeathEvent` fires twice per death: `dead=false` when dying starts, `dead=true` when dead. Counting only `dead=true` gave one count per kill.
- `actorKiller` is the player reference for the player's own kills; kills by other actors (dogs, hounds) had `killed by player=false`.
- Victim race read from `Actor::race` matched HumanRace, RadRoachRace, MirelurkQueenRace and SupermutantBehemothRace as expected.
- Swan spawned with `placeatme 56B7C` died with a generated base `0xFF001B00`; following the template links reached `DN131_LvlSMBehemothSwan` (0x056B7C), so `actor_killed` fired.
- `...The Harder They Fall` fired at 5/5. Counters (co-save CNTR) round-trip through save and reload.

## Phase 4c gate: holotape games (13 Nov 2026)

- Playing a holotape game from the Pip-Boy sends `TESEquipEvent` with `equipped=true` and the NOTE's form ID (Atomic Command 0x0006167B, Pipfall 0x00072802). Future Retro fired once.
- Weapons send equip and unequip events too (0x0015B043); they are ignored unless listed.

## Quitting to the main menu (seen in the 4c log)

- F4SE sends no message when the player quits to the main menu, but it does call the co-save revert callback, and the quest data resets (MQ101 stage 1000 -> 0).
- Before the fix, the network thread still thought a game was loaded and bound the cleared state to the seed. The revert callback now pauses detectors, delivery and sending until kPostLoadGame or kNewGame. Not yet checked: whether revert ever runs after kNewGame (that would leave a new game paused).

## Phase 4d: Papyrus bridge and spikes B and C (13 Nov 2026)

- F4SE Papyrus registration works: `FO4AP.Log` bound at startup; the start-game-enabled quest `FO4AP_ShimQuest` ran `OnQuestInit` on a new game.
- Spike B: map marker 0x024FBE read `IsMapMarkerVisible=False`, `CanFastTravelToMarker=False` before discovery and both `True` right after (user: "they change instantly"). Discovery can be polled. Plan to use `CanFastTravelToMarker`, because `AddToMap(false)` can show a marker that is not yet discovered.
- `FindAllReferencesOfType(MapMarker 0x10, 30000)` from the player returned only 2 markers, so a full scan needs a marker list, not a radius search.
- Spike C: `Game.QueryStat` returned 0 for all 16 names, but every call was made on a fresh character before any kill. Inconclusive; retest on a save with known Pip-Boy stats.
- Spike C retest on a mid-game save: `Game.QueryStat` returned the same value as the Pip-Boy for every one of the 87 stats (user-confirmed, all correct). Labels come from beside the `sMiscStat*` settings in Fallout4.exe; they include per-faction quest counts and per-holotape-game counts ("Atomic Command Holotape Game").

## Crash: object arrays from a native (13 Nov 2026)

- Returning `std::vector<RE::TESObjectREFR*>` from a native (`FO4AP.GetMarkersToWatch`, as `ObjectReference[]`) crashed the game on the Papyrus VM thread at the first marker poll: CommonLibF4 `PackVariable<TESObjectREFR>` -> `VirtualMachine::CreateObject` -> null read (Addictol log, Fallout4.exe+211EDD0).
- Fix: only plain values cross the bridge. The native returns form IDs (`int[]`); the script resolves them with `Game.GetForm` and reports back by ID. Rule for later natives: do not pass forms or references from C++ to Papyrus until object packing is understood.

## Location discovery gate (13 Nov 2026)

- No crash with the form-ID bridge; console open with polling running was fine. The 20:06 crash log came from the old DLL (installed 20:09).
- Mid-game save: the first poll after load reported Red Rocket, Sanctuary, Concord and Vault 111 within 5 s; Diamond City (not yet found) stayed pending. Catch-up works.
- New game: Vault 111 was reported during the pre-war intro (MQ101 stage 10). Its marker record has Map Flags `11` (visible + can travel to), so `CanFastTravelToMarker` is true from the start. 13 markers in the load order have these flags: base game Vault 75, Vault 111, Mercer Safehouse, Relay Tower, Weatherby Savings & Loan; Far Harbor 6; Nuka-World 2. They need a per-row rule in the phase 5 list (for example a quest-stage gate).
- `rule.after` gate (13 Nov 2026): on a new game, Vault 111 no longer fired during the intro; it fired right after the cryo pod (War Never Changes completed). The other starter locations fired as before. Phase 4 gate passed.

## stat_threshold (phase 5a, 13 Nov 2026)

- Pip-Boy stats polled through the shim (`GetStatsToWatch` string[] / `ReportStat` string+int) worked without issue; string arrays cross the bridge fine.
- Loading a save with 300+ creature kills sent Animal Control (Animals Killed + Creatures Killed) on the first poll; new kills raised the reported count.

## Base-game location list (phase 5a, 14 Nov 2026)

- 238 marked locations on a mid-game save: the number of checks sent on load matched what was expected (user-confirmed), a newly discovered location fired within the poll, and the 5 s poll over the list caused no lag.
- Weatherby Savings & Loan (MS11 Last Voyage of the U.S.S. Constitution): stage 960 is the ending where the ship leaves and the marker appears; stage 1300 is the ending where the ship stays on the roof, and the marker never appears. The check is the marker gated on stage >= 960, or MS11 stage 1300 (row "alternatives").
- The two unnamed "Cave" markers (0x0ADD90, 0x0ADD93) are both in the Glowing Sea. They are "North Cave" and "South Cave"; which is which is a guess until someone checks in-game.
- Added from the unlisted-marker review: The Institute, Combat Zone, Mass Pike Interchange, Hester's Consumer Robotics, Home Plate, Tucker Memorial Bridge. Removed Cambridge Crater (only after an ending); its ID is retired.
- NH&M Freight Depot can be neither discovered nor cleared in play (user, 8h playthrough, Dec 2026): both checks removed, their IDs retired.

## Stat achievements and legendary kills (phase 5, 14 Nov 2026)

- Legendary kills: a save at 0 logged each goal at 0/N on load; the first legendary kill sent Legendary Kill 1 within the 5 s poll.
- Touchdown! (Pip-Boy stat Fatman Deaths, not shown in the Pip-Boy but readable with QueryStat): fired on a self-kill with a Fat Man mini nuke and on a death to a Super Mutant Suicider. MIRV self-kills do not count, which matches vanilla.
- Prankster's Return uses the Pip-Boy stat "Pants Exploded" (found by the user), so it is a stat_threshold row (count 1) under Achievements, not a phase 10 check.

## Workshops unlocked (phase 5, 14 Nov 2026)

- `workshop_owned` (shim polls WorkshopScript.OwnedByPlayer): on a mid-game save the first poll sent all 11 owned settlements, including Farm01 (Tenpines Bluff), Farm02 (Nordhagen Beach) and Farm03 (Oberland Station); the user confirmed the list. Unlocking Coastal Cottage sent its check within the poll.
- Home Plate sets OwnedByPlayer on purchase like any other settlement.
- FO4Edit reports the attached script as `workshopscript` (lower case); the export matches it case-insensitively.

## Cleared locations (phase 5, 14 Nov 2026)

- Per location (`location_cleared`): loading a mid-game save sent 16 checks on the first poll. Several had `cleared=false everCleared=true` (Corvega, The Castle, Starlight Drive In, Sunshine Tidings, USAF Satellite Station Olivia): enemies came back or the location became a settlement, so reading everCleared matters. Clearing Hardware Town sent its check within the poll.
- Counted: with cleared_location_count 20, all 20 "Locations Cleared" checks fired on a save with 21 cleared, so the stat label "Dungeons Cleared" is the Pip-Boy's Locations Cleared.

## Side and misc quests (phase 5, 14 Nov 2026)

- The Combat Zone (CZ) is run-once but never sets its completed flag: at stage 550 the flags went 0xA111 -> 0x8110 (running bit off, completed bit 0x0002 never on). Quests without a Complete Quest stage therefore use quest_stage_done on their success stage, with the completed flag kept as an alternative.
- Greet the Dog (DogmeatQuest, quest_stage_done stage 1) fired on load for a save that already had Dogmeat.
- Message in a Bottle: picking up a bottle message (BOOK) sent its check.

## Unique weapons (phase 6g, 17 Nov 2026)

- Delivered uniques built by the shim (PlaceAtMe of the leveled list, AttachMod, AddItem) arrive with their name and effect.
- Unique IDs do not identify weapon copies: three different delivered uniques all got unique ID 7 (baseID 0x14, the player), a world Cryolator picked up next to a delivered one was reported with the same ID, and a delivered copy's ID changed after a drop. The container event's own unique ID is not the arriving copy's. Delivered uniques are therefore counted (copies held with the name vs. copies delivered) instead of identified.

## Script flags (1.2a, 19 Dec 2026)

- The DLL can read another quest's script from the Papyrus VM: both an auto property (`TamedCreaturesAchievementDone`) and a plain script variable (`bArenaFightAchievementDone`) read `false` after a load. Instigator's flag was seen turning true and sent its check.

## Vault-Tec Workshop hides Quincy Quarries (1.2c)

- DLCworkshop03.esm gives the Quincy Quarries map marker the Vault 88 marker as enable parent, set to the opposite state. Once Vault 88's marker appears, Quincy Quarries can no longer be discovered, in any seed on a game with the DLC. Its check now accepts the Vault 88 marker too. It is the only base check whose placed reference any DLC changes this way.

## Vault-Tec Workshop story (1.2c, 19 Dec 2026)

- A new seed with Vault-Tec Workshop as the goal ran from Vault-Tec Calling to Lady Luck: all 8 quests, Vault 88 Discovered, Vault 88 Workshop, Vault Dweller and Oversight sent their checks, and the goal was reported after Lady Luck. Time Out (Contraptions Workshop) works too.
- Quincy Quarries was discovered by its own marker in that run; a later test confirmed the Vault 88 stand-in, along with University Point Pharmacy Discovered and the Barstow warning.
