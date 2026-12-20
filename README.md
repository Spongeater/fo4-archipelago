# Fallout 4 Archipelago

A mod that brings Fallout 4 into [Archipelago](https://archipelago.gg), the multiworld randomizer. Quests,
bobbleheads, perk magazines, locations and more send checks to the other players' games, and items from their
games arrive in yours: perk ranks, companions, unique weapons, story items, supplies and traps.

**[Download the latest release](https://github.com/Spongeater/fo4-archipelago/releases/latest)**

## What you need

- Fallout 4 on runtime **1.11.240** (the current Steam version). DLC are only needed if you
  include them in your options. Available now: Far Harbor, Wasteland Workshop, Contraptions Workshop and
  Vault-Tec Workshop.
- [F4SE](https://f4se.silverlock.org) 0.7.9 or later.
- [Address Library for F4SE Plugins](https://www.nexusmods.com/fallout4/mods/47327).
- [Mod Configuration Menu](https://www.nexusmods.com/fallout4/mods/21497).
- [Archipelago](https://github.com/ArchipelagoMW/Archipelago/releases) 0.6.7 or later, to make your options and
  generate games.

## Quick start

1. Install F4SE, Address Library and MCM.
2. Install `FO4Archipelago-<version>.zip` from the release with Mod Organizer 2 or Vortex, and enable its ESPs.
3. Double-click `fallout4.apworld` to add Fallout 4 to Archipelago.
4. Make your options with the Archipelago Launcher's Options Creator, or edit `Fallout 4.yaml` from the release.
5. Start a **new game** through F4SE. In the pause menu, open **Mod Config > Archipelago > Connection**, enter
   the server address, your slot name and the password, then press **Connect**.

Items start arriving once you leave Vault 111.

The full [setup guide](apworld/fallout4/docs/setup_en.md) has recommended mods, a known conflict and
troubleshooting. The [game page](apworld/fallout4/docs/en_Fallout%204.md) explains what counts as a check, what
items you can receive and what the goal is.

## Good to know

- A save belongs to one seed and slot. Start a new game for each seed.
- The goal is any mix of your chosen faction's ending, the end of Far Harbor and the Vault-Tec Workshop story.
  The Automatron and Nuka-World goals are not available yet.
- DeathLink is supported, with an option to share only every Nth death.
- The mod replaces the game's `FollowersScript`, so mods that also replace it (such as Everyone's Best Friend)
  conflict with it.

## Reporting a bug

Open an [issue](https://github.com/Spongeater/fo4-archipelago/issues) and attach your log:
`Documents/My Games/Fallout4/F4SE/FO4Archipelago.log`. It lists every check sent, every item received and every
problem the mod ran into.

## Building from source

See [docs/development.md](docs/development.md).

## License and credits

GPL-3.0, see [LICENSE](LICENSE). Credits and third-party licenses are in [CREDITS.md](CREDITS.md).

## AI Disclosure

AI was used for all of the programming and tools made for this project. I tested everything in game and did a lot of the research.
