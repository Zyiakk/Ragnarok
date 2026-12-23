import os, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
if "ALTUI_DEV" not in os.environ:   # the AltUI checkout named in config.sh
    import subprocess
    os.environ["ALTUI_DEV"] = subprocess.run(["bash", "-c", 'source config.sh && printf %s "$ALTUI_DEV"'], cwd=ROOT,
                                             capture_output=True, text=True, check=True).stdout
sys.path[:0] = [str(ROOT / "assets/gen"), str(ROOT / "scripts")]
import gen_ragnarok as g
from ragnarok import names as N, values as V


def nodes(fnd):
    return fnd["graph"]["nodes"]


class Gen(unittest.TestCase):
    def setUp(self):
        self.list = g.build()
        self.assets = {e["path"]: e for e in self.list}
        self.weapon = self.assets[N.WEAPON]
        self.fns = {f["name"]: f for f in self.weapon["functions"]}

    def test_order_stubs_classes_tables(self):
        kinds = [("table" if e["type"] == "datatable" else "stub" if not e["path"].startswith(N.ROOT) else "class") for e in self.list]
        self.assertEqual(kinds, sorted(kinds, key=["stub", "class", "table"].index))

    def test_parents(self):
        self.assertEqual(self.weapon["parent"], N.HK416)
        self.assertEqual(self.assets[N.ITEM]["parent"], N.ITEM_HK416)
        self.assertEqual(self.assets[N.FUEL_ITEM]["parent"], N.ITEM_AMMO)
        self.assertEqual(self.assets[N.TANK]["parent"], g.P_MAGCOMP)
        self.assertEqual(self.assets[N.TANK]["defaults"]["StaticMesh"], N.obj(N.MESH_TANK))
        self.assertEqual(self.assets[N.FIRE]["parent"], "/Script/Engine.Actor")
        self.assertEqual(self.assets[N.BURN]["parent"], "/Script/Engine.ActorComponent")
        self.assertEqual(self.assets[N.PATCH]["parent"], "/Script/Engine.Actor")

    def test_overrides(self):
        over = {k for k, f in self.fns.items() if f.get("override")}
        self.assertEqual(over, {"Get Weapon Name", "Get Weapon Icon", "Get Fire Colddown Time", g.SHOW, "Fire", "Reload", "Init Gun with Data",
                                "Reset Default Attributes", g.HAS, g.TRY, g.SETVIS})
        stub = {f["name"] for f in self.assets[N.GUN_BASE]["functions"]} | {f["name"] for f in self.assets[g.P_WEAPON]["functions"]}
        # Set Visible is in AltUI's kit stand-in of Weapon_Base (gen_stubs), not in our augment
        self.assertTrue(over - {"Get Weapon Name", g.SETVIS} <= stub)

    def test_reload_keeps_montage(self):
        calls = nodes(self.fns["Reload"])
        self.assertTrue(any(n.get("function") == "Play Montage" for n in calls))
        self.assertTrue(any(n.get("in", {}).get("montage name") == "Reload" for n in calls))

    def test_fire_has_no_shot(self):
        calls = {(n.get("function")) for n in nodes(self.fns["Fire"])}
        for bad in ["Shoot Fx", "Create Ballistic", "Apply Gun Recoil", "Play Montage With Name", "Get Player Montage", "Play Montage"]:
            self.assertNotIn(bad, calls)
        for need in ["Change Ammo Count", "Change Nomontage Time", "On Weapon Fired", g.FLAME_ON, "Make Shoot Sound"]:
            self.assertIn(need, calls)
        dec = [n for n in nodes(self.fns["Fire"]) if n.get("function") == "Change Ammo Count"][0]
        self.assertEqual(dec["in"]["increment"], "-1")

    def test_colddown_is_fire_gap(self):
        lit = [n for n in nodes(self.fns["Get Fire Colddown Time"]) if n.get("function") == "MakeLiteralFloat"][0]
        self.assertAlmostEqual(float(lit["in"]["Value"]), V.FIRE_GAP)

    def test_jet_mesh_and_burning_sound(self):
        ins = [str(n.get("in", {})) for n in nodes(self.fns[g.FLAME_ON])]
        self.assertTrue(any(N.FX_FLAME in str(n) for n in nodes(self.fns["Jet 0"])) and any(N.SND_BURN in i for i in ins))
        timers = {n["in"]["FunctionName"] for n in nodes(self.fns[g.FLAME_ON]) if n.get("function") == "K2_SetTimer"}
        self.assertEqual(timers, {g.FLAME_OFF, g.MUZZLE_FLICKER})
        names = [n.get("name") for n in self.weapon["event_graph"]["nodes"] if n["kind"] == "custom_event"]
        self.assertEqual(sorted(names), sorted([g.FLAME_OFF, g.MUZZLE_FLICKER]))

    def test_tables(self):
        items = self.assets[N.ROOT + "/Mod_ExtraItemTable"]
        self.assertEqual(items["row_struct"], g.P_ITEM_S)
        gun, fuel = items["rows"][N.ROW_GUN], items["rows"][N.ROW_FUEL]
        self.assertEqual((gun["ItemClass"], gun["InteractiveClass"], gun["ActorClass"]), ("NewEnumerator3", N.cls(N.WEAPON), N.cls(N.ITEM)))
        self.assertEqual((fuel["ItemClass"], fuel["HyperBoxGroup"], fuel["NumberOfPick"], fuel["IsConsumable"]), ("NewEnumerator4", "Ammo", V.PACK, True))
        w = self.assets[N.ROOT + "/Mod_ExtraWeaponTable"]
        self.assertEqual(w["row_struct"], g.P_WEAPONTBL_S)
        self.assertEqual(w["rows"][N.ROW_GUN], dict(Ammo=N.ROW_FUEL, DefaultMagSize=V.MAG, Flag=0, AmmoBoxSize=V.AMMO_BOX,
                                                    Icon=N.obj(N.HUD_SPRITE)))   # score screen picture
        mod = self.assets[N.ROOT + "/TKA_Mod_Table"]["rows"]
        self.assertEqual(list(mod), [N.MOD]); self.assertEqual(mod[N.MOD]["Tables"], [])


class Fire(unittest.TestCase):
    def setUp(self):
        self.list = g.build()
        last = {}
        for e in self.list: last[e["path"]] = e      # the second pass of a class wins
        self.a = last

    def fns(self, path): return {f["name"]: f for f in self.a[path]["functions"]}

    def test_two_passes(self):
        paths = [e["path"] for e in self.list]
        for p in (N.FIRE, N.BURN, N.PATCH):
            self.assertEqual(paths.count(p), 3)
            first = paths.index(p)
            self.assertNotIn("functions", self.list[first])
            second = paths.index(p, first + 1)
            self.assertTrue(all("graph" not in f for f in self.list[second]["functions"]))
        self.assertLess(paths.index(N.FIRE), paths.index(N.WEAPON))

    def test_damage_has_jodi_as_murderer(self):
        w = self.fns(N.WEAPON)
        for graph in (nodes(w[g.BEAM]), self.a[N.BURN]["event_graph"]["nodes"]):
            hurts = [n for n in graph if n.get("function") == "Got Hurt"]
            self.assertEqual(len(hurts), 1)
            self.assertNotEqual(hurts[0]["in"]["murderer"], "None")

    def test_settings_defaults(self):
        v = {x["name"]: x.get("default") for x in self.a[N.FIRE]["variables"]}
        self.assertEqual(v["BurnJodi"], "false"); self.assertEqual(v["BurnFollowers"], "false")
        self.assertAlmostEqual(float(v["Range"]), V.RANGE); self.assertAlmostEqual(float(v["SpreadPct"]), 30.0)

    def test_fire_calls_beam_and_ground(self):
        calls = [n.get("function") for n in nodes(self.fns(N.WEAPON)["Fire"])]
        self.assertTrue({g.BEAM, g.GROUND} <= set(calls))

    def test_reset_restores_every_default_then_saves(self):
        from ragnarok import ui
        events = self.a[N.FIRE]["event_graph"]
        by_id = {n["id"]: n for n in events["nodes"]}
        row = ui.field_rows()[ui.ROW + ui.RESET]
        self.assertEqual(row["Type"], "Button")
        test = next(n for n in by_id.values() if n.get("in", {}).get("B") == row["Key"])
        branch = next(n for n in by_id.values() if n.get("in", {}).get("Condition") == "@"+test["id"]+".ReturnValue")
        chain = next(e for e in events["exec"] if e[0] == branch["id"]+":then")
        self.assertEqual(by_id[chain[-1]]["function"], g.rk_fire.SAVE)
        restored = [by_id[i] for i in chain[1:-1]]
        self.assertEqual({n["var"]: n["in"][n["var"]] for n in restored},
                         {k: g.rk_fire.lit(v) for k, v in ui.DEFAULTS.items()})

    def test_original_flame_offsets(self):
        class Math:
            fmax = staticmethod(max)
            def sel(self, cond, a, b): return a if cond else b
        import operator
        m = Math()
        m.sub, m.gt, m.div, m.mul = operator.sub, operator.gt, operator.truediv, operator.mul
        for metres in range(3, 16):
            offsets = [float(d) for d in g.jet_offsets(m, metres*100) if float(d)>=0]
            self.assertEqual(offsets[0], 0)
            self.assertAlmostEqual(offsets[-1]+V.JET_REACH, metres*100)
            self.assertTrue(all(0 < b-a <= V.JET_STEP for a,b in zip(offsets, offsets[1:])))
        for i in range(V.JET_COUNT):
            segment = nodes(self.fns(N.WEAPON)["Jet "+str(i)])
            self.assertIn(N.FX_FLAME, str(segment))
            self.assertIn("SetAllowScalability", str(segment))

    def test_pool_visible_without_niagara(self):
        self.assertIn(N.MESH_POOL, str(self.a[N.PATCH]["components"]))
        start = nodes(self.fns(N.PATCH)["Start"])
        self.assertNotIn(N.FX_FLAME, str(start))
        self.assertIn("SetAllowScalability", str(start))
        self.assertIn("Ignite", str(nodes(self.fns(N.FIRE)["Place Patch"])))

    def test_weapon_dip(self):
        import operator
        class Math:
            i2f = staticmethod(float)
            div, mul, sub = map(staticmethod, (operator.truediv, operator.mul, operator.sub))
        steps = [g.dip_distance(Math(), i) for i in range(V.DIP_STEPS+1)]
        self.assertEqual(steps[0], 0)
        self.assertEqual(steps[-1], 1.5)
        self.assertTrue(all(b>a for a,b in zip(steps, steps[1:])))
        self.assertGreater(V.DIP_RELEASE, V.FIRE_GAP)
        weapon = self.fns(N.WEAPON)
        self.assertIn(g.DIP_START, str(nodes(weapon["Fire"])))
        self.assertIn("K2_ClearTimer", str(nodes(weapon[g.DIP_TICK])))


class GasAndGifts(unittest.TestCase):
    def setUp(self):
        self.a = {e["path"]: e for e in g.build()}
        self.fire = self.a[N.FIRE]

    def test_gas_tank_stub_has_the_game_signatures(self):
        stub = self.a[N.GAS_TANK]
        self.assertEqual(stub["parent"], N.INTERACTIVE)
        self.assertEqual({f["name"] for f in stub["functions"]}, {"Is Leaking", "Detonated", "Get Aimming Location"})

    def test_heat_gas_detonates_through_the_game(self):
        heat = next(f for f in self.fire["functions"] if f["name"] == g.rk_fire.HEAT_GAS)
        calls = [n.get("function") for n in heat["graph"]["nodes"]]
        self.assertIn("Detonated", calls); self.assertIn("Is Leaking", calls)

    def test_beam_and_ground_fire_heat_gas(self):
        beam = next(f for f in self.a[N.WEAPON]["functions"] if f["name"] == g.BEAM)
        self.assertIn(g.rk_fire.HEAT_GAS, [n.get("function") for n in beam["graph"]["nodes"]])
        self.assertIn(g.rk_fire.HEAT_GAS, [n.get("function") for n in self.fire["event_graph"]["nodes"]])

    def test_buttons_give_gun_and_fuel(self):
        from ragnarok import ui
        rows = ui.field_rows()
        self.assertEqual([rows[ui.ROW + k]["Type"] for k, _ in ui.BUTTONS], ["Button", "Button"])
        ev = self.fire["event_graph"]["nodes"]
        self.assertIn("Got A Gun", [n.get("function") for n in ev])
        put = next(n for n in ev if n.get("function") == "Put Item to Bag")
        self.assertEqual((put["in"]["item name"], put["in"]["num"]), (N.ROW_FUEL, str(V.FUEL_GIFT)))
        orders = sorted(r["Order"] for r in rows.values())
        self.assertEqual(orders, sorted(set(orders)))


class HudIcon(unittest.TestCase):
    def test_weapon_icon_is_our_sprite(self):
        w = [e for e in g.build() if e["path"] == N.WEAPON][-1]      # the full pass
        f = next(f for f in w["functions"] if f["name"] == "Get Weapon Icon")
        self.assertTrue(f["override"] and f["pure"])
        self.assertEqual(f["graph"]["nodes"][0]["in"]["WeaponIcon"], N.obj(N.HUD_SPRITE))


class WeaponLight(unittest.TestCase):
    """The page's "Weapon light" (as Pale Dragon 2026-12-23): the game's lamp hidden and dark while off, never destroyed."""
    def setUp(self):
        self.list = g.build()
        last = {}
        for e in self.list: last[e["path"]] = e
        self.a = last
        self.w = {f["name"]: f for f in last[N.WEAPON]["functions"]}

    def test_overrides_call_the_game(self):
        for name in (g.HAS, g.TRY, g.SETVIS):
            self.assertTrue(self.w[name]["override"], name)
        self.assertTrue(self.w[g.HAS]["pure"] and self.w[g.LIGHT_ON]["pure"])
        self.assertEqual([p["name"] for p in self.w[g.TRY]["inputs"]], ["power on", "sound"])
        self.assertEqual([p["name"] for p in self.w[g.TRY]["outputs"]], ["successed"])
        self.assertEqual([p["name"] for p in self.w[g.HAS]["outputs"]], ["yes"])
        for name in (g.TRY, g.SETVIS):   # the game's version still runs (light on; Set Visible always first)
            parents = [n for n in nodes(self.w[name]) if n["kind"] == "call_parent"]
            self.assertEqual([(n["function"], n["class"]) for n in parents], [(name, g.P_WEAPON)])
        self.assertEqual(self.w[g.SETVIS]["graph"]["exec"][0][:2], ["entry", "sup"])

    def test_lamp_hidden_never_destroyed(self):
        calls = [(n.get("class"), n.get("function")) for n in nodes(self.w[g.APPLY]) if n["kind"] == "call"]
        self.assertIn((N.FLASHLIGHT, g.SETVIS), calls)   # the lamp's own Set Visible: hidden + powered off
        for f in self.w.values():
            if f["name"] in (g.HAS, g.TRY, g.SETVIS, g.APPLY, g.LIGHT_ON):
                self.assertNotIn("K2_DestroyActor", [n.get("function") for n in nodes(f)], f["name"])
                self.assertNotIn("K2_DestroyComponent", [n.get("function") for n in nodes(f)], f["name"])

    def test_fire_and_flame_untouched(self):
        # the light functions do not reach the flame, the muzzle light or the fire actor's spawning
        for name in (g.HAS, g.TRY, g.SETVIS, g.APPLY, g.LIGHT_ON):
            fns = {n.get("function") for n in nodes(self.w[name])}
            self.assertFalse(fns & {g.FLAME_ON, g.FIRE_FN, "Fire", g.BEAM, g.GROUND}, name)
            self.assertNotIn("Light", {n.get("var") for n in nodes(self.w[name])}, name)   # Ragnarök's own muzzle light

    def test_stubs_and_setting(self):
        stub = {f["name"] for f in self.a[g.P_WEAPON]["functions"]}
        self.assertTrue({g.HAS, g.TRY, g.ISVIS} <= stub)
        self.assertIn("Flashlight", [v["name"] for v in self.a[g.P_WEAPON]["variables"]])
        self.assertEqual({f["name"] for f in self.a[N.FLASHLIGHT]["functions"]}, {g.SETVIS, "Switch Power", "Is Power On"})
        from ragnarok import ui
        for path in (N.FIRE, N.SG):
            v = {x["name"]: x.get("default") for x in self.a[path]["variables"]}
            self.assertEqual(v[ui.WEAPON_LIGHT], "true", path)

    def test_settings_push_to_guns(self):
        fire = {f["name"]: f for f in self.a[N.FIRE]["functions"]}
        push = fire[g.rk_fire.PUSH]
        self.assertIn((N.WEAPON, g.APPLY), [(n.get("class"), n.get("function")) for n in nodes(push)])
        ev = self.a[N.FIRE]["event_graph"]
        by_id = {n["id"]: n for n in ev["nodes"]}
        begin = next(c for c in ev["exec"] if c[0] == "bp")
        self.assertEqual([by_id[i].get("function") for i in begin[1:3]], [g.rk_fire.LOAD, g.rk_fire.PUSH])
        saves = {i for i, n in by_id.items() if n.get("function") == g.rk_fire.SAVE and n["kind"] == "call_self"}
        after = [by_id[c[1]].get("function") for c in ev["exec"] if c[0] in saves]
        self.assertEqual(after, [g.rk_fire.PUSH])      # every page change and Reset: saved, then pushed
        # the weapon's first pass (LIT, RK Light On, RK Apply Light) comes before BP_RK_Fire's graphs
        paths = [e["path"] for e in self.list]
        first_w = paths.index(N.WEAPON)
        full_fire = len(paths) - 1 - paths[::-1].index(N.FIRE)
        self.assertLess(first_w, full_fire)
        self.assertEqual({f["name"] for f in self.list[first_w]["functions"]}, {g.LIGHT_ON, g.APPLY})

    def test_exec_nodes_are_wired(self):
        # exec nodes in BPGen: left out of every chain they are pruned and read as default (Pale Dragon's PD Light On, 2026-12-23)
        impure = {"GetActorOfClass", "GetAllActorsOfClass", "DoesSaveGameExist", "LoadGameFromSlot", "CreateSaveGameObject", "SaveGameToSlot"}
        for e in self.list:
            graphs = [f.get("graph") for f in e.get("functions", [])] + [e.get("event_graph")]
            for gr in filter(None, graphs):
                wired = {i.split(":")[0] for c in gr["exec"] for i in c}
                for n in gr["nodes"]:
                    if n.get("function") in impure:
                        self.assertIn(n["id"], wired, (e["path"], n["function"]))

    def test_one_primary_return_per_graph(self):
        # BPGen: a second "return" merges into the first (the last default wins); extra exits are "return_new"
        for e in self.list:
            for f in e.get("functions", []):
                kinds = [n["kind"] for n in f.get("graph", {}).get("nodes", [])]
                self.assertLessEqual(kinds.count("return"), 1, (e["path"], f["name"]))
