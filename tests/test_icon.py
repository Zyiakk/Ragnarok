"""Wheel silhouettes are displayed at roughly two screen pixels per three texels."""
from pathlib import Path
import unittest
from PIL import Image

ICON = Path(__file__).resolve().parents[1] / "build/T_RK_Icon.png"


@unittest.skipUnless(ICON.exists(), "run Blender first")
class Wheel(unittest.TestCase):
    def test_barrel_up_left(self):
        with Image.open(ICON) as icon:
            self.assertEqual(icon.size, (320, 224))
            alpha = icon.getchannel("A")
            left, top, right, bottom = alpha.getbbox()
            self.assertGreater(min(left, top, 320-right, 224-bottom), 4)
            self.assertTrue(230 <= right-left <= 275)
            self.assertIsNotNone(alpha.crop((0, 0, 100, 100)).getbbox())
            self.assertIsNone(alpha.crop((0, 140, 100, 224)).getbbox())
