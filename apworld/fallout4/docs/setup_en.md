# Fallout 4 setup guide

## Requirements

- Fallout 4 on runtime **1.11.240** (the current Steam version). DLC are only needed if you
  include them in your options. Available now: Far Harbor, Wasteland Workshop, Contraptions Workshop and
  Vault-Tec Workshop.
- [F4SE](https://f4se.silverlock.org) 0.7.9 or later for that runtime.
- [Address Library for F4SE Plugins](https://www.nexusmods.com/fallout4/mods/47327).
- [Mod Configuration Menu](https://www.nexusmods.com/fallout4/mods/21497).
- The **FO4Archipelago** mod zip and `fallout4.apworld` from the release.

## Recommended

- [Unofficial Fallout 4 Patch](https://www.nexusmods.com/fallout4/mods/4598). Not needed by this mod (and it
  needs every DLC), but it fixes many quest bugs.
- [Addictol](https://www.nexusmods.com/fallout4/mods/84214). Fixes many different engine bugs.
- [Community Fixes Merged](https://www.nexusmods.com/fallout4/mods/74945). Fixes several different bugs.
- [High FPS Physics Fix](https://www.nexusmods.com/fallout4/mods/44798). Allows the game to run somewhat well past 60 FPS.
- [Cell Offset Generator](https://www.nexusmods.com/fallout4/mods/104454). Improves cell loading times. You must set this "bEnableMenu = false" in the "CellOffsetGenerator.toml" next to the DLL to prevent a bug where dialogue only plays while the game is paused.
- [Raze My Settlement](https://www.nexusmods.com/fallout4/mods/39948). Makes scrapping settlements quick and easy so you can spend the time getting checks.

## Installing

1. Install F4SE, Address Library and MCM as their pages describe.
2. Install the FO4Archipelago zip with your mod manager (Mod Organizer 2: Install a new mod from archive) and
   enable `FO4Archipelago.esp`. The installer adds a small extra ESP for some of the DLC you have
   (`FO4Archipelago - Far Harbor.esp`, for example); enable those too. The three workshop DLC need none.
   Installing by hand: copy the contents of `Core` into `Data`, plus the ESP in `DLC` for each DLC you own.
3. Install the apworld: double-click `fallout4.apworld`, or copy it into `custom_worlds` in your Archipelago
   folder.
4. Always start the game through F4SE (`f4se_loader.exe`, or the F4SE entry in your mod manager).

The mod replaces the game's `FollowersScript` with a version based on the Unofficial Fallout 4 Patch's, so a
companion and Dogmeat can follow you together. Other mods that replace that script conflict with it. (Such as Everyone's Best Friend)

## Creating your options

Use the Options Creator in the Archipelago Launcher, or edit `Fallout 4.yaml` from the release (or from the
Archipelago Launcher's Generate Template Options). Each option explains itself there.

## Connecting

1. Start a new game. A save belongs to one seed and slot: the mod refuses to
   send or receive anything for a save from another one.
2. In the pause menu, open **Mod Config > Archipelago > Connection**. Select a field, type, and press Enter to
   save it: the server address (for example `archipelago.gg:38281`), your slot name and the password, if the
   room has one. Then press **Connect**. From then on the mod connects by itself whenever the game starts.
3. A notice in the corner of the screen shows when you are connected. **Show Status** on the same page shows
   the connection, checks and items.

The details are saved in `Data/F4SE/Plugins/FO4Archipelago.ini`, which you can also edit by hand.

Items start arriving once you leave Vault 111. They wait while a menu is open. Companions you have unlocked can
be summoned from the **Companions** page of the same menu.

## Troubleshooting

- The log is `Documents/My Games/Fallout4/F4SE/FO4Archipelago.log`. It names every check sent, every item
  received and every problem. Please attach it to bug reports.
- Nothing happens and there is no log: the game was not started through F4SE, or Address Library is missing.
- "This save belongs to another seed or slot": load the save you made for this seed, or start a new game.
- "This save was made by a newer version of the mod": update the mod. The save's Archipelago data is kept.
