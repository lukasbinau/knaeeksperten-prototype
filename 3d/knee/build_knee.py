"""Knee-joint close-up: BodyParts3D bones + modelled soft tissue.

blender -b -P 3d/knee/build_knee.py [-- render]
-> prototype/assets/3d/knee.glb   (Draco; named meshes, no materials)
-> 3d/knee/knee.blend, and with "render" a check still in 3d/renders/knee_check.png

Bones: BodyParts3D right femur/tibia/fibula/patella (CC BY 4.0), cut to the knee region.
Soft tissue (menisci, ACL, PCL, MCL, LCL, patellar + quadriceps tendon) is modelled here
from measured bone landmarks. It is an illustration, NOT segmented anatomy; to be checked by Caspar.
Output frame (glTF): joint centre at origin, Y up, front of knee faces +Z, lateral side = -X.
"""
import bpy, bmesh, sys, math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = HERE.parent / "source/bodyparts3d/obj/partof_BP3D_4.0_obj_99"
BONES = {"femur": "FJ3365", "tibia": "FJ3387", "fibula": "FJ3366", "patella": "FJ3381"}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# --- landmarks (BP3D frame, metres; from 3d/knee/landmarks.py) ---
ZTOP = 0.3739                     # top of tibial plateau
CX = -0.0729                      # plateau centre x (lateral = -x)
CY = -0.0835                      # plateau centre y (front = -y)
J = Vector((CX, CY, ZTOP))        # joint centre -> origin

def import_bone(name, f):
    bpy.ops.wm.obj_import(filepath=str(SRC / f"{f}.obj"), forward_axis="Y", up_axis="Z", global_scale=0.001)
    o = bpy.context.selected_objects[0]
    o.name = o.data.name = name
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)  # importer keeps mm->m as object scale
    o.select_set(False)
    return o

def cut(o, z, keep_above):
    """Bisect at height z and cap the hole."""
    bm = bmesh.new(); bm.from_mesh(o.data)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    r = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z), plane_no=(0, 0, 1),
                               clear_outer=keep_above is False, clear_inner=keep_above is True)
    edges = [e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    if edges:
        bmesh.ops.holes_fill(bm, edges=edges, sides=0)
    bm.to_mesh(o.data); bm.free()

bones = {k: import_bone(k, f) for k, f in BONES.items()}
cut(bones["femur"], ZTOP + 0.15, keep_above=False)
cut(bones["tibia"], ZTOP - 0.16, keep_above=True)
cut(bones["fibula"], ZTOP - 0.16, keep_above=True)

depsgraph = bpy.context.evaluated_depsgraph_get()
def bvh(o):
    return BVHTree.FromObject(o, depsgraph)
tib_bvh, fem_bvh, fib_bvh = bvh(bones["tibia"]), bvh(bones["femur"]), bvh(bones["fibula"])

def surface_z(x, y, tree=tib_bvh, z0=ZTOP + 0.05):
    hit = tree.ray_cast(Vector((x, y, z0)), Vector((0, 0, -1)), 0.2)
    return hit[0].z if hit[0] else ZTOP - 0.005

def surface_along(p, d, tree):
    """First hit from p (outside) along direction d."""
    hit = tree.ray_cast(p, d.normalized(), 0.2)
    return hit[0] if hit[0] else p

# --- menisci: wedge-shaped C rings that follow the real plateau surface ---
def meniscus(name, c, rx, ry, gap_dir, gap_deg, width=0.0095, h_out=0.0062):
    bm = bmesh.new()
    n = 64
    a0 = math.atan2(gap_dir[1], gap_dir[0]) + math.radians(gap_deg) / 2
    span = 2 * math.pi - math.radians(gap_deg)
    rings = []
    for i in range(n + 1):
        a = a0 + span * i / n
        ca, sa = math.cos(a), math.sin(a)
        # taper the horns (ends) so they anchor into the intercondylar area
        t = i / n
        horn = min(1.0, min(t, 1 - t) / 0.12)
        w = width * (0.55 + 0.45 * horn)
        h = h_out * (0.45 + 0.55 * horn)
        outer = Vector((c[0] + rx * ca, c[1] + ry * sa, 0))
        inner = Vector((c[0] + (rx - w * 1.15) * ca, c[1] + (ry - w) * sa, 0))
        mid = (outer + inner) / 2
        zo, zi, zm = surface_z(outer.x, outer.y), surface_z(inner.x, inner.y), surface_z(mid.x, mid.y)
        # cross-section: inner edge (thin) -> top -> outer wall -> bottom
        sec = [Vector((inner.x, inner.y, zi + 0.0008)),
               Vector((mid.x, mid.y, zm + h * 0.62)),
               Vector((outer.x, outer.y, zo + h)),
               Vector((outer.x, outer.y, zo - 0.0012)),
               Vector((mid.x, mid.y, zm - 0.0012))]
        rings.append([bm.verts.new(v) for v in sec])
    k = len(rings[0])
    for i in range(n):
        for j in range(k):
            bm.faces.new((rings[i][j], rings[i][(j + 1) % k], rings[i + 1][(j + 1) % k], rings[i + 1][j]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); scene.collection.objects.link(o)
    sub = o.modifiers.new("smooth", "SUBSURF"); sub.levels = 1
    for p in me.polygons: p.use_smooth = True
    return o

# lateral compartment (x < CX): near-circular, open medially; medial compartment: larger C, open laterally
meniscus("meniscus_lateral", (-0.0905, -0.0832), 0.0172, 0.0218, gap_dir=(1, 0), gap_deg=55)
meniscus("meniscus_medial",  (-0.0552, -0.0836), 0.0178, 0.0240, gap_dir=(-1, 0), gap_deg=80, width=0.0105)

# --- ligaments & tendons as tapered tubes / flat bands along curves ---
def band(name, pts, r0, r1=None, flat=1.0, twist_up=None):
    r1 = r0 if r1 is None else r1
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"
    sp = cu.splines.new("NURBS"); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (*p, 1); sp.points[i].radius = 1.0
    sp.use_endpoint_u = True; sp.order_u = min(4, len(pts))
    cu.bevel_depth = 1.0; cu.bevel_resolution = 6; cu.resolution_u = 24; cu.use_fill_caps = True
    o = bpy.data.objects.new(name, cu); scene.collection.objects.link(o)
    # taper via point radii (bevel_depth=1 m, so radius = size in metres)
    for i, p in enumerate(sp.points):
        t = i / (len(sp.points) - 1)
        p.radius = r0 + (r1 - r0) * t
    o.scale = (1, 1, 1)
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.object.convert(target="MESH"); o.select_set(False)
    if flat != 1.0:
        # flatten the cross-section along the band's sideways axis (scale about the band axis)
        a, b = Vector(pts[0]), Vector(pts[-1]); axis = (b - a).normalized()
        side = axis.cross(Vector(twist_up or (0, 0, 1))).normalized()
        if side.length < 1e-6:
            side = axis.cross(Vector((1, 0, 0))).normalized()
        thick = axis.cross(side).normalized()
        for v in o.data.vertices:
            p = v.co - a
            along = p.dot(axis); s = p.dot(side); th = p.dot(thick)
            v.co = a + axis * along + side * s + thick * th * flat
    for p in o.data.polygons: p.use_smooth = True
    return o

V3 = lambda x, y, z: (x, y, z)
# ACL: anterior intercondylar tibia -> posteromedial face of the lateral femoral condyle
band("ligament_acl", [V3(CX - 0.002, -0.0950, ZTOP - 0.001), V3(CX - 0.006, -0.0830, ZTOP + 0.010), V3(CX - 0.011, -0.0700, ZTOP + 0.020)], 0.0048, 0.0040)
# PCL: posterior intercondylar tibia -> lateral face of the medial femoral condyle (crosses the ACL)
band("ligament_pcl", [V3(CX + 0.001, -0.0640, ZTOP - 0.005), V3(CX + 0.006, -0.0700, ZTOP + 0.008), V3(CX + 0.011, -0.0860, ZTOP + 0.022)], 0.0052, 0.0046)
# MCL: medial epicondyle -> medial tibia, flat broad band hugging the bone
mcl_top = surface_along(Vector((-0.010, -0.0820, ZTOP + 0.032)), Vector((-1, 0, 0)), fem_bvh) + Vector((0.0025, 0, 0))
mcl_bot = surface_along(Vector((-0.010, -0.0870, ZTOP - 0.062)), Vector((-1, 0, 0)), tib_bvh) + Vector((0.0025, 0, 0))
mcl_mid = surface_along(Vector((-0.010, -0.0840, ZTOP - 0.002)), Vector((-1, 0, 0)), tib_bvh) + Vector((0.0045, 0, 0))
band("ligament_mcl", [tuple(mcl_top), tuple(mcl_mid), tuple(mcl_bot)], 0.0062, 0.0055, flat=0.3, twist_up=(1, 0, 0))
# LCL: lateral epicondyle -> fibular head, round cord standing off the joint
lcl_top = surface_along(Vector((-0.150, -0.0820, ZTOP + 0.028)), Vector((1, 0, 0)), fem_bvh) - Vector((0.0025, 0, 0))
lcl_bot = surface_along(Vector((-0.150, -0.0640, 0.3540)), Vector((1, 0, 0)), fib_bvh) - Vector((0.0015, 0, 0))
lcl_mid = (lcl_top + lcl_bot) / 2 - Vector((0.0045, 0, 0))
band("ligament_lcl", [tuple(lcl_top), tuple(lcl_mid), tuple(lcl_bot)], 0.0030, 0.0028)
# patellar tendon: patella lower pole -> tibial tuberosity (broad flat band in front)
tub = surface_along(Vector((-0.0870, -0.160, ZTOP - 0.050)), Vector((0, 1, 0)), tib_bvh) - Vector((0, 0.002, 0))
band("tendon_patellar", [(-0.0848, -0.1110, 0.3640), (-0.0858, -0.1150, ZTOP - 0.022), tuple(tub)], 0.0105, 0.0085, flat=0.68, twist_up=(0, 1, 0))
# quadriceps tendon: above the patella, into the thigh
band("tendon_quadriceps", [(-0.0853, -0.1110, 0.3990), (-0.0845, -0.1060, 0.4300), (-0.0830, -0.0980, 0.4700)], 0.0115, 0.0140, flat=0.7, twist_up=(0, 1, 0))

# --- centre on the joint, collect meshes ---
meshes = [o for o in scene.objects if o.type == "MESH"]
for o in meshes:
    o.location -= J
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for o in bones.values():
    m = o.modifiers.new("dec", "DECIMATE"); m.ratio = 1.0  # keep full detail: the knee is small
    for p in o.data.polygons: p.use_smooth = True

out = ROOT / "prototype/assets/3d/knee.glb"
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", use_selection=True, export_apply=True,
                          export_materials="NONE", export_normals=True, export_texcoords=False,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7, export_yup=True)
bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "knee.blend"), compress=True)
print("exported", out, [(o.name, len(o.data.polygons)) for o in meshes])

# --- optional check render ---
if "render" in sys.argv:
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try: scene.render.engine = eng; break
        except TypeError: pass
    scene.render.resolution_x, scene.render.resolution_y = 900, 1000
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    def mat(name, hexc, rough=0.5):
        m = bpy.data.materials.new(name); m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        h = hexc.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        b.inputs["Base Color"].default_value = (*[x ** 2.2 for x in c], 1); b.inputs["Roughness"].default_value = rough
        return m
    M = {"bone": mat("bone", "#f2e8da"), "men": mat("men", "#d4482a", 0.35), "lig": mat("lig", "#8a9a5b", 0.4), "ten": mat("ten", "#d9c6a8", 0.45)}
    for o in meshes:
        o.data.materials.clear()
        k = "bone" if o.name in bones else "men" if o.name.startswith("meniscus") else "ten" if o.name.startswith("tendon") else "lig"
        o.data.materials.append(M[k])
    w = bpy.data.worlds.new("w"); scene.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.25
    for n, loc, e in (("k", (-0.4, -0.5, 0.5), 9), ("f", (0.5, -0.4, 0.1), 3), ("r", (0.1, 0.5, 0.4), 6)):
        d = bpy.data.lights.new(n, "AREA"); d.energy = e; d.size = 0.5
        L = bpy.data.objects.new(n, d); L.location = loc; scene.collection.objects.link(L)
        L.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scene.collection.objects.link(cam); scene.camera = cam
    shots = {"front": (-0.13, -0.30, 0.06), "side": (-0.33, -0.08, 0.05), "back": (-0.12, 0.30, 0.06)}
    for k, pos in shots.items():
        cam.location = pos; cam.data.lens = 60
        cam.rotation_euler = (Vector((0, 0, -0.005)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(HERE.parent / f"renders/knee_check_{k}.png")
        bpy.ops.render.render(write_still=True)
