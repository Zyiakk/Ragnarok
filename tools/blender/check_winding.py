"""Run in Blender after export. Check actual FBX triangles per disconnected shell."""
from pathlib import Path
import bpy
import numpy as np

def verify(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    obj, = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    mesh = obj.data
    parent = list(range(len(mesh.vertices)))
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for edge in mesh.edges:
        a, b = edge.vertices
        parent[root(a)] = root(b)
    vertices = np.array([(obj.matrix_world @ v.co)[:] for v in mesh.vertices])
    mesh.calc_loop_triangles()
    groups = {}
    for tri in mesh.loop_triangles:
        groups.setdefault(root(tri.vertices[0]), []).append(tri.vertices[:])
    cavities = 0
    for tris in groups.values():
        idx = np.array(tris)
        points = vertices[np.unique(idx)]
        # A local interior reference also works for the open neck and throat.
        volume6 = np.linalg.det(vertices[idx] - points.mean(axis=0)).sum()
        if volume6 <= 0:
            center = points.mean(axis=0) * 100
            assert len(tris) == 64 and abs(center[1]+52.1)<.1 and volume6 < 0, (path,center,len(tris),volume6)
            cavities += 1
    assert cavities == int(path.stem == 'SM_RK_Ragnarok')
    print(path.stem, len(groups), 'shells checked,', cavities, 'inward throat')

for name in ('Ragnarok','Tank'):
    verify(Path(__file__).resolve().parents[2]/'build'/('SM_RK_'+name+'.fbx'))
