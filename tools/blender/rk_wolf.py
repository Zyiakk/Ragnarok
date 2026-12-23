"""Fenrir, the wolf's head at Ragnarök's muzzle, as a forged iron sculpture (game axes, cm, snout along +Y, Z up).

One continuous surface for skull, stop, snout and nose (no parts set on top): each cross-section along the snout is a
superellipse whose width, height and centre follow smooth profiles; the nose pad, the nostrils, the eye sockets, the brow
ridges and the lips are shaped into that surface and only coloured by material. Fur is a relief on the surface (strands
flowing back from the snout), plus tufts on the cheeks and a ruff around the neck. The jaw hangs open (the flame comes out
of the mouth at the socket Muzzle): lower jaw, tongue, teeth, a dark throat with an ember glow.

Proportions follow a grey wolf seen from the front (reference photo owned by the user, looked at only, never used as a
texture): long tapering muzzle, a clear stop, broad cheeks with flaring fur, almond eyes slanted upwards, set forward."""
import math
from math import sin, cos, pi

HINGE = (49.8, 8.9)      # (y, z) of the jaw's hinge
OPEN = math.radians(17)  # how far the jaw hangs open


def smooth_profile(keys):
    """keys: [(y, value)]; returns f(y) by cubic Hermite (Catmull-Rom) through them, clamped at the ends."""
    ys = [k[0] for k in keys]; vs = [k[1] for k in keys]
    def f(y):
        if y <= ys[0]: return vs[0]
        if y >= ys[-1]: return vs[-1]
        i = max(j for j in range(len(ys) - 1) if ys[j] <= y)
        t = (y - ys[i]) / (ys[i + 1] - ys[i])
        p0 = vs[max(i - 1, 0)]; p1 = vs[i]; p2 = vs[i + 1]; p3 = vs[min(i + 2, len(vs) - 1)]
        return .5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)
    return f


def hash01(i, j):
    h = (i * 374761393 + j * 668265263) & 0xffffffff
    h = (h ^ (h >> 13)) * 1274126177 & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffff) / 65535.0


def vnoise(x, y):
    """Smooth value noise in [0, 1]."""
    i, j = math.floor(x), math.floor(y); fx, fy = x - i, y - j
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = hash01(i, j), hash01(i + 1, j); c, d = hash01(i, j + 1), hash01(i + 1, j + 1)
    return (a + (b - a) * sx) * (1 - sy) + (c + (d - c) * sx) * sy


def bump(p, c, r):
    """1 at the centre c, 0 from distance r on (smooth)."""
    d = math.dist(p, c) / r
    return 0.0 if d >= 1 else (1 - d * d) ** 2


# upper head: skull + upper jaw, y from the neck to the nose tip (13.5 cm; the stop at about 55%)
Y0, Y1 = 48.2, 61.75
ZC = smooth_profile([(48.2, 10.5), (49.5, 11.0), (51.0, 11.35), (52.8, 11.45), (54.4, 11.35), (55.6, 11.15), (57.5, 10.95),
                     (59.5, 10.85), (60.8, 10.85), (61.5, 10.85), (61.75, 10.8)])
WID = smooth_profile([(48.2, 3.2), (49.4, 3.8), (50.8, 4.05), (52.3, 3.9), (53.8, 3.3), (55.0, 2.55), (56.2, 2.0), (57.8, 1.7),
                      (59.4, 1.5), (60.6, 1.4), (61.3, 1.2), (61.6, .75), (61.75, .05)])
TOP = smooth_profile([(48.2, 3.4), (49.4, 4.2), (50.8, 4.45), (52.4, 4.35), (53.8, 3.95), (54.8, 3.05), (55.6, 2.35), (57.0, 1.9),
                      (59.0, 1.7), (60.6, 1.6), (61.3, 1.45), (61.6, 1.0), (61.75, .05)])
BOT = smooth_profile([(48.2, 2.6), (49.6, 2.5), (51.0, 2.3), (53.0, 2.0), (55.0, 1.5), (57.0, 1.15), (59.0, 1.0), (60.8, .95),
                      (61.4, .75), (61.75, .05)])


def upper_point(y, v):
    """Surface point at y, angle v (0 = +x side, pi/2 = top), before relief."""
    c, s = cos(v), sin(v)
    p = (.68 if y < 55 else .88) if s > 0 else .62  # flat forehead, a rounder snout, flatter palate below
    x = WID(y) * math.copysign(abs(c) ** p, c)
    z = ZC(y) + (TOP(y) if s > 0 else BOT(y)) * math.copysign(abs(s) ** p, s)
    return x, y, z


EYE_Y, EYE_V = 54.3, .38      # the eye: y and the angle around the head; there the surface faces out and forward
EYE = upper_point(EYE_Y, EYE_V)
BROW = (EYE[0] - .25, EYE[1] - .35, EYE[2] + .95)
NOSTRIL = (.72, 61.35, 10.9)   # comma-shaped slits at the sides of the nose pad


def upper_relief(x, y, z, v):
    """Outward displacement (cm) at a point of the upper head: brow ridges, eye sockets, cheek bones, nostrils, a groove
    down the middle of the nose, fur strands that flow back from the snout and are absent on the nose and the lips."""
    ax = abs(x); p = (ax, y, z)
    d = 0.0
    d += .45 * bump(p, BROW, 1.5)                                  # brow ridge
    d -= .55 * bump(p, EYE, 1.15)                                   # eye socket
    d += .35 * bump(p, (3.9, 51.2, 10.6), 1.8)                      # cheek bone
    d += .25 * bump(p, (1.3, 59.6, 10.3), 1.4)                      # whisker pad
    d -= .32 * bump(p, NOSTRIL, .34) + .2 * bump(p, (NOSTRIL[0] + .28, NOSTRIL[1] - .25, NOSTRIL[2] - .18), .26)   # nostril slit
    d += .22 * bump(p, (.45, 61.2, 11.5), .75)                          # the nose pad's upper lobes
    d -= .08 * math.exp(-(ax / .12) ** 2) * (1 if y > 60.6 and z < 11.4 else 0)   # cleft down the nose pad
    d -= .12 * bump((ax, y, z), (0, 61.2, 10.4), .5) * (1 if ax < .15 else .4)   # philtrum
    d -= .10 * math.exp(-(ax / .18) ** 2) * (1 if 53.6 < y < 61.0 and sin(v) > 0 else 0)   # bridge groove
    # fur: strands running back along the head in overlapping clumps (shingles: each clump rises towards its back edge),
    # none on the nose pad and the lips, short on the snout
    fur = 1.0
    if y > 60.0: fur *= max(0.0, (60.9 - y) / .9)
    if sin(v) < -.55: fur *= max(0.0, (sin(v) + .85) / .3)
    fur *= .3 + .7 * min(1.0, max(0.0, (58.5 - y) / 4.5))
    if bump(p, EYE, 1.0) > 0: fur *= 1 - bump(p, EYE, 1.0)
    if fur > 0:
        a = v * 23 + y * .07 + 1.6 * vnoise(y * .45, v * 2.2)
        ridge = (1 - abs(math.fmod(a, 1.0) * 2 - 1)) ** 2.4
        b = v * 47 + 2.5 * vnoise(y * .9 + 3, v * 5)
        fine = (1 - abs(math.fmod(b, 1.0) * 2 - 1)) ** 2
        col = math.floor(a)                                                  # each strand column steps at its own phase
        c = math.fmod(-y * .62 + hash01(col, 7) * 1.0 + .6 * vnoise(v * 9, y * .3) + 50, 1.0)   # 0 at a clump's tip, 1 at its root
        step = c ** 1.5
        long = min(1.0, max(0.0, (57.0 - y) / 3.0))                          # clumps only on skull and cheeks
        d += fur * (.10 * step * long + .10 * ridge * (.5 + .5 * step) + .035 * fine)
    return d


def normal_of(f, y, v, e=1e-3):
    import numpy as np
    p = np.array(f(y, v)); py = np.array(f(y + e, v)) - p; pv = np.array(f(y, v + e)) - p
    n = np.cross(py, pv); l = np.linalg.norm(n)     # outward (checked: at the side of the head it points to +x)
    return n / l if l > 0 else n


def jaw_rot(y, z):
    """A point of the closed lower jaw rotated open about the hinge."""
    hy, hz = HINGE; dy, dz = y - hy, z - hz
    c, s = cos(-OPEN), sin(-OPEN)
    return hy + dy * c - dz * s, hz + dy * s + dz * c


JY0, JY1 = 49.8, 60.6
JZC = smooth_profile([(49.8, 8.3), (51.0, 8.4), (54.0, 8.6), (57.0, 8.8), (59.5, 8.9), (60.6, 8.9)])
JW = smooth_profile([(49.8, 2.6), (50.8, 2.75), (53.0, 2.55), (55.5, 1.95), (57.8, 1.55), (59.5, 1.3), (60.3, .85), (60.6, .05)])
JT = smooth_profile([(49.8, 1.0), (52.0, 1.0), (56.0, .85), (59.5, .75), (60.3, .55), (60.6, .05)])
JB = smooth_profile([(49.8, 2.2), (50.8, 2.3), (53.0, 2.0), (56.0, 1.6), (58.5, 1.45), (60.0, 1.2), (60.6, .05)])


def lower_closed(y, v):
    c, s = cos(v), sin(v)
    p = .7 if s > 0 else .85
    x = JW(y) * math.copysign(abs(c) ** p, c)
    z = JZC(y) + (JT(y) if s > 0 else JB(y)) * math.copysign(abs(s) ** p, s)
    return x, y, z


def lower_point(y, v):
    x, yy, z = lower_closed(y, v)
    ry, rz = jaw_rot(yy, z)
    return x, ry, rz


def build(m, Vector):
    """Adds the wolf to the Mesh m (tools/blender/ragnarok.py)."""
    import numpy as np
    NR, NV = 110, 112
    # -- upper head
    rings = []; mats = []
    for i in range(NR + 1):
        t = i / NR
        y = Y0 + (Y1 - Y0) * (1 - (1 - t) ** 1.6)          # denser towards the nose
        ring = []; mring = []
        for j in range(NV):
            v = 2 * pi * j / NV
            p = np.array(upper_point(y, v))
            n = normal_of(upper_point, y, v)
            d = upper_relief(p[0], y, p[2], v)
            ring.append(tuple(p + n * d))
            nose = math.dist((p[0] * 1.0, p[1], p[2]), (0.0, 61.05, 11.05)) < 1.32 and p[2] > 10.25
            lip = sin(v) < -.7 and y > 52.5
            mring.append("Onyx" if nose or lip else "Iron")
        rings.append(ring); mats.append(mring)
    m.grid(rings, mats, close_end=True)
    # -- lower jaw: lips dark, gums on top dark red
    rings = []; mats = []
    for i in range(70 + 1):
        t = i / 70
        y = JY0 + (JY1 - JY0) * (1 - (1 - t) ** 1.4)
        ring = []; mring = []
        for j in range(72):
            v = 2 * pi * j / 72
            p = np.array(lower_point(y, v)); n = normal_of(lower_point, y, v)
            fur = 0.0 if sin(v) > -.2 else .09 * (1 - abs(math.fmod(v * 14 + y * .5 + 2 * vnoise(y * .7, v * 3), 1.0) * 2 - 1)) ** 1.6
            ring.append(tuple(p + n * fur))
            mring.append("Gum" if sin(v) > .55 else ("Onyx" if sin(v) > .2 else "Iron"))
        rings.append(ring); mats.append(mring)
    m.grid(rings, mats, close_end=True, close_start=True)
    # -- tongue, resting in the lower jaw
    trings = []
    for i in range(24 + 1):
        t = i / 24; y = 50.5 + 8.6 * t
        w = 1.25 * math.sin(pi * (.15 + .85 * t)) ** .5 * (1 - .25 * t); h = .38 * (1 - .4 * t)
        ring = []
        for j in range(20):
            v = 2 * pi * j / 20
            x = w * cos(v); zz = JZC(y) + JT(y) - .15 + h * sin(v) - .12 * (1 - (x / max(w, .01)) ** 2) * (sin(v) > 0)
            ry, rz = jaw_rot(y, zz)
            ring.append((x, ry, rz))
        trings.append(ring)
    m.loft(trings, "Gum")
    # -- throat: dark cavity behind the teeth, an ember glow deep inside
    m.tube_y([(49.8, 0, 9.6, 1.9, 1.5), (52.0, 0, 9.3, 1.7, 1.5), (54.5, 0, 9.0, 1.4, 1.35)], "Onyx", 1.0, 16, cap=False, inward=True)
    m.tube_y([(50.0, 0, 9.55, 1.15, .95), (50.6, 0, 9.55, 1.15, .95)], "Ember", 1.0, 14)
    teeth(m, Vector)
    eyes(m, Vector)
    ears(m, Vector)
    fur_tufts(m, Vector)


def fang(m, Vector, root, tip, r, bend, n=7):
    """A curved tapering tooth from root to tip, bent by `bend` (a vector added at mid height)."""
    a, b = Vector(root), Vector(tip)
    pts = [a + (b - a) * t + Vector(bend) * sin(pi * t) for t in (0, .25, .5, .75, 1)]
    m.tube(pts, [r, r * .93, r * .78, r * .5, .02], "Bone", n, soft=True)


def teeth(m, Vector):
    up = lambda y: ZC(y) - BOT(y) * .92          # gum line of the upper jaw
    for s in (-1, 1):
        # upper canine, incisors, premolars, carnassial
        y = 59.25; x = s * 1.25
        fang(m, Vector, (x, y, up(y) + .1), (x * .92, y + .15, up(y) - 2.15), .33, (0, -.25, 0))
        for k in range(3):
            y = 60.75 - k * .02; x = s * (.22 + k * .34)
            fang(m, Vector, (x, y - k * .28, up(y) + .05), (x, y - k * .28 + .05, up(y) - .55), .13, (0, .02, 0), 5)
        for y, l in ((57.9, .55), (56.9, .5), (55.7, .62), (54.4, .9)):
            x = s * WID(y) * .78
            fang(m, Vector, (x, y, up(y) + .05), (x * .97, y + .1, up(y) - l), .2 + l * .08, (0, 0, 0), 5)
        # lower canine, incisors, premolars (closed-jaw coordinates, then rotated open)
        lo = lambda y: JZC(y) + JT(y) * .85
        def L(x, y, z):
            ry, rz = jaw_rot(y, z); return (x, ry, rz)
        y = 58.75; x = s * .98
        a, b = L(x, y, lo(y) - .1), L(x * .95, y - .2, lo(y) + 1.75)
        fang(m, Vector, a, b, .29, (0, .2, 0))
        for k in range(3):
            y = 60.15 - k * .25; x = s * (.2 + k * .3)
            fang(m, Vector, L(x, y, lo(y)), L(x, y + .05, lo(y) + .45), .12, (0, 0, 0), 5)
        for y, l in ((57.2, .45), (56.0, .55), (54.6, .7)):
            x = s * JW(y) * .72
            fang(m, Vector, L(x, y, lo(y)), L(x * .97, y, lo(y) + l), .19, (0, 0, 0), 5)


def eyes(m, Vector):
    """Almond amber eyes in the sockets, on the surface, slanted up towards the ears, looking forward and a little out; a dark
    lid rim around each."""
    import numpy as np
    for s in (-1, 1):
        p = Vector(upper_point(EYE_Y, EYE_V)); n = Vector(tuple(normal_of(upper_point, EYE_Y, EYE_V)))
        p.x *= s; n.x *= s
        c = p - n * .38                                              # in the socket (it is about .55 deep)
        fwd = (n * .85 + Vector((0, 1, 0)) * .25).normalized()       # where the eye looks: out of the socket, a bit forward
        side = Vector((s, -.55, -.1)).cross(Vector((0, 0, 1))).cross(fwd).normalized()   # across the eye
        if side.x * s < 0: side = -side
        up = fwd.cross(side).normalized()
        if up.z < 0: up = -up
        slant = .3
        rings = []
        for i in range(9):
            a = -1.0 + 2.0 * i / 8
            k = math.sqrt(max(0.0, 1 - a * a))
            ring = []
            for j in range(26):
                t = 2 * pi * j / 26
                ex = cos(t) * .78; ez = sin(t) * .4 * (1 - .4 * abs(cos(t)) ** 3) + slant * cos(t) * .78 * .5
                ring.append(c + side * ex * k + up * ez * k + fwd * a * .32)
            rings.append(ring)
        m.loft(rings, "Eye")
        lid = [c + fwd * .2 + side * cos(t) * .86 + up * (sin(t) * .5 + slant * cos(t) * .86 * .5) for t in [2 * pi * j / 28 for j in range(29)]]
        m.tube(lid, .12, "Onyx", 6)
        m.tube([c + fwd * .2 + side * .86 + up * .43, c + fwd * .0 + side * 1.4 + up * .3 - fwd * .3], [.1, .02], "Onyx", 5)   # tear line out


def ears(m, Vector):
    """Upright triangular ears, tilted back and a little out, the hollow facing forward: a shell of some thickness, dark
    leather inside, fur at the rim."""
    for s in (-1, 1):
        base = Vector((s * 2.35, 50.6, ZC(50.6) + TOP(50.6) * .8))
        up = Vector((s * .3, -.32, 1.0)).normalized()             # towards the tip
        across = Vector((1, -1.1 * s, 0)); across = across - up * up.dot(across); across.normalize()   # turned out: the shell shows from the side
        fwd = up.cross(across).normalized()
        if fwd.y < 0: fwd = -fwd                                    # the hollow faces forward
        H = 4.4
        rings, mats = [], []
        for i in range(19):
            t = i / 18
            w = 1.8 * (1 - t) ** .9 + .02; th = .85 * (1 - t) + .07; cup = 1.0 * (1 - t) ** 1.1
            ctr = base + up * H * t - fwd * .5 * sin(pi * t) * .6
            ring, mr = [], []
            for j in range(24):
                v = 2 * pi * j / 24; cx, cy = cos(v), sin(v)
                hollow = cup * (1 - cx * cx) if cy > 0 else 0.0
                ring.append(ctr + across * w * cx + fwd * (th * cy - hollow))
                mr.append("Leather" if cy > .25 and abs(cx) < .82 and t < .88 else "Iron")
            rings.append(ring); mats.append(mr)
        m.grid(rings, mats, close_end=True, close_start=True)
        for k in range(7):                                          # fur tufts on the inner rim and at the base
            t = .08 + k * .12
            side = (-1 if k % 2 else 1)
            q = base + up * H * t + across * 1.55 * (1 - t) * side + fwd * .2
            clump(m, Vector, q, (fwd * .8 + across * side * .3 - up * .2).normalized(), fwd, .9 + .4 * (1 - t), .35)


def clump(m, Vector, base, direction, normal, length, width, curl=.35, mat="Iron"):
    """A clump of fur: a flat, lens-shaped strand from base along direction, tapering to a point and curling away from
    normal at its end; its section is wide across and thin along normal, with a groove down the middle."""
    d = Vector(direction).normalized(); nrm = (Vector(normal) - d * d.dot(Vector(normal))).normalized()
    across = d.cross(nrm).normalized()
    rings = []
    for i in range(9):
        t = i / 8
        c = Vector(base) + d * length * t + nrm * curl * length * t * t * .35
        w = width * (1 - t) ** 1.15 * (.7 + .3 * sin(pi * min(1, t * 2.2))) + .012
        th = width * .32 * (1 - t) ** 1.2 + .01
        ring = []
        for j in range(12):
            v = 2 * pi * j / 12; cx, cy = cos(v), sin(v)
            groove = .35 * th * (1 - abs(cx)) ** 2 if cy > 0 else 0
            ring.append(c + across * w * cx + nrm * (th * cy - groove))
        rings.append(ring)
    m.loft(rings, mat, cap=True, soft=True)


def fur_tufts(m, Vector):
    """Cheek fur flaring back and down below the eyes, a mane of clumps around the neck lying back over the collar, more
    clumps over the back of the skull between the ears."""
    import random
    rnd = random.Random(11)
    for s in (-1, 1):
        for k in range(18):                       # cheeks: three layers, from under the eye back and down, flaring out
            layer = k % 3; row = k // 3
            y0 = 52.8 - row * .55 - layer * .25
            z0 = ZC(y0) - .3 - 1.0 * layer + .55 * row * .2 + rnd.uniform(-.25, .25)
            x0 = s * (WID(y0) * .96)
            dirn = Vector((s * (.45 + .2 * layer), -1.0, -.25 - .3 * layer + rnd.uniform(-.1, .1)))
            clump(m, Vector, (x0, y0, z0), dirn, (s, .2, .1), 2.4 + .6 * layer + rnd.uniform(-.2, .4), .75 + .1 * layer)
    for ring in range(3):                         # mane: three rings of clumps around the neck
        n = 20 + 2 * ring
        for k in range(n):
            a = 2 * pi * (k + .5 * (ring % 2)) / n
            r0 = 3.3 + .55 * ring
            base = Vector((r0 * cos(a), 48.9 - .7 * ring, 10.2 + r0 * 1.05 * sin(a)))
            radial = Vector((cos(a), 0, sin(a)))
            dirn = (Vector((0, -1, 0)) + radial * (.12 + .1 * ring) + Vector((-sin(a), 0, cos(a))) * rnd.uniform(-.12, .12)).normalized()
            clump(m, Vector, base, dirn, radial, 2.3 + .6 * ring + rnd.uniform(-.3, .4), 1.25 + .2 * ring, curl=.9)
    for k in range(10):                           # over the back of the skull, between and behind the ears
        y0 = 51.6 - k * .35; x0 = (k % 3 - 1) * 1.1 + rnd.uniform(-.2, .2)
        base = Vector((x0, y0, ZC(y0) + TOP(y0) * .92))
        clump(m, Vector, base, (x0 * .15, -1.0, .15), (x0 * .2, 0, 1), 2.0 + rnd.uniform(0, .6), .8)
