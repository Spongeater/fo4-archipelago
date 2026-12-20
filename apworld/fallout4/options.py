from dataclasses import dataclass

from Options import Choice, DeathLink, DefaultOnToggle, OptionError, OptionSet, PerGameCommonOptions, Range, Toggle

from .data.generated import PACKS

# Content packs (data/packs.json). Every goal and DLC is registered from the start; one that has no content yet
# (available false) is rejected when chosen.
GOAL_PACKS = {p["goal"]: p for p in PACKS if p["goal"]}  # Goals value -> its pack
DLC_PACKS = {p["name"]: p for p in PACKS if p["key"] != "base"}  # DLC Content value -> its pack


# Descriptions: the Options Creator and the website show each docstring as the option's help text, and every
# line break shows as a break. So each paragraph is one line, and paragraphs are split by a blank line.
# **bold** works in both.


class Goals(OptionSet):
    """Which endings you must reach to finish. Pick at least one.

    **Base Game:** finish your faction's last quest (see Base Game Faction): A New Dawn for the Brotherhood of Steel, Nuclear Family for the Institute, The Nuclear Option for the Railroad and the Minutemen.

    **Far Harbor:** finish Close to Home, the end of every Far Harbor main quest branch. If one of the Nakanos dies, the quest fails and you have to load an earlier save. **Far Harbor Endings** can also make you destroy factions first. Choosing it includes Far Harbor's content.

    **Vault-Tec Workshop:** finish Lady Luck, the last of Overseer Barstow's quests, and Explore Vault 88. Expelling or killing Barstow before that ends the story, and you have to load an earlier save. Choosing it includes Vault-Tec Workshop's content.

    The other DLC goals (Nuka-World and Automatron) are not available yet."""
    display_name = "Goals"
    valid_keys = set(GOAL_PACKS)
    default = frozenset({"Base Game"})


class DLCContent(OptionSet):
    """DLC whose quests, locations and items are in your seed, without making them a goal. A DLC you chose as a goal is always included, so you only need to list it here if it is not a goal.

    Your game must have each DLC you include, or its checks cannot be found.

    Available now: Far Harbor, Wasteland Workshop, Contraptions Workshop and Vault-Tec Workshop. Vault-Tec Workshop's 8 quests are always checks when it is in your seed."""
    display_name = "DLC Content"
    valid_keys = set(DLC_PACKS)
    default = frozenset()


class BaseGameFaction(Choice):
    """The faction you side with for the base-game ending.

    Quests that only the other factions get are left out, unless Other Faction Quests is on."""
    display_name = "Base Game Faction"
    option_brotherhood = 0
    option_institute = 1
    option_railroad = 2
    option_minutemen = 3
    default = option_brotherhood


class OtherFactionQuests(Toggle):
    """Adds the other factions' quests that you can still finish alongside your own, for example the Brotherhood up to Show No Mercy, or the Railroad's Road to Freedom and Tradecraft.

    Quests that your ending makes impossible are never checks."""
    display_name = "Other Faction Quests"


class SideQuests(DefaultOnToggle):
    """A check for finishing each side quest: the Commonwealth's own (Kid in a Fridge, The Silver Shroud, etc.) and the factions' side quests.

    Faction side quests follow Base Game Faction and Other Faction Quests.

    Base game only: Far Harbor's are set with **Far Harbor Side Quests**."""
    display_name = "Side Quests"


class MiscQuests(DefaultOnToggle):
    """A check for finishing each misc quest (Botany Class, Gun Run, Diamond City's Most Wanted, etc.) and for picking up each of the six Message in a Bottle notes."""
    display_name = "Misc Quests"


class CompanionQuests(DefaultOnToggle):
    """A check for finishing each companion's personal quest: Benign Intervention (Cait), Emergent Behavior (Curie), Long Road Ahead (MacCready) and Long Time Coming (Nick Valentine).

    These start once the companion likes you enough."""
    display_name = "Companion Quests"


class MinutemenRadiants(DefaultOnToggle):
    """Checks for finishing repeatable Minutemen quests (Taking Point, Ghoul Problem, Defend (settlement), etc.). Set how many with Minutemen Radiant Count."""
    display_name = "Minutemen Radiant Quests"


class MinutemenRadiantCount(Range):
    """How many Minutemen radiant-quest checks there are."""
    display_name = "Minutemen Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class BrotherhoodRadiants(DefaultOnToggle):
    """Checks for finishing repeatable Brotherhood of Steel quests (Cleansing the Commonwealth, Feeding the Troops, etc.). Set how many with Brotherhood Radiant Count."""
    display_name = "Brotherhood Radiant Quests"


class BrotherhoodRadiantCount(Range):
    """How many Brotherhood radiant-quest checks there are."""
    display_name = "Brotherhood Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class RailroadRadiants(DefaultOnToggle):
    """Checks for finishing repeatable Railroad quests (Jackpot, Variable Removal, Weathervane, etc.). Set how many with Railroad Radiant Count."""
    display_name = "Railroad Radiant Quests"


class RailroadRadiantCount(Range):
    """How many Railroad radiant-quest checks there are."""
    display_name = "Railroad Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class InstituteRadiants(DefaultOnToggle):
    """Checks for finishing repeatable Institute quests (Pest Control, Hypothesis, Appropriation, etc.). Set how many with Institute Radiant Count."""
    display_name = "Institute Radiant Quests"


class InstituteRadiantCount(Range):
    """How many Institute radiant-quest checks there are."""
    display_name = "Institute Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class MiscRadiants(DefaultOnToggle):
    """Checks for finishing repeatable treasure hunts (Search for caps in (location), Look for the stash of chems in (location), etc.). Set how many with Misc Radiant Count."""
    display_name = "Misc Radiant Quests"


class MiscRadiantCount(Range):
    """How many misc radiant-quest checks there are."""
    display_name = "Misc Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class FarHarborEndings(OptionSet):
    """Factions you must destroy for the Far Harbor goal, on top of finishing Close to Home. Pick any of them, or none to finish any way you like. All three can be done in one playthrough. Each one you pick is also a check.

    **Far Harbor:** shut down the wind farm with the Wind Turbine Code.

    **Acadia:** wipe out Acadia. Show Avery's Locket to Allen Lee and join Far Harbor's attack, and do this before you destroy Far Harbor. An attack by the Brotherhood of Steel or the Institute also counts, but only start it after The Way Life Should Be is over, or Close to Home will never start.

    **Children of Atom:** launch the missile in the Nucleus with the Nuclear Launch Key. Don't give the key to High Confessor Tektus.

    Destroying a faction sends the checks it makes impossible. If Far Harbor is in your seed but is not a goal, these are only checks."""
    display_name = "Far Harbor Endings"
    valid_keys = {"Far Harbor", "Acadia", "Children of Atom"}
    default = frozenset()


class FarHarborStoryItems(DefaultOnToggle):
    """Three items Far Harbor's main quest needs become Archipelago items, and finding each one is a check. The quest waits until the multiworld sends them to you.

    **Avery's Locket:** needed to tell Captain Avery, Allen Lee or DiMA about the grave, which finishes The Way Life Should Be and leads to Close to Home.

    **Wind Turbine Code:** needed to destroy Far Harbor.

    **Nuclear Launch Key:** needed to destroy the Children of Atom.

    Off: these items work as in the normal game. Only when Far Harbor is in your seed."""
    display_name = "Far Harbor Story Items"


class FarHarborSideQuests(DefaultOnToggle):
    """A check for finishing each of Far Harbor's 23 side quests (Blood Tide, The Hold Out, Brain Dead, etc.), including Search and Destroy and Forbidden Knowledge, which follow Base Game Faction and Other Faction Quests.

    Far Harbor's main quests and DiMA's memories are always checks. Only when Far Harbor is in your seed."""
    display_name = "Far Harbor Side Quests"


class FarHarborLocationDiscovery(DefaultOnToggle):
    """A check for discovering each of Far Harbor's 43 map locations, sent when you can fast travel there. Only when Far Harbor is in your seed."""
    display_name = "Far Harbor Location Discovery"


class FarHarborClearedLocations(DefaultOnToggle):
    """A check for clearing each of Far Harbor's 21 clearable locations, named after the location. Only when Far Harbor is in your seed.

    Clearing a Far Harbor location also counts toward the base game's counted Cleared Locations checks."""
    display_name = "Far Harbor Cleared Locations"


class FarHarborWorkshops(DefaultOnToggle):
    """A check for each of Far Harbor's 4 settlement workshops (Longfellow's Cabin, Dalton Farm, National Park Visitor's Center, Echo Lake Lumber), sent when the settlement becomes yours. Only when Far Harbor is in your seed."""
    display_name = "Far Harbor Workshops"


class FarHarborUniqueWeapons(DefaultOnToggle):
    """Far Harbor's 16 unique weapons become items, and picking one up in the game is a check (except Lucky Eddy, which only the destroy-Acadia ending gives). Only when Far Harbor is in your seed."""
    display_name = "Far Harbor Unique Weapons"


class FarHarborPerkRanks(DefaultOnToggle):
    """The 8 perk ranks Far Harbor adds (Strong Back 5, Lone Wanderer 4, Critical Banker 4, Rad Resistant 4, Action Boy/Girl 3, Scrapper 3, Night Person 3) become checks, and each adds one more Progressive copy of its perk.

    Off: those ranks work as in the normal game. Only when Far Harbor is in your seed."""
    display_name = "Far Harbor Perk Ranks"


class FarHarborAlmanac(DefaultOnToggle):
    """A check for picking up each of the 5 Islander's Almanac issues, and each issue is an item: picking one up no longer gives its perk, receiving its item does. Only when Far Harbor is in your seed."""
    display_name = "Islander's Almanac"


class FarHarborAchievements(DefaultOnToggle):
    """Checks named after Far Harbor achievements: Push Back the Fog (3 Far Harbor workshops), New England Vacationer (20 Far Harbor locations) and The Islander's Almanac (all 5 issues). Only when Far Harbor is in your seed."""
    display_name = "Far Harbor Achievements"


class FarHarborCompanion(DefaultOnToggle):
    """Old Longfellow is a check, sent the first time he follows you, and an item: receiving **Companion: Old Longfellow** makes him your companion. Only when Far Harbor is in your seed."""
    display_name = "Far Harbor Companion"


class FarHarborRadiants(DefaultOnToggle):
    """Checks for finishing Far Harbor's repeatable settlement quests (Condensers Down, Deadliest Catch, Super Mutants in the Fog, Trapper Attack). Set how many with Far Harbor Radiant Count.

    Only when Far Harbor is in your seed (a goal or DLC Content)."""
    display_name = "Far Harbor Radiant Quests"


class FarHarborRadiantCount(Range):
    """How many Far Harbor radiant-quest checks there are."""
    display_name = "Far Harbor Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class WastelandWorkshopAchievements(DefaultOnToggle):
    """Checks named after Wasteland Workshop achievements: Trapper (build all 15 cage types), Docile (5 tamed creatures in one settlement) and Instigator (an arena fight with settlers watching).

    Docile needs rank 1 of Animal Friend and Wasteland Whisperer. Only when Wasteland Workshop is in your seed (DLC Content)."""
    display_name = "Wasteland Workshop Achievements"


class ContraptionsWorkshopAchievements(DefaultOnToggle):
    """Checks named after Contraptions Workshop achievements: Show Off (a weapon, armor and power armor on display), Time Out (a settler assigned to a pillory) and Mass Production (100 items made by builders).

    Only when Contraptions Workshop is in your seed (DLC Content)."""
    display_name = "Contraptions Workshop Achievements"


class VaultTecControlBoards(DefaultOnToggle):
    """The North, East and North-East Sector Control Boards become Archipelago items, and finding each one is a check. Each part of Vault 88 stays closed until the multiworld sends you its board, and Explore Vault 88 needs all three.

    The first control board, from the start of the story, works as in the normal game.

    Off: all the boards work as in the normal game. Only when Vault-Tec Workshop is in your seed."""
    display_name = "Vault 88 Control Boards"


class VaultTecAchievements(DefaultOnToggle):
    """Checks named after Vault-Tec Workshop achievements: Oversight (become the overseer of Vault 88) and Vault Dweller (give a settler a Vault 88 suit and Pip-Boy). Only when Vault-Tec Workshop is in your seed."""
    display_name = "Vault-Tec Achievements"


class VaultTecLocationDiscovery(DefaultOnToggle):
    """A check for discovering Vault 88 and one for University Point Pharmacy, sent when you can fast travel there. Only when Vault-Tec Workshop is in your seed."""
    display_name = "Vault-Tec Location Discovery"


class VaultTecWorkshop(DefaultOnToggle):
    """A check for the Vault 88 settlement, sent when its workshop becomes yours. Only when Vault-Tec Workshop is in your seed."""
    display_name = "Vault 88 Workshop"


class Bobbleheads(DefaultOnToggle):
    """A check for picking up each of the 20 bobbleheads.

    Each bobblehead is also an item. Picking one up no longer gives its bonus; receiving its item gives you the bonus and the bobblehead."""
    display_name = "Bobbleheads"


class PerkMagazines(DefaultOnToggle):
    """A check for picking up each of the 119 perk magazines, including You're SPECIAL!. Where the game has two copies of an issue, either one counts.

    The 98 magazines that teach a perk are also items. Picking one up no longer teaches the perk; receiving its item does.

    You're SPECIAL! and the magazines that unlock paints, tattoos, workshop items, holotape games or Total Hack still work when picked up.

    Base game only: Far Harbor's are set with **Islander's Almanac**."""
    display_name = "Perk Magazines"


class StoryItems(DefaultOnToggle):
    """Items that quests need become Archipelago items.

    **Main quest:** Kellogg's House Key, the Courser Chip, the three Signal Interceptor parts (Relay Dish, Beam Emitter and Control Console Component), and the Beryllium Agitator (not in a Minutemen seed, which never uses it).

    **Side quests:** Green Paint, the Silver Shroud Costume and the FLL3 Turbopump Bearings.

    Finding one in the game sends a check, and the quest that needs it waits until the multiworld sends it to you. Kellogg's front door can still be picked at Master level.

    Off: these items work as in the normal game.

    Base game only: Far Harbor's are set with **Far Harbor Story Items**, and Vault-Tec Workshop's with **Vault 88 Control Boards**."""
    display_name = "Story Items"


class ProgressivePerks(DefaultOnToggle):
    """Every rank on the perk chart becomes a check: spending a point on it sends the check. The level and SPECIAL requirements are the same as the real rank's.

    The real ranks are items: one **Progressive (perk)** per rank, for example five Progressive Gunslinger. Each one gives the next rank, even if you don't meet its requirements yet.

    Off: the perk chart works as in the normal game.

    Base game only: Far Harbor's are set with **Far Harbor Perk Ranks**."""
    display_name = "Progressive Perks"


class Achievements(DefaultOnToggle):
    """Checks named after base-game achievements:

    **Levels:** reaching level 5, 10, 25 and 50.

    **Kills:** Masshole (300 people), Animal Control (300 creatures), ...The Harder They Fall (5 Behemoths or Mirelurk Queens).

    **Stats:** Armed and Dangerous (50 weapon mods), Fix-Er-Upper (100 armor mods), RobCo's Worst Nightmare (50 terminals hacked), Scavver (1000 junk items), Wasteland D.I.Y. (100 objects built), What's Yours Is Mine (50 locks picked).

    **Other:** Future Retro (play a holotape game), Prankster's Return (put a live grenade in someone's pocket), Lovable (reach maximum affinity with any companion).

    Base game only: each DLC has its own achievements option."""
    display_name = "Achievements"


class Touchdown(Toggle):
    """A check for the Touchdown! achievement. You have to die to get it, so it is off by default."""
    display_name = "Touchdown!"


class LegendaryKills(DefaultOnToggle):
    """A check for each legendary enemy you kill, up to Legendary Kill Count."""
    display_name = "Legendary Kills"


class LegendaryKillCount(Range):
    """How many legendary-kill checks there are."""
    display_name = "Legendary Kill Count"
    range_start = 1
    range_end = 50
    default = 10


class LocationDiscovery(DefaultOnToggle):
    """A check for discovering each of the 245 base-game locations with a map marker. It is sent when you can fast travel there.

    Base game only: Far Harbor's are set with **Far Harbor Location Discovery**."""
    display_name = "Location Discovery"


class Workshops(DefaultOnToggle):
    """A check for each base-game settlement workshop, sent when the settlement becomes yours.

    Base game only: Far Harbor's are set with **Far Harbor Workshops**."""
    display_name = "Workshops"


class ClearedLocations(Choice):
    """Checks for clearing locations of enemies.

    **Per Location:** one check for each of the 161 locations that can be cleared, named after the location.

    **Counted:** Locations Cleared 1 up to Cleared Location Count, using the Pip-Boy's Locations Cleared stat.

    **Disabled:** no cleared-location checks.

    Base game only: Far Harbor's are set with **Far Harbor Cleared Locations**."""
    display_name = "Cleared Locations"
    option_disabled = 0
    option_per_location = 1
    option_counted = 2
    default = option_per_location


class ClearedLocationCount(Range):
    """How many cleared-location checks there are. Only used when Cleared Locations is Counted."""
    display_name = "Cleared Location Count"
    range_start = 1
    range_end = 100
    default = 20


class UniqueKills(DefaultOnToggle):
    """A check for killing specific named creatures. For now this is only Swan."""
    display_name = "Unique Kills"


class Companions(DefaultOnToggle):
    """Each of the 13 companions is a check, sent the first time they follow you, and an item.

    Receiving a companion's item, for example **Companion: Piper**, makes them your companion and brings them to you, even before their own quest gets that far. If they are already yours, you get 500 caps instead.

    Unlocked companions can also be summoned from the mod's MCM page.

    Base game only: Far Harbor's are set with **Far Harbor Companion**."""
    display_name = "Companions"


class CompanionMode(Choice):
    """How strictly companions are locked.

    **Soft:** you can still recruit companions the normal way; their items just bring them early.

    **Hard:** a companion only stays once their item has arrived. Anyone who joins without it leaves again."""
    display_name = "Companion Mode"
    option_soft = 0
    option_hard = 1
    default = 0


class UniqueWeapons(DefaultOnToggle):
    """All 44 base-game unique weapons become items: receiving one builds it in your inventory, with its name and legendary effect.

    Picking up a unique weapon in the game is also a check, except for weapons that depend on a choice you make: Ashmaker, Lorenzo's Artifact Gun, Zeta Gun, Reba, Reba II, Survivor's Special and Zao's Sword.

    Weapons that only one faction gives follow Base Game Faction and Other Faction Quests.

    Base game only: Far Harbor's are set with **Far Harbor Unique Weapons**."""
    display_name = "Unique Weapons"


class AlienBlaster(Toggle):
    """Picking up the Alien Blaster Pistol is a check. It comes from a rare random encounter, so it is off by default.

    The Alien Blaster is an item either way when Unique Weapons is on."""
    display_name = "Alien Blaster Check"


class TrapPercentage(Range):
    """What percentage of filler items are replaced by traps. A trap spawns enemies behind you (Deathclaws, Raiders, Synths, Super Mutants, ...) that scale with your level.

    Traps wait while you are in a conversation or inside Vault 111, but they spawn everywhere else."""
    display_name = "Trap Percentage"
    range_start = 0
    range_end = 100
    default = 15


class DisguiseTrapNames(DefaultOnToggle):
    """A perk-chart rank that holds a trap shows the name of a real item from the receiving player's game instead (for example, "Synth Trap" might show as "Plasma Grenade"), so you can't spot traps before spending the point."""
    display_name = "Disguise Trap Names"


class Fallout4DeathLink(DeathLink):
    """When you die, everyone else in the multiworld with DeathLink on dies too, and when they die, so do you.

    A death caused by someone else's DeathLink is never sent back. The message other players see is picked from FO4Archipelago_DeathLink.json, which you can edit."""


class DeathLinkAmnesty(Range):
    """Only every Nth death is shared. 1 shares every death; 3 shares your third, sixth, ninth death and so on.

    Deaths caused by someone else's DeathLink don't count. The count starts over when you restart the game."""
    display_name = "DeathLink Amnesty"
    range_start = 1
    range_end = 20
    default = 1


@dataclass
class Fallout4Options(PerGameCommonOptions):
    goals: Goals
    dlc_content: DLCContent
    base_game_faction: BaseGameFaction
    other_faction_quests: OtherFactionQuests
    side_quests: SideQuests
    misc_quests: MiscQuests
    companion_quests: CompanionQuests
    minutemen_radiants: MinutemenRadiants
    minutemen_radiant_count: MinutemenRadiantCount
    brotherhood_radiants: BrotherhoodRadiants
    brotherhood_radiant_count: BrotherhoodRadiantCount
    railroad_radiants: RailroadRadiants
    railroad_radiant_count: RailroadRadiantCount
    institute_radiants: InstituteRadiants
    institute_radiant_count: InstituteRadiantCount
    misc_radiants: MiscRadiants
    misc_radiant_count: MiscRadiantCount
    far_harbor_endings: FarHarborEndings
    far_harbor_story_items: FarHarborStoryItems
    far_harbor_side_quests: FarHarborSideQuests
    far_harbor_location_discovery: FarHarborLocationDiscovery
    far_harbor_cleared_locations: FarHarborClearedLocations
    far_harbor_workshops: FarHarborWorkshops
    far_harbor_unique_weapons: FarHarborUniqueWeapons
    far_harbor_perk_ranks: FarHarborPerkRanks
    far_harbor_almanac: FarHarborAlmanac
    far_harbor_achievements: FarHarborAchievements
    far_harbor_companion: FarHarborCompanion
    far_harbor_radiants: FarHarborRadiants
    far_harbor_radiant_count: FarHarborRadiantCount
    wasteland_workshop_achievements: WastelandWorkshopAchievements
    contraptions_workshop_achievements: ContraptionsWorkshopAchievements
    vault_tec_control_boards: VaultTecControlBoards
    vault_tec_achievements: VaultTecAchievements
    vault_tec_location_discovery: VaultTecLocationDiscovery
    vault_tec_workshop: VaultTecWorkshop
    bobbleheads: Bobbleheads
    perk_magazines: PerkMagazines
    story_items: StoryItems
    progressive_perks: ProgressivePerks
    achievements: Achievements
    touchdown: Touchdown
    legendary_kills: LegendaryKills
    legendary_kill_count: LegendaryKillCount
    unique_kills: UniqueKills
    location_discovery: LocationDiscovery
    workshops: Workshops
    cleared_locations: ClearedLocations
    cleared_location_count: ClearedLocationCount
    trap_percentage: TrapPercentage
    companions: Companions
    companion_mode: CompanionMode
    unique_weapons: UniqueWeapons
    alien_blaster: AlienBlaster
    disguise_trap_names: DisguiseTrapNames
    death_link: Fallout4DeathLink
    death_link_amnesty: DeathLinkAmnesty


# Location category -> the option (field name above) that turns it on.
CATEGORY_TOGGLES = {"bobblehead": "bobbleheads", "perk_magazine": "perk_magazines", "story_item": "story_items",
                    "perk_rank": "progressive_perks", "companion": "companions",
                    "unique_weapon": "unique_weapons", "unique_weapon_random": "alien_blaster", "achievement": "achievements",
                    "unique_kill": "unique_kills", "location": "location_discovery", "touchdown": "touchdown",
                    "legendary_kill": "legendary_kills", "workshop": "workshops", "side_quest": "side_quests", "misc_quest": "misc_quests",
                    "companion_quest": "companion_quests",
                    "radiant_minutemen": "minutemen_radiants",
                    "radiant_brotherhood": "brotherhood_radiants",
                    "radiant_railroad": "railroad_radiants",
                    "radiant_institute": "institute_radiants",
                    "radiant_misc": "misc_radiants"}
# A DLC's own toggles: pack -> {location category -> option}. They replace the base toggles for that pack's rows,
# so for example side quests can be on for the base game and off for Far Harbor. A pack not listed here
# follows the base game's toggles.
PACK_CATEGORY_TOGGLES = {"far_harbor": {"side_quest": "far_harbor_side_quests",
                                        "story_item": "far_harbor_story_items",
                                        "location": "far_harbor_location_discovery",
                                        "location_cleared": "far_harbor_cleared_locations",
                                        "workshop": "far_harbor_workshops",
                                        "unique_weapon": "far_harbor_unique_weapons",
                                        "perk_rank": "far_harbor_perk_ranks",
                                        "perk_magazine": "far_harbor_almanac",
                                        "achievement": "far_harbor_achievements",
                                        "companion": "far_harbor_companion",
                                        "radiant_far_harbor": "far_harbor_radiants"},
                         "wasteland_workshop": {"achievement": "wasteland_workshop_achievements"},
                         "contraptions_workshop": {"achievement": "contraptions_workshop_achievements"},
                         "vault_tec_workshop": {"story_item": "vault_tec_control_boards",
                                                "achievement": "vault_tec_achievements",
                                                "location": "vault_tec_location_discovery",
                                                "workshop": "vault_tec_workshop"}}
# Endings a player can add to a pack's goal: pack -> (OptionSet field, {its value -> location category}). A picked
# value turns its category on, and the pack's goal then needs those checks too (world.goal_locations).
PACK_ENDINGS = {"far_harbor": ("far_harbor_endings", {"Far Harbor": "ending_far_harbor", "Acadia": "ending_acadia",
                                                      "Children of Atom": "ending_children_of_atom"})}
# Counted categories: location category -> the Range option that caps it. Rows of these categories carry
# "tier" (1, 2, 3, ...); only rows with tier <= the option's value are in the seed.
CATEGORY_COUNTS = {"legendary_kill": "legendary_kill_count", "location_cleared_count": "cleared_location_count",
                   "radiant_minutemen": "minutemen_radiant_count",
                   "radiant_brotherhood": "brotherhood_radiant_count",
                   "radiant_railroad": "railroad_radiant_count",
                   "radiant_institute": "institute_radiant_count",
                   "radiant_misc": "misc_radiant_count",
                   "radiant_far_harbor": "far_harbor_radiant_count"}
# Categories picked by a Choice instead of a Toggle: category -> (option field, the option value that turns it on).
CATEGORY_CHOICES = {"location_cleared": ("cleared_locations", ClearedLocations.option_per_location),
                    "location_cleared_count": ("cleared_locations", ClearedLocations.option_counted)}


def base_categories(options: Fallout4Options) -> set[str]:
    """The categories the base game's options turn on."""
    # getattr(obj, "name") reads a field by its name, like GDScript's obj.get("name").
    toggled = {cat for cat, field in CATEGORY_TOGGLES.items() if getattr(options, field).value}
    chosen = {cat for cat, (field, value) in CATEGORY_CHOICES.items() if getattr(options, field).value == value}
    return toggled | chosen


def ending_categories(options: Fallout4Options, pack: str) -> set[str]:
    """The categories of the endings picked for one content pack."""
    if pack not in PACK_ENDINGS:
        return set()
    field, categories = PACK_ENDINGS[pack]
    return {categories[value] for value in getattr(options, field).value}


def pack_categories(options: Fallout4Options, pack: str) -> set[str]:
    """The categories on for one content pack: its own toggles, or the base game's for a pack without any."""
    own = PACK_CATEGORY_TOGGLES.get(pack)
    if own is None:
        return base_categories(options)
    return {cat for cat, field in own.items() if getattr(options, field).value} | ending_categories(options, pack)


def enabled_categories(options: Fallout4Options, always_on: set[str]) -> set:
    """always_on as plain names (every pack), the rest as (pack, category) pairs; see locations.locations_for."""
    pairs = {(pack["key"], cat) for pack in PACKS for cat in pack_categories(options, pack["key"])}
    return set(always_on) | pairs


def category_limits(options: Fallout4Options) -> dict[str, int]:
    return {cat: getattr(options, field).value for cat, field in CATEGORY_COUNTS.items()}


def validate(options: Fallout4Options, player_name: str) -> None:
    """Raise OptionError for settings this version cannot generate."""
    if not options.goals.value:
        raise OptionError(f"{player_name}: Fallout 4 needs at least one goal.")
    missing = sorted(goal for goal in options.goals.value if not GOAL_PACKS[goal]["available"])
    if missing:
        raise OptionError(f"{player_name}: Fallout 4 goals not available yet: {', '.join(missing)}.")
    missing = sorted(name for name in options.dlc_content.value if not DLC_PACKS[name]["available"])
    if missing:
        raise OptionError(f"{player_name}: Fallout 4 DLC content not available yet: {', '.join(missing)}.")


def included_packs(options: Fallout4Options) -> frozenset[str]:
    """Content pack keys in the seed: the base game, every chosen DLC, and the pack of every chosen goal."""
    return frozenset({"base"} | {DLC_PACKS[name]["key"] for name in options.dlc_content.value}
                     | {GOAL_PACKS[goal]["key"] for goal in options.goals.value})
