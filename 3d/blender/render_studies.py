"""Material + storytelling studies on the BodyParts3D base scene.

blender -b 3d/blender/base.blend -P 3d/blender/render_studies.py -- [looks] [shots] [width]
  looks: comma list of porcelain,clay,xray   (default all)
  shots: comma list of full,knee,chain       (default all)
Renders to 3d/renders/<look>_<shot>.png (transparent background).
"""
import bpy, sys, json, math
from pathlib import Path
from mathutils import Vector

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "renders"
OUT.mkdir(exist_ok=True)
meta = json.loads((HERE / "base_meta.json").read_text())
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
LOOKS = (argv[0] if len(argv) > 0 else "porcelain,clay,xray").split(",")
SHOTS = argv[1].split(",") if len(argv) > 1 and argv[1] != "all" else None
WIDTH = int(argv[2]) if len(argv) > 2 else 1600

def hexrgb(h, a=1.0):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, a)

# palette matches the "Varm" website mood
PAIN = "#d4482a"     # terracotta-red: where it hurts
CAUSE = "#7c8a52"    # olive/sage: where the cause may sit
LOOK_DEF = {
    "porcelain": {"skin": ("shell", "#f6e8d8", 0.55), "bone": ("solid", "#efe3d1", 0.45, 0.25), "muscle": ("solid", "#b86b50", 0.42, 0.15)},
    "clay":      {"skin": None,                        "bone": ("solid", "#dcc3a6", 0.8, 0.0),  "muscle": ("solid", "#cfae8c", 0.75, 0.0)},
    "xray":      {"skin": ("shell", "#c9a98c", 0.9),   "bone": ("solid", "#f7efe4", 0.55, 0.35), "muscle": ("ghost", "#c27a5c", 0.22)},
}
# hot spots in world space (right side of body = -X, front = -Y)
SPOTS = {
    "knee": ((-0.09, -0.03, 0.49), 0.085),
    "hip":  ((-0.15, 0.02, 0.93), 0.11),
    "foot": ((-0.085, -0.005, 0.075), 0.075),
    "back": ((0.0, 0.09, 1.03), 0.10),
}
SHOT_DEF = {
    # the four steps of the site's scroll story
    # glow: region -> (color, strength); warp = local magnification of the painful knee
    "1-knee":  {"glow": {"knee": (PAIN, 3.5)}, "warp": 1.3,
                "cam": ((-0.85, -1.3, 0.66), (-0.08, 0.0, 0.5), 80)},
    "2-chain": {"glow": {"knee": (PAIN, 2.2), "hip": (CAUSE, 0.9), "foot": (CAUSE, 0.9)}, "warp": 1.12,
                "cam": ((-2.9, -1.35, 0.85), (-0.06, 0.0, 0.55), 92)},
    "3-ankle": {"glow": {"knee": (PAIN, 1.4), "foot": (CAUSE, 1.2)}, "warp": 1.08,
                "cam": ((-1.0, -1.35, 0.32), (-0.08, 0.0, 0.22), 66)},
    "4-whole": {"glow": {"knee": (PAIN, 2.2), "hip": (CAUSE, 0.85), "foot": (CAUSE, 0.85), "back": (CAUSE, 0.85)}, "warp": 1.0,
                "cam": ((-1.6, -3.7, 1.05), (0.0, 0.0, 0.86), 78)},
}
KNEE = Vector(SPOTS["knee"][0])

scene = bpy.context.scene
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scene.render.engine = eng
        break
    except TypeError:
        continue
scene.render.film_transparent = True
scene.render.resolution_x = WIDTH
scene.render.resolution_y = int(WIDTH * 1.25)
scene.view_settings.view_transform = "Standard"
scene.eevee.taa_render_samples = 64
for attr, val in (("use_raytracing", True), ("use_shadows", True)):
    if hasattr(scene.eevee, attr):
        setattr(scene.eevee, attr, val)

# world: soft warm ambient
world = bpy.data.worlds.new("world") if not scene.world else scene.world
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = hexrgb("#f2e9dd")
bg.inputs[1].default_value = 0.32

# lights
def area(name, loc, rot, energy, size, color="#fff3e6"):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.size, d.color = energy, size, hexrgb(color)[:3]
    o = bpy.data.objects.new(name, d)
    o.location, o.rotation_euler = loc, [math.radians(a) for a in rot]
    scene.collection.objects.link(o)
area("key", (-2.2, -2.6, 2.6), (55, 0, -40), 240, 2.2)
area("fill", (2.4, -2.0, 1.2), (75, 0, 50), 70, 3.0, "#ffe9d6")
area("rim", (0.6, 2.6, 2.2), (-60, 0, 170), 300, 1.4, "#ffd9b8")

# camera
cam_data = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

def look_at(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

# --- materials -------------------------------------------------------------
def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return m, nt, out

def set_blend(m):
    for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
        if hasattr(m, attr):
            try:
                setattr(m, attr, val)
                break
            except TypeError:
                pass
    if hasattr(m, "use_backface_culling"):
        m.use_backface_culling = True

def add_glow(nt, bsdf, glow, base_color):
    """glow: list of (point, radius, hex, strength). Drives Emission + tints base colour near the spots."""
    if not glow:
        return
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    acc = None
    for (pt, rad, col, strength) in glow:
        d = nt.nodes.new("ShaderNodeVectorMath"); d.operation = "DISTANCE"
        d.inputs[1].default_value = pt
        nt.links.new(geo.outputs["Position"], d.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHERSTEP"
        mr.inputs["From Min"].default_value = rad; mr.inputs["From Max"].default_value = rad * 0.25
        nt.links.new(d.outputs["Value"], mr.inputs["Value"])
        mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MIX"
        mul.inputs["A"].default_value = (0, 0, 0, 1); mul.inputs["B"].default_value = [c * strength for c in hexrgb(col)[:3]] + [1]
        nt.links.new(mr.outputs["Result"], mul.inputs["Factor"])
        tint = nt.nodes.new("ShaderNodeMix"); tint.data_type = "RGBA"
        tint.inputs["A"].default_value = hexrgb(base_color); tint.inputs["B"].default_value = hexrgb(col)
        nt.links.new(mr.outputs["Result"], tint.inputs["Factor"])
        if acc is None:
            acc, base_out = mul.outputs["Result"], tint.outputs["Result"]
        else:
            add = nt.nodes.new("ShaderNodeMix"); add.data_type = "RGBA"; add.blend_type = "ADD"
            add.inputs["Factor"].default_value = 1.0
            nt.links.new(acc, add.inputs["A"]); nt.links.new(mul.outputs["Result"], add.inputs["B"])
            acc = add.outputs["Result"]
            # tint base toward the last spot colour too
            t2 = nt.nodes.new("ShaderNodeMix"); t2.data_type = "RGBA"
            nt.links.new(mr.outputs["Result"], t2.inputs["Factor"])
            nt.links.new(base_out, t2.inputs["A"]); t2.inputs["B"].default_value = hexrgb(col)
            base_out = t2.outputs["Result"]
    nt.links.new(acc, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    nt.links.new(base_out, bsdf.inputs["Base Color"])


def solid(name, color, rough, sss, glow=None):
    m, nt, out = new_mat(name)
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = hexrgb(color)
    p.inputs["Roughness"].default_value = rough
    if sss:
        p.inputs["Subsurface Weight"].default_value = sss
        p.inputs["Subsurface Radius"].default_value = (0.6, 0.3, 0.2)
        p.inputs["Subsurface Scale"].default_value = 0.01
    p.inputs["Coat Weight"].default_value = 0.15
    add_glow(nt, p, glow, color)
    nt.links.new(p.outputs[0], out.inputs[0])
    return m

def shell(name, color, rim_strength, glow=None):
    """Fresnel glass shell: transparent where facing camera, warm rim at silhouette."""
    m, nt, out = new_mat(name)
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.35
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = 1.0; ramp.color_ramp.elements[1].color = (rim_strength,) * 3 + (1,)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = hexrgb(color)
    p.inputs["Roughness"].default_value = 0.35
    p.inputs["Emission Color"].default_value = hexrgb(color)
    p.inputs["Emission Strength"].default_value = 0.25
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lw.outputs["Facing"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(p.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    set_blend(m)
    return m

def ghost(name, color, alpha, glow=None):
    m, nt, out = new_mat(name)
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = hexrgb(color)
    p.inputs["Alpha"].default_value = alpha
    p.inputs["Roughness"].default_value = 0.5
    add_glow(nt, p, glow, color)
    nt.links.new(p.outputs[0], out.inputs[0])
    set_blend(m)
    return m

def make(spec, name, glow=None):
    if spec is None:
        return None
    kind = spec[0]
    if kind == "solid":
        return solid(name, spec[1], spec[2], spec[3], glow)
    if kind == "shell":
        return shell(name, spec[1], spec[2], glow)
    if kind == "ghost":
        return ghost(name, spec[1], spec[2], glow)

# --- knee magnifier (Warp modifier: scales geometry around the knee with soft falloff) ---
e_from = bpy.data.objects.new("warp_from", None); e_from.location = KNEE
e_to = bpy.data.objects.new("warp_to", None); e_to.location = KNEE
scene.collection.objects.link(e_from); scene.collection.objects.link(e_to)
for ob in [o for o in scene.objects if o.type == "MESH"]:
    w = ob.modifiers.new("magnify", "WARP")
    w.object_from, w.object_to = e_from, e_to
    w.falloff_radius = 0.17
    w.falloff_type = "SMOOTH"
    w.use_volume_preserve = False

GROUPS = {o.name: o for o in scene.objects if o.type == "MESH"}

def kind_of(gname):
    if gname == "skin":
        return "skin"
    return "bone" if gname.endswith("bone") or gname == "bones" else "muscle"

SHOTS = SHOTS or list(SHOT_DEF)
for look in LOOKS:
    L = LOOK_DEF[look]
    for shot in SHOTS:
        S = SHOT_DEF[shot]
        for gname, ob in GROUPS.items():
            kind = kind_of(gname)
            region = gname.split("_")[0] if "_" in gname else None
            glow = None if kind == "skin" else [(SPOTS[r][0], SPOTS[r][1], c, st) for r, (c, st) in S["glow"].items()]
            spec = L[kind]
            # in the x-ray look, the muscles of the story chain become solid so they read clearly
            if look == "xray" and kind == "muscle" and region and region in S["glow"]:
                spec = ("solid", "#c27a5c", 0.5, 0.1)
            mat = make(spec, f"{look}_{shot}_{gname}", glow)
            ob.hide_render = mat is None
            ob.data.materials.clear()
            if mat:
                ob.data.materials.append(mat)
        e_to.scale = (S["warp"],) * 3
        pos, tgt, lens = S["cam"]
        cam.location = pos
        look_at(cam, tgt)
        cam_data.lens = lens
        scene.render.filepath = str(OUT / f"{look}_{shot}.png")
        print("render", look, shot, flush=True)
        bpy.ops.render.render(write_still=True)

bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "studies.blend"), compress=True)
