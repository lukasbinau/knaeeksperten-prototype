// "Lys røntgen" anatomy scene for the sladrehank (tell-tale) scroll story.
// Model: BodyParts3D (© DBCLS, CC BY 4.0), prepared in Blender (3d/blender/export_web.py).
// glTF space: Y up, figure faces +Z, body's right side = -X.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { DRACOLoader } from "three/addons/loaders/DRACOLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const V = (x, y, z) => new THREE.Vector3(x, y, z);

// hot spots (world space) and their radius
const SPOTS = {
  knee: { p: V(-0.09, 0.49, 0.03), r: 0.085 },
  hip:  { p: V(-0.15, 0.93, -0.02), r: 0.11 },
  foot: { p: V(-0.085, 0.075, 0.005), r: 0.075 },
  back: { p: V(0.0, 1.03, -0.09), r: 0.10 },
};
const KEYS = ["knee", "hip", "foot", "back"];
const KNEE = SPOTS.knee.p;

// lens = Blender focal length (36 mm sensor fitted to the frame height)
const STEPS = [
  { glow: { knee: 1 },                                solid: { knee: 1 },                                warp: 1.3,  cam: [V(-0.85, 0.66, 1.3),  V(-0.08, 0.5, 0),  80], pulse: 0, orbit: 0 },
  { glow: { knee: .65, hip: .55, foot: .55 },         solid: { knee: 1, hip: 1, foot: 1 },               warp: 1.12, cam: [V(-2.9, 0.85, 1.35),  V(-0.06, 0.55, 0), 92], pulse: 0, orbit: 0 },
  { glow: { knee: .45, foot: .8 },                    solid: { knee: 1, foot: 1 },                       warp: 1.08, cam: [V(-1.0, 0.32, 1.35),  V(-0.08, 0.22, 0), 66], pulse: 1, orbit: 0 },
  { glow: { knee: .65, hip: .5, foot: .5, back: .5 }, solid: { knee: 1, hip: 1, foot: 1, back: 1 },      warp: 1.0,  cam: [V(-1.6, 1.05, 3.7),   V(0, 0.86, 0),     78], pulse: 0, orbit: 1 },
];

const LABELS = {
  da: { knee: "Smerte: knæ", hip: "Hofte", foot: "Fod & ankel", footOld: "Gammel forstuvning", back: "Lænd" },
  en: { knee: "Pain: knee", hip: "Hip", foot: "Foot & ankle", footOld: "Old ankle sprain", back: "Lower back" },
};

const PALETTE = { skin: "#c9a98c", bone: "#f7efe4", muscle: "#c27a5c", pain: "#d4482a", cause: "#7c8a52" };

// x1.12: a touch wider than the Blender stills so the labels have room
const lensToFov = (mm) => THREE.MathUtils.radToDeg(2 * Math.atan(18 / mm)) * 1.12;
const cssVar = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

// ---- shared uniforms: magnifier + glow ------------------------------------
const U = {
  uKnee: { value: KNEE.clone() },
  uWarp: { value: 1.0 },
  uWarpR: { value: 0.17 },
  uSpotPos: { value: [...KEYS.map((k) => SPOTS[k].p.clone()), V(0, -9, 0)] },
  uSpotR: { value: [...KEYS.map((k) => SPOTS[k].r), 0.05] },
  uSpotCol: { value: [...KEYS.map(() => new THREE.Color()), new THREE.Color()] },
  uSpotI: { value: [0, 0, 0, 0, 0] },
  uTime: { value: 0 },
};

const GLSL_WARP_DECL = /* glsl */ `
  uniform vec3 uKnee; uniform float uWarp; uniform float uWarpR;
  varying vec3 vGP;
`;
const GLSL_WARP = /* glsl */ `
  {
    vec3 d = transformed - uKnee;
    float f = 1.0 - smoothstep(0.0, uWarpR, length(d));
    transformed = uKnee + d * (1.0 + (uWarp - 1.0) * f);
  }
  vGP = transformed;
`;
const GLSL_GLOW_DECL = /* glsl */ `
  uniform vec3 uSpotPos[5]; uniform float uSpotR[5]; uniform vec3 uSpotCol[5]; uniform float uSpotI[5]; uniform float uTime;
  varying vec3 vGP;
  // returns emission; tintCol = weighted average spot colour, tint = how much to blend toward it
  vec3 glowAt(vec3 p, out float tint, out vec3 tintCol) {
    vec3 g = vec3(0.0); float ws = 0.0; tint = 0.0; tintCol = vec3(0.0);
    for (int i = 0; i < 5; i++) {
      float d = distance(p, uSpotPos[i]);
      float pulse = 0.88 + 0.12 * sin(uTime * 2.6 + float(i) * 1.9);
      float w = (1.0 - smoothstep(uSpotR[i] * 0.25, uSpotR[i], d)) * uSpotI[i] * pulse;
      g += uSpotCol[i] * w;
      tintCol += uSpotCol[i] * w; ws += w;
      tint = max(tint, clamp(w, 0.0, 1.0));
    }
    tintCol /= max(ws, 1e-4);
    return g;
  }
`;

// Patch a MeshStandardMaterial with the magnifier + glow
function patchStandard(mat) {
  mat.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, U);
    shader.vertexShader = GLSL_WARP_DECL + shader.vertexShader.replace("#include <begin_vertex>", "#include <begin_vertex>\n" + GLSL_WARP);
    shader.fragmentShader = GLSL_GLOW_DECL + shader.fragmentShader.replace(
      "#include <emissivemap_fragment>",
      `#include <emissivemap_fragment>
       float tintF; vec3 tintC; vec3 gl = glowAt(vGP, tintF, tintC);
       diffuseColor.rgb = mix(diffuseColor.rgb, tintC, tintF * 0.8);
       totalEmissiveRadiance += gl * 0.7;`
    );
  };
  return mat;
}

// Fresnel glass shell for the skin
function skinMaterial() {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: { ...U, uColor: { value: new THREE.Color(PALETTE.skin) }, uOpacity: { value: 1 } },
    vertexShader: GLSL_WARP_DECL + /* glsl */ `
      varying vec3 vN; varying vec3 vV;
      void main() {
        vec3 transformed = position;
        ${GLSL_WARP}
        vec4 mv = modelViewMatrix * vec4(transformed, 1.0);
        vN = normalize(normalMatrix * normal);
        vV = normalize(-mv.xyz);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor; uniform float uOpacity;
      varying vec3 vN; varying vec3 vV;
      void main() {
        float facing = abs(dot(normalize(vN), normalize(vV)));
        float rim = pow(1.0 - facing, 2.2);
        float light = 0.75 + 0.25 * normalize(vN).y;
        gl_FragColor = vec4(uColor * (0.9 + rim * 0.5) * light, (0.035 + rim * 0.85) * uOpacity);
        #include <colorspace_fragment>
      }`,
  });
}

export function initBody3D(canvas, labelsEl, posterEl) {
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
  } catch (e) {
    document.documentElement.classList.add("no-webgl");
    return { setStep(n) { posterStep(n); }, setTheme() {}, setLang() {} };
  }
  const isMobile = matchMedia("(max-width: 820px)").matches;
  renderer.setPixelRatio(Math.min(devicePixelRatio, isMobile ? 1.5 : 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.0;

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.55;

  scene.add(new THREE.HemisphereLight(0xfff4e6, 0xd9c2a8, 0.9));
  const key = new THREE.DirectionalLight(0xfff1e2, 1.7); key.position.set(-2.2, 2.6, 2.6); scene.add(key);
  const rim = new THREE.DirectionalLight(0xffd9b8, 1.4); rim.position.set(0.6, 2.2, -2.6); scene.add(rim);

  const camera = new THREE.PerspectiveCamera(25, 1, 0.05, 30);
  const camPos = STEPS[0].cam[0].clone();
  const camLook = STEPS[0].cam[1].clone();
  let camFov = lensToFov(STEPS[0].cam[2]);

  // materials
  const boneMat = patchStandard(new THREE.MeshStandardMaterial({ color: PALETTE.bone, roughness: 0.55, metalness: 0 }));
  const ghostMat = patchStandard(new THREE.MeshStandardMaterial({ color: PALETTE.muscle, roughness: 0.5, transparent: true, opacity: 0.2, depthWrite: false }));
  const chainMats = {};
  for (const k of KEYS) {
    chainMats[k] = patchStandard(new THREE.MeshStandardMaterial({ color: PALETTE.muscle, roughness: 0.5, transparent: true, opacity: 0.2, depthWrite: false }));
  }
  const skinMat = skinMaterial();

  // labels
  const labelEls = {};
  for (const k of KEYS) {
    const el = document.createElement("span");
    el.className = "chain-label";
    el.innerHTML = "<i></i><b></b>";
    labelsEl.appendChild(el);
    labelEls[k] = el;
  }

  let step = 0, lang = document.documentElement.lang === "en" ? "en" : "da", ready = false;
  const cur = { glow: { knee: 1, hip: 0, foot: 0, back: 0 }, solid: { knee: 1, hip: 0, foot: 0, back: 0 }, warp: 1.3, orbit: 0, pulse: 0 };

  function applyTheme() {
    const pain = cssVar("--pain") || PALETTE.pain;
    const cause = PALETTE.cause;
    KEYS.forEach((k, i) => {
      U.uSpotCol.value[i].set(k === "knee" ? pain : cause);
      labelEls[k].querySelector("i").style.background = k === "knee" ? pain : cause;
    });
    U.uSpotCol.value[4].set(cause);
  }
  function applyLabels() {
    const L = LABELS[lang];
    for (const k of KEYS) labelEls[k].querySelector("b").textContent = k === "foot" && step === 2 ? L.footOld : L[k];
  }
  function posterStep(n) {
    if (!posterEl) return;
    posterEl.querySelectorAll("img").forEach((img, i) => img.classList.toggle("on", i === n));
  }

  // load the model
  const draco = new DRACOLoader().setDecoderPath(new URL("./vendor/addons/libs/draco/gltf/", import.meta.url).href);
  new GLTFLoader().setDRACOLoader(draco).load(new URL("./assets/3d/body.glb", import.meta.url).href, (gltf) => {
    gltf.scene.traverse((o) => {
      if (!o.isMesh) return;
      const n = o.name.replace(/[._]\d+$/, "");
      const [region, kind] = n.includes("_") ? n.split("_") : [null, n];
      if (n === "skin") { o.material = skinMat; o.renderOrder = 4; }
      else if (n === "bones" || kind === "bone") { o.material = boneMat; o.renderOrder = 0; }
      else if (n === "muscles") { o.material = ghostMat; o.renderOrder = 2; }
      else if (kind === "muscle" && chainMats[region]) { o.material = chainMats[region]; o.renderOrder = 1; }
      o.frustumCulled = false;
    });
    scene.add(gltf.scene);
    ready = true;
    canvas.classList.add("ready");
    if (posterEl) posterEl.classList.add("hidden");
  }, undefined, (err) => {
    console.warn("3D model failed to load, showing renders instead", err);
    document.documentElement.classList.add("no-webgl");
  });

  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
  }
  new ResizeObserver(resize).observe(canvas);
  resize();

  const pointer = { x: 0, y: 0 };
  addEventListener("pointermove", (e) => {
    pointer.x = (e.clientX / innerWidth) * 2 - 1;
    pointer.y = (e.clientY / innerHeight) * 2 - 1;
  }, { passive: true });

  let visible = false;
  new IntersectionObserver(([en]) => { visible = en.isIntersecting; }, { rootMargin: "200px" }).observe(canvas);

  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const timer = new THREE.Timer();
  const tmp = new THREE.Vector3(), off = new THREE.Vector3();
  let pulseT = 0;

  function frame() {
    requestAnimationFrame(frame);
    timer.update();
    const dt = Math.min(timer.getDelta(), 0.05);
    if (!visible || !ready) return;
    const t = timer.getElapsed();
    const S = STEPS[step];
    const k = reduce ? 1 : 1 - Math.exp(-dt * 2.2);

    // animated state
    for (const key of KEYS) {
      cur.glow[key] += ((S.glow[key] || 0) - cur.glow[key]) * k;
      cur.solid[key] += ((S.solid[key] || 0) - cur.solid[key]) * k;
    }
    cur.warp += (S.warp - cur.warp) * k;
    cur.orbit += (S.orbit - cur.orbit) * k;
    cur.pulse += (S.pulse - cur.pulse) * k;

    KEYS.forEach((key, i) => { U.uSpotI.value[i] = cur.glow[key] * 1.6; });
    // the old sprain "talks": a pulse travels from the ankle up the shin into the knee
    if (!reduce) pulseT = (pulseT + dt * 0.45) % 1;
    U.uSpotPos.value[4].lerpVectors(SPOTS.foot.p, SPOTS.knee.p, pulseT);
    U.uSpotI.value[4] = cur.pulse * Math.sin(pulseT * Math.PI) * 1.4;
    // the painful knee swells, with a slow heartbeat
    U.uWarp.value = 1 + (cur.warp - 1) * (reduce ? 1 : 1 + 0.06 * Math.sin(t * 2.6));
    U.uTime.value = t;

    for (const key of KEYS) {
      const m = chainMats[key];
      m.opacity = 0.2 + 0.8 * cur.solid[key];
      m.depthWrite = cur.solid[key] > 0.85;
    }

    // camera: glide between steps, slow orbit on the last one, a little pointer parallax
    camPos.lerp(S.cam[0], k);
    camLook.lerp(S.cam[1], k);
    camFov += (lensToFov(S.cam[2]) - camFov) * k;
    off.copy(camPos).sub(camLook);
    const orbit = reduce ? 0 : Math.sin(t * 0.18) * 0.45 * cur.orbit;
    off.applyAxisAngle(THREE.Object3D.DEFAULT_UP, orbit + pointer.x * 0.05);
    camera.position.copy(camLook).add(off);
    camera.position.y += -pointer.y * 0.03;
    camera.lookAt(camLook);
    // keep the framing on narrow (portrait) and short (landscape) canvases
    const a = camera.aspect;
    let fov = camFov;
    if (a < 0.8) fov = THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(camFov) / 2) * 0.8 / a));
    if (a > 1.4) fov = camFov * 1.12;
    camera.fov = fov;
    camera.updateProjectionMatrix();

    renderer.render(scene, camera);

    // HTML labels follow their spot (including the magnifier offset at the knee)
    const w = canvas.clientWidth, h = canvas.clientHeight;
    for (const key of KEYS) {
      const el = labelEls[key];
      tmp.copy(SPOTS[key].p).project(camera);
      const x = (tmp.x * 0.5 + 0.5) * w, y = (-tmp.y * 0.5 + 0.5) * h;
      const on = cur.glow[key] > 0.3 && tmp.z < 1 && x > 30 && x < w - 150 && y > 20 && y < h - 20;
      el.classList.toggle("on", on);
      el.style.transform = `translate(${Math.round(x + 26)}px, ${Math.round(y)}px) translateY(-50%)`;
    }
  }

  applyTheme();
  applyLabels();
  frame();

  return {
    setStep(n) { step = Math.max(0, Math.min(STEPS.length - 1, n)); applyLabels(); posterStep(step); },
    setTheme: applyTheme,
    setLang(l) { lang = l; applyLabels(); },
  };
}
