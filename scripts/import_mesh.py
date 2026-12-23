"""Run in the Unreal editor (AltUI's edtest.sh). Imports Ragnarök's own meshes and icons into /Game/Mod/Ragnarok, gives
each material slot a simple material and puts the sockets of values.SOCKETS on the weapon mesh."""
import os, sys, unreal
W = os.environ["RAGNAROK_DEV"]
sys.path.insert(0, os.path.join(W, "scripts"))
from ragnarok import values as V, names as N
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
P = unreal.MaterialProperty
PALETTE = V.PALETTE   # slot -> (linear RGB, metallic, roughness, emissive strength)
GLOWING = ("Rune", "Ember")   # emissive x the scalar parameter Glow (GLOW_IDLE; the weapon raises it to GLOW_FIRE while it fires)


def task(path, name, opts=None):
    t = unreal.AssetImportTask()
    for key, value in dict(filename=os.path.join(W, "build", path), destination_path=N.ROOT, destination_name=name,
                           automated=True, save=False, replace_existing=True).items():
        t.set_editor_property(key, value)
    if opts: t.set_editor_property("options", opts)
    return t


def material(name):
    path = N.ROOT + "/M_RK_" + name
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    rgb, metal, rough, glow = PALETTE[name]
    m = AT.create_asset("M_RK_" + name, N.ROOT, unreal.Material, unreal.MaterialFactoryNew())
    c = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -600, 0)
    c.set_editor_property("constant", unreal.LinearColor(*rgb, 1))
    assert MEL.connect_material_property(c, "", P.MP_BASE_COLOR)
    if glow:
        e = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -600, 500)
        e.set_editor_property("constant", unreal.LinearColor(*(x * glow for x in rgb), 1))
        if name in GLOWING:
            g = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, 650)
            g.set_editor_property("parameter_name", "Glow")
            g.set_editor_property("default_value", V.GLOW_IDLE)
            mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -300, 550)
            assert MEL.connect_material_expressions(e, "", mul, "A")
            assert MEL.connect_material_expressions(g, "", mul, "B")
            assert MEL.connect_material_property(mul, "", P.MP_EMISSIVE_COLOR)
        else:
            assert MEL.connect_material_property(e, "", P.MP_EMISSIVE_COLOR)
    for y, prop, value in [(200, P.MP_METALLIC, metal), (350, P.MP_ROUGHNESS, rough)]:
        node = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -600, y)
        node.set_editor_property("r", value)
        assert MEL.connect_material_property(node, "", prop)
    MEL.recompile_material(m)
    assert EAL.save_loaded_asset(m)
    return m


ui = unreal.FbxImportUI()
for key, value in dict(import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False).items():
    ui.set_editor_property(key, value)
d = ui.static_mesh_import_data
d.set_editor_property("auto_generate_collision", True)
d.set_editor_property("generate_lightmap_u_vs", False)
d.set_editor_property("combine_meshes", True)
d.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_COMPUTE_NORMALS)
gun_name, tank_name = N.MESH_GUN.rsplit("/", 1)[1], N.MESH_TANK.rsplit("/", 1)[1]
icons = [N.ICON_GUN.rsplit("/", 1)[1], N.ICON_FUEL.rsplit("/", 1)[1], N.HUD_TEX.rsplit("/", 1)[1]]
scorch = N.SCORCH_TEX.rsplit("/", 1)[1]
AT.import_asset_tasks([task(gun_name + ".fbx", gun_name, ui), task(tank_name + ".fbx", tank_name, ui)]
                      + [task(i + ".png", i) for i in icons + [scorch]])
for i in icons:
    icon = EAL.load_asset(N.ROOT + "/" + i)
    icon.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    icon.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    icon.set_editor_property("never_stream", True)
    assert EAL.save_loaded_asset(icon, only_if_is_dirty=False)
# HUD weapon sprite (Get Weapon Icon): the whole T_RK_Hud as one PaperSprite, like the game's icon_hk416 on its sheet
hud_tex = EAL.load_asset(N.HUD_TEX)
hud_tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
assert EAL.save_loaded_asset(hud_tex, only_if_is_dirty=False)
# PaperSpriteFactory's InitialTexture is not exposed to Python: an empty sprite, then its own (EditAnywhere) properties; each
# set_editor_property runs PostEditChange, which rebakes the render data
sprite = AT.create_asset(N.HUD_SPRITE.rsplit("/", 1)[1], N.ROOT, unreal.PaperSprite, unreal.PaperSpriteFactory())
assert sprite, "PaperSprite not created"
sprite.set_editor_property("source_texture", hud_tex)
sprite.set_editor_property("source_uv", unreal.Vector2D(0, 0))
sprite.set_editor_property("source_dimension", unreal.Vector2D(V.HUD_W, V.HUD_H))
sprite.set_editor_property("pixels_per_unreal_unit", 1.0)
assert EAL.save_loaded_asset(sprite, only_if_is_dirty=False)
unreal.log_warning("EDTEST sprite %s" % sprite.get_path_name())
for path in (N.MESH_GUN, N.MESH_TANK):
    mesh = EAL.load_asset(path)
    names = [str(m.material_slot_name) for m in mesh.static_materials]
    unreal.log_warning("EDTEST slots %s %s" % (path, names))
    assert set(names) <= set(PALETTE), names
    for i, name in enumerate(names):
        mesh.set_material(i, material(name))
    if path == N.MESH_GUN:
        for name, (loc, (pitch, yaw, roll)) in V.SOCKETS.items():
            socket = unreal.StaticMeshSocket(mesh)
            socket.set_editor_property("socket_name", name)
            socket.set_editor_property("relative_location", unreal.Vector(*loc))
            socket.set_editor_property("relative_rotation", unreal.Rotator(roll, pitch, yaw))
            mesh.add_socket(socket)
    assert EAL.save_loaded_asset(mesh)
# The additive pool fades to black at the edges of each sheet.
pool_name = N.MESH_POOL.split("/")[-1]
d.set_editor_property("auto_generate_collision", False)
AT.import_asset_tasks([task(pool_name + ".fbx", pool_name, ui)])
pool = EAL.load_asset(N.MESH_POOL)
bounds = pool.get_bounding_box()
assert bounds.max.z < 70 and bounds.min.x <= -49 and bounds.max.x >= 49, bounds
m = AT.create_asset(N.MAT_POOL.split("/")[-1], N.ROOT, unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
m.set_editor_property("two_sided", True)
shader = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, -300, 0)
with open(os.path.join(W, "scripts", "pool.hlsl")) as src:
    shader.set_editor_property("code", src.read())
inputs = []
for name in ("UV", "ClockSec", "EyeDir"):
    pin = unreal.CustomInput()
    pin.set_editor_property("input_name", name)
    inputs.append(pin)
shader.set_editor_property("inputs", inputs)
shader.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
for name, cls in (("UV", unreal.MaterialExpressionTextureCoordinate), ("ClockSec", unreal.MaterialExpressionTime),
                  ("EyeDir", unreal.MaterialExpressionCameraVectorWS)):
    node = MEL.create_material_expression(m, cls, -600, 0)
    assert MEL.connect_material_expressions(node, "", shader, name)
assert MEL.connect_material_property(shader, "", P.MP_EMISSIVE_COLOR)
MEL.recompile_material(m)
assert EAL.save_loaded_asset(m)
pool.set_material(0, m)
assert EAL.save_loaded_asset(pool)
tex = EAL.load_asset(N.SCORCH_TEX)
tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
assert EAL.save_loaded_asset(tex, only_if_is_dirty=False)
# The burn mark left by a fire patch.
mname = N.SCORCH_MAT.rsplit("/", 1)[1]
m = AT.create_asset(mname, N.ROOT, unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
m.set_editor_property("decal_blend_mode", unreal.DecalBlendMode.DBM_TRANSLUCENT)
smp = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, 0)
smp.set_editor_property("texture", tex)
assert MEL.connect_material_property(smp, "RGB", P.MP_BASE_COLOR)
assert MEL.connect_material_property(smp, "A", P.MP_OPACITY)
rough = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -500, 300)
rough.set_editor_property("r", 0.95)
assert MEL.connect_material_property(rough, "", P.MP_ROUGHNESS)
MEL.recompile_material(m)
assert EAL.save_loaded_asset(m)
unreal.log_warning("EDTEST PASS Ragnarok")
