// "Inde i knæet": interactive knee-joint close-up.
// Bones: BodyParts3D (© DBCLS, CC BY 4.0). Menisci, ligaments and tendons: modelled in Blender
// from measured bone landmarks (3d/knee/build_knee.py). Illustration, to be checked by Caspar.
// glTF frame: joint centre at origin, Y up, front of the knee = +Z, lateral = -X.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { DRACOLoader } from "three/addons/loaders/DRACOLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const COL = { bone: "#f4ebdf", meniscus: "#c98a6b", ligament: "#b9a57e", tendon: "#d8c6aa", pain: "#d4482a" };

// what each tab shows: highlighted parts, bone opacity (x-ray where needed), camera
export const VIEWS = {
  menisk:   { parts: /^meniscus/, bones: { femur: 0.12, patella: 0.1, tibia: 1, fibula: 1 }, cam: [V(0.075, 0.085, 0.16), V(0, -0.006, 0), 30] },
  korsbaand:{ parts: /^ligament_(acl|pcl)/, bones: { femur: 0.22, patella: 0.1, tibia: 0.55, fibula: 1 }, cam: [V(0.11, 0.035, 0.2), V(0, 0.008, 0), 30] },
  ledbaand: { parts: /^ligament_(mcl|lcl)/, bones: { femur: 1, patella: 1, tibia: 1, fibula: 1 }, cam: [V(-0.24, 0.03, 0.09), V(0, -0.004, 0), 30] },
  knaeskal: { parts: /^(patella|tendon_)/, bones: { femur: 1, patella: 1, tibia: 1, fibula: 1 }, cam: [V(0.06, 0.04, 0.25), V(0, 0.01, 0), 30] },
};

const DIST = 1.85; // framing: pull every view back a bit so the whole joint fits
const camGoal = new THREE.Vector3();

const kindOf = (n) => n.startsWith("meniscus") ? "meniscus" : n.startsWith("ligament") ? "ligament" : n.startsWith("tendon") ? "tendon" : "bone";

export function initKnee3D(canvas) {
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  } catch (e) {
    canvas.closest(".knee-stage")?.classList.add("no-webgl");
    return { setView() {} };
  }
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping;

  const scene = new THREE.Scene();
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.45;
  scene.add(new THREE.HemisphereLight(0xfff4e6, 0x3a2a20, 0.7));
  const key = new THREE.DirectionalLight(0xfff1e2, 2.2); key.position.set(-0.4, 0.6, 0.6); scene.add(key);
  const rim = new THREE.DirectionalLight(0xffc9a0, 2.4); rim.position.set(0.4, 0.3, -0.6); scene.add(rim);

  const camera = new THREE.PerspectiveCamera(30, 1, 0.01, 5);
  const root = new THREE.Group(); scene.add(root);
  const parts = []; // { mesh, name, kind, mat, base }

  let view = "menisk";
  const camPos = VIEWS[view].cam[0].clone(), camLook = VIEWS[view].cam[1].clone();
  let ready = false;

  const draco = new DRACOLoader().setDecoderPath(new URL("./vendor/addons/libs/draco/gltf/", import.meta.url).href);
  new GLTFLoader().setDRACOLoader(draco).load(new URL("./assets/3d/knee.glb", import.meta.url).href, (gltf) => {
    gltf.scene.traverse((o) => {
      if (!o.isMesh) return;
      const name = o.name.replace(/[._]\d+$/, "");
      const kind = kindOf(name);
      const base = new THREE.Color(COL[kind]);
      const mat = new THREE.MeshStandardMaterial({
        color: base.clone(), roughness: kind === "bone" ? 0.6 : 0.42, transparent: true, opacity: 1,
        emissive: new THREE.Color(COL.pain), emissiveIntensity: 0,
      });
      o.material = mat;
      o.renderOrder = kind === "bone" ? 2 : 1; // soft tissue first, x-ray bones on top
      parts.push({ mesh: o, name, kind, mat, base, hl: 0 });
    });
    root.add(gltf.scene);
    ready = true;
    canvas.classList.add("ready");
  });

  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(canvas);
  resize();

  // drag to turn the knee (horizontal only, so vertical swipes still scroll the page)
  let yaw = 0, yawTarget = 0, dragging = false, lastX = 0;
  canvas.addEventListener("pointerdown", (e) => { dragging = true; lastX = e.clientX; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener("pointermove", (e) => { if (!dragging) return; yawTarget += (e.clientX - lastX) * 0.012; lastX = e.clientX; });
  const stop = () => { dragging = false; };
  canvas.addEventListener("pointerup", stop); canvas.addEventListener("pointercancel", stop);

  let visible = false;
  new IntersectionObserver(([en]) => { visible = en.isIntersecting; }, { rootMargin: "150px" }).observe(canvas);

  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const timer = new THREE.Timer();
  const pain = new THREE.Color(COL.pain), tmp = new THREE.Color();

  function frame() {
    requestAnimationFrame(frame);
    timer.update();
    const dt = Math.min(timer.getDelta(), 0.05), t = timer.getElapsed();
    if (!visible || !ready) return;
    const S = VIEWS[view];
    const k = reduce ? 1 : 1 - Math.exp(-dt * 3);

    for (const p of parts) {
      const on = S.parts.test(p.name);
      p.hl += ((on ? 1 : 0) - p.hl) * k;
      const targetOpacity = p.kind === "bone" ? (S.bones[p.name] ?? 1) : (on ? 1 : 0.85);
      p.mat.opacity += (targetOpacity - p.mat.opacity) * k;
      p.mat.depthWrite = p.mat.opacity > 0.9;
      // highlighted structure: pain colour + soft pulse
      const glow = p.hl * (reduce ? 1 : 0.85 + 0.15 * Math.sin(t * 3));
      p.mat.color.copy(p.base).lerp(tmp.copy(pain), p.kind === "bone" ? p.hl * 0.35 : p.hl);
      p.mat.emissiveIntensity = glow * 0.35;
    }

    camGoal.copy(S.cam[0]).sub(S.cam[1]).multiplyScalar(DIST).add(S.cam[1]);
    camPos.lerp(camGoal, k);
    camLook.lerp(S.cam[1], k);
    yaw += (yawTarget - yaw) * (reduce ? 1 : 1 - Math.exp(-dt * 8));
    const idle = reduce || dragging ? 0 : Math.sin(t * 0.4) * 0.18;
    const off = camPos.clone().sub(camLook).applyAxisAngle(THREE.Object3D.DEFAULT_UP, yaw + idle);
    camera.position.copy(camLook).add(off);
    camera.fov = S.cam[2] * (camera.aspect < 0.9 ? 1.25 : 1);
    camera.updateProjectionMatrix();
    camera.lookAt(camLook);
    renderer.render(scene, camera);
  }
  frame();

  return {
    setView(v) {
      if (!VIEWS[v]) return;
      view = v;
      yawTarget = Math.round(yawTarget / (Math.PI * 2)) * Math.PI * 2; // reset any drag to the designed angle
    },
  };
}
