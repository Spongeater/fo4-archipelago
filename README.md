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

Tests:

```
xmake build FO4APTests; xmake run FO4APTests     # DLL logic that needs no game (DeathLink causes, co-save format)
python -m unittest discover -s tools/tests       # data pipeline and ESP checks
python tools/apworld.py test                     # apworld (needs refs/archipelago and its venv)
```

The apworld tests include a sweep of random option combinations (24 per run). To search harder, set `FO4_SWEEP` first, for example `$env:FO4_SWEEP=300` in PowerShell.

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

## Papyrus shim

Sources: `esp/scripts/*.psc`. The build compiles changed scripts with the Creation Kit's compiler into
`build/papyrus/` (`python tools/papyrus.py --all` forces all). It needs `XSE_FO4_GAME_PATH` set to the Fallout 4
folder and the vanilla sources unzipped to `Data/Scripts/Source/Base`; without them the step is skipped.
`xmake install` copies the `.pex` files to `Scripts/` and the sources to `Scripts/Source/User/`, where the
Creation Kit finds them when it is started through MO2.

## Release

```
xmake
python tools/package.py          # build/release/: FO4Archipelago-<version>.zip, fallout4.apworld, Fallout 4.yaml
python tools/package.py --dev    # a test build: problems are warnings and the zip is marked -dev
```

`package.py` refuses when the generated files are stale, the DLL is older than its sources or was built from
other data than the apworld, a Papyrus script has no newer `.pex`, the ESP has a master other than
`Fallout4.esm`, or the working tree has uncommitted changes. The zip has the layout of the `Data` folder and the
same files as `xmake install`. The YAML template comes from Archipelago's own generator.

## Files at runtime

| File | Path |
| --- | --- |
| Settings | `Data/F4SE/Plugins/FO4Archipelago.ini`. MO2 may shadow it with a copy in `overwrite/F4SE/Plugins/`; the log prints the path, size and timestamp of the file it read. |
| Log | `Documents/My Games/Fallout4/F4SE/FO4Archipelago.log` |

## Local Archipelago server (testing)

Needs the Archipelago checkout in `refs/archipelago` (release 0.6.8) with its venv in `refs/archipelago/.venv`.

```
python tools/apworld.py test      # links apworld/fallout4 into refs/archipelago/worlds and runs its tests
cd refs/archipelago
.venv\Scripts\python Generate.py --player_files_path ..\..\tools\local\players
.venv\Scripts\python MultiServer.py output\AP_<seed>.zip
```

The server listens on `localhost:38281`. In `FO4Archipelago.ini`:

```
[Archipelago]
sServer=localhost:38281
sSlot=Lucas
```

`sSlot` must match `name:` in `tools/local/players/Fallout4.yaml`. For other Archipelago installs, `python tools/apworld.py build` writes `build/fallout4.apworld`.

## Network files

| File | Path |
| --- | --- |
| CA certificates for `wss://` | `Data/F4SE/Plugins/FO4Archipelago/cacert.pem` (curl's CA extract, Mozilla data, MPL 2.0) |
| Client ID | `Documents/My Games/Fallout4/F4SE/FO4Archipelago.uuid` |
| Data package cache | `%LOCALAPPDATA%/Archipelago/Cache` (shared with Archipelago's own client) |

## License

GPL-3.0 (`LICENSE`). Credits and third-party licenses: `CREDITS.md`. Player docs: `apworld/fallout4/docs/`
(the setup guide and game page Archipelago's website shows; `tools/package.py` also builds the release README
from them).

## AI Disclosure

AI was used for all of the programming and tools made for this project. I tested everything in game and did a lot of the research.
