import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ragnarok import values as v, names as n


class Values(unittest.TestCase):
    def test_ten_units_per_second(self):
        self.assertAlmostEqual(1 / v.FIRE_GAP, 10)
        self.assertEqual(v.MAG / (1 / v.FIRE_GAP), 10)   # one tank lasts 10 s

    def test_muzzle_points_along_y(self):
        (x, y, z), (p, yaw, r) = v.SOCKETS["Muzzle"]
        self.assertGreater(y, 50); self.assertAlmostEqual(x, 0, places=3); self.assertEqual(yaw, 90.0)
        self.assertLess(v.SOCKETS["Shoulder"][0][1], 0)
        self.assertTrue(v.LENGTH[0] <= v.SOCKETS["Shoulder"][0][1] and y <= v.LENGTH[1])

    def test_hk416_socket_names(self):
        self.assertEqual(set(v.SOCKETS), {"Muzzle", "Socket Flashlight", "Optics", "Hand", "Shoulder", "Grip", "Mag"})

    def test_names(self):
        self.assertTrue(all(p.startswith(n.ROOT + "/RK_") or "/" + "SM_RK_" in p or "/T_RK_" in p or "_RK_" in p
                            for p in [n.WEAPON, n.ITEM, n.FUEL_ITEM, n.TANK, n.MESH_GUN, n.MESH_TANK, n.ICON_GUN, n.ICON_FUEL]))
        self.assertEqual(n.cls(n.WEAPON), "/Game/Mod/Ragnarok/Weapon_RK_Ragnarok.Weapon_RK_Ragnarok_C")
        self.assertTrue(n.ROW_GUN.startswith("RK_") and n.ROW_FUEL.startswith("RK_"))
