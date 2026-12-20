"""Whole seeds across option combinations: they generate, fill, every location is reachable, and they are beatable.

Each single option already has its own class (test_categories.py and others), and every Fallout4TestBase
class runs Archipelago's default checks (fill, all locations reachable, beatable). This file adds:
- the extremes: everything on, everything off;
- a sweep of random option combinations over fixed seeds (reproducible: the same combos every run);
- two Fallout 4 players in one multiworld.
"""

import os
import random
from argparse import Namespace

from BaseClasses import CollectionState, MultiWorld
from Fill import distribute_items_restrictive
from Options import Choice, OptionError, OptionSet, Range, Toggle
from test.bases import WorldTestBase
from test.general import gen_steps
from worlds.AutoWorld import AutoWorldRegister, call_all

from .. import options as fo4_options
from .bases import Fallout4TestBase
from .test_slot_data import check_slot_data

# Random combinations per run. Search harder locally with:  set FO4_SWEEP=300  (PowerShell: $env:FO4_SWEEP=300)
SWEEP = int(os.environ.get("FO4_SWEEP", "24"))


def own_options() -> dict[str, type]:
    """Fallout 4's own options (not Archipelago's common ones like accessibility): name -> option class."""
    hints = fo4_options.Fallout4Options.type_hints
    return {name: cls for name, cls in hints.items() if cls.__module__ == fo4_options.__name__}


def available_values(cls: type) -> list[str]:
    """The values of a list option that this version can generate."""
    if cls is fo4_options.FarHarborEndings:
        return sorted(cls.valid_keys)  # every value can always be chosen
    packs = {fo4_options.Goals: fo4_options.GOAL_PACKS, fo4_options.DLCContent: fo4_options.DLC_PACKS}.get(cls)
    if packs is None:
        raise AssertionError(f"{cls.__name__}: add it to available_values")
    return sorted(value for value, pack in packs.items() if pack["available"])


def random_options(rng: random.Random) -> dict:
    out = {}
    for name, cls in own_options().items():
        if issubclass(cls, Toggle):  # before Choice: a Toggle is a yes/no option
            out[name] = rng.random() < 0.5
        elif issubclass(cls, Choice):
            out[name] = rng.choice(sorted(cls.name_lookup.values()))
        elif issubclass(cls, Range):
            out[name] = rng.randint(cls.range_start, cls.range_end)
        elif issubclass(cls, OptionSet):
            # Any mix of the values that may be chosen today (content packs with available false are rejected).
            values = available_values(cls)
            picked = [v for v in values if rng.random() < 0.5]
            if cls is fo4_options.Goals and not picked:
                picked = [rng.choice(values)]  # at least one goal
            out[name] = picked
        else:
            raise AssertionError(f"{name}: add {cls.__name__} to random_options")
    return out


def extreme_options(on: bool) -> dict:
    out = {}
    for name, cls in own_options().items():
        if issubclass(cls, Toggle):
            out[name] = on
        elif issubclass(cls, Range):
            out[name] = cls.range_end if on else cls.range_start
    out["cleared_locations"] = "counted" if on else "disabled"
    return out


class TestEverythingOn(Fallout4TestBase):
    options = extreme_options(True)

    def test_slot_data(self):
        check_slot_data(self)


class TestEverythingOff(Fallout4TestBase):
    # Only main quests (always on) and the required items: the smallest seed that must still work.
    options = extreme_options(False)

    def test_slot_data(self):
        check_slot_data(self)


class TestFewestLocationsMostItems(Fallout4TestBase):
    # Every location type off, every item group on (Progressive Perks, Unique Weapons): the tightest pool.
    options = {**extreme_options(False), "progressive_perks": True, "unique_weapons": True, "companions": True}

    def test_pool_fits(self):
        self.assertEqual(len(self.multiworld.itempool), len(self.multiworld.get_unfilled_locations(self.player)))


class TestRandomOptionSweep(Fallout4TestBase):
    run_default_tests = False  # the sweep runs the default checks itself, once per combination

    def test_sweep(self):
        rng = random.Random(84)
        generated, refused = 0, []
        for i in range(SWEEP):
            combo = random_options(rng)
            with self.subTest(combo=i, options=combo):
                self.options = combo
                try:
                    self.world_setup(seed=1000 + i)
                except OptionError as e:  # a clean refusal (for example more required items than locations)
                    refused.append(str(e))
                    continue
                generated += 1
                check_slot_data(self)
                self.run_default_tests = True  # the base class checks only run when this is set
                try:
                    # Fill first: the all-state check leaves every item collected in multiworld.state, and a
                    # fill run after it would treat everything as reachable and place items anywhere.
                    WorldTestBase.test_fill(self)
                    WorldTestBase.test_all_state_can_reach_everything(self)
                finally:
                    self.run_default_tests = False
        print(f"\noption sweep: {generated} generated, {len(refused)} refused of {SWEEP}")
        for reason in sorted(set(refused)):
            print("  refused:", reason)
        # Refusals are allowed, but most random combinations must generate or the sweep tests nothing.
        self.assertGreaterEqual(generated, SWEEP * 3 // 4, f"too many refused: {refused}")


class TestTwoFallout4Players(Fallout4TestBase):
    run_default_tests = False

    def test_two_slots(self):
        # Two players with different factions and settings share one multiworld: no state may leak between them.
        per_player = {1: {"base_game_faction": "institute", "companion_mode": "hard"},
                      2: {"base_game_faction": "minutemen", "bobbleheads": False, "trap_percentage": 0}}
        multiworld = MultiWorld(2)
        multiworld.set_seed(7)
        multiworld.player_name = {1: "A", 2: "B"}
        args = Namespace()
        for name, cls in AutoWorldRegister.world_types[self.game].options_dataclass.type_hints.items():
            setattr(args, name, {p: cls.from_any(per_player[p].get(name, cls.default)) for p in (1, 2)})
        for p in (1, 2):
            multiworld.game[p] = self.game
        multiworld.set_options(args)
        multiworld.state = CollectionState(multiworld)
        for step in gen_steps:
            call_all(multiworld, step)
        distribute_items_restrictive(multiworld)
        call_all(multiworld, "post_fill")

        self.assertEqual(multiworld.worlds[1].fill_slot_data()["base_game_faction"], "institute")
        self.assertEqual(multiworld.worlds[2].fill_slot_data()["base_game_faction"], "minutemen")
        self.assertNotEqual(len(multiworld.get_locations(1)), len(multiworld.get_locations(2)))  # B has no bobbleheads
        state = CollectionState(multiworld)
        state.sweep_for_advancements()
        self.assertTrue(multiworld.can_beat_game(state), "two Fallout 4 players: not beatable")
        self.assertTrue(multiworld.has_beaten_game(state, 1) and multiworld.has_beaten_game(state, 2))
