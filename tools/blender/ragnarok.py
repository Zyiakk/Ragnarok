"""Ragnarök: the weapon (SM_RK_Ragnarok) and its fuel cask (SM_RK_Tank), built from lofted sections, and the renders (icons,
preview). Authored in the game's axes (cm, muzzle along Unreal +Y, Z up, sockets as values.SOCKETS); Blender gets
(x, -y, z) / 100, which the FBX import turns back into Unreal (x, y, z). The cask is its own mesh with its origin at the
socket Mag: the weapon's magazine (the reload swaps it) and the fuel pickup.

Look (spec section 4): dark forged iron, bronze fittings and rivets, leather wraps on the grips, runes on the receiver that
glow, a wolf's head (Fenrir) at the muzzle with an open jaw the flame comes out of, ember eyes."""
import math, os, sys
from math import sin, cos, pi
import bpy
from mathutils import Vector, Quaternion

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, ROOT + "/scripts")
sys.path.append(os.path.dirname(os.path.abspath(__file__)))   # rk_wolf.py (appended: the package ragnarok must win over this file)
from ragnarok import values as V
OUT = ROOT + "/build"
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene

PALETTE = V.PALETTE   # material slots; the importer uses the same table
MATS = list(PALETTE)


class Mesh:
    def __init__(self):
        self.verts, self.faces, self.mats, self.smooth = [], [], [], []

    def face(self, ids, mat, soft=True):
        self.faces.append(ids); self.mats.append(MATS.index(mat)); self.smooth.append(soft)

    def loft(self, rings, mat, cap=True, soft=True, inward=False):
        """rings: lists of game-space points with equal length; quads between consecutive rings, caps at both ends."""
        mats = [[mat] * len(rings[0])] * len(rings)
        self.grid(rings, mats, cap, cap, soft, inward=inward, smooth_end=False)

    def tube_y(self, rows, mat, shape=1.0, n=20, cap=True, soft=True, inward=False):
        """A body along Y: rows (y, x0, z0, half width, half height); shape < 1 squares the section (superellipse)."""
        pw = lambda v: math.copysign(abs(v) ** shape, v)
        self.loft([[(x0 + w * pw(cos(2 * pi * i / n)), y, z0 + h * pw(sin(2 * pi * i / n))) for i in range(n)]
                   for y, x0, z0, w, h in rows], mat, cap, soft, inward)

    def tube(self, points, r, mat, n=8, soft=True):
        """A round tube along a polyline (game cm), radius r (one value or one per point)."""
        pts = [Vector(p) for p in points]; rings = []
        up = Vector((0, 0, 1))
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            ref = up if abs(t.dot(up)) < .97 else Vector((1, 0, 0))
            v = t.cross(ref).normalized(); u = v.cross(t)
            rr = r[i] if isinstance(r, (list, tuple)) else r
            rings.append([p + rr * (cos(2 * pi * j / n) * u + sin(2 * pi * j / n) * v) for j in range(n)])
        self.loft(rings, mat, True, soft)

    def grid(self, rings, mats, close_end=False, close_start=False, soft=True, inward=False, smooth_end=True):
        """Rings of equal length, closed around; mats[i][j] the material at each point (a quad takes its first corner's).
        close_*: an n-gon over the first / last ring."""
        # Each sweep can be mirrored or run backwards. Compare oriented ring
        # areas with travel before the game-to-Blender reflection in object().
        import numpy as np
        points = np.asarray(rings, dtype=float)
        centers = points.mean(axis=1)
        radial = points - centers[:, None]
        area = np.cross(radial, np.roll(radial, -1, axis=1)).sum(axis=1)
        orientation = ((area[:-1] + area[1:]) * np.diff(centers, axis=0)).sum()
        flip = (orientation < 0) != inward
        def emit(ids, mat, smooth):
            self.face(ids[::-1] if flip else ids, mat, smooth)

        n = len(rings[0]); off = len(self.verts)
        for ring in rings: self.verts.extend(tuple(p) for p in ring)
        for i in range(1, len(rings)):
            for j in range(n):
                a = off + (i - 1) * n + j; b = off + (i - 1) * n + (j + 1) % n
                emit((a, b, b + n, a + n), mats[i - 1][j], soft)
        if close_start: emit(list(reversed(range(off, off + n))), mats[0][0], False)
        if close_end: emit(list(range(len(self.verts) - n, len(self.verts))), mats[-1][0], smooth_end)

    def pearl(self, c, r, mat, n=10):
        x, y, z = c
        self.loft([[(x + r * cos(a) * cos(2 * pi * i / n), y + r * sin(a), z + r * cos(a) * sin(2 * pi * i / n)) for i in range(n)]
                   for a in [-1.45, -1.0, -.5, 0, .5, 1.0, 1.45]], mat)

    def cone(self, base, tip, r, mat, n=6):
        b, t = Vector(base), Vector(tip)
        self.tube([b, b + (t - b) * .5, t], [r, r * .55, .02], mat, n, soft=False)

    def object(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x / 100, -y / 100, z / 100) for x, y, z in self.verts], [], [tuple(reversed(f)) for f in self.faces])
        me.update()
        for m in MATS:
            mat = bpy.data.materials.get(m) or bpy.data.materials.new(m)
            rgb, metal, rough, glow = PALETTE[m]
            mat.diffuse_color = (*[min(1.0, c * (1 + glow * .15)) for c in rgb], 1); mat.metallic = metal; mat.roughness = rough
            me.materials.append(mat)
        for poly, mi, soft in zip(me.polygons, self.mats, self.smooth):
            poly.material_index = mi; poly.use_smooth = soft
        me.validate()
        ob = bpy.data.objects.new(name, me); SC.collection.objects.link(ob)
        return ob


BORE_Z = V.SOCKETS["Muzzle"][0][2]   # the barrel's axis height (HK416: 9.43)


def gun():
    m = Mesh()
    # stock: a forged iron frame with leather cheek pads and a bronze butt plate
    m.tube_y([(-29.0, 0, 3.6, 1.9, 5.2), (-27.0, 0, 3.7, 2.1, 5.3), (-20.0, 0, 5.2, 1.9, 4.2), (-14.0, 0, 6.8, 1.7, 3.0),
              (-11.0, 0, 7.4, 1.8, 2.8)], "Iron", .55)
    m.tube_y([(-29.6, 0, 3.6, 2.15, 5.5), (-29.0, 0, 3.6, 2.2, 5.55)], "Bronze", .5)
    for s in (-1, 1):
        m.tube_y([(-25.5, s * 2.0, 6.6, .35, 1.9), (-17.5, s * 2.0, 7.4, .35, 1.6)], "Leather", .7)
        for k in range(16):                                   # stitching round the pad
            t = 2 * pi * k / 16; y = -21.5 + 3.75 * cos(t); z = 7.0 + 1.55 * sin(t)
            m.tube([(s * 2.36, y - .18 * sin(t), z + .18 * cos(t)), (s * 2.36, y + .18 * sin(t), z - .18 * cos(t))], .05, "Bone", 4, soft=False)
        for y in (-27.5, -23.0, -18.5):
            m.pearl((s * 2.05, y, 3.0 + (y + 27.5) * .22), .32, "Bronze", 8)
        # bronze interlace along the stock's lower edge
        for ph in (0, pi):
            pts = [(s * 1.95, y, 1.0 + (y + 29) * .28 + .35 * sin(y * 1.6 + ph)) for y in [-28.5 + .25 * i for i in range(57)]]
            m.tube(pts, .12, "Bronze", 5)
    # pistol grip, leather wrapped, with a bronze cap
    grip = [(0, -5.0, 3.0), (0, -6.2, 0.0), (0, -7.6, -3.5), (0, -8.6, -6.8)]
    m.tube(grip, [1.55, 1.5, 1.45, 1.5], "Leather", 10)
    for i in range(6):
        p = Vector(grip[1]).lerp(Vector(grip[3]), .1 + i * .15)
        m.tube([p + Vector((0, .12, .3)), p - Vector((0, .12, .3))], 1.66, "Leather", 10, soft=False)
    m.tube_y([(-9.1, 0, -7.2, 1.6, .9), (-8.3, 0, -7.6, 1.5, .6)], "Bronze", .6)
    # trigger guard and trigger
    m.tube([(0, -3.6, 2.2), (0, -3.0, -.6), (0, -1.0, -1.4), (0, 1.2, -.4), (0, 1.6, 2.0)], .32, "Bronze", 6)
    m.tube([(0, -.6, 2.0), (0, -1.0, .6), (0, -1.6, -.1)], [.28, .25, .2], "Iron", 6)
    # receiver: a forged box with bronze edges, rivets and the rune plates
    m.tube_y([(-12.0, 0, 7.2, 2.4, 3.4), (-11.0, 0, 7.2, 2.9, 4.6), (-3.0, 0, 7.3, 3.0, 5.0), (6.0, 0, 7.6, 3.0, 4.8),
              (8.5, 0, 8.2, 2.7, 4.0)], "Iron", .35)
    for y in (-11.2, 7.6):
        m.tube_y([(y - .3, 0, 7.4, 3.12, 5.05), (y + .3, 0, 7.4, 3.12, 5.05)], "Bronze", .35)
    for s in (-1, 1):
        m.tube_y([(-8.6, s * 3.0, 7.0, .1, 2.6), (4.8, s * 3.0, 7.0, .1, 2.6)], "Onyx", .3)
        for y in (-8.0, 4.4):
            for z in (4.6, 10.2): m.pearl((s * 3.15, y, z), .32, "Bronze", 8)
    for s in (-1, 1):                                        # rivet rows along the receiver's top and bottom edges
        for k in range(9):
            y = -10.0 + k * 2.2
            m.pearl((s * 2.55, y, 11.9), .2, "Bronze", 6); m.pearl((s * 2.6, y, 2.9), .2, "Bronze", 6)
    # top rail with a bronze wolf-tooth ridge
    m.tube_y([(-10.0, 0, 12.5, .9, .5), (8.0, 0, 12.6, .9, .5)], "Iron", .5)
    for i in range(7):
        y = -8.5 + i * 2.4
        m.cone((0, y, 12.9), (0, y + .9, 14.2), .45, "Bronze")
    # barrel with heat fins and bronze bands; the pilot tube underneath
    m.tube_y([(8.0, 0, BORE_Z, 2.0, 2.0), (12.0, 0, BORE_Z, 2.1, 2.1), (47.0, 0, BORE_Z, 1.8, 1.8), (50.0, 0, BORE_Z, 2.0, 2.0)], "Iron", 1.0, 18)
    for i in range(9):
        y = 30.0 + i * 1.8
        m.tube_y([(y, 0, BORE_Z, 2.55, 2.55), (y + .55, 0, BORE_Z, 2.55, 2.55)], "Iron", 1.0, 18)
    for y in (13.0, 27.0):
        m.tube_y([(y - .3, 0, BORE_Z, 2.3, 2.3), (y, 0, BORE_Z, 2.5, 2.5), (y + 1.6, 0, BORE_Z, 2.5, 2.5), (y + 1.9, 0, BORE_Z, 2.3, 2.3)], "Bronze", 1.0, 24)
        knot(m, y + .8, BORE_Z, 2.58, .5, 7, "Iron")
    m.tube([(0, 21.0, 6.3), (0, 30.0, 6.6), (0, 46.0, 7.1), (0, 49.0, 7.9)], .55, "Bronze", 8)
    # fore grip at the socket Grip: leather wrapped, bending down from the barrel
    gy, gz = V.SOCKETS["Grip"][0][1], V.SOCKETS["Grip"][0][2]
    fg = [(0, gy - 1.0, BORE_Z - 1.5), (0, gy, gz - 1.0), (0, gy + .8, gz - 5.5), (0, gy + 1.4, gz - 8.0)]
    m.tube(fg, [1.3, 1.35, 1.3, 1.25], "Leather", 10)
    for i in range(4):
        p = Vector(fg[1]).lerp(Vector(fg[3]), .1 + .27 * i)
        m.tube([p + Vector((0, .05, .25)), p - Vector((0, .05, .25))], 1.47, "Leather", 10, soft=False)
    m.tube_y([(gy + 1.0, 0, gz - 8.6, 1.4, .5), (gy + 2.0, 0, gz - 8.8, 1.3, .4)], "Bronze", .6)
    runes(m)
    wolf(m)
    return m


# Elder Futhark letters of RAGNAROK, drawn as strokes in a 0.8 x 2 box (our own line drawing of the old alphabet)
FUTHARK = {
    "R": [[(0, 0), (0, 2), (.8, 1.6), (0, 1.1), (.8, 0)]],
    "A": [[(0, 0), (0, 2)], [(0, 1.8), (.7, 1.3)], [(0, 1.3), (.7, .8)]],
    "G": [[(0, 0), (.8, 2)], [(.8, 0), (0, 2)]],
    "N": [[(.4, 0), (.4, 2)], [(0, 1.3), (.8, .8)]],
    "O": [[(0, 0), (.8, 1.2), (.4, 2), (0, 1.2), (.8, 0)]],
    "K": [[(.8, 2), (0, 1), (.8, 0)]],
}


def runes(m):
    """RAGNAROK in runes on the dark plates of both sides of the receiver, read from the stock towards the muzzle on each side,
    as thin raised strokes in the glowing material."""
    for s in (-1, 1):
        for i, ch in enumerate("RAGNAROK"):
            y0 = -8.0 + i * 1.6
            for stroke in FUTHARK[ch]:
                m.tube([(s * 3.14, y0 + u, 5.2 + v * 1.8) for u, v in stroke], .11, "Rune", 5, soft=False)


def wolf(m):
    """Fenrir at the muzzle (tools/blender/rk_wolf.py), behind him a bronze collar with knotwork and rivets on the barrel."""
    import rk_wolf
    rk_wolf.build(m, Vector)
    z = BORE_Z
    m.tube_y([(45.6, 0, z, 2.6, 2.6), (45.9, 0, z, 2.85, 2.85), (47.4, 0, z, 2.85, 2.85), (47.7, 0, z, 2.6, 2.6)], "Bronze", 1.0, 28)
    knot(m, 46.65, z, 2.95, .55, 9)
    for k in range(10):
        a = 2 * pi * k / 10
        m.pearl((3.0 * cos(a), 46.0, z + 3.0 * sin(a)), .22, "Iron", 8)
        m.pearl((3.0 * cos(a + .31), 47.3, z + 3.0 * sin(a + .31)), .22, "Iron", 8)


def knot(m, y, z, r, amp, waves, mat="Bronze"):
    """Two interlaced strands running around a band (a simple knotwork): sine waves in y, half a wave apart."""
    for ph in (0, pi):
        pts = []
        for k in range(97):
            a = 2 * pi * k / 96
            rr = r + .06 * cos(waves * a + ph)                     # over and under
            pts.append((rr * cos(a), y + amp * sin(waves * a + ph), z + rr * sin(a)))
        m.tube(pts, .13, mat, 5)


def tank():
    """The fuel cask, its origin at the socket Mag: a bulging bronze-hooped cask along Y, iron ends, a filler cap, the rune of
    fire (Kenaz) on both sides."""
    m = Mesh()
    rows = []
    for i in range(13):
        t = i / 12; r = 3.9 + 1.0 * sin(pi * t)
        rows.append((-7.0 + 14.0 * t, 0, -3.6, r, r))
    m.tube_y(rows, "Leather", 1.0, 22)
    for y in (-6.4, -2.2, 2.2, 6.4):
        r = 3.9 + 1.0 * sin(pi * (y + 7) / 14) + .18
        m.tube_y([(y - .45, 0, -3.6, r, r), (y + .45, 0, -3.6, r, r)], "Bronze", 1.0, 22)
    for y, d in ((-7.0, -1), (7.0, 1)):
        m.tube_y([(y, 0, -3.6, 3.95, 3.95), (y + d * .4, 0, -3.6, 3.3, 3.3)], "Iron", 1.0, 22)
    m.tube([(0, 0, 1.1), (0, 0, 2.0)], .9, "Iron", 10)
    wheel = [(1.25 * cos(2 * pi * k / 24), 1.25 * sin(2 * pi * k / 24), 2.25) for k in range(25)]
    m.tube(wheel, .16, "Bronze", 6)
    for k in range(4):
        a = pi / 4 + k * pi / 2
        m.tube([(0, 0, 2.25), (1.2 * cos(a), 1.2 * sin(a), 2.25)], .1, "Bronze", 5)
    m.pearl((0, 0, 2.3), .3, "Bronze", 8)
    # the hose from the cask's front to the barrel (it goes with the cask when the tank is changed)
    m.tube([(0, 7.2, -3.2), (0, 8.6, -2.6), (0, 9.6, -.6), (0, 10.4, 2.0), (0, 11.0, 4.6)], .55, "Leather", 10)
    for t in (.25, .5, .75):
        m.tube_y([(7.4 + 3.6 * t - .15, 0, -3.0 + 7.4 * t, .7, .7), (7.4 + 3.6 * t + .15, 0, -3.0 + 7.4 * t, .7, .7)], "Bronze", 1.0, 10)
    for s in (-1, 1):
        m.tube([(s * 4.95, 1.2, -1.6), (s * 5.0, -.9, -3.6), (s * 4.95, 1.2, -5.6)], .16, "Rune", 5, soft=False)
    return m


def export(ob, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, bake_space_transform=True, bake_anim=False,
                             mesh_smooth_type="FACE", add_leaf_bones=False)


G = gun().object("SM_RK_Ragnarok")
T = tank().object("SM_RK_Tank")
export(G, OUT + "/SM_RK_Ragnarok.fbx")
export(T, OUT + "/SM_RK_Tank.fbx")
ys = [-v.co.y * 100 for v in G.data.vertices]
print("RAGNAROK y %.1f .. %.1f" % (min(ys), max(ys)), len(G.data.vertices), "vertices", len(G.data.polygons), "faces")

# renders: the weapon with its cask in place (icon, preview, the wolf close up, the runes), the cask alone
mx, my, mz = V.SOCKETS["Mag"][0]
T2 = T.copy(); T2.data = T.data; SC.collection.objects.link(T2)
T2.location = Vector((mx / 100, -my / 100, mz / 100))
SC.render.engine = "BLENDER_WORKBENCH"
SC.display.shading.light = "STUDIO"; SC.display.shading.color_type = "MATERIAL"
SC.display.shading.show_cavity = True; SC.display.shading.cavity_type = "BOTH"
SC.display.shading.show_specular_highlight = True
SC.world = bpy.data.worlds.new("Slate"); SC.world.color = (.03, .035, .045)
SC.render.image_settings.file_format = "PNG"; SC.render.image_settings.color_mode = "RGBA"
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")); SC.collection.objects.link(cam); SC.camera = cam
cam.data.type = "ORTHO"


def shot(name, objs, center, direction, width, w, h, roll=0.0, transparent=True):
    """direction in game axes (from the target to the camera)."""
    for o in (G, T, T2): o.hide_render = o not in objs
    SC.render.film_transparent = transparent
    dx, dy, dz = direction
    v = Vector((dx, -dy, dz)).normalized()
    cam.location = Vector((center[0] / 100, -center[1] / 100, center[2] / 100)) + v * 2
    cam.rotation_euler = ((-v).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), roll)).to_euler()
    cam.data.ortho_scale = width
    SC.render.resolution_x, SC.render.resolution_y = w, h
    SC.render.filepath = OUT + "/" + name + ".png"
    bpy.ops.render.render(write_still=True)


if os.environ.get("RK_CLAY"):
    # form check (Sichtprüfung): one grey for every material, the wolf from all sides, nothing else
    SC.display.shading.color_type = "SINGLE"; SC.display.shading.single_color = (.55, .55, .58)
    for nm, d in (("side", (-1, 0, 0)), ("front", (0, 1, 0)), ("fl", (-1, 1, .25)), ("top", (0, .25, 1)), ("bl", (-1, -.8, .35)),
                  ("under", (-.5, .8, -.6))):
        shot("clay_" + nm, [G], (0, 54.5, 10.5), d, .2, 900, 760, transparent=False)
    sys.exit(0)
# from the weapon's left (game -X) the muzzle is on the right, as in the game's icons
shot("T_RK_Icon", [G, T2], (0, 16, 3), (1, 0, 0), 1.03, 320, 224, math.radians(29))
# raw side view for the HUD sprite (tools/hud_icon.py makes the white silhouette); 4x the 266 x 80 of the game's sprites
shot("HudRaw", [G, T2], (0, 16, 3), (1, 0, 0), 1.0, 1064, 320)
shot("T_RK_FuelIcon", [T], (0, 0, -3.6), (-1, .25, .3), .19, 512, 512)
shot("Preview", [G, T2], (0, 16, 3), (-1, .35, .3), .98, 1440, 640, transparent=False)
shot("Profile", [G, T2], (0, 16, 3), (-1, 0, 0), .96, 1440, 520, transparent=False)
shot("Wolf", [G], (0, 55, 9.5), (-1, .8, .35), .2, 1000, 760, transparent=False)
shot("WolfFront", [G], (0, 55, 9.5), (0, 1, .08), .14, 900, 900, transparent=False)
shot("Runes", [G, T2], (0, -2, 6), (-1, 0, 0), .26, 1200, 700, transparent=False)

# A low fuel bed with staggered tongues. UV.x selects a separate noise phase per sheet.
verts, faces, coords = [], [], []
def sheet(corners, phase):
    start = len(verts)
    verts.extend(corners)
    faces.append(tuple(range(start, start + 4)))
    coords.extend((phase + .02 + .96*u, v) for u, v in ((0,0),(1,0),(1,1),(0,1)))

radius = V.PATCH_RADIUS / 100
sheet([(x*radius, y*radius, .012) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))], 0)
for k in range(17):
    angle = k * 2.399963
    r = radius * .78 * math.sqrt(k/16)
    x,y = r*cos(angle), r*sin(angle)
    w = .24 - .08*r/radius
    h = (.52 + .11*cos(5*k)) * (1 - .55*r/radius)
    dx,dy = w*cos(2*angle), w*sin(2*angle)
    sheet([(x-dx,y-dy,-.015),(x+dx,y+dy,-.015),(x+dx,y+dy,h),(x-dx,y-dy,h)], k+1)
# Overhead slices, sampled only as the upright sheets turn edge-on.
for level, z in enumerate((.065, .145, .245), start=1):
    sheet([(x*radius, y*radius, z) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))], 17+level)
pool = bpy.data.meshes.new("Pool")
pool.from_pydata(verts, [], faces)
uv = pool.uv_layers.new()
for loop in pool.loops:
    uv.data[loop.index].uv = coords[loop.vertex_index]
ob = bpy.data.objects.new("SM_RK_Pool", pool)
SC.collection.objects.link(ob)
export(ob, OUT + "/SM_RK_Pool.fbx")
