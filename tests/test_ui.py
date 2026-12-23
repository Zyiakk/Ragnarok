import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ragnarok import ui as U, values as V


class Page(unittest.TestCase):
    def test_defaults_inside_ranges(self):
        for k, t, _, lo, hi, _, f in U.SETTINGS:
            if t == "Number":
                self.assertTrue(lo <= U.to_page(k, U.DEFAULTS[k]) <= hi, k)

    def test_spec_table(self):
        self.assertEqual(U.to_page("Range", V.RANGE), 8.0)
        self.assertEqual(U.to_var("Range", 20), 1500.0)
        self.assertEqual(U.to_var("BurnJodi", 1.0), True)
        self.assertEqual(U.DEFAULTS["SpreadPct"], 30.0)
        self.assertEqual([s[0] for s in U.SETTINGS], ["BurnJodi", "BurnFollowers", "Range", "DamagePct", "BurnTime", "SpreadPct",
                                                      "PatchesOn", "PatchTime", "LightOn", "WeaponLight", "GasTime"])

    def test_weapon_light_toggle(self):
        row = U.field_rows()[U.ROW + U.WEAPON_LIGHT]
        self.assertEqual((row["Entry"], row["Key"], row["Type"], row["Label"]), (U.ENTRY, "WeaponLight", "Toggle", "Weapon light"))
        self.assertIs(U.DEFAULTS[U.WEAPON_LIGHT], True)   # on: the game's behaviour until the player switches it off
        self.assertGreater(row["Order"], U.field_rows()[U.ROW + "LightOn"]["Order"])

    def test_rows_prefixed_and_numbers_ranged(self):
        rows = U.field_rows()
        self.assertTrue(all(r.startswith(U.ROW) for r in rows))
        for r in rows.values():
            if r["Type"] == "Number": self.assertLess(r["Min"], r["Max"])
