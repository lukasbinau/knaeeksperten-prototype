"""Blend the anatomy renders into the photo: python photo_layers.py <photo.json> <photo> <renderdir> <outdir> [phone photo]"""
import sys, json, cv2, numpy as np
from pathlib import Path
cfg = json.load(open(sys.argv[1])); rd, out = Path(sys.argv[3]), Path(sys.argv[4]); out.mkdir(parents=True, exist_ok=True)
photo0 = cv2.imread(sys.argv[2]); W, H = cfg["size"]; K = cfg["render"][0] / W; RW, RH = cfg["render"]
poly = lambda pts: cv2.fillPoly(np.zeros((H, W), np.uint8), [np.array(q, np.int32) for q in (pts if isinstance(pts[0][0], list) else [pts])], 255)
# exact body outline: traced polygon, tightened on the picture
rough = poly(cfg["body"]); k = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
gc = np.full((H, W), cv2.GC_BGD, np.uint8); gc[cv2.dilate(rough, k(11)) > 0] = cv2.GC_PR_BGD; gc[rough > 0] = cv2.GC_PR_FGD; gc[cv2.erode(rough, k(13)) > 0] = cv2.GC_FGD
cv2.grabCut(photo0, gc, None, np.zeros((1, 65)), np.zeros((1, 65)), 4, cv2.GC_INIT_WITH_MASK)
body = np.where((gc == 1) | (gc == 3), 255, 0).astype(np.uint8)
body = cv2.morphologyEx(cv2.morphologyEx(body, cv2.MORPH_OPEN, k(7)), cv2.MORPH_CLOSE, k(7)); body = np.where(cv2.dilate(rough, k(5)) > 0, body, 0).astype(np.uint8); body |= rough
# control points: given ones + outline of the rendered skin vs outline of the patient, column by column
skin = cv2.resize(cv2.imread(str(rd/"skin.png"), cv2.IMREAD_UNCHANGED)[..., 3], (W, H), interpolation=cv2.INTER_AREA) > 127
src, dst = [p[0] for p in cfg["warp"]], [p[1] for p in cfg["warp"]]
for x in cfg["cols"]["both"]:
    a, b = np.where(skin[:, x])[0], np.where(body[:, x])[0]; src += [[x, int(a[0])], [x, int(a[-1])]]; dst += [[x, int(b[0])], [x, int(b[-1])]]
for x in cfg["cols"]["top"]: src += [[x, int(np.where(skin[:, x])[0][0])]]; dst += [[x, int(np.where(body[:, x])[0][0])]]
src += [p[0] for p in cfg["edge"]]; dst += [p[1] for p in cfg["edge"]]
src, dst = np.array(src, float), np.array(dst, float)
U = lambda a, b: (lambda r2: np.where(r2 > 0, r2*np.log(r2+1e-9), 0))(((a[:, None]-b[None])**2).sum(-1))
n = len(dst); A = np.zeros((n+3, n+3)); A[:n, :n] = U(dst, dst) + np.eye(n)*3000; P = np.c_[np.ones(n), dst]; A[:n, n:] = P; A[n:, :n] = P.T
C = np.linalg.solve(A, np.r_[src-dst, np.zeros((3, 2))])                       # backward map photo -> render
g = np.stack(np.meshgrid(np.arange(0, W+8, 8), np.arange(0, H+8, 8)), -1).astype(float); q = g.reshape(-1, 2)
D = (U(q, dst)@C[:n] + np.c_[np.ones(len(q)), q]@C[n:]).reshape(g.shape)
Xo, Yo = np.meshgrid(np.arange(RW)/K, np.arange(RH)/K); di = [cv2.remap(D[..., i].astype(np.float32), (Xo/8).astype(np.float32), (Yo/8).astype(np.float32), cv2.INTER_LINEAR) for i in (0, 1)]
mx, my = ((Xo+di[0])*K).astype(np.float32), ((Yo+di[1])*K).astype(np.float32)
big = lambda m, s: cv2.GaussianBlur(cv2.resize(m, (RW, RH), interpolation=cv2.INTER_CUBIC), (0, 0), s).astype(np.float32)/255
photo = cv2.resize(photo0, (RW, RH), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
bm = big(body, 2.2)*(1-big(poly(cfg["front"]), 2.2)); fade = np.clip((Xo-cfg["fade"][0])/(cfg["fade"][1]-cfg["fade"][0]), 0, 1); fade = fade*fade*(3-2*fade)
L = cv2.cvtColor(photo.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32); wb = cv2.GaussianBlur(bm, (0, 0), 40)+1e-3
L = cv2.GaussianBlur(L, (0, 0), 7); shade = np.clip(L/(cv2.GaussianBlur(L*bm, (0, 0), 40)/wb+1), .82, 1.14)[..., None]
glass = np.array([206, 218, 230], np.float32)*shade*.97                         # the body as warm frosted glass
edge = np.clip(bm - cv2.GaussianBlur(bm, (0, 0), 16), 0, 1)[..., None]*1.1; glass = glass*(1-edge)+255*edge
def grade(im):                                                                # lift and warm the picture a little
    x = np.clip(im, 0, 255)/255; return 255*np.clip(x**.74*np.array([.965, .995, 1.015], np.float32), 0, 1)
a = (bm*fade)[..., None]*.92
overlay = {}                                                                     # step -> picture of the inside, blended in by a
for s in ("s1", "s2", "s3"):
    r = cv2.remap(cv2.imread(str(rd/f"{s}.png"), cv2.IMREAD_UNCHANGED).astype(np.float32), mx, my, cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0)); al = r[..., 3:]/255
    overlay[s] = np.clip(glass*(1-al*.94) + r[..., :3]*al*.94, 0, 255)
def export(kind, base, size, T=None):
    """T: 2x3 matrix from big-photo pixels to base pixels (None = same framing)"""
    h, w = base.shape[:2]; fit = lambda im: im if T is None else cv2.warpAffine(im, T, (w, h), flags=cv2.INTER_AREA)
    A = fit(a[..., 0])[..., None]
    for s in ("photo", "s1", "s2", "s3"):
        im = base if s == "photo" else base*(1-A) + fit(overlay[s])*A
        cv2.imwrite(str(out/f"{kind}-{s}.png"), cv2.resize(np.clip(grade(im), 0, 255), size, interpolation=cv2.INTER_AREA).astype(np.uint8))
export("wide", photo, (2400, 1350)); show = lambda n, p, w, h: print(n, {k: [round(100*x/w, 2), round(100*y/h, 2)] for k, (x, y) in p.items()})
show("wide %", cfg["joints"], W, H)
if len(sys.argv) > 5:                                                            # phone photo = same shot extended: find how it maps
    ph = cv2.imread(sys.argv[5]); PW, PH = 1440, 2880; h2 = round(ph.shape[0]*PW/ph.shape[1])
    big2 = cv2.resize(ph, (PW, h2), interpolation=cv2.INTER_LANCZOS4)           # never stretch: a shorter picture gets more wall on top
    big2 = cv2.copyMakeBorder(big2, PH-h2, 0, 0, 0, cv2.BORDER_REFLECT_101) if h2 < PH else big2[h2-PH:]
    sf = cv2.SIFT_create(6000); ka, da = sf.detectAndCompute(cv2.cvtColor(photo0, 6), None); kb, db = sf.detectAndCompute(cv2.cvtColor(big2, 6), None)
    good = [m for m, n in cv2.BFMatcher().knnMatch(da, db, 2) if m.distance < .72*n.distance]
    pa, pb = np.float32([ka[m.queryIdx].pt for m in good]), np.float32([kb[m.trainIdx].pt for m in good])
    on = cv2.dilate(rough, k(41))[np.clip(pa[:, 1].astype(int), 0, H-1), np.clip(pa[:, 0].astype(int), 0, W-1)] > 0
    T, inl = cv2.estimateAffine2D(pa[on], pb[on], ransacReprojThreshold=4); print("phone match", int(inl.sum()), "of", int(on.sum()), T.round(3).tolist())
    show("tall %", {n: (T @ [x, y, 1]).tolist() for n, (x, y) in cfg["joints"].items()}, PW, PH)
    T2 = T.copy(); T2[:, :2] /= K; export("tall", big2.astype(np.float32), (PW, PH), T2)
v = photo0.copy(); cv2.drawContours(v, cv2.findContours(body, 0, 2)[0], -1, (0, 255, 0), 1); cv2.polylines(v, [np.array(q, np.int32) for q in cfg["front"]], True, (0, 0, 255), 1); cv2.imwrite(str(out/"outline.png"), v)
