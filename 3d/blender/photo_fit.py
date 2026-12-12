"""Solve the camera of a photo from marked body points: python photo_fit.py <photo.json>"""
import sys, json, math, numpy as np
p = sys.argv[1]; cfg = json.load(open(p)); W, H = cfg["size"]
def sm(a, b, x): t = max(0, min(1, (x-a)/(b-a))); return t*t*(3-2*t)
def stage(c):                                   # must mirror pose() + M in photo_anatomy.py
    x, y, z = c; w = 1 - sm(.05, .13, z)
    if w > 0:
        a = math.radians(cfg.get("foot", 15))*w; dy, dz = y-.01, z-.085; y, z = .01+dy*math.cos(a)-dz*math.sin(a), .085+dy*math.sin(a)+dz*math.cos(a)
    y -= .055*(1-sm(.35, .95, z)); return [-z, x, y]
names = list(cfg["points"]); P3 = np.array([stage(cfg["points"][n]["body"]) for n in names]); P2 = np.array([cfg["points"][n]["photo"] for n in names], float)
w = np.array([cfg["points"][n].get("w", 1) for n in names])
def R(yaw, pitch, roll):                        # camera looks along -Z, Y up
    cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
    Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]]); Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]); Rr = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return Rz @ Rx @ Rr
def proj(q, X=P3):
    C = (X - q[:3]) @ R(*q[3:6]); f = math.exp(q[6]); return np.c_[W/2 + f*C[:, 0]/-C[:, 2], H/2 - f*C[:, 1]/-C[:, 2]]
def res(q): return np.r_[((proj(q)-P2)*w[:, None]).ravel(), (math.exp(q[6])/W*36-40)*.25]   # weak preference for ~40 mm
best = None
for x0 in (-.3, .3, .9):
    for y0 in (-2.2, -3.2):
        q = np.array([x0, y0, 1.1, math.atan2(.8+x0, -y0), math.radians(72), 0, math.log(W*1.1)]); lam = 1e-2; r = res(q)
        for _ in range(400):
            J = np.array([(res(q+np.eye(7)[i]*1e-5)-r)/1e-5 for i in range(7)]).T; A = J.T@J
            d = np.linalg.solve(A+lam*np.diag(np.diag(A)+1e-9), -J.T@r); r2 = res(q+d)
            if r2@r2 < r@r: q, r, lam = q+d, r2, lam*.5
            else: lam *= 3
            if lam > 1e12: break
        if best is None or r@r < best[0]: best = (r@r, q)
q = best[1]; Mx = np.eye(4); Mx[:3, :3] = R(*q[3:6]); Mx[:3, 3] = q[:3]
cfg["camera"] = {"matrix": Mx.tolist(), "f": math.exp(q[6])}
pp = proj(q)
for n, a in zip(names, pp): cfg["points"][n]["fit"] = [round(float(v), 1) for v in a]; print(f"{n:10} photo {cfg['points'][n]['photo']} fit {a.round()} off {np.hypot(*(a-cfg['points'][n]['photo'])):.0f}px")
print("camera", q[:3].round(2), "lens mm", round(math.exp(q[6])/W*36)); json.dump(cfg, open(p, "w"), indent=1)
