from Options import OptionError

from .bases import Fallout4TestBase


class TestDefaultGoal(Fallout4TestBase):
    def test_goal_event_exists(self):
        event = self.multiworld.get_location("Base Game Ending", self.player)
        self.assertIsNone(event.address)
        self.assertEqual(event.item.name, "Base Game Complete")

    def test_beatable(self):
        # The goal needs story items now: not from the start, but with everything collected.
        self.assertBeatable(False)
        self.collect_all_but([])
        self.assertBeatable(True)


class TestUnimplementedGoalsRejected(Fallout4TestBase):
    auto_construct = False  # build inside the test so the expected error can be caught
    run_default_tests = False

    def test_dlc_goal_rejected(self):
        self.options = {"goals": ["Base Game", "Far Harbor"]}
        with self.assertRaises(OptionError):
            self.world_setup()

    def test_empty_goals_rejected(self):
        self.options = {"goals": []}
        with self.assertRaises(OptionError):
            self.world_setup()
