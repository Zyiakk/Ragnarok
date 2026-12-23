"""Ragnarök's fire (plan internal design notes): BP_RK_Fire (one per level: settings, the burn
rule, Ignite, the fire patches), RK_Burn (component on a burning figure) and RK_FirePatch (fire on the ground). The rules follow
scripts/ragnarok/rules.py step by step; the numbers are values.py's. The game's flame, smoke and burning sound are loaded by
path at run time."""
from bpdsl import G, blueprint, fn, param, var, component, K_SYS, K_MATH, K_GS, K_ARR, E_ACTOR, P_CB, P_CPB, P_GUN_S
from rk_expr import X, num, VEC
from ragnarok import names as N, values as V, ui as UI
import modui as mu

E = "/Script/Engine."
E_SMC, E_ACOMP, E_SCENE, E_AUDIO = E + "StaticMeshComponent", E + "ActorComponent", E + "SceneComponent", E + "AudioComponent"
E_POINT, E_LIGHT, E_SOUNDBASE, E_CHAR, E_SKMC = E + "PointLightComponent", E + "LightComponent", E + "SoundBase", E + "Character", E + "SkeletalMeshComponent"
E_MATI, E_DECAL = E + "MaterialInterface", E + "DecalComponent"
NI_LIB, NI_SYSTEM, NI_COMP = "/Script/Niagara.NiagaraFunctionLibrary", "/Script/Niagara.NiagaraSystem", "/Script/Niagara.NiagaraComponent"
FIRE_PIN, BURN_PIN, PATCH_PIN, CB_PIN, ZB_PIN = "AsBP RK Fire", "AsRK Burn", "AsRK Fire Patch", "AsCharacter Base", "AsZombie Base"
CAN_BURN, IGNITE, PLACE, PATCH_OUT, PATCH_TICK = "Can Burn", "Ignite", "Place Patch", "Patch Out", "Patch Tick"
START, REFRESH, BURN_TICK, FLICKER, OUT = "Start", "Refresh", "Burn Tick", "Flicker", "Go Out"
SPREAD = "Spread"
HEAT_GAS = "Heat Gas"
GAS_PIN = "AsGas Tank Base"
# settings of BP_RK_Fire and SG_RK: variable -> default (ui.py: the AltUI page)
SETTINGS = UI.DEFAULTS
LOAD, SAVE = "Load Settings", "Save Settings"
# the page's "Weapon light" (ui.WEAPON_LIGHT): Push Weapon Light hands it to every Ragnarök in the level (its RK Apply Light)
PUSH, APPLY = "Push Weapon Light", "RK Apply Light"
WEAPON_PIN = "AsWeapon RK Ragnarok"
SG_PIN = "AsSG RK"


def lit(v):
    return ("true" if v else "false") if isinstance(v, bool) else num(v)


def setting_vars():
    return [var(k, "bool" if isinstance(v, bool) else "float", default=lit(v)) for k, v in SETTINGS.items()]


# ---- shared steps (each returns node ids to chain, or pin references)
def load(x, path, cls, pin):
    """LoadAsset_Blocking of a game asset by path, cast (impure) to cls: returns (load id, cast id, the cast's output)."""
    g = x.g
    sp = x.call(K_SYS, "MakeSoftObjectPath", PathString=path)
    sr = x.call(K_SYS, "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=sp)
    ld = x.nid("ld"); g.call(ld, K_SYS, "LoadAsset_Blocking", inp={"Asset": sr})
    c = x.nid("lc"); g.cast(c, cls, "@%s.ReturnValue" % ld, pure=False, miss="ignore")
    return ld, c, "@%s.%s" % (c, pin)


def up_rot(x):
    """The flame's rotation pointing up: FLAME_ROT (flame along X) then pitched 90 degrees (X -> Z)."""
    p, y, r = V.FLAME_ROT
    a = x.m("MakeRotator", Roll=num(r), Pitch=num(p), Yaw=num(y))
    return x.m("ComposeRotators", A=a, B=x.m("MakeRotator", Roll="0.0", Pitch="90.0", Yaw="0.0"))


def light_setup(x, light, values):
    """Colour, radius, no shadows, a first intensity: exec ids in order."""
    lo, hi, radius = values
    r, gg, b = V.LIGHT_COLOR
    return [x.do(E_LIGHT, "SetLightColor", self=light, NewLightColor="(R=%s,G=%s,B=%s,A=1.0)" % (r, gg, b), bSRGB="true"),
            x.do(E_POINT, "SetAttenuationRadius", self=light, NewRadius=num(radius)),
            x.do(E_LIGHT, "SetCastShadows", self=light, bNewValue="false"),
            x.do(E_LIGHT, "SetIntensity", self=light, NewIntensity=num((lo + hi) / 2))]


def flicker_step(x, light, values):
    """A new random intensity between the light's min and max."""
    lo, hi, _ = values
    return x.do(E_LIGHT, "SetIntensity", self=light, NewIntensity=x.m("RandomFloatInRange", Min=num(lo), Max=num(hi)))


def add_light(x, owner, var_name):
    """A point light added to owner (attached to its root), kept in var_name: exec ids."""
    i = x.nid("al")
    x.g.call(i, E_ACTOR, "AddComponentByClass", inp={"self": owner, "Class": E_POINT, "bManualAttachment": "false",
                                                     "RelativeTransform": x.m("MakeTransform", Location="(X=0,Y=0,Z=0)", Scale="(X=1,Y=1,Z=1)"),
                                                     "bDeferredFinish": "false"})
    c = x.nid("alc"); x.g.cast(c, E_POINT, "@%s.ReturnValue" % i, pure=True)
    return [i, x.setv(var_name, "@%s.AsPoint Light Component" % c)]


def valid(x, obj): return x.call(K_SYS, "IsValid", Object=obj)


# ---- BP_RK_Fire
def f_can_burn():
    """rules.can_burn: alive (Health > 0); Jodi only with BurnJodi, a zombie always, any other figure with BurnFollowers."""
    g = G(); x = X(g, "cb")
    t = "@entry.Target"
    alive = x.gt(x.var("Health", P_CB, t), 0.0)
    is_jodi = x.m("EqualEqual_ObjectObject", A=t, B="@entry.Jodi")
    zc = x.nid("zc"); g.cast(zc, N.ZOMBIE_BASE, t, pure=True)
    is_zombie = "@%s.bSuccess" % zc
    jodi_ok = x.and_(is_jodi, x.var("BurnJodi"))
    zombie_ok = x.and_(x.not_(is_jodi), is_zombie)
    other_ok = x.and_(x.not_(is_jodi), x.not_(is_zombie), x.var("BurnFollowers"))
    yes = x.and_(valid(x, t), alive, x.or_(jodi_ok, zombie_ok, other_ok))
    g.chain("entry", x.ret(yes=yes))
    return fn(CAN_BURN, [param("Target", "object:" + P_CB), param("Jodi", "object:" + P_CB)], [param("yes", "bool")], graph=g, pure=True)


def f_ignite():
    """Can Burn -> the figure's RK_Burn refreshed, or a new one added and started."""
    g = G(); x = X(g, "ig")
    t = "@entry.Target"
    ok = x.self_fn(CAN_BURN, out="yes", Target=t, Jodi="@entry.Jodi")
    b = x.br(ok)
    have = x.nid("gc"); g.call(have, E_ACTOR, "GetComponentByClass", inp={"self": t, "ComponentClass": N.cls(N.BURN)})
    hc = x.nid("hc"); g.cast(hc, N.BURN, "@%s.ReturnValue" % have, pure=False, miss="ignore")
    rf = x.nid("rf"); g.call(rf, N.BURN, REFRESH, inp={"self": "@%s.%s" % (hc, BURN_PIN)})
    add = x.nid("ad"); g.call(add, E_ACTOR, "AddComponentByClass", inp={"self": t, "Class": N.cls(N.BURN), "bManualAttachment": "false",
                                                                       "RelativeTransform": x.m("MakeTransform", Location="(X=0,Y=0,Z=0)", Scale="(X=1,Y=1,Z=1)"),
                                                                       "bDeferredFinish": "false"})
    nc = x.nid("nc"); g.cast(nc, N.BURN, "@%s.ReturnValue" % add, pure=False, miss="ignore")
    st = x.nid("st"); g.call(st, N.BURN, START, inp={"self": "@%s.%s" % (nc, BURN_PIN), "Jodi": "@entry.Jodi", "Fire": x.me()})
    g.chain("entry", b); g.chain(b + ":then", hc); g.chain(hc, rf); g.chain(hc + ":CastFailed", add, nc, st)
    return fn(IGNITE, [param("Target", "object:" + P_CB), param("Jodi", "object:" + P_CB)], graph=g)


def touches(x, pl, cl):
    return x.and_(x.le(x.dist2d(pl, cl), V.PATCH_RADIUS + 35.0), x.le(x.abs_(x.sub(x.brk(cl)[2], x.brk(pl)[2])), 150.0))


def f_place_patch():
    """rules.patch_action: a burning patch within PATCH_MERGE is refreshed; else, with PATCH_MAX burning, the oldest goes out and a
    new one is spawned at Spot. Only while PatchesOn."""
    g = G(); x = X(g, "pp")
    b0 = x.br(x.var("PatchesOn"))
    clr = x.setv("Near", "None")
    fe = x.nid("fe"); g.foreach(fe, x.var("Patches"))
    el = "@%s.Array Element" % fe
    near = x.and_(x.not_(valid(x, x.var("Near"))), x.le(x.dist(x.loc(el), "@entry.Spot"), V.PATCH_MERGE))
    bn = x.br(near); sn = x.setv("Near", el)
    bv = x.br(valid(x, x.var("Near")))
    rf = x.nid("rf"); g.call(rf, N.PATCH, REFRESH, inp={"self": x.var("Near")})
    full = x.br(x.gei(x.call(K_ARR, "Array_Length", TargetArray=x.var("Patches")), V.PATCH_MAX))
    oldest = x.nid("og"); g.call(oldest, K_ARR, "Array_Get", inp={"TargetArray": x.var("Patches"), "Index": "0"})
    go = x.nid("go"); g.call(go, N.PATCH, OUT, inp={"self": "@%s.Item" % oldest})
    tr = x.m("MakeTransform", Location="@entry.Spot", Rotation=x.rot(x.m("RandomFloatInRange", Min="0.0", Max="360.0")), Scale="(X=1,Y=1,Z=1)")
    sp = x.nid("sp"); g.n(sp, "spawn", inp={"SpawnTransform": tr, "Class": N.cls(N.PATCH)})
    pc = x.nid("pc"); g.cast(pc, N.PATCH, "@%s.ReturnValue" % sp, pure=False, miss="ignore")
    ini = x.nid("in"); g.call(ini, N.PATCH, START, inp={"self": "@%s.%s" % (pc, PATCH_PIN), "Jodi": "@entry.Jodi", "Fire": x.me()})
    add = x.nid("aa"); g.call(add, K_ARR, "Array_Add", inp={"TargetArray": x.var("Patches"), "NewItem": "@%s.%s" % (pc, PATCH_PIN)})
    g.chain("entry", b0); g.chain(b0 + ":then", clr, fe); g.chain(fe, bn); g.chain(bn + ":then", sn)
    g.chain(fe + ":Completed", bv); g.chain(bv + ":then", rf); g.chain(bv + ":else", full)
    g.chain(full + ":then", go, sp); g.chain(full + ":else", sp); g.chain(sp, pc, ini, add)
    # First contact is synchronous. Subsequent contacts use the shared timer.
    g.call("targets", K_GS, "GetAllActorsOfClass", inp={"ActorClass": N.cls(P_CB)})
    g.foreach("touch", "@targets.OutActors")
    g.cast("victim", P_CB, "@touch.Array Element", pure=False, miss="ignore")
    target = "@victim." + CB_PIN
    close = x.br(touches(x, "@entry.Spot", x.loc(target)))
    g.chain(add, "targets", "touch")
    g.chain("touch", "victim", close)
    g.chain(close + ":then", x.do_self(IGNITE, Target=target, Jodi="@entry.Jodi"))
    return fn(PLACE, [param("Spot", VEC), param("Jodi", "object:" + P_CB)], graph=g)


def f_heat_gas():
    """A gas tank in the flame for Dt more seconds (beam: FIRE_GAP, ground fire: PATCH_TICK). Its count (GasHeat, parallel to
    GasTanks) starts anew after a gap of more than GAS_GAP s (GasLast); at GasTime s a tank that does not leak yet gets the game's
    Detonated(From): steam jet, then its own explosion 1-3 s later."""
    g = G(); x = X(g, "hg")
    t = x.now()
    tank = "@entry.Tank"
    idx = x.call(K_ARR, "Array_Find", TargetArray=x.var("GasTanks"), ItemToFind=tank)
    known = x.br(x.gei(idx, 0))
    gi = x.nid("gi"); g.call(gi, K_ARR, "Array_Get", inp={"TargetArray": x.var("GasHeat"), "Index": idx})
    li = x.nid("li"); g.call(li, K_ARR, "Array_Get", inp={"TargetArray": x.var("GasLast"), "Index": idx})
    cont = x.le(x.sub(t, "@%s.Item" % li), V.GAS_GAP)
    sh = x.setv("GasNow", x.add(x.sel(cont, "@%s.Item" % gi, 0.0), "@entry.Dt"))
    s1 = x.nid("s1"); g.call(s1, K_ARR, "Array_Set", inp={"TargetArray": x.var("GasHeat"), "Index": idx, "Item": x.var("GasNow"), "bSizeToFit": "false"})
    s2 = x.nid("s2"); g.call(s2, K_ARR, "Array_Set", inp={"TargetArray": x.var("GasLast"), "Index": idx, "Item": t, "bSizeToFit": "false"})
    a0 = x.nid("a0"); g.call(a0, K_ARR, "Array_Add", inp={"TargetArray": x.var("GasTanks"), "NewItem": tank})
    sn = x.setv("GasNow", x.add("@entry.Dt", 0.0))
    a1 = x.nid("a1"); g.call(a1, K_ARR, "Array_Add", inp={"TargetArray": x.var("GasHeat"), "NewItem": x.var("GasNow")})
    a2 = x.nid("a2"); g.call(a2, K_ARR, "Array_Add", inp={"TargetArray": x.var("GasLast"), "NewItem": t})
    leaking = x.call(N.GAS_TANK, "Is Leaking", out="yes", self=tank)
    hot = x.br(x.and_(x.ge(x.var("GasNow"), x.var("GasTime")), x.not_(leaking)))
    det = x.do(N.GAS_TANK, "Detonated", self=tank, origin="@entry.From")
    g.chain("entry", known); g.chain(known + ":then", sh, s1, s2, hot); g.chain(known + ":else", a0, sn, a1, a2, hot)
    g.chain(hot + ":then", det)
    return fn(HEAT_GAS, [param("Tank", "object:" + N.GAS_TANK), param("Dt", "float"), param("From", VEC)], graph=g)


def give_events(g, prev):
    """The page's buttons: Got A Gun with Ragnarök's Gun_Struct (the game equips it as with any new gun), and FUEL_GIFT units of
    fuel into the backpack (Put Item to Bag)."""
    x = X(g, "gv")
    def player():
        pc = x.call(K_GS, "GetPlayerCharacter", WorldContextObject=x.me(), PlayerIndex="0")
        c = x.nid("pc"); g.cast(c, P_CPB, pc, pure=True)
        return "@%s.AsCharacter Player Base" % c
    bg = x.br(x.m("EqualEqual_NameName", A="@oc.Key", B=UI.GIVE_GUN))
    mk = x.nid("gs"); g.make(mk, P_GUN_S, GunName=N.ROW_GUN)
    gun = x.do(P_CPB, "Got A Gun", self=player(), **{"Gun Data": "@%s.Gun_Struct" % mk})
    bf = x.br(x.m("EqualEqual_NameName", A="@oc.Key", B=UI.GIVE_FUEL))
    fuel = x.do(P_CPB, "Put Item to Bag", self=player(), **{"item name": N.ROW_FUEL, "num": str(V.FUEL_GIFT), "is clothing": "false", "fx": "true"})
    g.chain(prev, bg); g.chain(bg + ":then", gun); g.chain(bg + ":else", bf); g.chain(bf + ":then", fuel)
    return bf + ":else"


def f_patch_out():
    g = G(); x = X(g, "po")
    rm = x.nid("rm"); g.call(rm, K_ARR, "Array_RemoveItem", inp={"TargetArray": x.var("Patches"), "Item": "@entry.Patch"})
    g.chain("entry", rm)
    return fn(PATCH_OUT, [param("Patch", "object:" + N.PATCH)], graph=g)


def f_get_value():
    """Get AltUI Value(Key): each setting on the page's scale (ui.to_page); anything else 0."""
    g = G(); x = X(g, "gv")
    v = "0.0"
    for k, t, *_ , f in UI.SETTINGS:
        cur = x.sel(x.var(k), 1.0, 0.0) if t == "Toggle" else x.div(x.var(k), f)
        v = x.sel(x.m("EqualEqual_NameName", A="@entry.Key", B=k), cur, v)
    g.chain("entry", x.ret(Value=v))
    return fn(mu.GET_VALUE, graph=g)


def f_get_greyed():
    """Get AltUI Greyed(Key): a field of ui.GREYED while its toggle is off."""
    g = G(); x = X(g, "gg")
    out = "false"
    for k, toggle in UI.GREYED.items():
        out = x.or_(out, x.and_(x.m("EqualEqual_NameName", A="@entry.Key", B=k), x.not_(x.var(toggle))))
    g.chain("entry", x.ret(Greyed=out))
    return fn(mu.GET_GREYED, graph=g)


def f_load():
    """SG_RK from its slot, if there is one: every setting copied (a save from before a setting existed loads its default)."""
    g = G(); x = X(g, "ld")
    ex = x.nid("ex"); g.call(ex, K_GS, "DoesSaveGameExist", inp={"SlotName": UI.SLOT, "UserIndex": "0"})   # an exec node in BPGen
    b = x.br("@%s.ReturnValue" % ex)
    lg = x.nid("lg"); g.call(lg, K_GS, "LoadGameFromSlot", inp={"SlotName": UI.SLOT, "UserIndex": "0"})
    c = x.nid("c"); g.cast(c, N.SG, "@%s.ReturnValue" % lg, pure=False, miss="ignore")
    sets = [x.setv(k, x.var(k, N.SG, "@%s.%s" % (c, SG_PIN))) for k in SETTINGS]
    g.chain("entry", ex, b); g.chain(b + ":then", lg, c, *sets)
    return fn(LOAD, graph=g)


def f_save():
    g = G(); x = X(g, "sv")
    mk = x.nid("mk"); g.call(mk, K_GS, "CreateSaveGameObject", inp={"SaveGameClass": N.cls(N.SG)})
    c = x.nid("c"); g.cast(c, N.SG, "@%s.ReturnValue" % mk, pure=True)
    sets = [x.setv(k, x.var(k), cls=N.SG, obj="@%s.%s" % (c, SG_PIN)) for k in SETTINGS]
    sv = x.do(K_GS, "SaveGameToSlot", SaveGameObject="@%s.ReturnValue" % mk, SlotName=UI.SLOT, UserIndex="0")
    g.chain("entry", mk, *sets, sv)
    return fn(SAVE, graph=g)


def f_push():
    """Push Weapon Light: every Ragnarök in the level applies the setting at once (its RK Apply Light; the lamp shown or hidden)."""
    g = G(); x = X(g, "pw")
    all_ = x.nid("all"); g.call(all_, K_GS, "GetAllActorsOfClass", inp={"ActorClass": N.cls(N.WEAPON)})
    fe = x.nid("fe"); g.foreach(fe, "@%s.OutActors" % all_)
    cw = x.nid("cw"); g.cast(cw, N.WEAPON, "@%s.Array Element" % fe, pure=False, miss="ignore")
    ap = x.nid("ap"); g.call(ap, N.WEAPON, APPLY, inp={"self": "@%s.%s" % (cw, WEAPON_PIN)})
    g.chain("entry", all_, fe); g.chain(fe, cw, ap)
    return fn(PUSH, graph=g)


def page_events(g):
    """On AltUI Changed: the setting with this key from the page's value (ui.to_var), then saved, then the weapon light pushed
    onto the guns (cheap, any change: so Reset to default reaches the lamp too)."""
    x = X(g, "oc")
    g.event("oc", mu.INTERFACE_CLASS, mu.ON_CHANGED)
    prev = "oc"
    save = x.do_self(SAVE)
    g.chain(save, x.do_self(PUSH))
    for k, t, _, lo, hi, _, f in UI.SETTINGS:
        b = x.br(x.m("EqualEqual_NameName", A="@oc.Key", B=k))
        val = x.gt("@oc.Value", 0.5) if t == "Toggle" else x.mul(x.m("FClamp", Value="@oc.Value", Min=num(lo), Max=num(hi)), f)
        st = x.setv(k, val)
        g.chain(prev, b); g.chain(b + ":then", st, save)
        prev = b + ":else"
    prev = give_events(g, prev)
    reset = x.br(x.m("EqualEqual_NameName", A="@oc.Key", B=UI.RESET))
    g.chain(prev, reset)
    g.chain(reset + ":then", *[x.setv(k, lit(v)) for k, v in SETTINGS.items()], save)


def save_game():
    return blueprint(N.SG, "/Script/Engine.SaveGame", variables=setting_vars())


def fire_events():
    """BeginPlay: the saved settings, pushed onto guns drawn before this actor was spawned, then Patch Tick every PATCH_TICK. On AltUI Changed (page_events). Patch Tick: every figure within PATCH_RADIUS (2D, height within 1.5 m) of a burning
    patch is ignited by that patch's Jodi (Ignite asks Can Burn)."""
    g = G(); x = X(g, "fe")
    g.event("bp", E_ACTOR, "ReceiveBeginPlay")
    g.chain("bp", x.do_self(LOAD), x.do_self(PUSH), x.timer(PATCH_TICK, V.PATCH_TICK, loop=True))
    page_events(g)
    g.custom("pt", PATCH_TICK)
    has = x.br(x.gti(x.call(K_ARR, "Array_Length", TargetArray=x.var("Patches")), 0))
    all_ = x.nid("all"); g.call(all_, K_GS, "GetAllActorsOfClass", inp={"ActorClass": P_CB + "." + P_CB.rsplit("/", 1)[1] + "_C"})
    fc = x.nid("fc"); g.foreach(fc, "@%s.OutActors" % all_)
    cc = x.nid("cc"); g.cast(cc, P_CB, "@%s.Array Element" % fc, pure=False, miss="ignore")
    ch = "@%s.%s" % (cc, CB_PIN)
    fp = x.nid("fp"); g.foreach(fp, x.var("Patches"))
    p = "@%s.Array Element" % fp
    pc = x.nid("pc"); g.cast(pc, N.PATCH, p, pure=True)
    pl, cl = x.loc(p), x.loc(ch)
    near = touches(x, pl, cl)
    bn = x.br(near)
    ig = x.do_self(IGNITE, Target=ch, Jodi=x.var("Jodi", N.PATCH, "@%s.%s" % (pc, PATCH_PIN)))
    g.chain("pt", has); g.chain(has + ":then", all_, fc); g.chain(fc, cc, fp); g.chain(fp, bn); g.chain(bn + ":then", ig)
    # gas tanks standing in a ground fire heat up (Heat Gas, PATCH_TICK per tick and patch)
    tanks = x.nid("gt"); g.call(tanks, K_GS, "GetAllActorsOfClass", inp={"ActorClass": N.cls(N.GAS_TANK)})
    ft = x.nid("ft"); g.foreach(ft, "@%s.OutActors" % tanks)
    tc = x.nid("tc"); g.cast(tc, N.GAS_TANK, "@%s.Array Element" % ft, pure=False, miss="ignore")
    tk = "@%s.%s" % (tc, GAS_PIN)
    fq = x.nid("fq"); g.foreach(fq, x.var("Patches"))
    q = "@%s.Array Element" % fq
    bq = x.br(touches(x, x.loc(q), x.loc(tk)))
    hq = x.do_self(HEAT_GAS, Tank=tk, Dt=num(V.PATCH_TICK), From=x.loc(q))
    g.chain(fc + ":Completed", tanks, ft); g.chain(ft, tc, fq); g.chain(fq, bq); g.chain(bq + ":then", hq)
    return g


def fire_actor():
    return blueprint(N.FIRE, E_ACTOR, interfaces=[mu.INTERFACE],
                     variables=setting_vars() + [var("Patches", "object:" + N.PATCH, "array"), var("Near", "object:" + N.PATCH),
                                                 var("GasTanks", "object:" + N.GAS_TANK, "array"), var("GasHeat", "float", "array"),
                                                 var("GasLast", "float", "array"), var("GasNow", "float")],
                     functions=[f_can_burn(), f_ignite(), f_place_patch(), f_patch_out(), f_heat_gas(), f_get_value(), f_get_greyed(), f_load(), f_save(), f_push()],
                     event_graph=fire_events())


# ---- RK_Burn
def owner_cb(x):
    o = x.call(E_ACOMP, "GetOwner", self=x.me())
    c = x.nid("oc"); x.g.cast(c, P_CB, o, pure=True)
    return "@%s.%s" % (c, CB_PIN)


def f_burn_start():
    """Jodi and the fire actor kept, the full burn time, the game's flame (pointing up, BODY_FX_SCALE) and smoke at the body's
    BURN_BONE, the burning sound there, a flickering light (when LightOn); Burn Tick every BURN_TICK."""
    g = G(); x = X(g, "bs")
    s1, s2 = x.setv("Jodi", "@entry.Jodi"), x.setv("Fire", "@entry.Fire")
    s3 = x.setv("Left", x.var("BurnTime", N.FIRE, "@entry.Fire"))
    me = owner_cb(x)
    mesh = x.var("Mesh", E_CHAR, me)
    rot = up_rot(x)
    ld, lc, sys_ = load(x, N.FX_FLAME, NI_SYSTEM, "AsNiagara System")
    att = lambda system: x.do(NI_LIB, "SpawnSystemAttached", SystemTemplate=system, AttachToComponent=mesh, AttachPointName=V.BURN_BONE,
                              Location="(X=0,Y=0,Z=0)", Rotation=rot, LocationType="KeepRelativeOffset", bAutoDestroy="true",
                              bAutoActivate="true", PoolingMethod="None", bPreCullCheck="false")
    sp = att(sys_); sfx = x.setv("Fx", "@%s.ReturnValue" % sp)
    sc = x.do(E_SCENE, "SetRelativeScale3D", self=x.var("Fx"), NewScale3D=x.vec(V.BODY_FX_SCALE, V.BODY_FX_SCALE, V.BODY_FX_SCALE))
    ld2, lc2, smoke = load(x, N.FX_SMOKE, NI_SYSTEM, "AsNiagara System")
    sp2 = att(smoke); ssm = x.setv("Smoke", "@%s.ReturnValue" % sp2)
    ld3, lc3, snd = load(x, N.SND_BURN, E_SOUNDBASE, "AsSound Base")
    ss = x.do(K_GS, "SpawnSoundAttached", Sound=snd, AttachToComponent=mesh, AttachPointName=V.BURN_BONE, Location="(X=0,Y=0,Z=0)",
              Rotation=x.rot(0.0), LocationType="KeepRelativeOffset", bStopWhenAttachedToDestroyed="true", VolumeMultiplier="0.8",
              PitchMultiplier="1.0", StartTime="0.0", bAutoDestroy="false")
    sso = x.setv("Snd", "@%s.ReturnValue" % ss)
    bl = x.br(x.var("LightOn", N.FIRE, "@entry.Fire"))
    lights = add_light(x, me, "Light") + light_setup(x, x.var("Light"), V.LIGHT_BODY) + [x.timer(FLICKER, V.FLICKER, loop=True)]
    tick = x.timer(BURN_TICK, V.BURN_TICK, loop=True)
    g.chain("entry", s1, s2, s3, ld, lc, sp, sfx, sc, ld2)
    g.chain(lc + ":CastFailed", ld2)
    g.chain(ld2, lc2, sp2, ssm, ld3); g.chain(lc2 + ":CastFailed", ld3)
    g.chain(ld3, lc3, ss, sso, bl); g.chain(lc3 + ":CastFailed", bl)
    g.chain(bl + ":then", *lights, tick); g.chain(bl + ":else", tick)
    return fn(START, [param("Jodi", "object:" + P_CB), param("Fire", "object:" + N.FIRE)], graph=g)


def f_burn_refresh():
    """A new hit on a living figure: the full burn time again."""
    g = G(); x = X(g, "br")
    b = x.br(x.and_(x.not_(x.var("Dead")), valid(x, x.var("Fire"))))
    g.chain("entry", b); g.chain(b + ":then", x.setv("Left", x.var("BurnTime", N.FIRE, x.var("Fire"))))
    return fn(REFRESH, graph=g)


def f_spread():
    """Every figure within SPREAD_RADIUS that is not burning catches fire with SpreadPct % (Ignite asks Can Burn)."""
    g = G(); x = X(g, "sp")
    me = owner_cb(x)
    all_ = x.nid("all"); g.call(all_, K_GS, "GetAllActorsOfClass", inp={"ActorClass": P_CB + "." + P_CB.rsplit("/", 1)[1] + "_C"})
    fe = x.nid("fe"); g.foreach(fe, "@%s.OutActors" % all_)
    o = "@%s.Array Element" % fe
    oc = x.nid("oc"); g.cast(oc, P_CB, o, pure=False, miss="ignore")
    other = "@%s.%s" % (oc, CB_PIN)
    burning = valid(x, x.call(E_ACTOR, "GetComponentByClass", self=other, ComponentClass=N.cls(N.BURN)))
    chance = x.div(x.var("SpreadPct", N.FIRE, x.var("Fire")), 100.0)
    ok = x.and_(x.not_(x.m("EqualEqual_ObjectObject", A=other, B=me)), x.not_(burning),
                x.le(x.dist(x.loc(other), x.loc(me)), V.SPREAD_RADIUS), x.lt(x.m("RandomFloat"), chance))
    b = x.br(ok)
    ig = x.nid("ig"); g.call(ig, N.FIRE, IGNITE, inp={"self": x.var("Fire"), "Target": other, "Jodi": x.var("Jodi")})
    g.chain("entry", all_, fe); g.chain(fe, oc, b); g.chain(b + ":then", ig)
    return fn(SPREAD, graph=g)


def out_pairs(x, fade, effects=("Fx", "Smoke")):
    """Effects deactivated (they destroy themselves when done), sound faded, light destroyed: (branch, body) pairs."""
    pairs = [(x.br(valid(x, x.var(v))), [x.do(E_ACOMP, "Deactivate", self=x.var(v))]) for v in effects]
    pairs.append((x.br(valid(x, x.var("Snd"))), [x.do(E_AUDIO, "FadeOut", self=x.var("Snd"), FadeOutDuration=num(fade), FadeVolumeLevel="0.0")]))
    pairs.append((x.br(valid(x, x.var("Light"))), [x.do(E_ACOMP, "K2_DestroyComponent", self=x.var("Light"), Object=x.var("Light"))]))
    return pairs


def chain_pairs(g, src, pairs, nxt):
    g.chain(src, pairs[0][0])
    for i, (b, body) in enumerate(pairs):
        after = pairs[i + 1][0] if i + 1 < len(pairs) else nxt
        g.chain(b + ":then", *body, after); g.chain(b + ":else", after)


def f_go_out_burn():
    """Effects out, sound faded, light gone, timers cleared, the component destroyed."""
    g = G(); x = X(g, "go")
    end = [x.do(K_SYS, "K2_ClearTimer", Object=x.me(), FunctionName=BURN_TICK), x.do(K_SYS, "K2_ClearTimer", Object=x.me(), FunctionName=FLICKER),
           x.do(E_ACOMP, "K2_DestroyComponent", self=x.me(), Object=x.me())]
    chain_pairs(g, "entry", out_pairs(x, 0.6), end[0]); g.chain(*end)
    return fn(OUT, graph=g)


def burn_events():
    """Burn Tick (rules.burn_steps): while alive, damage BURN_DPS x tick x DamagePct over Got Hurt with Jodi as murderer; on death
    at most CORPSE_BURN more, no damage, no spreading; while alive, Spread every SPREAD_EVERY; Left down, at 0 Go Out. Flicker: the
    light's next intensity."""
    g = G(); x = X(g, "be")
    g.custom("bt", BURN_TICK)
    me = owner_cb(x)
    bv = x.br(x.and_(valid(x, me), valid(x, x.var("Fire"))))
    bd = x.br(x.var("Dead"))
    dmg = x.mul(V.BURN_DPS * V.BURN_TICK, x.div(x.var("DamagePct", N.FIRE, x.var("Fire")), 100.0))
    alive = x.br(x.gt(x.var("Health", P_CB, me), 0.0))
    hurt = x.nid("gh"); g.call(hurt, P_CB, "Got Hurt", inp={"self": me, "damage": dmg, "murderer": x.var("Jodi"), "force ragdoll": "false", "headshot": "false"})
    died = x.br(x.le(x.var("Health", P_CB, me), 0.0))
    dead = [x.setv("Dead", True), x.setv("Left", x.fmin(x.var("Left"), V.CORPSE_BURN))]
    st = x.setv("SpreadT", x.add(x.var("SpreadT"), V.BURN_TICK))
    bs = x.br(x.ge(x.var("SpreadT"), V.SPREAD_EVERY))
    spr = [x.setv("SpreadT", 0.0), x.do_self(SPREAD)]
    dec = x.setv("Left", x.sub(x.var("Left"), V.BURN_TICK))
    be = x.br(x.le(x.var("Left"), 0.0))
    out = x.do_self(OUT)
    out2 = x.do_self(OUT)
    g.chain("bt", bv); g.chain(bv + ":else", out2)
    g.chain(bv + ":then", bd); g.chain(bd + ":then", dec); g.chain(bd + ":else", alive)
    g.chain(alive + ":then", hurt, died); g.chain(alive + ":else", dead[0])
    g.chain(died + ":then", dead[0]); g.chain(died + ":else", st, bs)
    g.chain(dead[0], dead[1], dec)
    g.chain(bs + ":then", *spr, dec); g.chain(bs + ":else", dec)
    g.chain(dec, be); g.chain(be + ":then", out)
    g.custom("fl", FLICKER)
    bl = x.br(valid(x, x.var("Light")))
    g.chain("fl", bl); g.chain(bl + ":then", flicker_step(x, x.var("Light"), V.LIGHT_BODY))
    return g


def burn_component():
    return blueprint(N.BURN, E_ACOMP,
                     variables=[var("Jodi", "object:" + P_CB), var("Fire", "object:" + N.FIRE), var("Left", "float"), var("SpreadT", "float"),
                                var("Dead", "bool"), var("Fx", "object:" + NI_COMP), var("Smoke", "object:" + NI_COMP),
                                var("Snd", "object:" + E_AUDIO), var("Light", "object:" + E_POINT)],
                     functions=[f_burn_start(), f_burn_refresh(), f_spread(), f_go_out_burn()], event_graph=burn_events())


# ---- RK_FirePatch
def f_patch_start():
    """The pool is visible on spawn. Start smoke, sound, scorch, light and lifetime independently."""
    g = G(); x = X(g, "ps")
    s1, s2 = x.setv("Jodi", "@entry.Jodi"), x.setv("Fire", "@entry.Fire")
    s3, s4 = x.setv("Left", x.var("PatchTime", N.FIRE, "@entry.Fire")), x.setv("Burning", True)
    spot = x.loc()
    rot = up_rot(x)
    sc = V.PATCH_SMOKE_SCALE
    ld2, lc2, smoke = load(x, N.FX_SMOKE, NI_SYSTEM, "AsNiagara System")
    sp2 = x.do(NI_LIB, "SpawnSystemAtLocation", WorldContextObject=x.me(), SystemTemplate=smoke,
               Location=spot, Rotation=rot, Scale=x.vec(sc, sc, sc), bAutoDestroy="true",
               bAutoActivate="false", PoolingMethod="None", bPreCullCheck="false")
    ssm = x.setv("Smoke", "@%s.ReturnValue" % sp2)
    ok = x.br(valid(x, x.var("Smoke")))
    allow = x.do(NI_COMP, "SetAllowScalability", self=x.var("Smoke"), bAllow="false")
    activate = x.do(E_ACOMP, "Activate", self=x.var("Smoke"), bReset="false")
    ld3, lc3, snd = load(x, N.SND_BURN, E_SOUNDBASE, "AsSound Base")
    ss = x.do(K_GS, "SpawnSoundAtLocation", WorldContextObject=x.me(), Sound=snd, Location=spot, Rotation=x.rot(0.0),
              VolumeMultiplier="0.7", PitchMultiplier="0.9", StartTime="0.0", bAutoDestroy="false")
    sso = x.setv("Snd", "@%s.ReturnValue" % ss)
    root = x.call(E_ACTOR, "K2_GetRootComponent", self=x.me())
    dr = x.m("MakeRotator", Roll=x.m("RandomFloatInRange", Min="0.0", Max="360.0"), Pitch="-90.0", Yaw="0.0")
    dec = x.do(K_GS, "SpawnDecalAttached", DecalMaterial=N.obj(N.SCORCH_MAT), DecalSize=x.vec(40.0, V.SCORCH_SIZE, V.SCORCH_SIZE),
               AttachToComponent=root, AttachPointName="None", Location="(X=0,Y=0,Z=0)", Rotation=dr,
               LocationType="KeepRelativeOffset", LifeSpan="0.0")
    bl = x.br(x.var("LightOn", N.FIRE, "@entry.Fire"))
    lights = add_light(x, x.me(), "Light") + light_setup(x, x.var("Light"), V.LIGHT_PATCH) + [x.timer(FLICKER, V.FLICKER, loop=True)]
    tick = x.timer(BURN_TICK, V.PATCH_TICK, loop=True)
    g.chain("entry", s1, s2, s3, s4, ld2)
    g.chain(ld2, lc2, sp2, ssm, ok); g.chain(lc2 + ":CastFailed", ld3)
    g.chain(ok + ":then", allow, activate, ld3); g.chain(ok + ":else", ld3)
    g.chain(ld3, lc3, ss, sso, dec); g.chain(lc3 + ":CastFailed", dec)
    g.chain(dec, bl); g.chain(bl + ":then", *lights, tick); g.chain(bl + ":else", tick)
    return fn(START, [param("Jodi", "object:" + P_CB), param("Fire", "object:" + N.FIRE)], graph=g)


def f_patch_refresh():
    g = G(); x = X(g, "pr")
    b = x.br(x.and_(x.var("Burning"), valid(x, x.var("Fire"))))
    g.chain("entry", b); g.chain(b + ":then", x.setv("Left", x.var("PatchTime", N.FIRE, x.var("Fire"))))
    return fn(REFRESH, graph=g)


def f_patch_go_out():
    """Fire out: effects deactivated, sound faded, light gone, timers cleared, off the fire actor's list; the actor (and with it
    the burn mark) lives SCORCH_KEEP more."""
    g = G(); x = X(g, "pg")
    b0 = x.br(x.var("Burning")); off = x.setv("Burning", False)
    fb = x.br(valid(x, x.var("Fire")))
    po = x.nid("po"); g.call(po, N.FIRE, PATCH_OUT, inp={"self": x.var("Fire"), "Patch": x.me()})
    end = [x.do(K_SYS, "K2_ClearTimer", Object=x.me(), FunctionName=BURN_TICK), x.do(K_SYS, "K2_ClearTimer", Object=x.me(), FunctionName=FLICKER),
           x.do(E_ACTOR, "SetLifeSpan", self=x.me(), InLifespan=num(V.SCORCH_KEEP))]
    g.chain("entry", b0); g.chain(b0 + ":then", off)
    hide = x.do(E_SCENE, "SetVisibility", self=x.var("Pool"), bNewVisibility="false", bPropagateToChildren="false")
    g.chain(off, hide)
    chain_pairs(g, hide, out_pairs(x, 0.8, ("Smoke",)), fb)
    g.chain(fb + ":then", po, end[0]); g.chain(fb + ":else", end[0]); g.chain(*end)
    return fn(OUT, graph=g)


def patch_events():
    """Burn Tick: Left down by PATCH_TICK, at 0 Go Out. Flicker: the light's next intensity."""
    g = G(); x = X(g, "pe")
    g.custom("bt", BURN_TICK)
    dec = x.setv("Left", x.sub(x.var("Left"), V.PATCH_TICK))
    be = x.br(x.le(x.var("Left"), 0.0))
    g.chain("bt", dec, be); g.chain(be + ":then", x.do_self(OUT))
    g.custom("fl", FLICKER)
    bl = x.br(valid(x, x.var("Light")))
    g.chain("fl", bl); g.chain(bl + ":then", flicker_step(x, x.var("Light"), V.LIGHT_PATCH))
    return g


def patch_actor():
    return blueprint(N.PATCH, E_ACTOR, components=[component("Root", E_SCENE),
                     component("Pool", E_SMC, "Root", StaticMesh=N.obj(N.MESH_POOL), Mobility="Movable",
                               BodyInstance='(CollisionEnabled=NoCollision,CollisionProfileName="NoCollision")',
                               bCanEverAffectNavigation=False, CastShadow=False, bNeverDistanceCull=True)],
                     variables=[var("Jodi", "object:" + P_CB), var("Fire", "object:" + N.FIRE), var("Left", "float"), var("Burning", "bool"),
                                var("Smoke", "object:" + NI_COMP), var("Snd", "object:" + E_AUDIO),
                                var("Light", "object:" + E_POINT)],
                     functions=[f_patch_start(), f_patch_refresh(), f_patch_go_out()], event_graph=patch_events())


def sig(f):
    """A function's signature without its graph (the first pass)."""
    return {k: v for k, v in f.items() if k != "graph"}


def declared():
    """First pass: the three classes with their variables and function signatures, so that each can call the others (BP_RK_Fire
    calls RK_Burn and RK_FirePatch, they call it back); the second pass (build) fills in the graphs."""
    out = [blueprint(bp["path"], bp["parent"]) for bp in build()]   # bare classes: the types exist
    for bp in build():
        d = {k: v for k, v in bp.items() if k not in ("event_graph",)}
        d["functions"] = [sig(f) for f in bp.get("functions", [])]
        out.append(d)
    return out


def build():
    return [fire_actor(), burn_component(), patch_actor()]
