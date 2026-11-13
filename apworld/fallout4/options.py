from dataclasses import dataclass

from Options import Choice, OptionError, OptionSet, PerGameCommonOptions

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


@dataclass
class Fallout4Options(PerGameCommonOptions):
    goals: Goals
    base_game_faction: BaseGameFaction


def validate(options: Fallout4Options, player_name: str) -> None:
    """Raise OptionError for settings this version cannot generate."""
    if not options.goals.value:
        raise OptionError(f"{player_name}: Fallout 4 needs at least one goal.")
    missing = sorted(set(options.goals.value) - IMPLEMENTED_GOALS)
    if missing:
        raise OptionError(f"{player_name}: Fallout 4 goals not implemented yet: {', '.join(missing)}.")
