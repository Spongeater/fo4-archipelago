from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, OptionError, OptionSet, PerGameCommonOptions, Range, Toggle

# Goals that have content today. The others are registered now and rejected until their DLC phase.
IMPLEMENTED_GOALS = {"Base Game"}


class Goals(OptionSet):
    """Which endings must be reached to finish the seed. Pick at least one.
    Base Game: the final quest of your base_game_faction (A New Dawn for the Brotherhood,
    Nuclear Family for the Institute, The Nuclear Option for the Railroad and Minutemen).
    DLC goals are not available yet."""
    display_name = "Goals"
    valid_keys = {"Base Game", "Far Harbor", "Nuka-World", "Vault-Tec Workshop", "Automatron"}
    default = frozenset({"Base Game"})


class BaseGameFaction(Choice):
    """The faction whose ending you will play. Quests that only other factions get are left out."""
    display_name = "Base Game Faction"
    option_brotherhood = 0
    option_institute = 1
    option_railroad = 2
    option_minutemen = 3
    default = option_brotherhood


class OtherFactionQuests(Toggle):
    """Quests of the factions you did not pick that your playthrough can still complete (for example the
    Brotherhood up to Show No Mercy, or the Railroad's Road to Freedom and Tradecraft) become checks.
    Off: only your own faction's quests and the shared ones are checks. Quests your ending makes
    impossible are never checks."""
    display_name = "Other Faction Quests"


class SideQuests(DefaultOnToggle):
    """Checks for completing side quests: the secondary quests (Kid in a Fridge, The Silver Shroud, ...) and
    the factions' side quests. Faction side quests follow base_game_faction and other_faction_quests."""
    display_name = "Side Quests"


class MiscQuests(DefaultOnToggle):
    """Checks for completing misc quests (Botany Class, Gun Run, Diamond City's Most Wanted, ...) and for picking
    up each of the six Message in a Bottle notes."""
    display_name = "Misc Quests"


class CompanionQuests(DefaultOnToggle):
    """Checks for completing the companion quests that start at high affinity: Benign Intervention (Cait),
    Emergent Behavior (Curie), Long Road Ahead (MacCready) and Long Time Coming (Nick Valentine)."""
    display_name = "Companion Quests"


class MinutemenRadiants(DefaultOnToggle):
    """Checks for completing Minutemen radiant quests (Taking Point, Ghoul Problem, Defend <settlement>, ...): Minutemen Radiant 1 to minutemen_radiant_count.
    Completions count from when the mod is installed."""
    display_name = "Minutemen Radiant Quests"


class MinutemenRadiantCount(Range):
    """How many Minutemen radiant-quest checks there are."""
    display_name = "Minutemen Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class BrotherhoodRadiants(DefaultOnToggle):
    """Checks for completing Brotherhood radiant quests (Cleansing the Commonwealth, Feeding the Troops, ...): Brotherhood Radiant 1 to brotherhood_radiant_count.
    Completions count from when the mod is installed."""
    display_name = "Brotherhood Radiant Quests"


class BrotherhoodRadiantCount(Range):
    """How many Brotherhood radiant-quest checks there are."""
    display_name = "Brotherhood Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class RailroadRadiants(DefaultOnToggle):
    """Checks for completing Railroad radiant quests (Jackpot, Variable Removal, Weathervane, ...): Railroad Radiant 1 to railroad_radiant_count.
    Completions count from when the mod is installed."""
    display_name = "Railroad Radiant Quests"


class RailroadRadiantCount(Range):
    """How many Railroad radiant-quest checks there are."""
    display_name = "Railroad Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class InstituteRadiants(DefaultOnToggle):
    """Checks for completing Institute radiant quests (Pest Control, Hypothesis, Appropriation, ...): Institute Radiant 1 to institute_radiant_count.
    Completions count from when the mod is installed."""
    display_name = "Institute Radiant Quests"


class InstituteRadiantCount(Range):
    """How many Institute radiant-quest checks there are."""
    display_name = "Institute Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class MiscRadiants(DefaultOnToggle):
    """Checks for completing Misc radiant quests (the treasure hunts: Search for caps in <location>, Look for the stash of chems in <location>, ...): Misc Radiant 1 to misc_radiant_count.
    Completions count from when the mod is installed."""
    display_name = "Misc Radiant Quests"


class MiscRadiantCount(Range):
    """How many Misc radiant-quest checks there are."""
    display_name = "Misc Radiant Count"
    range_start = 1
    range_end = 10
    default = 5


class Bobbleheads(DefaultOnToggle):
    """Checks for picking up each of the 20 bobbleheads. Each bobblehead is also an item: picking one up no
    longer gives its bonus; receiving its item gives the bonus and the bobblehead itself."""
    display_name = "Bobbleheads"


class PerkMagazines(DefaultOnToggle):
    """Checks for picking up each of the 119 perk magazines (including You're SPECIAL!). Where the game has
    two copies of one issue, either copy counts. The 98 magazines that teach a perk are also items: picking one
    up no longer gives its perk; receiving its item does. You're SPECIAL! and the magazines that unlock paints,
    tattoos, workshop items, holotape games or Total Hack keep their effect on pickup."""
    display_name = "Perk Magazines"


class StoryItems(DefaultOnToggle):
    """Story items that unlock main-quest progress become items: Kellogg's House Key and the Courser Chip.
    Picking one up in the game sends a check, and the game only lets you keep it once the multiworld has sent
    it to you. Kellogg's door can still be picked at Master level. Off: the items work as in the base game."""
    display_name = "Story Items"


class ProgressivePerks(DefaultOnToggle):
    """Every slot on the perk chart (one per rank) is a check: spending a perk point there sends it, with the same
    level and SPECIAL requirements as the real rank. The real ranks are items: one Progressive <Perk> per rank,
    for example five Progressive Gunslinger. Each copy gives the next rank, even if you do not meet its
    requirements yet. Off: the perk chart works as in the base game."""
    display_name = "Progressive Perks"


class Achievements(DefaultOnToggle):
    """Checks named after base-game achievements: the level achievements (5, 10, 25, 50), the kill
    achievements Masshole (300 people), Animal Control (300 creatures) and ...The Harder They Fall
    (5 behemoths or Mirelurk Queens), Future Retro (play a holotape game), and the stat achievements
    Armed and Dangerous (50 weapon mods), Fix-Er-Upper (100 armor mods), RobCo's Worst Nightmare
    (50 terminals hacked), Scavver (1000 junk items), Wasteland D.I.Y. (100 objects built) and
    What's Yours Is Mine (50 locks picked), Prankster's Return (reverse-pickpocket a live grenade)
    and Lovable (maximum affinity with any companion, read from owning any companion perk).
    Achievements that read Pip-Boy stats count what you did before the mod; ...The Harder They Fall
    counts kills made with the mod installed."""
    display_name = "Achievements"


class Touchdown(Toggle):
    """A check for the Touchdown! achievement. You have to die for it, so it is off by default."""
    display_name = "Touchdown!"


class LegendaryKills(DefaultOnToggle):
    """Checks for killing legendary enemies: one per kill, up to legendary_kill_count. Reads the Pip-Boy stat
    Legendary Enemies Killed, so earlier kills count."""
    display_name = "Legendary Kills"


class LegendaryKillCount(Range):
    """How many legendary-kill checks there are (Legendary Kill 1 to this number)."""
    display_name = "Legendary Kill Count"
    range_start = 1
    range_end = 50
    default = 10


class LocationDiscovery(DefaultOnToggle):
    """Checks for discovering locations: one per marked base-game location (245), sent when its map
    marker becomes fast-travelable. Locations found before the mod count on the first load."""
    display_name = "Location Discovery"


class Workshops(DefaultOnToggle):
    """Checks for unlocking each base-game settlement workshop, sent when the workshop becomes yours.
    Settlements unlocked before the mod count on the first load."""
    display_name = "Workshops"


class ClearedLocations(Choice):
    """Checks for clearing locations of enemies. Locations cleared before the mod count on the first load.
    Per Location: one check per marked location that can be cleared (161), named after it.
    Counted: Locations Cleared 1 to cleared_location_count, from the Pip-Boy's Locations Cleared count.
    Disabled: no cleared-location checks."""
    display_name = "Cleared Locations"
    option_disabled = 0
    option_per_location = 1
    option_counted = 2
    default = option_per_location


class ClearedLocationCount(Range):
    """How many counted cleared-location checks there are (only used when cleared_locations is counted)."""
    display_name = "Cleared Location Count"
    range_start = 1
    range_end = 100
    default = 20


class UniqueKills(DefaultOnToggle):
    """Checks for killing specific named creatures. Currently Swan."""
    display_name = "Unique Kills"


class Companions(DefaultOnToggle):
    """Each of the 13 companions is a check (the first time they are your companion) and an item: receiving
    "Companion: Piper" makes her your companion and brings her to you, even before her own quest gets there, or
    gives 500 caps if she has been your companion before."""
    display_name = "Companions"


class UniqueWeapons(DefaultOnToggle):
    """All 44 base-game unique weapons are items: receiving one builds it in your inventory with its name and
    legendary effect. Picking up a unique weapon in the game is also a check, except for the ones that depend on
    a choice (Ashmaker, Lorenzo's Artifact Gun, Zeta Gun, Reba, Reba II, Survivor's Special, Zao's Sword).
    Faction-only ones follow Base Game Faction and Other Faction Quests."""
    display_name = "Unique Weapons"


class AlienBlaster(Toggle):
    """Picking up the Alien Blaster Pistol is a check. It comes from a random encounter, so it is off by default.
    (The Alien Blaster is an item either way when Unique Weapons is on.)"""
    display_name = "Alien Blaster Check"


class CompanionMode(Choice):
    """soft: companions can still be recruited the normal way; their items just recruit them early.
    hard: a companion only stays with you once their item has arrived; anyone who joins without it leaves again."""
    display_name = "Companion Mode"
    option_soft = 0
    option_hard = 1
    default = 0


class TrapPercentage(Range):
    """Percentage of filler items replaced by traps: enemies that spawn behind you (Deathclaw, Raiders,
    Synths, Super Mutants, ...; they scale with your level). Traps wait while you are in dialogue or
    inside Vault 111, but can hit you in settlements."""
    display_name = "Trap Percentage"
    range_start = 0
    range_end = 100
    default = 15


class DisguiseTrapNames(DefaultOnToggle):
    """A perk-chart slot that holds a trap shows the name of another real item from the receiving player's game
    (for this game, for example, "Synth Trap" could show as "Plasma Grenade"), so you cannot tell traps apart
    before spending the point. The slot's description always reads like filler."""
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
