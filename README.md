# Fallout 4 Archipelago

Archipelago multiworld integration for Fallout 4 (runtime 1.11.240). Plan: `docs/roadmap.md`. Rules: `CLAUDE.md`.

## Layout

| Folder | Contents |
| --- | --- |
| `plugin/` | F4SE DLL (CommonLibF4). `src/core` entry point and listeners, `detect`, `state`, `net`, `deliver`, `generated`. `dist/` holds the shipped INI. |
| `esp/` | `FO4Archipelago.esp` and, later, Papyrus shim sources. |
| `data/` | Shared JSON (checks, ID registry). |
| `tools/` | Generators and FO4Edit scripts. |
| `apworld/` | Archipelago world. |
| `extern/commonlibf4` | Submodule, pinned to 7c8c6f8. |
| `refs/` | Read-only reference clones (not committed). |

## Build

Requirements: Visual Studio 2026 with the C++ desktop workload (MSVC 14.51), xmake 3.x, git.

```
git submodule update --init --recursive
xmake f -p windows -m releasedbg --vs_sdkver=10.0.28000.0   # once; -m debug for more log output
xmake
```

Run these from PowerShell. From Git Bash, xmake did not find the Windows SDK headers (`string.h`), even with `--vs_sdkver`.

## Install (Mod Organizer 2)

Set the user environment variable `XSE_FO4_MODS_PATH` to your MO2 `mods` folder, then run the command below. Without it, CommonLibF4 falls back to `XSE_FO4_GAME_PATH` and installs straight into the game's `Data` folder, which bypasses MO2. A plain `xmake` build never installs.

```
xmake install
```

This creates or updates the mod `FO4Archipelago` with:

```
FO4Archipelago.esp
F4SE/Plugins/FO4Archipelago.dll (+ .pdb)
F4SE/Plugins/FO4Archipelago.ini
```

Enable it in MO2 and launch through F4SE. Requires F4SE and Address Library for 1.11.240.

## Files at runtime

| File | Path |
| --- | --- |
| Settings | `Data/F4SE/Plugins/FO4Archipelago.ini`. MO2 may shadow it with a copy in `overwrite/F4SE/Plugins/`; the log prints the path, size and timestamp of the file it read. |
| Log | `Documents/My Games/Fallout4/F4SE/FO4Archipelago.log` |
