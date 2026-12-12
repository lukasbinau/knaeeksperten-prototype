"""Stage the opening shot: patient prone on a table, therapist behind, hands on the lower back.

blender -b 3d/blender/base.blend -P 3d/blender/stage_treatment.py -- [cams] [states] [width]
  cams: ref,a,b   states: photo,inside
  final layers: -- wide,tall photo,s1,s2,s3 <width>
-> 3d/renders/stage_<cam>_<state>.png
Body space -> stage: head points to -X, back faces up, the detailed (right) leg is nearest the camera (mirrored).
"""
import bpy, sys, math
from pathlib import Path
from mathutils import Vector, Matrix
OUT = Path(__file__).resolve().parent.parent / "renders"; OUT.mkdir(exist_ok=True)
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CAMS = (argv[0] if argv else "ref,a,b").split(",")
STATES = (argv[1] if len(argv) > 1 else "photo,inside").split(",")
W = int(argv[2]) if len(argv) > 2 else 1200
TABLE = 0.74
S = bpy.context.scene
def rgb(h):
    c = [int(h[i:i+2], 16) / 255 for i in (1, 3, 5)]
    return (*[x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4 for x in c], 1)
PAIN, CAUSE = "#e02400", "#4f8a12"

def mat(name, col, rough=.6, glow=None, alpha=None, rim=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    p = nt.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = rgb(col); p.inputs["Roughness"].default_value = rough
    if glow:
        geo = nt.nodes.new("ShaderNodeNewGeometry"); base = emit = None
        for pt, r, c, s in glow:
            d = nt.nodes.new("ShaderNodeVectorMath"); d.operation = "DISTANCE"; d.inputs[1].default_value = pt
            nt.links.new(geo.outputs["Position"], d.inputs[0])
            f = nt.nodes.new("ShaderNodeMapRange"); f.interpolation_type = "SMOOTHERSTEP"
            f.inputs["From Min"].default_value = r; f.inputs["From Max"].default_value = r*.25
            nt.links.new(d.outputs["Value"], f.inputs["Value"])
            x = nt.nodes.new("ShaderNodeMix"); x.data_type = "RGBA"
            x.inputs["A"].default_value = rgb(col); x.inputs["B"].default_value = rgb(c)
            if base: nt.links.new(base, x.inputs["A"])
            nt.links.new(f.outputs["Result"], x.inputs["Factor"]); base = x.outputs["Result"]
            y = nt.nodes.new("ShaderNodeMix"); y.data_type = "RGBA"   # light only inside the hot spots
            y.inputs["A"].default_value = (0, 0, 0, 1); y.inputs["B"].default_value = rgb(c)
            if emit: nt.links.new(emit, y.inputs["A"])
            nt.links.new(f.outputs["Result"], y.inputs["Factor"]); emit = y.outputs["Result"]
        nt.links.new(base, p.inputs["Base Color"]); nt.links.new(emit, p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = 1.1
    if rim:
        lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .35
        f = nt.nodes.new("ShaderNodeMapRange"); f.inputs["To Min"].default_value = .06; f.inputs["To Max"].default_value = .75
        nt.links.new(lw.outputs["Facing"], f.inputs["Value"]); nt.links.new(f.outputs["Result"], p.inputs["Alpha"])
        m.surface_render_method = "BLENDED"; m.use_backface_culling = True
    return m

# body space -> stage space
M = Matrix(((0, 0, -1, 0), (1, 0, 0, 0), (0, 1, 0, TABLE + .145), (0, 0, 0, 1)))
def sm(a, b, x):
    t = max(0, min(1, (x-a)/(b-a))); return t*t*(3-2*t)
def relax(c):
    """prone pose: legs sink onto the table, feet point away (applied to skin and anatomy alike)"""
    c = Vector(c); w = 1 - sm(.05, .13, c.z)
    if w > 0:
        piv = Vector((c.x, .01, .085)); c = piv + Matrix.Rotation(math.radians(48)*w, 3, "X") @ (c - piv)
    k = 1 - sm(.40, .56, c.z)                                   # lower legs rest on the table
    if k > 0:
        piv = Vector((c.x, 0, .49)); c = piv + Matrix.Rotation(math.radians(-6)*k, 3, "X") @ (c - piv)
    c.y -= .055 * (1 - sm(.35, .95, c.z)); return c
def st(p): return M @ relax(p)
meshes = {o.name: o for o in S.objects if o.type == "MESH"}
skin = meshes["skin"]
bpy.context.view_layer.update()
skin.data.transform(skin.matrix_world); skin.matrix_world = Matrix()

def clone(name, keep=None, push=0.0, cuts=()):
    me = skin.data.copy(); o = bpy.data.objects.new(name, me); S.collection.objects.link(o); me.materials.clear()
    if keep:
        import bmesh
        b = bmesh.new(); b.from_mesh(me)
        for z in cuts: bmesh.ops.bisect_plane(b, geom=b.verts[:]+b.edges[:]+b.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, 1))
        bmesh.ops.delete(b, geom=[v for v in b.verts if not keep(v.co)], context="VERTS")
        edge = [v for v in b.verts if v.is_boundary]; inner = [v for v in b.verts if not v.is_boundary]
        for _ in range(8): bmesh.ops.smooth_vert(b, verts=inner, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        b.normal_update()
        for v in b.verts: v.co += v.normal * push
        b.to_mesh(me); b.free()
    for p in me.polygons: p.use_smooth = True
    return o

shorts = clone("shorts", lambda c: .6199 < c.z < 1.0001 and abs(c.x) < .185, .012, (.62, 1.0)); shorts.data.materials.append(mat("shorts", "#39424c", .9))
therapist = clone("therapist")
import bmesh
bm = bmesh.new(); bm.from_mesh(therapist.data)
for z in (.06, .95, 1.16, 1.435): bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, 1))
# bare arms = everything below the sleeve hem that hangs together with the hands
low = lambda f: f.calc_center_median().z < 1.16
todo = [f for f in bm.faces if low(f) and abs(f.calc_center_median().x) > .27]; arms = set(todo)
while todo:
    for e in todo.pop().edges:
        for f in e.link_faces:
            if f not in arms and low(f): arms.add(f); todo.append(f)
bm.normal_update(); cloth = set()
for f in bm.faces:
    c = f.calc_center_median()
    f.material_index = 0 if (c.z > 1.435 or c.z < .06 or f in arms) else (1 if c.z > .95 else 2)
    if f.material_index: cloth.update(f.verts)
for _ in range(14): bmesh.ops.smooth_vert(bm, verts=[v for v in cloth if all(f.material_index for f in v.link_faces)], factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
bm.normal_update()
for v, n in [(v, v.normal.copy()) for v in cloth]: v.co += n * .012
bm.to_mesh(therapist.data); bm.free()
for m in (mat("t_skin", "#c99a7c"), mat("shirt", "#23262a", .9), mat("pants", "#8b8f92", .9)): therapist.data.materials.append(m)

for o in list(meshes.values()) + [shorts]:
    if o is not skin and o is not shorts: o.data.transform(o.matrix_world); o.matrix_world = Matrix()
    for v in o.data.vertices: v.co = relax(v.co)
    o.matrix_world = M @ o.matrix_world

# therapist: swing the arms forward from the shoulder, lean and look down (smooth falloff bend, no rig)
for o in (therapist,):
    for v in o.data.vertices:
        c = v.co
        s = 1 if c.x > 0 else -1
        w = sm(.155, .20, abs(c.x) + max(0, 1.15 - c.z) * .06) * (1 - sm(1.36, 1.43, c.z)) if c.z > .6 else 0
        if w > 0:
            piv = Vector((s*.17, 0, 1.36)); R = Matrix.Rotation(math.radians(-50)*w, 3, "X") @ Matrix.Identity(3)
            q = R @ (c - piv)
            down = max(0, 1.30 - c.z); q.x -= s * down * .24 * w
            c = piv + q
        h = sm(1.42, 1.54, v.co.z) if w == 0 else 0
        if h > 0:
            piv = Vector((0, .02, 1.45)); c = piv + Matrix.Rotation(math.radians(30)*h, 3, "X") @ (c - piv)
        l = sm(.85, 1.15, v.co.z) if w == 0 else 1
        piv = Vector((0, 0, .95)); c = piv + Matrix.Rotation(math.radians(14)*l, 3, "X") @ (c - piv)
        v.co = c
    o.scale = (1.05,)*3; o.location = (-1.13, .52, 0)   # 1.80 m tall, feet on the floor

def box(n, loc, size, col, bevel=.02):
    bpy.ops.mesh.primitive_cube_add(location=loc); o = bpy.context.object; o.name = n; o.scale = [x/2 for x in size]
    bpy.ops.object.transform_apply(location=False, rotation=False)
    b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 4
    o.data.materials.append(mat(n, col, .75)); return o
box("pad", (-1.03, 0, TABLE-.045), (1.78, .74, .09), "#e9e2d6", .035)
for x in (-1.75, -.36):
    for y in (-.28, .28): box("leg", (x, y, TABLE/2-.05), (.05, .05, TABLE-.1), "#a97f55", .008)
box("floor", (0, 0, -.05), (14, 14, .1), "#b99d7d", .001); box("wall", (0, 2.2, 1.5), (14, .1, 14), "#f1ebe1", .001)

w = S.world or bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True
bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground"); bg.inputs[0].default_value = rgb("#f4eee6"); bg.inputs[1].default_value = .75
for loc, e, sz in (((-3, -2.5, 3.2), 170, 2.5), ((2.5, -2, 2.8), 60, 2.5)):
    d = bpy.data.lights.new("l", "AREA"); d.energy = e; d.size = sz; o = bpy.data.objects.new("l", d); S.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (Vector((-.8, 0, .9)) - o.location).to_track_quat("-Z", "Y").to_euler()

cd = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", cd); S.collection.objects.link(cam); S.camera = cam
CAM = {"ref": ((-.95, -3.6, 1.15), (-.95, 0, 1.0), 52),    # the reference picture: straight on, table height
       "a": ((.1, -3.3, 1.85), (-.86, 0, 1.17), 54),       # slightly higher, a bit to the right
       "wide": ((.1, -3.3, 1.85), (-1.06, 0, 1.24), 47),    # final desktop: angle A, room for text top left
       "tall": ((.1, -3.3, 1.85), (-.80, 0, 1.22), 57),      # final phone, portrait
       "tele": ((.72, -5.5, 2.12), (-.88, 0, 1.05), 74),     # photo template: same angle from 5.8 m, so feet don't balloon
       "teletall": ((.72, -5.5, 2.12), (-.83, 0, 1.22), 86),
       "b": ((1.05, -2.9, 2.0), (-.83, 0, 1.15), 53)}     # clearly to the right, leg comes towards us
S.render.engine = "BLENDER_EEVEE"; S.render.resolution_x = W; S.render.resolution_y = int(W*9/16); S.eevee.taa_render_samples = 64
try: S.eevee.use_raytracing = True
except Exception: pass
S.view_settings.view_transform = "AgX"

SP = {"knee": ((-.09, -.03, .49), .13, PAIN), "hip": ((-.15, .02, .93), .15, CAUSE), "foot": ((-.085, -.005, .075), .11, CAUSE), "back": ((-.04, .09, 1.06), .15, CAUSE)}
STEP = {"photo": (), "inside": ("knee", "hip", "foot"), "s1": ("knee",), "s2": ("knee", "hip", "foot"), "s3": ("knee", "hip", "foot", "back")}
import json
from bpy_extras.object_utils import world_to_camera_view
opaque = mat("skin", "#d3a68a"); shell = mat("shell", "#e9cdb6", .4, rim=True); pos = {}
for state in STATES:
    inside = state != "photo"
    gl = [(st(SP[k][0]), SP[k][1], SP[k][2], 1) for k in STEP[state]]
    skin.data.materials.clear(); skin.data.materials.append(shell if inside else opaque)
    shorts.hide_render = inside
    if inside: bone = mat("bone", "#f1e7d8", .45, gl); mus = mat("mus", "#c0937a", .5, gl)
    for n, o in meshes.items():
        if n == "skin": continue
        o.hide_render = not inside
        if inside: o.data.materials.clear(); o.data.materials.append(bone if n.endswith(("bone", "bones")) else mus)
    for c in CAMS:
        p, t, l = CAM[c]; cam.location = p; cam.rotation_euler = (Vector(t)-cam.location).to_track_quat("-Z", "Y").to_euler(); cd.lens = l
        tall = c in ("tall", "teletall"); cd.sensor_fit = "HORIZONTAL"
        S.render.resolution_x = W; S.render.resolution_y = int(W*(2 if tall else 9/16))
        bpy.context.view_layer.update()
        pos[c] = {k: [round(100*v.x, 1), round(100*(1-v.y), 1)] for k in SP for v in [world_to_camera_view(S, cam, st(SP[k][0]))]}
        S.render.filepath = str(OUT / f"stage_{c}_{state}.png"); bpy.ops.render.render(write_still=True)
print("POS", json.dumps(pos))
