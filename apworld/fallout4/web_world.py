from BaseClasses import Tutorial
from Options import OptionGroup
from worlds.AutoWorld import WebWorld

from . import options as o

# Categories in the launcher's Options Creator, on the website and in the generated YAML template. Options
# not listed land in a generic "Game Options" group; test_options checks that every option is listed once.
OPTION_GROUPS = [
    OptionGroup("Goal and Factions", [o.Goals, o.DLCContent, o.BaseGameFaction, o.OtherFactionQuests]),
    OptionGroup("Quests", [o.SideQuests, o.MiscQuests, o.CompanionQuests]),
    OptionGroup("Radiant Quests", [o.MinutemenRadiants, o.MinutemenRadiantCount,
                                   o.BrotherhoodRadiants, o.BrotherhoodRadiantCount,
                                   o.RailroadRadiants, o.RailroadRadiantCount,
                                   o.InstituteRadiants, o.InstituteRadiantCount,
                                   o.MiscRadiants, o.MiscRadiantCount], start_collapsed=True),
    OptionGroup("Far Harbor", [o.FarHarborEndings, o.FarHarborStoryItems, o.FarHarborSideQuests,
                               o.FarHarborRadiants, o.FarHarborRadiantCount,
                               o.FarHarborLocationDiscovery, o.FarHarborClearedLocations, o.FarHarborWorkshops,
                               o.FarHarborUniqueWeapons, o.FarHarborPerkRanks, o.FarHarborAlmanac,
                               o.FarHarborAchievements, o.FarHarborCompanion], start_collapsed=True),
    OptionGroup("Workshop DLC", [o.WastelandWorkshopAchievements, o.ContraptionsWorkshopAchievements,
                                 o.VaultTecControlBoards, o.VaultTecAchievements, o.VaultTecLocationDiscovery, o.VaultTecWorkshop],
                start_collapsed=True),
    OptionGroup("Exploration", [o.LocationDiscovery, o.Workshops, o.ClearedLocations, o.ClearedLocationCount]),
    OptionGroup("Collectibles", [o.Bobbleheads, o.PerkMagazines]),
    OptionGroup("Combat", [o.LegendaryKills, o.LegendaryKillCount, o.UniqueKills]),
    OptionGroup("Achievements", [o.Achievements, o.Touchdown]),
    OptionGroup("Items and Unlocks", [o.StoryItems, o.ProgressivePerks, o.Companions, o.CompanionMode,
                                      o.UniqueWeapons, o.AlienBlaster]),
    OptionGroup("Traps", [o.TrapPercentage, o.DisguiseTrapNames]),
    OptionGroup("DeathLink", [o.Fallout4DeathLink, o.DeathLinkAmnesty]),
]


class Fallout4WebWorld(WebWorld):
    game = "Fallout 4"
    theme = "dirt"
    rich_text_options_doc = True  # the website shows option descriptions as Markdown (**bold**, paragraphs)
    option_groups = OPTION_GROUPS
    tutorials = [Tutorial(
        "Multiworld Setup Guide",
        "How to set up Fallout 4 for Archipelago.",
        "English",
        "setup_en.md",
        "setup/en",
        ["Spongeater"],
    )]
