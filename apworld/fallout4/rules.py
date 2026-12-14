"""Fallout 4 logic: story gates, the "Reached Level N" chain and the Universal Tracker glitch item.

Every location row carries (see tools/gen_tables.py, render_py):
    region      a place; regions only group locations for hints and trackers, they hold no rules
    level       the "Reached Level N" event it waits for (1 = none)
    glitchable  the glitch item may stand in for that level (the check is possible earlier, just harder)
    requires    story gates, all must hold; an entry "a|b" holds if either side does

Requirement tokens:
    after:<key>      that location's full rule holds (its level and its own requires)
    via:<key>        like after:, but only if the chosen faction can complete that row at all (exclusive_to /
                     other_factions). For "a|b" lists of each faction's own way in: "via:mq.spoils_of_war" never
                     holds in a Minutemen seed. (after: stays faction-blind: quest rows use it for ordering.)
                     In a row this faction only has as an excluded other-faction check, via: acts like after:
                     (AP still wants every location reachable).
    perk:<Perk>:<n>  n copies of "Progressive <Perk>" (perk rank n), when this world has that item: locks
                     (Locksmith 1/2/3 = Advanced/Expert/Master), terminals (Hacker), Local Leader, Pickpocket
    started:<key>    that location's requires hold (it can be started), whatever its level
    item:<name>      that item, when this world has it; otherwise the game hands it out as normal
    kelloggs_key     Kellogg's House Key, or 3 Progressive Locksmith (the third rank opens Master locks)
    companion:<name> hard companion mode: that companion's item
    any_companion    hard companion mode: any companion item
    recruit:<name>   that companion's item; in soft mode the glitch item also counts (they can join normally)
    relay_components all three Molecular Relay components (the relay recipes need them instead of rare junk)

Level chain (data/logic/levels.json): "Reached Level N" needs the level below it plus that level's anchor items.
"""

from __future__ import annotations

from collections.abc import Callable

from BaseClasses import CollectionState

from .data.generated import LEVEL_ANCHORS, LOCATIONS, PENDING_REQUIREMENTS

Rule = Callable[[CollectionState], bool]  # a type alias: a function that takes the state and returns a bool

GLITCH_ITEM = "Glitched Logic"  # Universal Tracker collects it to show glitched checks; never in the pool
KELLOGG_KEY = "Kellogg's House Key"
LOCKSMITH = "Progressive Locksmith"
LOCKSMITH_MASTER_RANK = 3
PERK_PREFIX = "Progressive "
COMPANION_PREFIX = "Companion: "
RELAY_COMPONENTS = ("Relay Dish Component", "Beam Emitter Component", "Control Console Component")
BY_KEY = {loc["key"]: loc for loc in LOCATIONS}


def always(state: CollectionState) -> bool:
    return True


def never(state: CollectionState) -> bool:
    return False


def faction_can_complete(loc: dict, faction: str | None) -> bool:
    """Whether a playthrough of this faction can complete the row at all (None: no faction known, assume yes)."""
    return (faction is None or not loc["exclusive_to"] or faction in loc["exclusive_to"]
            or faction in loc["other_factions"])


def level_event(level: int) -> str:
    """Name of the event location and of its locked event item."""
    return f"Reached Level {level}"


def event_levels(levels_in_use) -> list[int]:
    """Levels that get an event: every gate above 1 in use, plus every anchor level, in order."""
    return sorted({n for n in levels_in_use if n > 1} | set(LEVEL_ANCHORS))


class Logic:
    """Builds rules for one player. pool: the item names this world puts in the pool (an item:<name> gate
    whose item is not in the pool is met: the game gives that item out the normal way)."""

    def __init__(self, player: int, pool: set[str], hard_companions: bool, levels: list[int],
                 faction: str | None = None):
        self.player = player
        self.faction = faction  # the base-game faction; via:<key> fails for rows it can never complete
        self.pool = pool
        self.hard = hard_companions
        self.levels = levels
        self.companions = sorted(name for name in pool if name.startswith(COMPANION_PREFIX))
        self._full: dict[str, Rule] = {}
        self._requires: dict[str, Rule] = {}

    # --- items -----------------------------------------------------------------------------------------------
    def has(self, name: str) -> Rule:
        if name not in self.pool:
            return always
        player = self.player
        return lambda state: state.has(name, player)

    def all_items(self, names) -> Rule:
        rules = [self.has(name) for name in names]
        return lambda state: all(rule(state) for rule in rules)

    def perk_rank(self, perk: str, rank: int) -> Rule:
        name = PERK_PREFIX + perk
        if name not in self.pool:
            return always  # Progressive Perks off: perks are taken the normal way
        player = self.player
        return lambda state: state.has(name, player, rank)  # state.has(name, player, count)

    def kellogg(self) -> Rule:
        if KELLOGG_KEY not in self.pool:
            return always  # the game gives out the key itself
        player = self.player
        locksmith = LOCKSMITH in self.pool
        return lambda state: (state.has(KELLOGG_KEY, player)
                              or (locksmith and state.has(LOCKSMITH, player, LOCKSMITH_MASTER_RANK)))

    # --- levels ----------------------------------------------------------------------------------------------
    def level(self, level: int, glitchable: bool) -> Rule:
        if level <= 1:
            return always
        event, player = level_event(level), self.player
        if glitchable:
            return lambda state: state.has(event, player) or state.has(GLITCH_ITEM, player)
        return lambda state: state.has(event, player)

    def level_event_rule(self, level: int) -> Rule:
        """"Reached Level N": the level below it in the chain, plus N's anchors."""
        below = [n for n in self.levels if n < level]
        previous = self.level(below[-1], glitchable=False) if below else always
        anchors = self.all_of(LEVEL_ANCHORS.get(level, []))
        return lambda state: previous(state) and anchors(state)

    # --- requirements ----------------------------------------------------------------------------------------
    def token(self, token: str, blind: bool = False) -> Rule:
        """blind: the row is an excluded other-faction check here, so via: ignores the faction."""
        if token in PENDING_REQUIREMENTS:
            return always  # its item arrives later in phase 6h
        prefix, _, value = token.partition(":")
        if token == "kelloggs_key":
            return self.kellogg()
        if token == "relay_components":
            return self.all_items(RELAY_COMPONENTS)
        if token == "any_companion":
            if not self.hard or not self.companions:
                return always
            names, player = self.companions, self.player
            return lambda state: state.has_any(names, player)
        if prefix == "after":
            return lambda state: self.full(value)(state)  # looked up late: rules may name later rows
        if prefix == "via":
            if not blind and not faction_can_complete(BY_KEY[value], self.faction):
                return never
            return lambda state: self.full(value)(state)
        if prefix == "started":
            return lambda state: self.requires(value)(state)
        if prefix == "item":
            return self.has(value)
        if prefix == "perk":
            perk, _, rank = value.rpartition(":")
            return self.perk_rank(perk, int(rank))
        if prefix == "companion":
            return self.has(COMPANION_PREFIX + value) if self.hard else always
        if prefix == "recruit":
            item = self.has(COMPANION_PREFIX + value)
            if self.hard or item is always:
                return item
            player = self.player
            return lambda state: item(state) or state.has(GLITCH_ITEM, player)
        raise ValueError(f"unknown requirement {token!r}")

    def entry(self, entry: str, blind: bool = False) -> Rule:
        """One requires entry: "a|b|c" holds if any alternative does."""
        rules = [self.token(t, blind) for t in entry.split("|")]
        if len(rules) == 1:
            return rules[0]
        return lambda state: any(rule(state) for rule in rules)

    def all_of(self, entries: list[str], blind: bool = False) -> Rule:
        rules = [self.entry(e, blind) for e in entries]
        if not rules:
            return always
        return lambda state: all(rule(state) for rule in rules)

    def requires(self, key: str) -> Rule:
        if key not in self._requires:  # memoised: each row's rule is built once
            loc = BY_KEY[key]
            blind = self.faction is not None and bool(loc["exclusive_to"]) and self.faction not in loc["exclusive_to"]
            self._requires[key] = self.all_of(loc["requires"], blind)
        return self._requires[key]

    def full(self, key: str) -> Rule:
        """The access rule of a location row: its level and its requirements."""
        if key not in self._full:
            loc = BY_KEY[key]
            level, requires = self.level(loc["level"], loc["glitchable"]), self.requires(key)
            self._full[key] = lambda state: level(state) and requires(state)
        return self._full[key]
