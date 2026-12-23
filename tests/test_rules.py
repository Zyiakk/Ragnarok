import math, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ragnarok import rules as R, values as V

F = (0.0, 1.0, 0.0)


class Cone(unittest.TestCase):
    def test_axis_and_range(self):
        self.assertTrue(R.in_cone((0, 0, 0), F, (0, 500, 0)))
        self.assertTrue(R.in_cone((0, 0, 0), F, (0, V.RANGE, 0)))
        self.assertFalse(R.in_cone((0, 0, 0), F, (0, V.RANGE + 1, 0)))
        self.assertFalse(R.in_cone((0, 0, 0), F, (0, -50, 0)))

    def test_width_grows(self):
        r = lambda along: V.BEAM_R0 + along * math.tan(math.radians(V.HALF_ANGLE))
        self.assertTrue(R.in_cone((0, 0, 0), F, (r(100) - 1, 100, 0)))
        self.assertFalse(R.in_cone((0, 0, 0), F, (r(100) + 1, 100, 0)))
        self.assertTrue(R.in_cone((0, 0, 0), F, (r(700) - 1, 700, 0)))
        self.assertGreater(r(800), 140)   # about 1.5 m wide at full range


class Rule(unittest.TestCase):
    def test_who(self):
        z = dict(kind="zombie", health=2); f = dict(kind="figure", health=5); j = dict(kind="figure", health=5, is_jodi=True)
        self.assertTrue(R.can_burn(z, None)); self.assertFalse(R.can_burn(f, None)); self.assertFalse(R.can_burn(j, None))
        self.assertTrue(R.can_burn(f, None, burn_followers=True)); self.assertTrue(R.can_burn(j, None, burn_jodi=True))
        self.assertFalse(R.can_burn(dict(kind="zombie", health=0), None))


class Patches(unittest.TestCase):
    def test_merge_and_cap(self):
        self.assertEqual(R.patch_action((0, 0, 0), [(50, 0, 0)]), ("refresh", 0))
        self.assertEqual(R.patch_action((0, 0, 0), [(200, 0, 0)]), ("new", None))
        full = [(i * 1000, 0, 0) for i in range(V.PATCH_MAX)]
        self.assertEqual(R.patch_action((500, 500, 0), full), ("new", 0))


class Burning(unittest.TestCase):
    def test_common_zombie_dies_while_burning(self):
        hs, t = R.burn_steps(2.0)
        self.assertLessEqual(min(hs), 0)
        self.assertLessEqual(t, V.BURN_TIME + 1e-9)

    def test_strong_survives(self):
        hs, t = R.burn_steps(30.0)
        self.assertAlmostEqual(hs[-1], 30 - V.BURN_DPS * V.BURN_TIME, places=3)
        self.assertAlmostEqual(t, V.BURN_TIME)

    def test_corpse_burn_limited(self):
        hs, t = R.burn_steps(0.05)
        self.assertLessEqual(t, V.CORPSE_BURN + V.BURN_TICK + 1e-9)

    def test_beam_kills_common_zombie_fast(self):
        self.assertLess(2.0 / V.BEAM_DPS, 1.5)
