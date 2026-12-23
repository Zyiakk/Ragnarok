#!/usr/bin/env python3
"""What VERIFY OK does not see, on the packed Ragnarok.pak: exactly the expected files (no kit stand-in packed), the classes'
real parents, every override a function of the game's class (knowledge/api), Fire's bytecode without the shot (no Shoot Fx,
Create Ballistic, Apply Gun Recoil) but with one unit of fuel and the flame, the game's effect and sound named by path, the
parent calls bound to the game's HK416, the table rows, the weapon mesh's sockets as values.SOCKETS and the mesh along +Y as
the game's weapons (UE Viewer export). Usage: verify_cooked.py <Ragnarok.pak> (needs ALTUI_DEV, TOOLS_DEV, UMODEL)."""
import json, os, re, struct, subprocess, sys, tempfile
from pathlib import Path
REPO = Path(__file__).resolve().parents[1]
ALTUI = Path(os.environ["ALTUI_DEV"]); modtools = Path(os.environ["TOOLS_DEV"])
sys.path[:0] = [str(ALTUI / "scripts"), str(REPO / "scripts"), str(REPO / "assets" / "gen")]
from uasset_props import read_summary, dump
from ragnarok import names as N, values as V
import gen_ragnarok as G

BPDUMP = ALTUI / "tools/bpdump/bin/Release/net10.0/bpdump"
UMODEL = os.environ.get("UMODEL") or str(REPO.parents[1] / "workbench/tools/UEViewer/umodel")
base = lambda p: p.rsplit("/", 1)[1]
CLASSES = {base(N.WEAPON): N.HK416, base(N.ITEM): N.ITEM_HK416, base(N.FUEL_ITEM): N.ITEM_AMMO,
           base(N.TANK): "/Game/Project/Actors/Weapons/Equipment/Gun_Mag_Comp",
           base(N.FIRE): "/Script/Engine.Actor", base(N.BURN): "/Script/Engine.ActorComponent", base(N.PATCH): "/Script/Engine.Actor"}
FILES = set(CLASSES) | {"TKA_Mod_Table", "Mod_ExtraItemTable", "Mod_ExtraWeaponTable", base(N.MESH_GUN), base(N.MESH_TANK), base(N.MESH_POOL), base(N.MAT_POOL),
                        base(N.ICON_GUN), base(N.ICON_FUEL), base(N.HUD_TEX), base(N.HUD_SPRITE), base(N.SCORCH_TEX), base(N.SCORCH_MAT), base(N.SG),
                        "AltUI_Entries", "AltUI_Fields", "TKA_BlueprintLoader"} | {"M_RK_" + m for m in V.PALETTE}
STUBS = {base(p) for p in (N.GUN_BASE, N.HK416, N.ITEM_HK416, N.ITEM_AMMO, N.CHARACTER_BASE, N.PLAYER_BASE, N.GAS_TANK)}


def fail(msg):
    print("VERIFY_COOKED FAIL:", msg); sys.exit(1)


def api_functions(cls):
    out = {}
    for line in (modtools / "knowledge/api" / (cls + ".txt")).read_text().splitlines():
        m = re.match(r"  (\S.*?)\s{2,}\((.*?)\)\s+\[", line)
        if m: out[m.group(1)] = m.group(2)
    return out


def pseudo(uasset, tmp):
    js = Path(tmp) / (Path(uasset).stem + ".json")
    subprocess.run([str(BPDUMP), uasset, str(js)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    txt = subprocess.run([sys.executable, str(ALTUI / "scripts/kismet_pp.py"), str(js)], check=True, capture_output=True, text=True).stdout
    fns, cur = {}, None
    for line in txt.splitlines():
        if line.startswith("==== "): cur = line[5:]; fns[cur] = []
        elif cur: fns[cur].append(line)
    return {k: "\n".join(v) for k, v in fns.items()}, txt


def verify(folder, tmp):
    found = {f.stem for f in folder.rglob("*.uasset")}
    if found != FILES: fail("files %s" % sorted(found ^ FILES))
    if found & STUBS: fail("stand-ins packed %s" % (found & STUBS))
    paths = {f.stem: str(f) for f in folder.rglob("*.uasset")}
    # parents
    for name, parent in CLASSES.items():
        _, names, imports, exports, _ = read_summary(paths[name])
        own = next(e for e in exports if e[0] == name + "_C")
        sup = imports[-own[2] - 1]
        want = (parent.rsplit(".", 1)[1], parent.rsplit(".", 1)[0]) if parent.startswith("/Script/") else (base(parent) + "_C", parent)
        if (sup[3], imports[-sup[2] - 1][3]) != want: fail("%s parent %s" % (name, sup))
    # overrides against the game's classes
    gun_api = {**api_functions("Weapon_Base"), **api_functions("Weapon_Gun_Base")}
    _, names, imports, exports, _ = read_summary(paths[base(N.WEAPON)])
    exported = {e[0] for e in exports}
    over = {f["name"] for f in G.weapon()["functions"] if f.get("override")}
    if not over <= exported: fail("overrides missing %s" % (over - exported))
    if not over <= set(gun_api): fail("override not in the game's gun classes %s" % (over - set(gun_api)))
    for f in G.SIG_GUN:
        want = [p["name"] for p in f.get("inputs", []) + f.get("outputs", [])]
        got = [p.split(":")[0].replace("out ", "").replace("ref ", "").strip() for p in gun_api[f["name"]].split(",") if p.strip()]
        if want != got: fail("signature %s: ours %s, game %s" % (f["name"], want, got))
    # bytecode
    fns, txt = pseudo(paths[base(N.WEAPON)], tmp)
    fire = fns.get("Fire", "")
    for bad in ("Shoot Fx", "Create Ballistic", "Apply Gun Recoil", "Get Player Montage", "Play Montage"):
        if bad in fire: fail("Fire calls %s" % bad)
    if G.DIP_START not in fire or "Change Ammo Count(-1)" not in fire or G.FLAME_ON not in fire: fail("Fire without fuel or flame:\n" + fire)
    for path in (N.FX_FLAME, N.SND_BURN):
        if path not in txt: fail("not loaded by path: " + path)
    for fn_name in ("Init Gun with Data", "Reset Default Attributes"):
        if "Weapon_HK416" not in " ".join(i[3] for i in imports): fail("HK416 not imported")
    for f in ("Beam", "Ground"):
        if f not in fire: fail("Fire does not call " + f)
    beam = fns.get("Beam", "")
    if "Got Hurt(" not in beam or "noobject" in beam.split("Got Hurt(")[1].split("\n")[0]: fail("Beam without a murderer:\n" + beam)
    bfns, btxt = pseudo(paths[base(N.BURN)], tmp)
    hurt = [l for l in btxt.splitlines() if "Got Hurt(" in l]
    if len(hurt) != 1 or "noobject" in hurt[0]: fail("Burn Tick Got Hurt %s" % hurt)
    for path in (N.FX_FLAME, N.FX_SMOKE, N.SND_BURN):
        if path not in btxt: fail("RK_Burn does not load " + path)
    # the page: rows, the loader's row naming BP_RK_Fire, the interface on it
    from ragnarok import ui as UI
    frows = dump(paths["AltUI_Fields"])["AltUI_Fields"]["rows"]
    if set(frows) != set(UI.field_rows()): fail("AltUI_Fields rows %s" % sorted(frows))
    lrow = json.dumps(dump(paths["TKA_BlueprintLoader"]), default=str)
    if base(N.FIRE) + "_C" not in lrow: fail("loader row does not name BP_RK_Fire")
    _, fnames, fimports, fexports, _ = read_summary(paths[base(N.FIRE)])
    if "BPI_AltUIMod_C" not in {i[3] for i in fimports}: fail("BP_RK_Fire without BPI_AltUIMod")
    if not {"Get AltUI Value", "Get AltUI Greyed"} <= {e[0] for e in fexports}: fail("BP_RK_Fire page functions missing")
    # HUD icon: Get Weapon Icon returns our sprite (signature as the game's Weapon_Base)
    for f in G.SIG_WEAPON:
        want = [p["name"] for p in f.get("inputs", []) + f.get("outputs", [])]
        got = [p.split(":")[0].replace("out ", "").strip() for p in gun_api[f["name"]].split(",") if p.strip()]
        if want != got: fail("signature %s: ours %s, game %s" % (f["name"], want, got))
    if base(N.HUD_SPRITE) not in fns.get("Get Weapon Icon", ""): fail("Get Weapon Icon:\n" + fns.get("Get Weapon Icon", ""))
    sp = dump(paths[base(N.HUD_SPRITE)])[base(N.HUD_SPRITE)]["props"]
    if sp.get("BakedSourceDimension") != {"x": float(V.HUD_W), "y": float(V.HUD_H)}: fail("sprite %s" % sp.get("BakedSourceDimension"))
    # gas tanks: our stub's signatures are the game's, Heat Gas calls the game's own Detonated, the buttons give gun and fuel
    gas_api = api_functions("GasTank_Base")
    for f in G.SIG_GAS:
        want = [p["name"] for p in f.get("inputs", []) + f.get("outputs", [])]
        got = [p.split(":")[0].replace("out ", "").replace("ref ", "").strip() for p in gas_api[f["name"]].split(",") if p.strip()]
        if want != got: fail("signature %s: ours %s, game %s" % (f["name"], want, got))
    # Detonated / Is Leaking are BlueprintEvents of the game: called by name on the tank (virtual, no function import)
    ffns, ftxt = pseudo(paths[base(N.FIRE)], tmp)
    heat = ffns.get("Heat Gas", "")
    if "Tank.Detonated(From)" not in heat or "Tank.Is Leaking(" not in heat: fail("Heat Gas:\n" + heat)
    for want in ("Got A Gun(", "Put Item to Bag("):
        if want not in ftxt: fail("BP_RK_Fire does not call " + want)
    if "Get Aimming Location" not in fns.get("Beam", ""): fail("Beam does not heat gas tanks")
    # weapon light (page toggle "Weapon light"): the overrides call the game's Weapon_Base, the lamp is hidden by its own Set
    # Visible and never destroyed, RK Light On really reads BP_RK_Fire (GetActorOfClass not pruned), BP_RK_Fire pushes it
    light = {G.HAS, G.TRY, G.SETVIS, G.LIGHT_ON, G.APPLY}
    if not light <= exported: fail("weapon light functions missing %s" % (light - exported))
    pairs = {(i[3], imports[-i[2] - 1][3]) for i in imports if i[1] == "Function"}
    if not {(G.SETVIS, "Weapon_Base_C"), (G.TRY, "Weapon_Base_C")} <= pairs: fail("weapon light parent calls %s" % sorted(pairs))
    if not {"Flashlight", "Switch Power", "Is Power On", G.LIT, "GetActorOfClass", UI.WEAPON_LIGHT} <= set(names): fail("weapon light names")
    if "GetActorOfClass" not in fns.get(G.LIGHT_ON, "") or UI.WEAPON_LIGHT not in fns.get(G.LIGHT_ON, ""):
        fail("RK Light On does not read BP_RK_Fire:\n" + fns.get(G.LIGHT_ON, ""))
    for f in light:
        if "Destroy" in fns.get(f, ""): fail("%s destroys something:\n%s" % (f, fns[f]))
    if G.APPLY not in fns.get(G.SETVIS, ""): fail("Set Visible does not apply the light:\n" + fns.get(G.SETVIS, ""))
    if G.PUSH not in {e[0] for e in fexports} or G.APPLY not in fnames: fail("BP_RK_Fire without Push Weapon Light")
    if G.APPLY not in ffns.get(G.PUSH, ""): fail("Push Weapon Light:\n" + ffns.get(G.PUSH, ""))
    wl = {k.split("_")[0]: v for k, v in frows[UI.ROW + UI.WEAPON_LIGHT].items()}
    if (wl["Type"], wl["Key"]) != ("Toggle", UI.WEAPON_LIGHT): fail("Weapon light row %s" % wl)
    cdt = fns.get("Get Fire Colddown Time", "")
    if str(V.FIRE_GAP) not in cdt: fail("colddown:\n" + cdt)
    # tables
    rows = dump(paths["Mod_ExtraItemTable"])["Mod_ExtraItemTable"]["rows"]
    if set(rows) != {N.ROW_GUN, N.ROW_FUEL}: fail("item rows %s" % list(rows))
    short = lambda r: {k.split("_")[0]: v for k, v in r.items()}
    gun, fuel = short(rows[N.ROW_GUN]), short(rows[N.ROW_FUEL])
    if gun["InteractiveClass"] != "import:%s_C (BlueprintGeneratedClass)" % base(N.WEAPON): fail("gun row %s" % gun)
    if gun["ActorClass"] != "import:%s_C (BlueprintGeneratedClass)" % base(N.ITEM): fail("gun row %s" % gun)
    if fuel["ActorClass"] != "import:%s_C (BlueprintGeneratedClass)" % base(N.FUEL_ITEM): fail("fuel row %s" % fuel)
    if fuel["ItemClass"] != "ItemClass::NewEnumerator4" or fuel["NumberOfPick"] != V.PACK or fuel["HyperBoxGroup"] != "Ammo": fail("fuel row %s" % fuel)
    w = short(dump(paths["Mod_ExtraWeaponTable"])["Mod_ExtraWeaponTable"]["rows"][N.ROW_GUN])
    if (w["Ammo"], w["DefaultMagSize"], w["Flag"]) != (N.ROW_FUEL, V.MAG, 0): fail("weapon row %s" % w)
    if w.get("Icon") != "import:%s (PaperSprite)" % base(N.HUD_SPRITE): fail("weapon row icon %s (score screen)" % w.get("Icon"))
    tank = dump(paths[base(N.TANK)])
    if base(N.MESH_TANK) not in json.dumps(tank, default=str): fail("tank without its mesh")
    # mesh: sockets and axis
    data = dump(paths[base(N.MESH_GUN)])
    sockets = {v["props"]["SocketName"]: v["props"] for v in data.values() if "SocketName" in v.get("props", {})}
    for name, (loc, rot) in V.SOCKETS.items():
        s = sockets.get(name)
        if not s: fail("socket %s missing" % name)
        l = s.get("RelativeLocation", {}); r = s.get("RelativeRotation", {})
        if any(abs(l.get(k, 0) - v) > .01 for k, v in zip("xyz", loc)): fail("socket %s at %s" % (name, l))
        if any(abs(((r.get(k, 0) - v) + 180) % 360 - 180) > .01 for k, v in zip(("pitch", "yaw", "roll"), rot)): fail("socket %s rot %s" % (name, r))
    out = Path(tmp) / "gltf"
    subprocess.run([UMODEL, "-game=ue4.27", "-export", "-gltf", "-out=" + str(out), "-path=" + str(Path(paths[base(N.MESH_GUN)]).parent),
                    base(N.MESH_GUN) + ".uasset"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    g = json.loads((out / (base(N.MESH_GUN) + ".gltf")).read_text()); b = (out / (base(N.MESH_GUN) + ".bin")).read_bytes()
    pts = []
    for m in g["meshes"]:
        for p in m["primitives"]:
            a = g["accessors"][p["attributes"]["POSITION"]]; v = g["bufferViews"][a["bufferView"]]
            o = v.get("byteOffset", 0) + a.get("byteOffset", 0); st = v.get("byteStride", 12)
            pts += [struct.unpack_from("<3f", b, o + i * st) for i in range(a["count"])]
    ys = [p[2] * 100 for p in pts]; xs = [p[0] * 100 for p in pts]   # UE Viewer's glTF: (x, z, y) of Unreal, in m
    if not (abs(min(ys) - V.LENGTH[0]) < 1.5 and abs(max(ys) - V.LENGTH[1]) < 1.5 and max(map(abs, xs)) < 8):
        fail("mesh not along +Y: y %.1f..%.1f, |x| %.1f" % (min(ys), max(ys), max(map(abs, xs))))
    print("RAGNAROK VERIFIED %d assets, muzzle along +Y (y %.1f..%.1f)" % (len(found), min(ys), max(ys)))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, str(ALTUI / "scripts/pak11_extract.py"), sys.argv[1], tmp + "/x", "."], check=True,
                       stdout=subprocess.DEVNULL)
        verify(Path(tmp) / "x", tmp)
