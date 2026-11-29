"""Print landmarks of BodyParts3D right knee bones (metres, BP3D frame: Z up, front -Y, body right = -X)."""
import bpy, sys
import numpy as np
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "source/bodyparts3d/obj/partof_BP3D_4.0_obj_99"
BONES = {"femur": "FJ3365", "tibia": "FJ3387", "fibula": "FJ3366", "patella": "FJ3381"}
bpy.ops.wm.read_factory_settings(use_empty=True)
V = {}
for k, f in BONES.items():
    bpy.ops.wm.obj_import(filepath=str(P / f"{f}.obj"), forward_axis="Y", up_axis="Z", global_scale=0.001)
    o = bpy.context.selected_objects[0]; o.name = k
    V[k] = np.array([o.matrix_world @ v.co for v in o.data.vertices])
    print(k, len(V[k]), "min", V[k].min(0).round(4), "max", V[k].max(0).round(4))
t = V["tibia"]; ztop = t[:, 2].max()
plat = t[t[:, 2] > ztop - 0.012]
cx = (plat[:, 0].min() + plat[:, 0].max()) / 2
print("tibia top z", round(ztop, 4), "plateau x", plat[:, 0].min().round(4), plat[:, 0].max().round(4), "y", plat[:, 1].min().round(4), plat[:, 1].max().round(4), "cx", round(cx, 4))
for name, sel in (("x<cx (lateral, body right=-x)", plat[:, 0] < cx), ("x>cx (medial)", plat[:, 0] > cx)):
    q = plat[sel]; print(" ", name, "n", len(q), "x", q[:, 0].min().round(4), q[:, 0].max().round(4), "y", q[:, 1].min().round(4), q[:, 1].max().round(4), "z mean", q[:, 2].mean().round(4))
f = V["femur"]; zb = f[:, 2].min()
low = f[f[:, 2] < zb + 0.015]
print("femur bottom z", round(zb, 4))
for name, sel in (("lat condyle", low[:, 0] < cx), ("med condyle", low[:, 0] > cx)):
    q = low[sel]; i = q[:, 2].argmin(); print(" ", name, "lowest", q[i].round(4), "x", q[:, 0].min().round(4), q[:, 0].max().round(4))
band = f[(f[:, 2] > zb + 0.02) & (f[:, 2] < zb + 0.05)]
print("femur epicondyles: lateral x", band[:, 0].min().round(4), "medial x", band[:, 0].max().round(4), "y range", band[:, 1].min().round(4), band[:, 1].max().round(4))
fi = V["fibula"]; i = fi[:, 2].argmax(); print("fibula head top", fi[i].round(4))
pa = V["patella"]; print("patella lowest", pa[pa[:, 2].argmin()].round(4), "highest", pa[pa[:, 2].argmax()].round(4), "front y", pa[:, 1].min().round(4))
front = t[(t[:, 2] < ztop - 0.03) & (t[:, 2] > ztop - 0.07)]
i = front[:, 1].argmin(); print("tibial tuberosity (most anterior 3-7cm below plateau)", front[i].round(4))
