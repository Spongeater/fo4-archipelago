# Credits

Fallout 4 Archipelago is by **Spongeater**. It is free software under the GNU General Public License,
version 3 (see `LICENSE`). Source: https://github.com/Spongeater/fo4-archipelago

Fallout 4 is © Bethesda Softworks. This is an unofficial fan project, not affiliated with or endorsed by
Bethesda or ZeniMax.

## Built on

| Project | Used for | License |
| --- | --- | --- |
| [Archipelago](https://archipelago.gg) | the multiworld randomizer this connects to | MIT |
| [F4SE](https://f4se.silverlock.org) (the F4SE team) | loading the plugin into the game | its own terms |
| [CommonLibF4](https://github.com/libxse/commonlibf4) | game structures and functions for the DLL | GPL-3.0 |
| [Address Library for F4SE Plugins](https://www.nexusmods.com/fallout4/mods/47327) | game addresses for each runtime | its own terms |
| [Mod Configuration Menu](https://www.nexusmods.com/fallout4/mods/21497) | the in-game settings page | its own terms |
| [Unofficial Fallout 4 Patch](https://www.nexusmods.com/fallout4/mods/4598) (the Unofficial Patch Project) | `FollowersScript` is based on its version (2.2.2), as its permissions allow | its own terms |

## Compiled into the DLL

| Library | License |
| --- | --- |
| [apclientpp](https://github.com/black-sliver/apclientpp) (black-sliver, FelicitusNeko, highrow623, NewSoupVi) | MIT |
| [wswrap](https://github.com/black-sliver/wswrap) (black-sliver) | MIT |
| [websocketpp](https://github.com/zaphoyd/websocketpp) (Peter Thorson) | BSD 3-Clause |
| [asio](https://github.com/chriskohlhoff/asio) (Christopher M. Kohlhoff) | Boost Software License 1.0 |
| [OpenSSL](https://www.openssl.org) 3 | Apache 2.0 |
| [zlib](https://zlib.net) (Jean-loup Gailly, Mark Adler) | zlib |
| [nlohmann/json](https://github.com/nlohmann/json) (Niels Lohmann) | MIT |
| [valijson](https://github.com/tristanpenman/valijson) (Tristan Penman) | BSD 2-Clause |
| [SimpleIni](https://github.com/brofield/simpleini) (Brodie Thiesfield) | MIT |

`plugin/dist/FO4Archipelago/cacert.pem` is the Mozilla CA certificate bundle (as published by curl), used to
check the server's certificate for `wss://` connections.
