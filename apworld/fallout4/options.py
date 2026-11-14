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


class Bobbleheads(DefaultOnToggle):
    """Checks for picking up each of the 20 bobbleheads."""
    display_name = "Bobbleheads"


class PerkMagazines(DefaultOnToggle):
    """Checks for picking up each of the 119 perk magazines (including You're SPECIAL!). Where the game has
    two copies of one issue, either copy counts."""
    display_name = "Perk Magazines"


class Achievements(DefaultOnToggle):
    """Checks named after base-game achievements: the level achievements (5, 10, 25, 50), the kill
    achievements Masshole (300 people), Animal Control (300 creatures) and ...The Harder They Fall
    (5 behemoths or Mirelurk Queens), Future Retro (play a holotape game), and the stat achievements
    Armed and Dangerous (50 weapon mods), Fix-Er-Upper (100 armor mods), RobCo's Worst Nightmare
    (50 terminals hacked), Scavver (1000 junk items), Wasteland D.I.Y. (100 objects built) and
    What's Yours Is Mine (50 locks picked), and Prankster's Return (reverse-pickpocket a live grenade).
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


class UniqueKills(DefaultOnToggle):
    """Checks for killing specific named creatures. Currently Swan."""
    display_name = "Unique Kills"


@dataclass
class Fallout4Options(PerGameCommonOptions):
    goals: Goals
    base_game_faction: BaseGameFaction
    bobbleheads: Bobbleheads
    perk_magazines: PerkMagazines
    achievements: Achievements
    touchdown: Touchdown
    legendary_kills: LegendaryKills
    legendary_kill_count: LegendaryKillCount
    unique_kills: UniqueKills
    location_discovery: LocationDiscovery
    workshops: Workshops


# Location category -> the option (field name above) that turns it on.
CATEGORY_TOGGLES = {"bobblehead": "bobbleheads", "perk_magazine": "perk_magazines", "achievement": "achievements",
                    "unique_kill": "unique_kills", "location": "location_discovery", "touchdown": "touchdown",
                    "legendary_kill": "legendary_kills", "workshop": "workshops"}
# Counted categories: location category -> the Range option that caps it. Rows of these categories carry
# "tier" (1, 2, 3, ...); only rows with tier <= the option's value are in the seed.
CATEGORY_COUNTS = {"legendary_kill": "legendary_kill_count"}


def enabled_categories(options: Fallout4Options, always_on: set[str]) -> set[str]:
    # getattr(obj, "name") reads a field by its name, like GDScript's obj.get("name").
    return set(always_on) | {cat for cat, field in CATEGORY_TOGGLES.items() if getattr(options, field).value}


def category_limits(options: Fallout4Options) -> dict[str, int]:
    return {cat: getattr(options, field).value for cat, field in CATEGORY_COUNTS.items()}


def validate(options: Fallout4Options, player_name: str) -> None:
    """Raise OptionError for settings this version cannot generate."""
    if not options.goals.value:
        raise OptionError(f"{player_name}: Fallout 4 needs at least one goal.")
    missing = sorted(set(options.goals.value) - IMPLEMENTED_GOALS)
    if missing:
        raise OptionError(f"{player_name}: Fallout 4 goals not implemented yet: {', '.join(missing)}.")
