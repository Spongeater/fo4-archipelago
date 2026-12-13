from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, OptionError, OptionSet, PerGameCommonOptions, Range, Toggle

# Goals that have content today. The others are registered now and rejected until their DLC phase.
IMPLEMENTED_GOALS = {"Base Game"}


# Descriptions: the Options Creator and the website show each docstring as the option's help text, and every
# line break shows as a break. So each paragraph is one line, and paragraphs are split by a blank line.
# **bold** works in both.


class Goals(OptionSet):
    """Which endings you must reach to finish. Pick at least one.

    **Base Game:** finish your faction's last quest (see Base Game Faction): A New Dawn for the Brotherhood of Steel, Nuclear Family for the Institute, The Nuclear Option for the Railroad and the Minutemen.

    The DLC goals (Far Harbor, Nuka-World, Vault-Tec Workshop, Automatron) are not available yet."""
    display_name = "Goals"
    valid_keys = {"Base Game", "Far Harbor", "Nuka-World", "Vault-Tec Workshop", "Automatron"}
    default = frozenset({"Base Game"})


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
    """A check for finishing each side quest: the Commonwealth's own (Kid in a Fridge, The Silver Shroud, ...) and the factions' side quests.

    Faction side quests follow Base Game Faction and Other Faction Quests."""
    display_name = "Side Quests"


class MiscQuests(DefaultOnToggle):
    """A check for finishing each misc quest (Botany Class, Gun Run, Diamond City's Most Wanted, ...) and for picking up each of the six Message in a Bottle notes."""
    display_name = "Misc Quests"


class CompanionQuests(DefaultOnToggle):
    """A check for finishing each companion's personal quest: Benign Intervention (Cait), Emergent Behavior (Curie), Long Road Ahead (MacCready) and Long Time Coming (Nick Valentine).

    These start once the companion likes you enough."""
    display_name = "Companion Quests"


class MinutemenRadiants(DefaultOnToggle):
    """Checks for finishing repeatable Minutemen quests (Taking Point, Ghoul Problem, Defend (settlement), ...). Set how many with Minutemen Radiant Count.

    Only quests finished with the mod installed count."""
    display_name = "Minutemen Radiant Quests"


class MinutemenRadiantCount(Range):
    """How many Minutemen radiant-quest checks there are."""
    display_name = "Minutemen Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class BrotherhoodRadiants(DefaultOnToggle):
    """Checks for finishing repeatable Brotherhood of Steel quests (Cleansing the Commonwealth, Feeding the Troops, ...). Set how many with Brotherhood Radiant Count.

    Only quests finished with the mod installed count."""
    display_name = "Brotherhood Radiant Quests"


class BrotherhoodRadiantCount(Range):
    """How many Brotherhood radiant-quest checks there are."""
    display_name = "Brotherhood Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class RailroadRadiants(DefaultOnToggle):
    """Checks for finishing repeatable Railroad quests (Jackpot, Variable Removal, Weathervane, ...). Set how many with Railroad Radiant Count.

    Only quests finished with the mod installed count."""
    display_name = "Railroad Radiant Quests"


class RailroadRadiantCount(Range):
    """How many Railroad radiant-quest checks there are."""
    display_name = "Railroad Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class InstituteRadiants(DefaultOnToggle):
    """Checks for finishing repeatable Institute quests (Pest Control, Hypothesis, Appropriation, ...). Set how many with Institute Radiant Count.

    Only quests finished with the mod installed count."""
    display_name = "Institute Radiant Quests"


class InstituteRadiantCount(Range):
    """How many Institute radiant-quest checks there are."""
    display_name = "Institute Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class MiscRadiants(DefaultOnToggle):
    """Checks for finishing repeatable treasure hunts (Search for caps in (location), Look for the stash of chems in (location), ...). Set how many with Misc Radiant Count.

    Only quests finished with the mod installed count."""
    display_name = "Misc Radiant Quests"


class MiscRadiantCount(Range):
    """How many misc radiant-quest checks there are."""
    display_name = "Misc Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class Bobbleheads(DefaultOnToggle):
    """A check for picking up each of the 20 bobbleheads.

    Each bobblehead is also an item. Picking one up no longer gives its bonus; receiving its item gives you the bonus and the bobblehead."""
    display_name = "Bobbleheads"


class PerkMagazines(DefaultOnToggle):
    """A check for picking up each of the 119 perk magazines, including You're SPECIAL!. Where the game has two copies of an issue, either one counts.

    The 98 magazines that teach a perk are also items. Picking one up no longer teaches the perk; receiving its item does.

    You're SPECIAL! and the magazines that unlock paints, tattoos, workshop items, holotape games or Total Hack still work when picked up."""
    display_name = "Perk Magazines"


class StoryItems(DefaultOnToggle):
    """Items that quests need become Archipelago items.

    **Main quest:** Kellogg's House Key, the Courser Chip, and the three Signal Interceptor parts (Relay Dish, Beam Emitter and Control Console Component).

    **Side quests:** the Beryllium Agitator, Green Paint, the Silver Shroud Costume and the FLL3 Turbopump Bearings.

    Finding one in the game sends a check, and the quest that needs it waits until the multiworld sends it to you. Kellogg's front door can still be picked at Master level.

    Off: these items work as in the normal game."""
    display_name = "Story Items"


class ProgressivePerks(DefaultOnToggle):
    """Every rank on the perk chart becomes a check: spending a point on it sends the check. The level and SPECIAL requirements are the same as the real rank's.

    The real ranks are items: one **Progressive (perk)** per rank, for example five Progressive Gunslinger. Each one gives the next rank, even if you don't meet its requirements yet.

    Off: the perk chart works as in the normal game."""
    display_name = "Progressive Perks"


class Achievements(DefaultOnToggle):
    """Checks named after base-game achievements:

    **Levels:** reaching level 5, 10, 25 and 50.

    **Kills:** Masshole (300 people), Animal Control (300 creatures), ...The Harder They Fall (5 Behemoths or Mirelurk Queens).

    **Stats:** Armed and Dangerous (50 weapon mods), Fix-Er-Upper (100 armor mods), RobCo's Worst Nightmare (50 terminals hacked), Scavver (1000 junk items), Wasteland D.I.Y. (100 objects built), What's Yours Is Mine (50 locks picked).

    **Other:** Future Retro (play a holotape game), Prankster's Return (put a live grenade in someone's pocket), Lovable (reach maximum affinity with any companion).

    Counts from the Pip-Boy include what you did before installing the mod. ...The Harder They Fall only counts kills made with the mod installed."""
    display_name = "Achievements"


class Touchdown(Toggle):
    """A check for the Touchdown! achievement. You have to die to get it, so it is off by default."""
    display_name = "Touchdown!"


class LegendaryKills(DefaultOnToggle):
    """A check for each legendary enemy you kill, up to Legendary Kill Count.

    Uses the Pip-Boy's Legendary Enemies Killed stat, so kills from before the mod count."""
    display_name = "Legendary Kills"


class LegendaryKillCount(Range):
    """How many legendary-kill checks there are."""
    display_name = "Legendary Kill Count"
    range_start = 1
    range_end = 50
    default = 10


class LocationDiscovery(DefaultOnToggle):
    """A check for discovering each of the 245 base-game locations with a map marker. It is sent when you can fast travel there.

    Locations you found before the mod count the first time you load."""
    display_name = "Location Discovery"


class Workshops(DefaultOnToggle):
    """A check for each base-game settlement workshop, sent when the settlement becomes yours.

    Settlements you unlocked before the mod count the first time you load."""
    display_name = "Workshops"


class ClearedLocations(Choice):
    """Checks for clearing locations of enemies.

    **Per Location:** one check for each of the 161 locations that can be cleared, named after the location.

    **Counted:** Locations Cleared 1 up to Cleared Location Count, using the Pip-Boy's Locations Cleared stat.

    **Disabled:** no cleared-location checks.

    Locations cleared before the mod count the first time you load."""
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

    Unlocked companions can also be summoned from the mod's MCM page."""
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

    Weapons that only one faction gives follow Base Game Faction and Other Faction Quests."""
    display_name = "Unique Weapons"


class AlienBlaster(Toggle):
    """Picking up the Alien Blaster Pistol is a check. It comes from a random encounter, so it is off by default.

    The Alien Blaster is an item either way when Unique Weapons is on."""
    display_name = "Alien Blaster Check"


class TrapPercentage(Range):
    """What percentage of filler items are replaced by traps. A trap spawns enemies behind you (Deathclaws, Raiders, Synths, Super Mutants, ...) that scale with your level.

    Traps wait while you are in a conversation or inside Vault 111, but they can still hit you in settlements."""
    display_name = "Trap Percentage"
    range_start = 0
    range_end = 100
    default = 15


class DisguiseTrapNames(DefaultOnToggle):
    """A perk-chart rank that holds a trap shows the name of a real item from the receiving player's game instead (for example, "Synth Trap" might show as "Plasma Grenade"), so you can't spot traps before spending the point.

    The rank's description always reads like a filler item."""
    display_name = "Disguise Trap Names"


@dataclass
class Fallout4Options(PerGameCommonOptions):
    goals: Goals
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
# Counted categories: location category -> the Range option that caps it. Rows of these categories carry
# "tier" (1, 2, 3, ...); only rows with tier <= the option's value are in the seed.
CATEGORY_COUNTS = {"legendary_kill": "legendary_kill_count", "location_cleared_count": "cleared_location_count",
                   "radiant_minutemen": "minutemen_radiant_count",
                   "radiant_brotherhood": "brotherhood_radiant_count",
                   "radiant_railroad": "railroad_radiant_count",
                   "radiant_institute": "institute_radiant_count",
                   "radiant_misc": "misc_radiant_count"}
# Categories picked by a Choice instead of a Toggle: category -> (option field, the option value that turns it on).
CATEGORY_CHOICES = {"location_cleared": ("cleared_locations", ClearedLocations.option_per_location),
                    "location_cleared_count": ("cleared_locations", ClearedLocations.option_counted)}


def enabled_categories(options: Fallout4Options, always_on: set[str]) -> set[str]:
    # getattr(obj, "name") reads a field by its name, like GDScript's obj.get("name").
    toggled = {cat for cat, field in CATEGORY_TOGGLES.items() if getattr(options, field).value}
    chosen = {cat for cat, (field, value) in CATEGORY_CHOICES.items() if getattr(options, field).value == value}
    return set(always_on) | toggled | chosen


def category_limits(options: Fallout4Options) -> dict[str, int]:
    return {cat: getattr(options, field).value for cat, field in CATEGORY_COUNTS.items()}


def validate(options: Fallout4Options, player_name: str) -> None:
    """Raise OptionError for settings this version cannot generate."""
    if not options.goals.value:
        raise OptionError(f"{player_name}: Fallout 4 needs at least one goal.")
    missing = sorted(set(options.goals.value) - IMPLEMENTED_GOALS)
    if missing:
        raise OptionError(f"{player_name}: Fallout 4 goals not implemented yet: {', '.join(missing)}.")
