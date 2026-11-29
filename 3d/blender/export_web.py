"""Export the anatomy for the website.

blender -b 3d/blender/base.blend -P 3d/blender/export_web.py
-> prototype/assets/3d/body.glb  (Draco compressed, no materials; the site applies its own shaders)

Each group stays a separate named mesh: skin, bones, muscles, knee_bone, knee_muscle, hip_*, foot_*, back_*.
Transforms are applied so mesh coordinates are world coordinates (glTF: Y up, figure faces +Z).
"""
import bpy, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "prototype" / "assets" / "3d"
OUT.mkdir(parents=True, exist_ok=True)

# target share of triangles to keep per group (detail goes where the camera looks)
RATIO = {
    "skin": 0.22,
    "bones": 0.16,
    "muscles": 0.25,
    "knee_bone": 0.6, "knee_muscle": 0.5,
    "hip_bone": 0.6, "hip_muscle": 0.5,
    "foot_bone": 0.6, "foot_muscle": 0.5,
    "back_bone": 0.35, "back_muscle": 0.5,
}

meshes = [o for o in bpy.data.objects if o.type == "MESH"]
stats = {}
for ob in meshes:
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob.select_set(False)
    before = len(ob.data.polygons)
    m = ob.modifiers.new("decimate", "DECIMATE")
    m.ratio = RATIO.get(ob.name, 0.3)
    m.use_collapse_triangulate = True
    stats[ob.name] = [before, int(before * m.ratio)]

bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(
    filepath=str(OUT / "body.glb"),
    export_format="GLB",
    use_selection=True,
    export_apply=True,
    export_materials="NONE",
    export_normals=True,
    export_texcoords=False,
    export_draco_mesh_compression_enable=True,
    export_draco_mesh_compression_level=7,
    export_draco_position_quantization=14,
    export_draco_normal_quantization=10,
    export_yup=True,
)
print(json.dumps(stats, indent=1))
print("total kept tris ~", sum(v[1] for v in stats.values()))
