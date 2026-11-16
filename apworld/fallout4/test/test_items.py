from ..items import CLASSIFICATION, FILLER, TRAPS
from .bases import Fallout4TestBase


def pool(test: Fallout4TestBase) -> list[str]:
    return [item.name for item in test.multiworld.itempool if item.player == test.player]


class TestItemPoolDefault(Fallout4TestBase):
    def test_one_item_per_location(self):
        self.assertEqual(len(pool(self)), len(self.world.active_locations()))

    def test_about_fifteen_percent_traps(self):
        names = pool(self)
        traps = sum(name in TRAPS for name in names)
        self.assertEqual(traps, round(len(names) * 15 / 100))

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
        self.assertTrue(all(name in TRAPS for name in pool(self)))


class TestItemTables(Fallout4TestBase):
    def test_filler_and_traps_classified(self):
        self.assertIn("Spawn Deathclaw", TRAPS)
        self.assertIn("Shipment of Steel - 100", FILLER)
        self.assertEqual(CLASSIFICATION["Spawn Deathclaw"].name, "trap")
