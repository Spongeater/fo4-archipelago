from BaseClasses import Tutorial
from worlds.AutoWorld import WebWorld


class Fallout4WebWorld(WebWorld):
    game = "Fallout 4"
    theme = "dirt"
    tutorials = [Tutorial(
        "Multiworld Setup Guide",
        "How to set up Fallout 4 for Archipelago.",
        "English",
        "setup_en.md",
        "setup/en",
        ["Spongeater"],
    )]
