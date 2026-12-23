"""Ragnarök's page in AltUI's Mods tab (AltUI's MOD_UI.md): rows of AltUI_Entries / AltUI_Fields and the keys BP_RK_Fire answers
in BPI_AltUIMod. Labels are one English text each (AltUI translates only its own texts). Each setting: (key = variable in
BP_RK_Fire and SG_RK, type, label, page min, max, step, page -> variable factor). Plain Python (tests read it)."""
from . import values as V

ENTRY = "RK_Ragnarok"; CAPTION = "Ragnarök"
ROW = "RK_"
RESET = "ResetDefaults"
GIVE_GUN, GIVE_FUEL = "GiveGun", "GiveFuel"
BUTTONS = [(GIVE_GUN, "Get Ragnarök"), (GIVE_FUEL, "Get %d fuel" % V.FUEL_GIFT)]
SLOT = "Ragnarok"       # save slot of SG_RK
WEAPON_LIGHT = "WeaponLight"   # the game's lamp on the gun; BP_RK_Fire pushes it onto every Ragnarök (Push Weapon Light)
SETTINGS = [
    ("BurnJodi", "Toggle", "Jodi can burn", None, None, None, 1),
    ("BurnFollowers", "Toggle", "Followers can burn", None, None, None, 1),
    ("Range", "Number", "Range (m)", 3.0, 15.0, 1.0, 100.0),
    ("DamagePct", "Number", "Damage (%)", 25.0, 400.0, 25.0, 1.0),
    ("BurnTime", "Number", "Burn time (s)", 1.0, 20.0, 1.0, 1.0),
    ("SpreadPct", "Number", "Spread to neighbours (%)", 0.0, 100.0, 10.0, 1.0),
    ("PatchesOn", "Toggle", "Fire on the ground", None, None, None, 1),
    ("PatchTime", "Number", "Ground fire time (s)", 2.0, 30.0, 1.0, 1.0),
    ("LightOn", "Toggle", "Light", None, None, None, 1),
    ("WeaponLight", "Toggle", "Weapon light", None, None, None, 1),
    ("GasTime", "Number", "Gas tanks leak after (s)", 1.0, 10.0, 0.5, 1.0),
]
DEFAULTS = {"BurnJodi": False, "BurnFollowers": False, "Range": V.RANGE, "DamagePct": 100.0, "BurnTime": V.BURN_TIME,
            "SpreadPct": V.SPREAD_CHANCE * 100, "PatchesOn": V.PATCHES, "PatchTime": V.PATCH_TIME, "LightOn": V.LIGHT,
            "WeaponLight": V.WEAPON_LIGHT, "GasTime": V.GAS_TIME}
GREYED = {"PatchTime": "PatchesOn"}   # field -> toggle: greyed while that toggle is off


def to_var(key, page):
    """A page value -> the variable: toggles > 0.5, numbers held within the page's range, times the factor."""
    k, t, _, lo, hi, _, f = next(s for s in SETTINGS if s[0] == key)
    if t == "Toggle": return page > 0.5
    return min(max(page, lo), hi) * f


def to_page(key, value):
    k, t, _, lo, hi, _, f = next(s for s in SETTINGS if s[0] == key)
    if t == "Toggle": return 1.0 if value else 0.0
    return value / f


def entry_rows(cls): return {ENTRY: {"Caption": CAPTION, "Actor": cls, "Order": 0}}


def field_rows():
    rows = {ROW + "Head": {"Entry": ENTRY, "Key": "Head", "Type": "Header", "Label": "Flamethrower", "Order": 0}}
    for i, (k, label) in enumerate(BUTTONS):
        rows[ROW + k] = {"Entry": ENTRY, "Key": k, "Type": "Button", "Label": label, "Order": i + 1}
    first = len(BUTTONS) + 1
    for i, (k, t, label, lo, hi, step, _) in enumerate(SETTINGS):
        row = {"Entry": ENTRY, "Key": k, "Type": t, "Label": label, "Order": first + i}
        if t == "Number": row.update(Min=lo, Max=hi, Step=step)
        rows[ROW + k] = row
    rows[ROW + RESET] = {"Entry": ENTRY, "Key": RESET, "Type": "Button", "Label": "Reset to default",
                         "Order": first + len(SETTINGS), "NoQuickMenu": True}
    return rows
