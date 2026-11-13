from test.bases import WorldTestBase

from ..world import Fallout4World


class Fallout4TestBase(WorldTestBase):
    game = "Fallout 4"
    world: Fallout4World
