"""Render the see-through anatomy for a real photo.

1. python 3d/blender/photo_fit.py <photo.json>      -> camera solved from the marked body points
2. blender -b 3d/blender/base.blend -P 3d/blender/photo_anatomy.py -- <photo.json> <outdir> [states]
Transparent PNGs, same framing as the photo. States: bare,s1,s2,s3 + skin (silhouette check).
"""
import bpy, sys, math, json
from pathlib import Path
from mathutils import Vector, Matrix
argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.loads(Path(argv[0]).read_text()); out = Path(argv[1]).resolve(); out.mkdir(parents=True, exist_ok=True)
states = argv[2].split(",") if len(argv) > 2 else ["s1", "s2", "s3"]
S = bpy.context.scene
src = (Path(__file__).parent / "stage_treatment.py").read_text()
ns = dict(bpy=bpy, math=math, Vector=Vector, Matrix=Matrix, S=S)
a, b = src.index("def rgb(h):"), src.index("# body space -> stage space"); exec(src[a:b], ns)      # materials
mat, rgb, PAIN, CAUSE = ns["mat"], ns["rgb"], ns["PAIN"], ns["CAUSE"]
def sm(a, b, x): t = max(0, min(1, (x-a)/(b-a))); return t*t*(3-2*t)
def pose(c):
    c = Vector(c); w = 1 - sm(.05, .13, c.z)
    if w > 0:
        piv = Vector((c.x, .01, .085)); c = piv + Matrix.Rotation(math.radians(cfg.get("foot", 15))*w, 3, "X") @ (c - piv)
    k = 1 - sm(.40, .56, c.z)                                   # lower legs rest on the table
    if k > 0:
        piv = Vector((c.x, 0, .49)); c = piv + Matrix.Rotation(math.radians(cfg.get("shin", 0))*k, 3, "X") @ (c - piv)
    c.y -= .055 * (1 - sm(.35, .95, c.z)); return c
M = Matrix(((0, 0, -1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
bpy.context.view_layer.update()
import bmesh
for o in [o for o in S.objects if o.type == "MESH"]:
    o.data.transform(o.matrix_world); o.matrix_world = Matrix()
    if o.name != "skin":                                     # arms hang down in the model; the patient's don't
        bm = bmesh.new(); bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if abs(v.co.x) > .155 + max(0, v.co.z-1.1)*.12 and v.co.z > .62 and not (v.co.z < 1.0 and abs(v.co.x) < .19)], context="VERTS")
        bm.to_mesh(o.data); bm.free()
    for v in o.data.vertices: v.co = M @ pose(v.co)
SP = {"knee": ((-.09, -.03, .49), .13, PAIN), "hip": ((-.15, .02, .93), .15, CAUSE), "foot": ((-.085, -.005, .075), .11, CAUSE), "back": ((-.04, .09, 1.06), .15, CAUSE)}
STEP = {"skin": (), "bare": (), "s1": ("knee",), "s2": ("knee", "hip", "foot"), "s3": ("knee", "hip", "foot", "back")}
W, H = cfg["size"]; cam = cfg["camera"]
cd = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cd); S.collection.objects.link(co); S.camera = co
co.matrix_world = Matrix(cam["matrix"]); cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36; cd.lens = cam["f"] / W * 36; cd.clip_start = .05
S.render.resolution_x, S.render.resolution_y = cfg.get("render", [W, H]); S.render.film_transparent = True
S.render.engine = "BLENDER_EEVEE"; S.eevee.taa_render_samples = 64; S.view_settings.view_transform = "AgX"; S.render.image_settings.color_mode = "RGBA"
w = S.world or bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True
bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground"); bg.inputs[0].default_value = rgb("#f4eee6"); bg.inputs[1].default_value = .32
for loc, e in (((-3, -2.5, 2.4), 330), ((2.5, -2, 2), 60)):
    d = bpy.data.lights.new("l", "AREA"); d.energy = e; d.size = 2.5; o = bpy.data.objects.new("l", d); S.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (Vector((-.8, 0, 0)) - o.location).to_track_quat("-Z", "Y").to_euler()
for st in states:
    gl = [(M @ pose(SP[k][0]), SP[k][1], SP[k][2], 1) for k in STEP[st]]
    bone, mus = mat("bone", "#f3eadc", .45, gl or None), mat("mus", "#b5583f", .42, gl or None)
    for o in [o for o in S.objects if o.type == "MESH"]:
        o.hide_render = (o.name == "skin") != (st == "skin"); o.data.materials.clear()
        o.data.materials.append(bone if o.name.endswith(("bone", "bones")) else mus)
    S.render.filepath = str(out / f"{st}.png"); bpy.ops.render.render(write_still=True)
