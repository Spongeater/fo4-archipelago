from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, OptionError, OptionSet, PerGameCommonOptions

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
    (5 behemoths or Mirelurk Queens), and Future Retro (play a holotape game).
    Masshole and Animal Control read the Pip-Boy stats, so earlier kills count; ...The Harder They Fall
    counts kills made with the mod installed."""
    display_name = "Achievements"


class LocationDiscovery(DefaultOnToggle):
    """Checks for discovering locations: one per marked base-game location (238), sent when its map
    marker becomes fast-travelable. Locations found before the mod count on the first load."""
    display_name = "Location Discovery"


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
    unique_kills: UniqueKills
    location_discovery: LocationDiscovery


# Location category -> the option (field name above) that turns it on.
CATEGORY_TOGGLES = {"bobblehead": "bobbleheads", "perk_magazine": "perk_magazines", "achievement": "achievements",
                    "unique_kill": "unique_kills", "location": "location_discovery"}


def enabled_categories(options: Fallout4Options, always_on: set[str]) -> set[str]:
    # getattr(obj, "name") reads a field by its name, like GDScript's obj.get("name").
    return set(always_on) | {cat for cat, field in CATEGORY_TOGGLES.items() if getattr(options, field).value}


def validate(options: Fallout4Options, player_name: str) -> None:
    """Raise OptionError for settings this version cannot generate."""
    if not options.goals.value:
        raise OptionError(f"{player_name}: Fallout 4 needs at least one goal.")
    missing = sorted(set(options.goals.value) - IMPLEMENTED_GOALS)
    if missing:
        raise OptionError(f"{player_name}: Fallout 4 goals not implemented yet: {', '.join(missing)}.")
