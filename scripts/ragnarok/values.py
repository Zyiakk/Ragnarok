"""All numbers of Ragnarök in one place (spec internal design notes). Lengths in cm (Unreal
units), times in s. Coordinates in the game's axes: muzzle along +Y, Z up, as the game's SM_HK416 (measured 2026-12-22)."""

# Weapon and fuel (spec section 1)
MAG = 100            # fuel units per tank (WeaponTable DefaultMagSize)
PACK = 100           # fuel units per pickup / AltUI ammo pack (ItemTable NumberOfPick)
AMMO_BOX = 100       # WeaponTable AmmoBoxSize
FIRE_GAP = 0.1       # s between two Fire calls while the button is held: 10 units per second
DIP_CM = 1.5         # local downward travel of the visible weapon
DIP_STEPS = 6        # 100 ms each way, ease in and out
DIP_PERIOD = 1.0 / 60
DIP_RELEASE = FIRE_GAP + 0.06  # allow frame jitter between fuel ticks
RELOAD_TIME = 0.5    # s a tank change takes while fuel is left (the reload montage is played faster to fit)
SOUND_RADIUS = 1200.0   # how far zombies hear the flame (Weapon_Gun_Base Sound Radius; HK416 1800)
WEIGHT = 260         # ItemTable Weight of the weapon (HK416 200, SA58 280)
FUEL_WEIGHT = 4
PRICE, FUEL_PRICE = 1400, 20

# Flame at the muzzle (stage 1: effect and sound only)
FLAME_HOLD = 0.25    # s without a Fire call until the flame goes out
FLAME_ROT = (0.0, 0.0, 0.0)   # (pitch, yaw, roll) of the flame effect relative to the Muzzle socket (socket X = along the barrel)

# Sockets of SM_RK_Ragnarok, names and placement as SM_HK416 (the game's animations use them); location, rotation (pitch, yaw, roll)
SOCKETS = {
    "Muzzle": ((0.0, 58.0, 9.43), (0.0, 90.0, 0.0)),
    "Socket Flashlight": ((-2.77, 38.0, 9.63), (0.0, 90.0, 270.0)),
    "Optics": ((0.0, 0.33, 13.08), (0.0, 90.0, 0.0)),
    "Hand": ((-5.144, -6.65, 0.25), (3.1, -103.54, -3.2)),
    "Shoulder": ((2.0, -29.0, 6.0), (0.0, 0.0, 0.0)),
    "Grip": ((0.0, 26.0, 6.37), (0.0, 90.0, 0.0)),
    "Mag": ((0.0, 13.5, 0.0), (0.0, 0.0, 0.0)),
}
LENGTH = (-29.6, 61.8)   # y extent of the weapon mesh (HK416 -29 .. 60); x stays within +-8 (the wolf's mane)

# Beam and burning (stage 2; spec section 2). Zombie health from ZombieAttributesTable: a common one has 2 (x difficulty).
RANGE = 800.0          # cm (AltUI "Range", 3..15 m)
HALF_ANGLE = 7.5       # degrees, half the cone's opening
BEAM_R0 = 40.0         # cm added to the cone's radius at every distance: a capsule half in the cone is hit
BEAM_DPS = 1.5         # health per second in the beam (x AltUI "Damage" %)
BURN_DPS = 0.4         # health per second while burning (x AltUI "Damage" %)
BURN_TIME = 6.0        # s (AltUI)
BURN_TICK = 0.25       # s between two burn steps (damage, timer)
CORPSE_BURN = 4.0      # s a dead body burns on at most
SPREAD_RADIUS = 150.0  # cm
SPREAD_CHANCE = 0.30   # per second and neighbour (AltUI "Spread", 0 = off)
SPREAD_EVERY = 1.0     # s
BURN_BONE = "pelvis"   # where the flames sit on a body
BODY_FX_SCALE = 0.45   # the game's flame jet, pointed up, on a body
GROUND_DROP = 200.0    # cm searched straight down from the beam's end when the beam hits nothing

# Fire patches on the ground (stage 3)
PATCHES = True
PATCH_TIME = 8.0       # s (AltUI)
PATCH_RADIUS = 50.0    # cm: who stands within it catches fire (1 m across)
PATCH_MERGE = 80.0     # cm: no new patch within this distance of a burning one; that one gets its full time again
PATCH_MAX = 40
PATCH_TICK = 0.25      # s between two checks of all patches against all figures
PATCH_SMOKE_SCALE = 0.55
SCORCH_KEEP = 30.0     # s the burn mark stays after the fire went out
SCORCH_SIZE = 60.0     # cm, half size of the decal

# Light
LIGHT = True
WEAPON_LIGHT = True   # the game's lamp on the gun (Socket Flashlight): page toggle "Weapon light", on = the game's behaviour
LIGHT_COLOR = (1.0, 0.45, 0.12)
LIGHT_MUZZLE = (3000.0, 9000.0, 700.0)   # intensity min, max (flicker), attenuation radius (cm)
LIGHT_BODY = (1500.0, 4000.0, 400.0)
LIGHT_PATCH = (1200.0, 3500.0, 400.0)
FLICKER = 0.08         # s between two flicker steps

# Materials of the model (stage 4): slot -> (linear RGB, metallic, roughness, emissive strength). Rune and Eye glow; the
# weapon raises the runes' parameter Glow while it fires (GLOW_IDLE .. GLOW_FIRE).
PALETTE = {
    "Iron": ((.16, .16, .17), .9, .38, 0.0),
    "Bronze": ((.55, .33, .13), .95, .32, 0.0),
    "Leather": ((.10, .05, .025), 0.0, .72, 0.0),
    "Onyx": ((.012, .01, .01), .2, .6, 0.0),
    "Bone": ((.78, .70, .55), 0.0, .45, 0.0),
    "Gum": ((.16, .025, .02), 0.0, .35, 0.0),
    "Ember": ((1.0, .28, .04), 0.0, .5, 1.5),
    "Eye": ((1.0, .35, .05), 0.0, .4, 12.0),
    "Rune": ((1.0, .30, .05), .3, .4, 1.0),
}
GLOW_IDLE, GLOW_FIRE = 0.6, 14.0

# Approximate visible reach of one stock jet and maximum spacing (cm).
JET_REACH = 300.0
JET_STEP = 250.0
JET_COUNT = 6  # covers the 15 m slider maximum

# Gas tanks of the game (GasTank_Base): flame on one for GAS_TIME s at a stretch (beam or ground fire) -> it starts leaking
# like after a bullet hit (the game's steam jet, then its explosion 1-3 s later). Gaps of more than GAS_GAP s start the count anew.
GAS_TIME = 3.0
GAS_GAP = 0.4
FUEL_GIFT = 200        # units the page's fuel button puts into the backpack

# HUD weapon sprite (Get Weapon Icon): the size of the game's weapon sprites (icon_hk416 266 x 80), white silhouette
HUD_W, HUD_H, HUD_PAD = 266, 80, 2
