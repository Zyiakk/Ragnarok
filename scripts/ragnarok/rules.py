"""Python reference of Ragnarök's rules; the blueprints (assets/gen/gen_ragnarok.py) follow them step by step.
Vectors are (x, y, z) in cm."""
import math
from . import values as V


def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def length(a): return math.sqrt(dot(a, a))


def in_cone(muzzle, forward, target, rng=V.RANGE, half=V.HALF_ANGLE, r0=V.BEAM_R0):
    """forward is a unit vector. Along the beam 0 < along <= rng, and the distance from the axis at most
    r0 + along * tan(half)."""
    d = sub(target, muzzle)
    along = dot(d, forward)
    if along <= 0 or along > rng:
        return False
    off = math.sqrt(max(dot(d, d) - along * along, 0.0))
    return off <= r0 + along * math.tan(math.radians(half))


def can_burn(target, jodi, burn_jodi=False, burn_followers=False):
    """target: dict(kind="zombie"|"figure", health, is_jodi). Zombies always, Jodi and other figures by their switch."""
    if target["health"] <= 0:
        return False
    if target.get("is_jodi"):
        return burn_jodi
    if target["kind"] == "zombie":
        return True
    return burn_followers


def patch_action(spot, patches, merge=V.PATCH_MERGE, most=V.PATCH_MAX):
    """patches: list of burning patch spots, oldest first. Returns ("refresh", index) when one burns within merge,
    else ("new", index of the oldest to remove or None)."""
    for i, p in enumerate(patches):
        if length(sub(p, spot)) <= merge:
            return ("refresh", i)
    return ("new", 0 if len(patches) >= most else None)


def burn_steps(health, burn_time=V.BURN_TIME, dps=V.BURN_DPS, tick=V.BURN_TICK, factor=1.0):
    """Health after each burn tick until the fire goes out (alive: damage each tick; dead: no damage, at most
    CORPSE_BURN more). Returns (healths, seconds burnt)."""
    left, t, out, dead_left = burn_time, 0.0, [], None
    while True:
        if dead_left is None and health > 0:
            health -= dps * tick * factor
        if health <= 0 and dead_left is None:
            dead_left = min(left, V.CORPSE_BURN)
            left = dead_left
        left -= tick; t += tick; out.append(round(health, 4))
        if left <= 1e-9:
            return out, round(t, 4)
