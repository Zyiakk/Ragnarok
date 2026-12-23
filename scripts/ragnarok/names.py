"""Asset paths and row names of Ragnarök. Technical names without the umlaut: folder and pak Ragnarok, prefix RK_."""
MOD = "Ragnarok"
ROOT = "/Game/Mod/" + MOD
ROW_GUN = "RK_Ragnarok"           # ItemTable and WeaponTable row of the weapon
ROW_FUEL = "RK_Fuel"              # ItemTable row of the fuel (the weapon's ammo)

WEAPON = ROOT + "/Weapon_RK_Ragnarok"
ITEM = ROOT + "/Item_RK_Ragnarok"
FUEL_ITEM = ROOT + "/Item_RK_Fuel"
TANK = ROOT + "/RK_FuelTank"      # the fuel tank as the weapon's magazine (Gun_Mag_Comp)
MESH_GUN = ROOT + "/SM_RK_Ragnarok"
MESH_TANK = ROOT + "/SM_RK_Tank"
ICON_GUN = ROOT + "/T_RK_Icon"
ICON_FUEL = ROOT + "/T_RK_FuelIcon"
SCORCH_TEX = ROOT + "/T_RK_Scorch"
SCORCH_MAT = ROOT + "/M_RK_Scorch"   # deferred decal of a burnt-out fire patch
FIRE = ROOT + "/BP_RK_Fire"          # one per level: settings, the burn rule, Ignite, the fire patches
BURN = ROOT + "/RK_Burn"             # component on a burning figure
PATCH = ROOT + "/RK_FirePatch"       # a fire patch on the ground
SG = ROOT + "/SG_RK"                 # the page's settings, saved
ZOMBIE_BASE = "/Game/Project/Zombie/Zombie_Base"
FLASHLIGHT = "/Game/Project/Actors/Misc/Flashlight"   # the game's lamp class (Flashlight_C; WeaponLight_C on guns); kit stand-in

# The game's classes Ragnarök builds on (kit stand-ins, never packed)
GUN_BASE = "/Game/Project/Actors/Weapons/Weapon_Gun_Base"
HK416 = "/Game/Project/Actors/Weapons/Weapon_HK416"
ITEM_HK416 = "/Game/Project/Actors/Items/Weapon/Item_HK416"
ITEM_AMMO = "/Game/Project/Actors/Items/Item_ShotgunAmmo"
GUN_STRUCT = "/Game/Project/Classes/Struct/Gun_Struct"
CHARACTER_BASE = "/Game/Project/Classes/Character_Base"
PLAYER_BASE = "/Game/Project/Classes/Character_Player_Base"

# The game's effects and sounds, loaded by path at run time (never in the pak)
FX_FLAME = "/Game/Project/FX/Fire_Flamethrower.Fire_Flamethrower"
FX_SMOKE = "/Game/Project/FX/Fire_Smoke.Fire_Smoke"
SND_BURN = "/Game/Project/Sounds/Misc/BurningSteam.BurningSteam"


def obj(path):
    """/Game/X/Name -> /Game/X/Name.Name"""
    return path + "." + path.rsplit("/", 1)[1]


def cls(path):
    """/Game/X/Name -> /Game/X/Name.Name_C"""
    return obj(path) + "_C"

MESH_POOL = ROOT + "/SM_RK_Pool"
MAT_POOL = ROOT + "/M_RK_Pool"
GAS_TANK = "/Game/Project/Classes/InteractiveActor/GasTank_Base"           # the game's gas cylinders and propane tanks
INTERACTIVE = "/Game/Project/Classes/InteractiveActor/InteractiveActor_Base"
HUD_TEX = ROOT + "/T_RK_Hud"          # white silhouette (tools/hud_icon.py)
HUD_SPRITE = ROOT + "/SP_RK_Hud"      # PaperSprite of it: Get Weapon Icon (HUD bottom right, weapon wheel)
