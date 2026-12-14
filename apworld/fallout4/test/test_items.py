from ..items import CLASSIFICATION, COMPANIONS, FILLER, LINKED, PACK, PROGRESSIVE_PERKS, TRAPS, UNIQUE_WEAPONS, UNLOCKS
from .bases import Fallout4TestBase


def pool(test: Fallout4TestBase) -> list[str]:
    return [item.name for item in test.multiworld.itempool if item.player == test.player]


class TestItemPoolDefault(Fallout4TestBase):
    def test_one_item_per_location(self):
        self.assertEqual(len(pool(self)), len(self.world.active_locations()))

    def test_about_fifteen_percent_traps(self):
        # 15% of the slots left after the linked collectibles.
        names = pool(self)
        traps = sum(name in TRAPS for name in names)
        fixed = sum(name in LINKED.values() or name in PROGRESSIVE_PERKS or name in UNIQUE_WEAPONS for name in names)
        self.assertEqual(traps, round((len(names) - fixed) * 15 / 100))

    def test_collectibles_are_in_the_pool(self):
        names = pool(self)
        self.assertIn("Luck Bobblehead", names)
        self.assertIn("Guns & Bullets: The Future of Hunting?", names)
        self.assertEqual(sum(name in LINKED.values() for name in names), 20 + 98 + 9 + 13)  # + 9 story items + 13 companions
        self.assertEqual(len(set(LINKED.values()) & set(names)), 20 + 98 + 9 + 13)  # each exactly once

    def test_stage_magazines_and_youre_special_are_not_items(self):
        self.assertNotIn("magazine.youre_special", LINKED)
        self.assertNotIn("magazine.hot_rodder_01", LINKED)

    def test_best_friends_once(self):
        self.assertEqual(pool(self).count("Best Friends"), 1)

    def test_legendary_spawner_token_is_filler(self):
        from ..data.generated import ITEMS
        token = next(it for it in ITEMS if it["name"] == "Legendary Spawner Token")
        self.assertEqual(token["classification"], "filler")
        self.assertGreater(token["weight"], 0)

    def test_filler_is_varied(self):
        # Weighted picks over 80 filler rows: hundreds of slots should use many different rows.
        self.assertGreater(len({name for name in pool(self) if name in FILLER}), 20)


class TestNoTraps(Fallout4TestBase):
    options = {"trap_percentage": 0}

    def test_none(self):
        self.assertFalse([name for name in pool(self) if name in TRAPS])


class TestAllTraps(Fallout4TestBase):
    options = {"trap_percentage": 100}

    def test_only_traps(self):
        # Every slot not taken by a linked collectible.
        self.assertTrue(all(name in TRAPS or name in LINKED.values() or name in PROGRESSIVE_PERKS or name in UNIQUE_WEAPONS or name in UNLOCKS
                            for name in pool(self)))


class TestItemTables(Fallout4TestBase):
    def test_filler_and_traps_classified(self):
        self.assertIn("Deathclaw Trap", TRAPS)
        self.assertIn("Shipment of Steel - 100", FILLER)
        self.assertEqual(CLASSIFICATION["Deathclaw Trap"].name, "trap")
        self.assertEqual(CLASSIFICATION["Luck Bobblehead"].name, "useful")

    def test_ammo_filler(self):
        # Every playable ammo type in four stack sizes, except mini nukes, missiles and fusion cores (8h).
        ammo = [name for name in FILLER if name.rsplit(" x", 1)[-1] in ("50", "100", "200", "500") and PACK[name] == "base"]
        self.assertEqual(len(ammo), 19 * 4)
        self.assertIn("10mm Round x500", FILLER)
        self.assertFalse([name for name in ammo if name.startswith(("Mini Nuke", "Missile", "Fusion Core"))])
        # About a third of filler weight, so a long seed hands out some.
        base = [name for name in FILLER if PACK[name] == "base"]
        self.assertTrue(0.25 < sum(FILLER[name] for name in ammo) / sum(FILLER[name] for name in base) < 0.35)


class TestNoCollectibles(Fallout4TestBase):
    options = {"bobbleheads": False, "perk_magazines": False, "story_items": False, "progressive_perks": False,
               "companions": False}

    def test_none_in_pool(self):
        names = pool(self)
        self.assertFalse([name for name in names if name in LINKED.values()])
        self.assertEqual(len(names), len(self.world.active_locations()))


class TestBobbleheadsOnly(Fallout4TestBase):
    options = {"perk_magazines": False, "story_items": False, "companions": False}

    def test_only_bobbleheads(self):
        linked = [name for name in pool(self) if name in LINKED.values()]
        self.assertEqual(len(linked), 20)
        self.assertTrue(all(name.endswith("Bobblehead") for name in linked))


class TestStoryItems(Fallout4TestBase):
    def test_in_pool_and_progression(self):
        names = pool(self)
        for name in ("Kellogg's House Key", "Courser Chip"):
            self.assertEqual(names.count(name), 1)
            self.assertEqual(CLASSIFICATION[name].name, "progression")


class TestNoStoryItems(Fallout4TestBase):
    options = {"story_items": False}

    def test_not_in_pool(self):
        names = pool(self)
        self.assertNotIn("Kellogg's House Key", names)
        self.assertNotIn("Courser Chip", names)
        self.assertEqual(len(names), len(self.world.active_locations()))


class TestProgressivePerks(Fallout4TestBase):
    def test_every_slot_is_a_location(self):
        names = {loc["name"] for loc in self.world.active_locations()}
        for rank in range(1, 6):
            self.assertIn(f"Gunslinger Rank {rank}", names)

    def test_one_copy_per_rank(self):
        names = pool(self)
        self.assertEqual(names.count("Progressive Gunslinger"), 5)
        for name, copies in PROGRESSIVE_PERKS.items():
            self.assertEqual(names.count(name), copies.get("base", 0))


class TestNoProgressivePerks(Fallout4TestBase):
    options = {"progressive_perks": False}

    def test_not_in_pool(self):
        self.assertNotIn("Progressive Gunslinger", pool(self))

    def test_no_slot_locations(self):
        names = {loc["name"] for loc in self.world.active_locations()}
        self.assertNotIn("Gunslinger Rank 1", names)


class TestDisguiseTrapNames(Fallout4TestBase):
    def test_on_by_default_in_slot_data(self):
        self.assertTrue(self.world.fill_slot_data()["disguise_trap_names"])


class TestDisguiseTrapNamesOff(Fallout4TestBase):
    options = {"disguise_trap_names": False}

    def test_off_in_slot_data(self):
        self.assertFalse(self.world.fill_slot_data()["disguise_trap_names"])


class TestCompanionsSoft(Fallout4TestBase):
    def test_locations_items_and_classification(self):
        names = {loc["name"] for loc in self.world.active_locations()}
        self.assertIn("Companion: Piper", names)
        self.assertEqual(len([c for c in COMPANIONS if PACK[c] == "base"]), 13)
        piper = [item for item in self.multiworld.itempool if item.player == self.player and item.name == "Companion: Piper"]
        self.assertEqual(len(piper), 1)
        self.assertTrue(piper[0].advancement)  # her check waits for her item in both modes (rules.py, recruit:)
        self.assertEqual(self.world.fill_slot_data()["companion_mode"], "soft")


class TestCompanionsHard(Fallout4TestBase):
    options = {"companion_mode": "hard"}

    def test_companions_are_progression(self):
        piper = [item for item in self.multiworld.itempool if item.player == self.player and item.name == "Companion: Piper"]
        self.assertTrue(piper[0].advancement)
        self.assertEqual(self.world.fill_slot_data()["companion_mode"], "hard")


class TestNoCompanions(Fallout4TestBase):
    options = {"companions": False}

    def test_none(self):
        self.assertFalse([name for name in pool(self) if name in COMPANIONS])
        self.assertNotIn("Companion: Piper", {loc["name"] for loc in self.world.active_locations()})


class TestUniqueWeapons(Fallout4TestBase):
    def test_items_and_checks(self):
        from ..items import UNIQUE_WEAPONS
        names = pool(self)
        base = [w for w in UNIQUE_WEAPONS if PACK[w] == "base"]
        self.assertEqual(len(base), 44)
        self.assertTrue(all(names.count(w) == 1 for w in base))
        self.assertNotIn("Lucky Eddy", names)  # Far Harbor's: not in a base-only seed
        locs = {loc["name"] for loc in self.world.active_locations()}
        self.assertIn("Kellogg's Pistol", locs)
        self.assertNotIn("Ashmaker", locs)              # choice-dependent: item only
        self.assertNotIn("Alien Blaster Pistol", locs)  # its own option, off by default


class TestAlienBlasterCheck(Fallout4TestBase):
    options = {"alien_blaster": True}

    def test_alien_blaster_is_a_check(self):
        self.assertIn("Alien Blaster Pistol", {loc["name"] for loc in self.world.active_locations()})


class TestNoUniqueWeapons(Fallout4TestBase):
    options = {"unique_weapons": False}

    def test_none(self):
        from ..items import UNIQUE_WEAPONS
        self.assertFalse([name for name in pool(self) if name in UNIQUE_WEAPONS])
        self.assertNotIn("Kellogg's Pistol", {loc["name"] for loc in self.world.active_locations()})
