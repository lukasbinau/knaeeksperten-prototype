"""Build the base anatomy scene from BodyParts3D OBJ files.

blender -b -P 3d/blender/build_base.py
-> 3d/blender/base.blend with one joined object per group:
   skin, bones, muscles, knee_bone, knee_muscle, hip_bone, hip_muscle,
   foot_bone, foot_muscle, back_bone, back_muscle
Units: metres, Z up, figure facing -Y, feet on z=0, centred on x/y.
"""
import bpy, json, os, sys
from pathlib import Path
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
parts = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))

bpy.ops.wm.read_factory_settings(use_empty=True)

groups = {}
for i, p in enumerate(parts):
    role = p["role"]
    if role.startswith("focus_"):
        region, kind = role[len("focus_"):].split(":")
        gname = f"{region}_{kind}"
    else:
        gname = {"skin": "skin", "bone": "bones", "muscle": "muscles"}[role]
    before = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=str(ROOT / p["file"]), forward_axis="Y", up_axis="Z", global_scale=0.001)
    for ob in set(bpy.data.objects) - before:
        ob["part_name"] = p["name"]
        groups.setdefault(gname, []).append(ob)
    if i % 25 == 0:
        print(f"imported {i}/{len(parts)}", flush=True)

# right-side sign (BodyParts3D: which x is the body's right?)
rf = next(o for g in groups.values() for o in g if o["part_name"].lower() == "right femur")
rf_x = sum((rf.matrix_world @ Vector(c)).x for c in rf.bound_box) / 8

# join each group
joined = {}
for gname, obs in groups.items():
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = gname
    ob.data.name = gname
    for poly in ob.data.polygons:
        poly.use_smooth = True
    joined[gname] = ob

# global bounds -> recentre: feet at z=0, centre x/y
mins = Vector((1e9, 1e9, 1e9)); maxs = Vector((-1e9, -1e9, -1e9))
for ob in joined.values():
    for c in ob.bound_box:
        w = ob.matrix_world @ Vector(c)
        mins = Vector(map(min, mins, w)); maxs = Vector(map(max, maxs, w))
skin_ob = joined["skin"]
offset = Vector((-(mins.x + maxs.x) / 2, -(mins.y + maxs.y) / 2, -mins.z))
for ob in joined.values():
    ob.location += offset
    bpy.context.view_layer.update()

# store useful centres for the render script
meta = {"right_x_sign": 1 if rf_x + offset.x > 0 else -1, "height": maxs.z - mins.z, "groups": {}}
for gname, ob in joined.items():
    bpy.context.view_layer.update()
    ws = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    lo = Vector(map(min, *ws)); hi = Vector(map(max, *ws))
    meta["groups"][gname] = {"min": list(lo), "max": list(hi), "center": list((lo + hi) / 2), "tris": len(ob.data.polygons)}
(HERE / "base_meta.json").write_text(json.dumps(meta, indent=1))
print(json.dumps(meta, indent=1))

bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "base.blend"), compress=True)
print("saved base.blend")
