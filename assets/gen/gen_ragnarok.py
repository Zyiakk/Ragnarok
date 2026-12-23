"""Ragnarök, stage 1 (plan internal design notes): the weapon as a child of the game's HK416,
its pickup, the fuel as ammunition with its pickup and the tank as the weapon's magazine, and AltUI's extra item and weapon
tables. Fire keeps only the ammunition count, the no-montage time and the hook for the player; instead of the shot, the
bullet, the recoil and the shot sound it runs the game's flame effect and burning sound at the muzzle (Flame On), which go
out FLAME_HOLD after the last Fire (Flame Off, a timer). Reload plays the player's reload montage faster so that a tank
change takes RELOAD_TIME. The game's effect and sound are loaded by path at run time; nothing of the game is packed."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.environ["ALTUI_DEV"], "assets", "gen"), os.path.join(HERE, "..", "..", "scripts")]
from bpdsl import (G, blueprint, fn, param, var, datatable, write, K_SYS, K_MATH, K_GS, E_ACTOR, E_CHARACTER, E_SKELMESHCOMP,
                   P_ITEM_S, P_WEAPONTBL_S, P_PICKABLE, P_PICKABLE_ACTOR, P_WEAPON, P_CB, P_CPB, P_MAGCOMP, P_OPTICSCOMP)
from ragnarok import names as N, values as V, ui as UI
import rk_fire
from rk_expr import X, VEC

E_SMC = "/Script/Engine.StaticMeshComponent"
E_ACOMP = "/Script/Engine.ActorComponent"
E_AUDIO = "/Script/Engine.AudioComponent"
E_SOUNDBASE = "/Script/Engine.SoundBase"
E_ANIMINST = "/Script/Engine.AnimInstance"
E_MONTAGE = "/Script/Engine.AnimMontage"
SHOW = "show static mesh"
FLAME_ON, FLAME_OFF, PICKABLE_FN = "Flame On", "Flame Off", "Pickable Comp"
FIRE_FN, BEAM, GROUND, IN_CONE, MUZZLE_FLICKER = "Fire Manager", "Beam", "Ground", "In Cone", "Muzzle Flicker"
E_CAM, E_POINT = "/Script/Engine.CameraComponent", "/Script/Engine.PointLightComponent"


def num(v): return repr(float(v))


# ---- kit stand-ins: the game's signatures (knowledge/api, bytecode 2026-12-22); editor only, never packed
SIG_GUN = [
    fn("Fire", [param("montage section", "name")], [param("successed", "bool")]),
    fn("Get Fire Colddown Time", outputs=[param("sec", "float")], pure=True),
    fn("Reload"),
    fn("Init Gun with Data", [param("data", "struct:" + N.GUN_STRUCT, ref=True)]),
    fn(SHOW, [param("visible", "bool")]),
    fn("Change Ammo Count", [param("increment", "int")]),
    fn("Make Shoot Sound"),
    fn("Reset Default Attributes"),
]
VARS_GUN = [var("Equipment Optics", "object:" + P_OPTICSCOMP), var("first person view", "bool"),
            var("disable first person aiming time", "float"), var("Sound Radius", "float")]
SIG_CB = [fn("Change Nomontage Time", [param("time", "float")])]
SIG_CPB = [fn("Is Stuck ?", outputs=[param("stuck", "bool")], pure=True), fn("On Weapon Fired"),
           fn("Get Camera Component", outputs=[param("cam", "object:/Script/Engine.CameraComponent")])]


SIG_GAS = [fn("Is Leaking", outputs=[param("yes", "bool")], pure=True), fn("Detonated", [param("origin", VEC)]),
           fn("Get Aimming Location", outputs=[param("loc", VEC)], pure=True)]


# Weapon light (page toggle "Weapon light", as Pale Dragon 2026-12-23): Weapon_Base.Init spawns the game's lamp (WeaponLight_C, a
# Flashlight_C) into the variable Flashlight on "Socket Flashlight" for Jodi; Jodi's "use flashlight" asks the gun Has Flashlight
# (while aiming) and Try to Switch Flashlight Power (successed: the gun's lamp is used, else her hand flashlight). Weapon_Gun_Base
# and Weapon_HK416 override none of them (Gun_Base's Init calls Weapon_Base's). Signatures as in the game (knowledge/api).
HAS, TRY, SETVIS, ISVIS = "Has Flashlight", "Try to Switch Flashlight Power", "Set Visible", "is visible"
TRY_IN = [param("power on", "bool"), param("sound", "bool")]
TRY_OUT = [param("successed", "bool")]
VISIBLE = [param("visible", "bool")]
LIGHT_ON, APPLY, PUSH = "RK Light On", rk_fire.APPLY, rk_fire.PUSH   # own functions of the gun; PUSH on BP_RK_Fire
LIT = "RKLitWhenOff"   # the lamp was lit when the setting went off: Jodi still counts it as her light in use
SIG_WEAPON = [fn("Get Weapon Icon", outputs=[param("WeaponIcon", "object:/Script/Paper2D.PaperSprite")], pure=True),
              fn(HAS, outputs=[param("yes", "bool")], pure=True), fn(TRY, TRY_IN, TRY_OUT),
              fn(ISVIS, outputs=[param("visible", "bool")], pure=True)]
SIG_FLASH = [fn(SETVIS, [param("visiible", "bool")]), fn("Switch Power", TRY_IN), fn("Is Power On", outputs=[param("yes", "bool")], pure=True)]


def stubs():
    return [
        blueprint(P_WEAPON, mode="augment", functions=SIG_WEAPON, variables=[var("Flashlight", "object:" + N.FLASHLIGHT)]),
        blueprint(N.FLASHLIGHT, mode="augment", functions=SIG_FLASH),   # the kit's empty stand-in of the game's lamp
        blueprint(N.GUN_BASE, mode="augment", functions=SIG_GUN, variables=VARS_GUN),
        blueprint(P_CB, mode="augment", functions=SIG_CB),
        blueprint(P_CPB, mode="augment", functions=SIG_CPB),
        blueprint(N.HK416, N.GUN_BASE),
        blueprint(N.ITEM_HK416, P_PICKABLE_ACTOR),
        blueprint(N.ITEM_AMMO, P_PICKABLE_ACTOR),
        # the game's gas cylinders (signatures from GasTank_Base, knowledge/api); editor only, never packed
        blueprint(N.GAS_TANK, N.INTERACTIVE, functions=SIG_GAS),
    ]


# ---- shared pieces
def f_pickable():
    """The weapon's ItemComp_Pickable: the static mesh the game shows, carrying the sockets Muzzle and Mag."""
    g = G(); g.self_("me")
    g.call("gc", E_ACTOR, "GetComponentByClass", inp={"self": "@me.self", "ComponentClass": P_PICKABLE})
    g.cast("cp", E_SMC, "@gc.ReturnValue", pure=True)
    g.link("cp.AsStatic Mesh Component", "return.comp")
    g.chain("entry", "return")
    return fn(PICKABLE_FN, outputs=[param("comp", "object:" + E_SMC)], graph=g, pure=True)


def display(row, mesh, gun):
    """Our model on the ItemComp_Pickable (as Pale Dragon). The weapon calls its parent's show static mesh with true, so the
    inherited animated HK416 stays hidden; the pickups call their parent's on Begin Play first."""
    g = G(); g.self_("me")
    g.call("cs", E_ACTOR, "K2_GetComponentsByClass", inp={"self": "@me.self", "ComponentClass": P_PICKABLE})
    g.foreach("fe", "@cs.ReturnValue")
    g.cast("cp", P_PICKABLE, "@fe.Array Element", pure=False, miss="ignore")
    comp = "@cp.AsItem Comp Pickable"
    g.set("sn", "Item Name", cls=P_PICKABLE, inp={"self": comp, "Item Name": row})
    g.call("sm", E_SMC, "SetStaticMesh", inp={"self": comp, "NewMesh": N.obj(mesh)})
    if gun:
        g.n("sup", "call_parent", function=SHOW, cls=N.GUN_BASE, inp={"visible": "true"})
        g.chain("entry", "sup", "fe")
    else:
        g.n("sup", "call_parent", function="on Begin Play", cls=P_PICKABLE_ACTOR)
        if mesh == N.MESH_GUN:   # the weapon's pickup: its cask too
            x = X(g, "tp")
            pk = x.call(E_ACTOR, "GetComponentByClass", self=x.me(), ComponentClass=P_PICKABLE)
            pc = x.nid("pc"); g.cast(pc, E_SMC, pk, pure=True); comp = "@%s.AsStatic Mesh Component" % pc
            al = x.nid("al"); g.call(al, E_ACTOR, "AddComponentByClass", inp={"self": x.me(), "Class": E_SMC, "bManualAttachment": "true",
                "RelativeTransform": x.m("MakeTransform", Location="(X=0,Y=0,Z=0)", Scale="(X=1,Y=1,Z=1)"), "bDeferredFinish": "false"})
            ac = x.nid("ac"); g.cast(ac, E_SMC, "@%s.ReturnValue" % al, pure=True); t = "@%s.AsStatic Mesh Component" % ac
            steps = [al, x.do(E_SMC, "SetStaticMesh", self=t, NewMesh=N.obj(N.MESH_TANK)),
                     x.do("/Script/Engine.PrimitiveComponent", "SetCollisionProfileName", self=t, InCollisionProfileName="NoCollision", bUpdateOverlaps="true"),
                     x.do("/Script/Engine.SceneComponent", "K2_AttachToComponent", self=t, Parent=comp, SocketName="Mag", LocationRule="SnapToTarget",
                          RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies="false")]
            g.chain("entry", "sup", *steps, "fe")
        else:
            g.chain("entry", "sup", "fe")
    g.chain("fe", "cp", "sn", "sm")
    return fn(SHOW if gun else "on Begin Play", inputs=[param("visible", "bool")] if gun else (), graph=g, override=True)


def load(g, id, path, cls):
    """LoadAsset_Blocking of a game asset by path, cast (impure) to cls; returns the cast node id."""
    g.call(id + "p", K_SYS, "MakeSoftObjectPath", inp={"PathString": path})
    g.call(id + "r", K_SYS, "Conv_SoftObjPathToSoftObjRef", inp={"SoftObjectPath": "@%sp.ReturnValue" % id})
    g.call(id + "l", K_SYS, "LoadAsset_Blocking", inp={"Asset": "@%sr.ReturnValue" % id})
    g.cast(id, cls, "@%sl.ReturnValue" % id, pure=False, miss="ignore")
    return id


# ---- the weapon
def f_weapon_name():
    g = G(); g.lit_name("nm", N.ROW_GUN); g.link("nm.ReturnValue", "return.name"); g.chain("entry", "return")
    return fn("Get Weapon Name", outputs=[param("name", "name")], pure=True, graph=g, override=True)


def f_weapon_icon():
    """HUD bottom right and the weapon wheel: our white silhouette instead of the HK416's (icon_hk416)."""
    g = G()
    g.n("r", "return", inp={"WeaponIcon": N.obj(N.HUD_SPRITE)})
    g.chain("entry", "r")
    return fn("Get Weapon Icon", outputs=[param("WeaponIcon", "object:/Script/Paper2D.PaperSprite")], graph=g, pure=True, override=True)


def f_colddown():
    g = G(); g.lit_float("t", num(V.FIRE_GAP)); g.link("t.ReturnValue", "return.sec"); g.chain("entry", "return")
    return fn("Get Fire Colddown Time", outputs=[param("sec", "float")], pure=True, graph=g, override=True)


DIP_START, DIP_TICK = "Start Weapon Dip", "Update Weapon Dip"


def f_dip_start():
    """Only sample the resting transform once. A quick restart reverses the return in place."""
    g = G(); x = X(g, "ds")
    pk = x.self_fn(PICKABLE_FN, out="comp")
    idle = x.br(x.eqi(x.var("DipStep"), 0))
    valid = x.br(rk_fire.valid(x, pk))
    rest = x.var("RelativeLocation", cls=rk_fire.E_SCENE, obj=pk)
    up = x.m("GetUpVector", InRot=x.var("RelativeRotation", cls=rk_fire.E_SCENE, obj=pk))
    g.chain("entry", x.setv("DipUntil", x.add(x.now(), V.DIP_RELEASE)), idle)
    g.chain(idle + ":then", valid)
    g.chain(valid + ":then", x.setv("DipRest", rest), x.setv("DipUp", up),
            x.timer(DIP_TICK, V.DIP_PERIOD, loop=True), x.do_self(DIP_TICK))
    return fn(DIP_START, graph=g)


def dip_distance(x, step):
    t = x.div(x.i2f(step), V.DIP_STEPS)
    return x.mul(V.DIP_CM, x.mul(x.mul(t, t), x.sub(3, x.mul(2, t))))


def f_dip_tick():
    """Apply absolute offsets so repeated bursts cannot accumulate displacement."""
    g = G(); x = X(g, "dt")
    pk = x.self_fn(PICKABLE_FN, out="comp")
    valid = x.br(rk_fire.valid(x, pk))
    down = x.br(x.lt(x.now(), x.var("DipUntil")))
    step = x.var("DipStep")
    moving = x.br(x.lti(step, V.DIP_STEPS))
    pos = x.vsub(x.var("DipRest"), x.vmul(x.var("DipUp"), dip_distance(x, step)))
    move = x.do(rk_fire.E_SCENE, "K2_SetRelativeLocation", self=pk, NewLocation=pos, bSweep="false", bTeleport="true")
    done = x.br(x.eqi(step, 0))
    clear = x.do(K_SYS, "K2_ClearTimer", Object=x.me(), FunctionName=DIP_TICK)
    g.chain("entry", valid)
    g.chain(valid + ":else", x.setv("DipStep", 0), clear)
    g.chain(valid + ":then", down)
    g.chain(down + ":then", moving)
    g.chain(moving + ":then", x.setv("DipStep", x.addi(step, 1)), move)
    g.chain(down + ":else", x.setv("DipStep", x.subi(step, 1)), move)
    g.chain(move, done); g.chain(done + ":then", clear)
    return fn(DIP_TICK, graph=g)


def f_fire():
    """Keep the aiming pose during sustained fire. Replaying the HK416 Attack
    montage on every fuel tick kicks the character's head and barrel back."""
    g = G()
    g.lit_bool("yes", "true"); g.link("yes.ReturnValue", "return.successed")
    g.n("mss", "call_self", function="Make Shoot Sound")
    g.get("oc", "Owner Character")
    g.call("st", P_CPB, "Is Stuck ?", inp={"self": "@oc.Owner Character"}); g.branch("bst", "@st.stuck")
    g.n("cd", "call_self", function="Get Fire Colddown Time")
    g.get("oc3", "Owner Character")
    g.call("nmt", P_CB, "Change Nomontage Time", inp={"self": "@oc3.Owner Character", "time": "@cd.sec"})
    g.n("cac", "call_self", function="Change Ammo Count", inp={"increment": "-1"})
    g.n("dip", "call_self", function=DIP_START)
    g.n("fon", "call_self", function=FLAME_ON)
    g.n("beam", "call_self", function=BEAM)
    g.n("grd", "call_self", function=GROUND)
    g.get("oc4", "Owner Character")
    g.call("owf", P_CPB, "On Weapon Fired", inp={"self": "@oc4.Owner Character"})
    g.chain("entry", "mss", "bst")
    g.chain("bst:then", "return")
    g.chain("bst:else", "nmt")
    g.chain("nmt", "cac", "dip", "fon", "beam", "grd", "owf", "return")
    return fn("Fire", [param("montage section", "name")], [param("successed", "bool")], graph=g, override=True)


def f_reload():
    """Weapon_Gun_Base.Reload (HK416 keeps it), with the player's reload montage played at duration / RELOAD_TIME (at least 1),
    so a tank change takes RELOAD_TIME; its notifies (new magazine) come along at that rate."""
    g = G()
    g.n("gpm", "call_self", function="Get Player Montage", inp={"montage name": "Reload"})
    g.get("oc", "Owner Character")
    g.call("pm", P_CPB, "Play Montage", inp={"self": "@oc.Owner Character", "AnimMontage": "@gpm.montage", "StartSectionName": "None"})
    g.call("dv", K_MATH, "Divide_FloatFloat", inp={"A": "@pm.duration", "B": num(V.RELOAD_TIME)})
    g.call("rt", K_MATH, "FMax", inp={"A": "@dv.ReturnValue", "B": "1.0"})
    g.get("oc2", "Owner Character"); g.get("mesh", "Mesh", cls=E_CHARACTER); g.link("oc2.Owner Character", "mesh.self")
    g.call("ai", E_SKELMESHCOMP, "GetAnimInstance", inp={"self": "@mesh.Mesh"})
    g.call("spr", E_ANIMINST, "Montage_SetPlayRate", inp={"self": "@ai.ReturnValue", "Montage": "@gpm.montage", "NewPlayRate": "@rt.ReturnValue"})
    g.self_("me")
    g.call("tm", E_ACTOR, "GetGameTimeSinceCreation", inp={"self": "@me.self"})
    g.call("ad", K_MATH, "Add_FloatFloat", inp={"A": "@tm.ReturnValue", "B": num(V.RELOAD_TIME)})
    g.set("dfp", "disable first person aiming time", inp={"disable first person aiming time": "@ad.ReturnValue"})
    g.chain("entry", "gpm", "pm", "spr", "dfp")
    return fn("Reload", graph=g, override=True)


def f_init_gun():
    """Our tank as the magazine before the HK416's own init (it mounts its magazine and iron sight only where the slot is
    empty), then the iron sight taken off again (destroyed: Try Remove a Part could hand the part to the player)."""
    g = G()
    g.n("mm", "call_self", function="Mount Mag", inp={"class": N.cls(N.TANK)})
    g.n("sup", "call_parent", function="Init Gun with Data", cls=N.HK416, inp={"data": "@entry.data"})
    g.get("eo", "Equipment Optics"); g.call("iv", K_SYS, "IsValid", inp={"Object": "@eo.Equipment Optics"}); g.branch("b", "@iv.ReturnValue")
    g.get("eo2", "Equipment Optics")
    g.call("ds", E_ACOMP, "K2_DestroyComponent", inp={"self": "@eo2.Equipment Optics", "Object": "@eo2.Equipment Optics"})
    g.set("clr", "Equipment Optics", inp={"Equipment Optics": "None"})
    g.chain("entry", "mm", "sup", "b"); g.chain("b:then", "ds", "clr")
    return fn("Init Gun with Data", [param("data", "struct:" + N.GUN_STRUCT, ref=True)], graph=g, override=True)


def flame_name(i):
    return "FlameComp" + str(i)


def f_segment(i):
    """Reuse a stock emitter at a muzzle-relative offset. A negative offset switches it off."""
    g = G(); x = X(g, "sg")
    comp = x.var(flame_name(i))
    have = x.br(rk_fire.valid(x, comp))
    enabled = x.br(x.gt("@entry.Offset", -1.0))
    stop = x.br(rk_fire.valid(x, comp))
    g.chain("entry", enabled)
    g.chain(enabled + ":else", stop)
    g.chain(stop + ":then", x.do(E_ACOMP, "Deactivate", self=comp))
    g.chain(enabled + ":then", have)
    g.n("pk", "call_self", function=PICKABLE_FN)
    load(g, "fx", N.FX_FLAME, rk_fire.NI_SYSTEM)
    loc = x.vec("@entry.Offset", 0, 0)
    sp = x.do(rk_fire.NI_LIB, "SpawnSystemAttached", SystemTemplate="@fx.AsNiagara System",
              AttachToComponent="@pk.comp", AttachPointName="Muzzle", Location=loc, Rotation=x.rot(0),
              LocationType="KeepRelativeOffset", bAutoDestroy="false", bAutoActivate="false",
              PoolingMethod="None", bPreCullCheck="false")
    check = x.br(rk_fire.valid(x, comp))
    act = x.do(E_ACOMP, "Activate", self=comp, bReset="false")
    g.chain(have + ":else", "fxl", "fx", sp, x.setv(flame_name(i), "@%s.ReturnValue" % sp), check)
    g.chain(check + ":then", x.do(rk_fire.NI_COMP, "SetAllowScalability", self=comp, bAllow="false"), act)
    move = x.do(rk_fire.E_SCENE, "K2_SetRelativeLocation", self=comp, NewLocation=loc, bSweep="false", bTeleport="true")
    g.chain(have + ":then", move, act)
    return fn("Jet " + str(i), [param("Offset", "float")], graph=g)


def jet_offsets(x, reach):
    """Spread active emitters evenly so the last flame ends near the selected range."""
    span = x.fmax(0, x.sub(reach, V.JET_REACH))
    # Each threshold adds one gap. Avoid division by zero for the single muzzle flame.
    count = 1
    for i in range(1, V.JET_COUNT - 1):
        count = x.sel(x.gt(span, V.JET_STEP * i), i + 1, count)
    step = x.div(span, count)
    return ["0.0"] + [x.sel(x.gt(span, V.JET_STEP * (i - 1)), x.mul(step, i), -1)
                      for i in range(1, V.JET_COUNT)]


def f_flame_on():
    g = G(); g.self_("me")
    g.n("pk", "call_self", function=PICKABLE_FN)
    g.call("fr", K_MATH, "MakeRotator", inp={"Roll": "0.0", "Pitch": "0.0", "Yaw": "0.0"})
    # sound
    g.get("sc", "SoundComp"); g.call("sv", K_SYS, "IsValid", inp={"Object": "@sc.SoundComp"}); g.branch("sb", "@sv.ReturnValue")
    load(g, "snd", N.SND_BURN, E_SOUNDBASE)
    g.call("ss", K_GS, "SpawnSoundAttached", inp={
        "Sound": "@snd.AsSound Base", "AttachToComponent": "@pk.comp", "AttachPointName": "Muzzle",
        "Location": "(X=0.0,Y=0.0,Z=0.0)", "Rotation": "@fr.ReturnValue", "LocationType": "KeepRelativeOffset",
        "bStopWhenAttachedToDestroyed": "true", "VolumeMultiplier": "1.0", "PitchMultiplier": "1.0", "StartTime": "0.0",
        "bAutoDestroy": "false"})
    g.set("ssc", "SoundComp", inp={"SoundComp": "@ss.ReturnValue"})
    g.get("sc2", "SoundComp"); g.call("ip", E_AUDIO, "IsPlaying", inp={"self": "@sc2.SoundComp"}); g.branch("pb", "@ip.ReturnValue")
    g.get("sc3", "SoundComp"); g.call("pl", E_AUDIO, "Play", inp={"self": "@sc3.SoundComp", "StartTime": "0.0"})
    # light (when the fire actor's LightOn): added once at the muzzle, shown, flickering while the flame burns
    x = X(g, "li")
    fire = x.self_fn(FIRE_FN, out="fire")
    bl = x.br(x.var("LightOn", N.FIRE, fire))
    bh = x.br(rk_fire.valid(x, x.var("Light")))
    al = x.nid("al"); g.call(al, "/Script/Engine.Actor", "AddComponentByClass", inp={"self": x.me(), "Class": E_POINT, "bManualAttachment": "true",
        "RelativeTransform": x.m("MakeTransform", Location="(X=0,Y=0,Z=0)", Scale="(X=1,Y=1,Z=1)"), "bDeferredFinish": "false"})
    alc = x.nid("alc"); g.cast(alc, E_POINT, "@%s.ReturnValue" % al, pure=True)
    sl = x.setv("Light", "@%s.AsPoint Light Component" % alc)
    at = x.do("/Script/Engine.SceneComponent", "K2_AttachToComponent", self=x.var("Light"), Parent="@pk.comp", SocketName="Muzzle",
              LocationRule="SnapToTarget", RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies="false")
    setup = rk_fire.light_setup(x, x.var("Light"), V.LIGHT_MUZZLE)
    vis = x.do("/Script/Engine.SceneComponent", "SetVisibility", self=x.var("Light"), bNewVisibility="true", bPropagateToChildren="false")
    fl = x.timer(MUZZLE_FLICKER, V.FLICKER, loop=True)
    glow = x.do("/Script/Engine.MeshComponent", "SetScalarParameterValueOnMaterials", self="@pk.comp", ParameterName="Glow",
                ParameterValue=num(V.GLOW_FIRE))
    # timer
    g.call("tm", K_SYS, "K2_SetTimer", inp={"Object": "@me.self", "FunctionName": FLAME_OFF, "Time": num(V.FLAME_HOLD), "bLooping": "false"})
    g.chain(bl + ":then", bh); g.chain(bh + ":then", vis, fl, glow); g.chain(bh + ":else", al, sl, at, *setup, vis)
    g.chain(bl + ":else", glow); g.chain(glow, "tm")
    fm = fire.split(".")[0][1:]
    offsets = jet_offsets(x, x.var("Range", N.FIRE, fire))
    g.chain("entry", fm, *(x.do_self("Jet " + str(i), Offset=d) for i, d in enumerate(offsets)), "sb")
    g.chain("sb:else", "sndl", "snd", "ss", "ssc", bl)
    g.chain("sb:then", "pb"); g.chain("pb:else", "pl", bl); g.chain("pb:then", bl)
    g.chain("snd:CastFailed", bl)
    return fn(FLAME_ON, graph=g)


def f_fire_manager():
    """The level's BP_RK_Fire: kept once found; found by class, or spawned (stage 4: the Blueprint Loader spawns it)."""
    g = G(); x = X(g, "fm")
    have = x.br(rk_fire.valid(x, x.var("FireActor")))
    ga = x.nid("ga"); g.call(ga, K_GS, "GetActorOfClass", inp={"ActorClass": N.cls(N.FIRE)})
    gc = x.nid("gc"); g.cast(gc, N.FIRE, "@%s.ReturnValue" % ga, pure=True)
    found = x.br(rk_fire.valid(x, "@%s.AsBP RK Fire" % gc))
    sf = x.setv("FireActor", "@%s.AsBP RK Fire" % gc)
    sp = x.nid("sp"); g.n(sp, "spawn", inp={"SpawnTransform": x.m("MakeTransform", Location="(X=0,Y=0,Z=0)", Scale="(X=1,Y=1,Z=1)"),
                                            "Class": N.cls(N.FIRE)})
    spc = x.nid("spc"); g.cast(spc, N.FIRE, "@%s.ReturnValue" % sp, pure=True)
    ss = x.setv("FireActor", "@%s.AsBP RK Fire" % spc)
    r = x.ret(fire=x.var("FireActor"))
    g.chain("entry", have); g.chain(have + ":then", r); g.chain(have + ":else", ga, found)
    g.chain(found + ":then", sf, r); g.chain(found + ":else", sp, ss, r)
    return fn(FIRE_FN, outputs=[param("fire", "object:" + N.FIRE)], graph=g)


def f_in_cone():
    """rules.in_cone: 0 < along <= Range and the distance from the axis <= BEAM_R0 + along x tan(HALF_ANGLE)."""
    import math
    g = G(); x = X(g, "ic")
    d = x.vsub("@entry.Target", "@entry.Muzzle")
    along = x.dot(d, "@entry.Dir")
    off2 = x.sub(x.dot(d, d), x.mul(along, along))
    off = x.sqrt(x.fmax(off2, 0.0))
    reach = x.add(V.BEAM_R0, x.mul(along, math.tan(math.radians(V.HALF_ANGLE))))
    yes = x.and_(x.gt(along, 0.0), x.le(along, "@entry.Range"), x.le(off, reach))
    g.chain("entry", x.ret(yes=yes))
    return fn(IN_CONE, [param("Muzzle", VEC), param("Dir", VEC), param("Target", VEC), param("Range", "float")], [param("yes", "bool")],
              graph=g, pure=True)


def aim(g, x):
    """BeamFrom = the muzzle socket, BeamDir = the camera's forward (the player aims with it), else the muzzle's forward."""
    pk = x.self_fn(PICKABLE_FN, out="comp")
    gc = x.nid("gc"); g.call(gc, P_CPB, "Get Camera Component", inp={"self": x.var("Owner Character")})
    cam = "@%s.cam" % gc
    sock = x.call("/Script/Engine.SceneComponent", "GetSocketRotation", self=pk, InSocketName="Muzzle")
    dir_ = x.vsel(rk_fire.valid(x, cam), x.call("/Script/Engine.SceneComponent", "GetForwardVector", self=cam), x.m("GetForwardVector", InRot=sock))
    s1 = x.setv("BeamFrom", x.call("/Script/Engine.SceneComponent", "GetSocketLocation", self=pk, InSocketName="Muzzle"))
    s2 = x.setv("BeamDir", dir_)
    return [gc, s1, s2]


def f_beam():
    """Every figure in the cone (In Cone, the fire actor's Range) that the fire actor lets burn (Can Burn) and that the muzzle
    sees (a Visibility trace hits nothing or the figure): Got Hurt by BEAM_DPS x FIRE_GAP x DamagePct with Jodi as murderer,
    then Ignite."""
    g = G(); x = X(g, "bm")
    steps = aim(g, x)
    fire = x.self_fn(FIRE_FN, out="fire")
    sf = x.setv("BeamFire", fire)
    jodi = x.var("Owner Character")
    all_ = x.nid("all"); g.call(all_, K_GS, "GetAllActorsOfClass", inp={"ActorClass": N.cls(P_CB)})
    fe = x.nid("fe"); g.foreach(fe, "@%s.OutActors" % all_)
    cc = x.nid("cc"); g.cast(cc, P_CB, "@%s.Array Element" % fe, pure=False, miss="ignore")
    c = "@%s.AsCharacter Base" % cc
    target = x.loc(c)
    inside = x.self_fn(IN_CONE, out="yes", Muzzle=x.var("BeamFrom"), Dir=x.var("BeamDir"), Target=target,
                       Range=x.var("Range", N.FIRE, x.var("BeamFire")))
    can = x.call(N.FIRE, rk_fire.CAN_BURN, out="yes", self=x.var("BeamFire"), Target=c, Jodi=jodi)
    b1 = x.br(x.and_(inside, can))
    t, hit, res = x.trace(x.var("BeamFrom"), target, ignore=jodi)
    hb = x.hit(res)
    seen = x.or_(x.not_(hit), x.m("EqualEqual_ObjectObject", A="@%s.HitActor" % hb, B=c))
    b2 = x.br(seen)
    dmg = x.mul(V.BEAM_DPS * V.FIRE_GAP, x.div(x.var("DamagePct", N.FIRE, x.var("BeamFire")), 100.0))
    hurt = x.nid("gh"); g.call(hurt, P_CB, "Got Hurt", inp={"self": c, "damage": dmg, "murderer": jodi, "force ragdoll": "false", "headshot": "false"})
    ig = x.nid("ig"); g.call(ig, N.FIRE, rk_fire.IGNITE, inp={"self": x.var("BeamFire"), "Target": c, "Jodi": jodi})
    g.chain("entry", *steps, fire.split(".")[0][1:], sf, all_, fe); g.chain(fe, cc, b1); g.chain(b1 + ":then", t, b2); g.chain(b2 + ":then", hurt, ig)
    # gas tanks in the cone that the muzzle sees heat up (Heat Gas, FIRE_GAP per call)
    tanks = x.nid("gt"); g.call(tanks, K_GS, "GetAllActorsOfClass", inp={"ActorClass": N.cls(N.GAS_TANK)})
    ft = x.nid("ft"); g.foreach(ft, "@%s.OutActors" % tanks)
    tc = x.nid("tc"); g.cast(tc, N.GAS_TANK, "@%s.Array Element" % ft, pure=False, miss="ignore")
    tk = "@%s.%s" % (tc, rk_fire.GAS_PIN)
    aimp = x.call(N.GAS_TANK, "Get Aimming Location", out="loc", self=tk)
    tin = x.self_fn(IN_CONE, out="yes", Muzzle=x.var("BeamFrom"), Dir=x.var("BeamDir"), Target=aimp,
                    Range=x.var("Range", N.FIRE, x.var("BeamFire")))
    bt = x.br(tin)
    tt, thit, tres = x.trace(x.var("BeamFrom"), aimp, ignore=jodi)
    thb = x.hit(tres)
    bs = x.br(x.or_(x.not_(thit), x.m("EqualEqual_ObjectObject", A="@%s.HitActor" % thb, B=tk)))
    heat = x.nid("hg"); g.call(heat, N.FIRE, rk_fire.HEAT_GAS, inp={"self": x.var("BeamFire"), "Tank": tk, "Dt": num(V.FIRE_GAP), "From": x.var("BeamFrom")})
    g.chain(fe + ":Completed", tanks, ft); g.chain(ft, tc, bt); g.chain(bt + ":then", tt, bs); g.chain(bs + ":then", heat)
    return fn(BEAM, graph=g)


def f_ground():
    """A fire patch where the beam meets the world: a Visibility trace along BeamDir over Range; a hit on something that is no
    figure and faces up (normal z > 0.5) -> Place Patch there; no hit -> GROUND_DROP straight down from the beam's end."""
    g = G(); x = X(g, "gd")
    jodi = x.var("Owner Character")
    rng = x.var("Range", N.FIRE, x.var("BeamFire"))
    end = x.vadd(x.var("BeamFrom"), x.vmul(x.var("BeamDir"), rng))
    se = x.setv("BeamEnd", end)
    t1, hit1, res1 = x.trace(x.var("BeamFrom"), x.var("BeamEnd"), ignore=jodi)
    h1 = x.hit(res1)
    def ok(h):
        cc = x.nid("cc"); g.cast(cc, P_CB, "@%s.HitActor" % h, pure=True)
        return x.and_(x.not_("@%s.bSuccess" % cc), x.gt(x.brk("@%s.ImpactNormal" % h)[2], 0.5))
    b1 = x.br(hit1)
    ok1 = x.br(ok(h1))
    pp1 = x.nid("pp1"); g.call(pp1, N.FIRE, rk_fire.PLACE, inp={"self": x.var("BeamFire"), "Spot": "@%s.ImpactPoint" % h1, "Jodi": jodi})
    t2, hit2, res2 = x.trace(x.var("BeamEnd"), x.vsub(x.var("BeamEnd"), x.vec(0, 0, V.GROUND_DROP)), ignore=jodi)
    h2 = x.hit(res2)
    b2 = x.br(x.and_(hit2, ok(h2)))
    pp2 = x.nid("pp2"); g.call(pp2, N.FIRE, rk_fire.PLACE, inp={"self": x.var("BeamFire"), "Spot": "@%s.ImpactPoint" % h2, "Jodi": jodi})
    g.chain("entry", se, t1, b1); g.chain(b1 + ":then", ok1); g.chain(ok1 + ":then", pp1)
    g.chain(b1 + ":else", t2, b2); g.chain(b2 + ":then", pp2)
    return fn(GROUND, graph=g)


def f_reset_attributes():
    """HK416's attributes (it sets Sound Radius, recoil, muzzle flash, shot sound here), then how far zombies hear the flame."""
    g = G()
    g.n("sup", "call_parent", function="Reset Default Attributes", cls=N.HK416)
    g.set("sr", "Sound Radius", inp={"Sound Radius": num(V.SOUND_RADIUS)})
    g.chain("entry", "sup", "sr")
    return fn("Reset Default Attributes", graph=g, override=True)


# ---- the weapon light (the game's lamp on Socket Flashlight; the page's WeaponLight on BP_RK_Fire)
def f_light_on():
    """RK Light On: the page's setting from the level's BP_RK_Fire; without one (no Blueprint Loader) on, as the game. Never spawns
    the fire actor (Fire Manager would)."""
    g = G()
    g.call("ga", K_GS, "GetActorOfClass", inp={"ActorClass": N.cls(N.FIRE)})
    g.cast("cs", N.FIRE, "@ga.ReturnValue", pure=True)
    g.call("iv", K_SYS, "IsValid", inp={"Object": "@cs." + rk_fire.FIRE_PIN})
    g.branch("b", "@iv.ReturnValue")
    g.get("gl", UI.WEAPON_LIGHT, cls=N.FIRE); g.link("cs." + rk_fire.FIRE_PIN, "gl.self")
    g.n("r", "return", inp={"on": "@gl." + UI.WEAPON_LIGHT})
    g.n("r2", "return_new", inp={"on": "true"})
    g.chain("entry", "ga", "b"); g.chain("b:then", "r"); g.chain("b:else", "r2")   # GetActorOfClass is an exec node in BPGen
    return fn(LIGHT_ON, outputs=[param("on", "bool")], pure=True, graph=g)


def my_light_on(g, id):
    g.self_(id + "_me"); g.call(id, N.WEAPON, LIGHT_ON, inp={"self": "@%s_me.self" % id})
    return "@%s.on" % id


def f_has_flashlight():
    """Has Flashlight: the game's IsValid(Flashlight), and only while the setting is on (or the lamp was still lit when it went
    off, so that Jodi's next key press can switch it off in her books)."""
    g = G()
    g.get("gf", "Flashlight"); g.call("iv", K_SYS, "IsValid", inp={"Object": "@gf.Flashlight"})
    g.get("gw", LIT); g.call("or", K_MATH, "BooleanOR", inp={"A": my_light_on(g, "lo"), "B": "@gw." + LIT})
    g.call("and", K_MATH, "BooleanAND", inp={"A": "@iv.ReturnValue", "B": "@or.ReturnValue"})
    g.n("r", "return", inp={"yes": "@and.ReturnValue"})
    g.chain("entry", "r")
    return fn(HAS, outputs=[param("yes", "bool")], pure=True, graph=g, override=True)


def f_try_switch():
    """Try to Switch Flashlight Power: the game's while the setting is on. Off: the lamp is already dark and hidden (RK Apply
    Light); switching off succeeds once if it was lit when the setting went off (Jodi's Using Flashlight goes false), anything
    else fails, so Jodi takes her hand flashlight as with a gun without lamp."""
    g = G()
    g.branch("b", my_light_on(g, "lo"))
    g.n("sup", "call_parent", function=TRY, cls=P_WEAPON, inp={"power on": "@entry.power on", "sound": "@entry.sound"})
    g.n("r", "return", inp={"successed": "@sup.successed"})
    g.call("np", K_MATH, "Not_PreBool", inp={"A": "@entry.power on"})
    g.get("gw", LIT); g.call("ok", K_MATH, "BooleanAND", inp={"A": "@np.ReturnValue", "B": "@gw." + LIT})
    g.branch("bo", "@ok.ReturnValue")
    g.set("c1", LIT, inp={LIT: "false"}); g.n("r1", "return_new", inp={"successed": "true"})
    g.set("c2", LIT, inp={LIT: "false"}); g.n("r2", "return_new", inp={"successed": "false"})
    g.chain("entry", "b"); g.chain("b:then", "sup", "r"); g.chain("b:else", "bo")
    g.chain("bo:then", "c1", "r1"); g.chain("bo:else", "c2", "r2")
    return fn(TRY, TRY_IN, TRY_OUT, graph=g, override=True)


def f_set_visible():
    """Set Visible: the game's first (it shows or hides the gun and the lamp), then the setting again; holstered forgets LIT.
    Ragnarök's own model sits on ItemComp_Pickable (show static mesh), which Weapon_Base's Set Visible handles as before."""
    g = G()
    g.n("sup", "call_parent", function=SETVIS, cls=P_WEAPON, inp={"visible": "@entry.visible"})
    g.get("gw", LIT); g.call("and", K_MATH, "BooleanAND", inp={"A": "@gw." + LIT, "B": "@entry.visible"})
    g.set("sw", LIT, inp={LIT: "@and.ReturnValue"})
    g.self_("me"); g.call("ap", N.WEAPON, APPLY, inp={"self": "@me.self"})
    g.chain("entry", "sup", "sw", "ap")
    return fn(SETVIS, VISIBLE, graph=g, override=True)


def f_apply_light():
    """RK Apply Light: the setting onto the lamp, at once. Off: remember whether it was lit, then the lamp's own Set Visible(false)
    (hidden and powered off; never destroyed). On: the lamp's Set Visible with the gun's visibility, relit if it was lit when it
    went off."""
    g = G(); F = N.FLASHLIGHT
    g.get("gf", "Flashlight"); g.call("iv", K_SYS, "IsValid", inp={"Object": "@gf.Flashlight"}); g.branch("b0", "@iv.ReturnValue")
    g.branch("b1", my_light_on(g, "lo"))
    g.self_("me"); g.call("vis", N.WEAPON, ISVIS, inp={"self": "@me.self"})
    g.call("fon", F, SETVIS, inp={"self": "@gf.Flashlight", "visiible": "@vis.visible"})
    g.get("gw", LIT); g.call("rl", K_MATH, "BooleanAND", inp={"A": "@gw." + LIT, "B": "@vis.visible"}); g.branch("b2", "@rl.ReturnValue")
    g.call("pw", F, "Switch Power", inp={"self": "@gf.Flashlight", "power on": "true", "sound": "false"})
    g.set("c1", LIT, inp={LIT: "false"}); g.set("c2", LIT, inp={LIT: "false"})
    g.call("ip", F, "Is Power On", inp={"self": "@gf.Flashlight"})
    g.get("gw2", LIT); g.call("or", K_MATH, "BooleanOR", inp={"A": "@gw2." + LIT, "B": "@ip.yes"})
    g.set("sl", LIT, inp={LIT: "@or.ReturnValue"})
    g.call("foff", F, SETVIS, inp={"self": "@gf.Flashlight", "visiible": "false"})
    g.chain("entry", "b0"); g.chain("b0:then", "b1")
    g.chain("b1:then", "fon", "b2"); g.chain("b2:then", "pw", "c1"); g.chain("b2:else", "c2")
    g.chain("b1:else", "sl", "foff")
    return fn(APPLY, graph=g)


def light_fns():
    return [f_light_on(), f_has_flashlight(), f_try_switch(), f_set_visible(), f_apply_light()]


def weapon_declared():
    """First pass of the weapon: LIT and the two functions BP_RK_Fire's Push Weapon Light and the overrides call, before
    BP_RK_Fire's graphs are built (the two call each other)."""
    return blueprint(N.WEAPON, N.HK416, variables=[var(LIT, "bool")],
                     functions=[{k: v for k, v in f.items() if k != "graph"} for f in (f_light_on(), f_apply_light())])


def weapon_events():
    """Flame Off (the timer of Flame On): all jets off, the sound faded out."""
    g = G(); g.custom("off", FLAME_OFF)
    g.get("sc", "SoundComp"); g.call("sv", K_SYS, "IsValid", inp={"Object": "@sc.SoundComp"}); g.branch("sb", "@sv.ReturnValue")
    g.get("sc2", "SoundComp"); g.call("fo", E_AUDIO, "FadeOut", inp={"self": "@sc2.SoundComp", "FadeOutDuration": "0.2", "FadeVolumeLevel": "0.0"})
    x = X(g, "lo")
    lb = x.br(rk_fire.valid(x, x.var("Light")))
    hide = x.do("/Script/Engine.SceneComponent", "SetVisibility", self=x.var("Light"), bNewVisibility="false", bPropagateToChildren="false")
    clr = x.do(K_SYS, "K2_ClearTimer", Object=x.me(), FunctionName=MUZZLE_FLICKER)
    g.chain("off", *(x.do_self("Jet " + str(i), Offset="-1.0") for i in range(V.JET_COUNT)), "sb")
    g.chain("sb:then", "fo", lb); g.chain("sb:else", lb)
    pk = x.self_fn(PICKABLE_FN, out="comp")
    idle = x.do("/Script/Engine.MeshComponent", "SetScalarParameterValueOnMaterials", self=pk, ParameterName="Glow",
                ParameterValue=num(V.GLOW_IDLE))
    g.chain(lb + ":then", hide, clr); g.chain(lb + ":else", clr); g.chain(clr, idle)
    g.custom("mfl", MUZZLE_FLICKER)
    y = X(g, "mf")
    mb = y.br(rk_fire.valid(y, y.var("Light")))
    g.chain("mfl", mb); g.chain(mb + ":then", rk_fire.flicker_step(y, y.var("Light"), V.LIGHT_MUZZLE))
    return g


def weapon():
    return blueprint(N.WEAPON, N.HK416,
                     variables=[*(var(flame_name(i), "object:" + rk_fire.NI_COMP) for i in range(V.JET_COUNT)), var("SoundComp", "object:" + E_AUDIO), var("FireActor", "object:" + N.FIRE),
                                var("BeamFire", "object:" + N.FIRE), var("Light", "object:" + E_POINT), var("BeamFrom", VEC),
                                var("BeamDir", VEC), var("BeamEnd", VEC), var("DipRest", VEC), var("DipUp", VEC),
                                var("DipStep", "int"), var("DipUntil", "float"), var(LIT, "bool")],
                     functions=[f_weapon_name(), f_weapon_icon(), f_colddown(), f_pickable(), display(N.ROW_GUN, N.MESH_GUN, True), f_fire(),
                                f_dip_start(), f_dip_tick(), f_reload(), f_init_gun(), *(f_segment(i) for i in range(V.JET_COUNT)), f_flame_on(), f_reset_attributes(), f_fire_manager(), f_in_cone(),
                                f_beam(), f_ground(), *light_fns()],
                     event_graph=weapon_events())


def tables():
    gun_item = dict(Caption="Ragnarök", Description="A Norse flamethrower with a wolf's head at the muzzle. Burns fuel.",
                    Weight=V.WEIGHT, IsConsumable=False, NumberOfPick=1, ItemClass="NewEnumerator3", Flag=2, Icon=N.obj(N.ICON_GUN),
                    HyperBoxGroup="Weapon", Tag="None", ActorClass=N.cls(N.ITEM), InteractiveClass=N.cls(N.WEAPON),
                    UnequipWeapon=True, DefaultShortcutGroup=0, Price=V.PRICE, Level=0)
    fuel_item = dict(Caption="Ragnarök fuel", Description="A small cask of fuel for Ragnarök: %d units, one tank." % V.PACK,
                     Weight=V.FUEL_WEIGHT, IsConsumable=True, NumberOfPick=V.PACK, ItemClass="NewEnumerator4", Flag=0,
                     Icon=N.obj(N.ICON_FUEL), HyperBoxGroup="Ammo", Tag="None", ActorClass=N.cls(N.FUEL_ITEM),
                     UnequipWeapon=False, DefaultShortcutGroup=-1, Price=V.FUEL_PRICE, Level=0)
    # Icon: the score screen (StatisticRow_Weapon) takes the weapon picture from this WeaponTable row, not from the gun
    gun = dict(Ammo=N.ROW_FUEL, DefaultMagSize=V.MAG, Flag=0, AmmoBoxSize=V.AMMO_BOX, Icon=N.obj(N.HUD_SPRITE))
    return [
        datatable(N.ROOT + "/TKA_Mod_Table", "/Game/Project/Tables/DLC_Struct",
                  rows={N.MOD: dict(Caption="Ragnarök", Desc="A Norse flamethrower with its own fuel", Version=.1, Tables=[])}),
        datatable(N.ROOT + "/Mod_ExtraItemTable", P_ITEM_S, rows={N.ROW_GUN: gun_item, N.ROW_FUEL: fuel_item}),
        datatable(N.ROOT + "/Mod_ExtraWeaponTable", P_WEAPONTBL_S, rows={N.ROW_GUN: gun}),
    ]


BPL_STRUCT = "/Game/Mod/TKA_BlueprintLoader/BlueprintToLoad_Struct"   # the Blueprint Loader's row structure (kit stand-in)


def page_tables():
    """The page in AltUI's Mods tab (ui.py) on AltUI's row structs (in the kit, never packed), and the Blueprint Loader's row that
    spawns BP_RK_Fire in every level."""
    import modui as mu
    from ragnarok import ui as UI
    return [datatable(N.ROOT + "/" + mu.ENTRIES_TABLE, mu.ENTRY_STRUCT, rows=UI.entry_rows(N.cls(N.FIRE))),
            datatable(N.ROOT + "/" + mu.FIELDS_TABLE, mu.FIELD_STRUCT, rows=UI.field_rows()),
            datatable(N.ROOT + "/TKA_BlueprintLoader", BPL_STRUCT, rows={N.MOD: {"Actor Class": N.cls(N.FIRE)}})]


def build():
    """Stand-ins first, then the classes, then the tables (classes before tables: a class a table names must exist when the
    table is written, or it is cooked as null without a message - KillingEdge)."""
    return stubs() + [rk_fire.save_game()] + rk_fire.declared() + [weapon_declared(),
        blueprint(N.TANK, P_MAGCOMP, defaults={"StaticMesh": N.obj(N.MESH_TANK)}),
    ] + rk_fire.build() + [
        weapon(),
        blueprint(N.ITEM, N.ITEM_HK416, functions=[display(N.ROW_GUN, N.MESH_GUN, False)]),
        blueprint(N.FUEL_ITEM, N.ITEM_AMMO, functions=[display(N.ROW_FUEL, N.MESH_TANK, False)]),
    ] + tables() + page_tables()


if __name__ == "__main__":
    write(os.path.join(HERE, "..", "92_ragnarok.json"), build())
