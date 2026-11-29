import { initBody3D } from "./body3d.js";
import { initKnee3D } from "./knee3d.js";

const root = document.documentElement;

/* ---------- knee conditions (Caspar's own YouTube explainers) ---------- */
const CONDITIONS = [
  { id: "cwtpSxtnJ4k", t: "8:13", da: ["Løberknæ", "Smerter på ydersiden af knæet, når du løber."], en: ["Runner’s knee", "Pain on the outside of the knee when you run."] },
  { id: "53BRW83ui8k", t: "6:00", da: ["Patellofemoralt syndrom", "Ondt foran og omkring knæskallen, fx på trapper."], en: ["Patellofemoral syndrome", "Pain at the front of and around the kneecap, e.g. on stairs."] },
  { id: "cBZeyNG2lYc", t: "7:06", da: ["Slidgigt", "Stivhed og smerter, men scanningen er ikke hele forklaringen."], en: ["Osteoarthritis", "Stiffness and pain, but the scan isn’t the whole story."] },
  { id: "WSpvkcJLe9Q", t: "1:49", da: ["Meniskskade", "Vejen tilbage efter en skade på menisken."], en: ["Meniscus injury", "The way back after a meniscus injury."] },
  { id: "bGX964wqDwQ", t: "5:50", da: ["Klik i knæet", "Det klikker, knaser eller låser."], en: ["Clicking knee", "It clicks, grinds or locks."] },
  { id: "8Hs_yhwwoZ4", t: "4:46", da: ["Knæet føles svagt", "Knæet svigter eller føles ustabilt."], en: ["Knee feels weak", "The knee gives way or feels unstable."] },
  { id: "NQ8Eae8ijo4", t: "5:53", da: ["Bakers cyste", "Hævelse og stramhed i knæhasen."], en: ["Baker’s cyst", "Swelling and tightness behind the knee."] },
  { id: "LXI34Qeqb-4", t: "7:01", da: ["Schlatterknæ", "Øm bule under knæskallen, ofte hos aktive unge."], en: ["Osgood-Schlatter", "Sore bump below the kneecap, common in active teens."] },
];

const grid = document.getElementById("cond-grid");
function renderConditions() {
  const lang = root.lang === "en" ? "en" : "da";
  grid.innerHTML = CONDITIONS.map((c) => `
    <button class="cond reveal in" type="button" data-video="${c.id}" data-title="${c[lang][0]}">
      <span class="cond-thumb">
        <img src="assets/thumbs/${c.id}.jpg" alt="" loading="lazy">
        <span class="cond-time">${c.t}</span>
        <span class="cond-play" aria-hidden="true">▶</span>
      </span>
      <span class="cond-body"><span class="cond-title">${c[lang][0]}</span><span class="cond-desc">${c[lang][1]}</span></span>
    </button>`).join("");
}
renderConditions();

/* ---------- video modal ---------- */
const modal = document.getElementById("video-modal");
const iframe = document.getElementById("video-iframe");
function openVideo(e) {
  const b = e.target.closest("[data-video]");
  if (!b) return;
  iframe.src = `https://www.youtube-nocookie.com/embed/${b.dataset.video}?autoplay=1&rel=0&modestbranding=1`;
  document.getElementById("video-title").textContent = b.dataset.title;
  modal.showModal();
}
grid.addEventListener("click", openVideo);
document.querySelectorAll(".knee-video").forEach((b) => b.addEventListener("click", openVideo));
function closeModal() { modal.close(); }
modal.querySelector(".video-close").addEventListener("click", closeModal);
modal.addEventListener("click", (e) => { if (e.target === modal) closeModal(); });
modal.addEventListener("close", () => { iframe.src = "about:blank"; });

/* ---------- 3D ---------- */
const body = initBody3D(document.getElementById("body3d"), document.getElementById("chain-labels"), document.getElementById("chain-poster"));
/* pinned scroll story: progress through the section picks the step; bars fill continuously */
const chain = document.querySelector(".chain");
const pin = chain.querySelector(".chain-pin");
const steps = [...chain.querySelectorAll(".step")];
const cpButtons = [...chain.querySelectorAll(".chain-progress button")];
const N = steps.length;
let currentStep = -1;

function chainRange() {
  const pinTop = parseFloat(getComputedStyle(pin).top) || 0;
  const start = chain.getBoundingClientRect().top + scrollY - pinTop;
  return { start, length: Math.max(1, chain.offsetHeight - pin.offsetHeight) };
}
function updateChain() {
  const { start, length } = chainRange();
  const f = Math.min(Math.max((scrollY - start) / length, 0), 0.9999) * N;
  const step = Math.floor(f);
  cpButtons.forEach((btn, i) => btn.style.setProperty("--p", Math.min(Math.max(f - i, 0), 1).toFixed(3)));
  if (step !== currentStep) {
    currentStep = step;
    steps.forEach((s, i) => s.classList.toggle("active", i === step));
    cpButtons.forEach((btn, i) => { if (i === step) btn.setAttribute("aria-current", "step"); else btn.removeAttribute("aria-current"); });
    body?.setStep(step);
  }
}
let chainTick = false;
addEventListener("scroll", () => { if (!chainTick) { chainTick = true; requestAnimationFrame(() => { chainTick = false; updateChain(); }); } }, { passive: true });
addEventListener("resize", updateChain);
updateChain();
cpButtons.forEach((btn, i) => btn.addEventListener("click", () => {
  const { start, length } = chainRange();
  scrollTo({ top: start + length * (i + 0.5) / N, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}));

/* ---------- knee close-up tabs ---------- */
const knee = initKnee3D(document.getElementById("knee3d"));
const kneeTabs = [...document.querySelectorAll(".knee-tabs [data-view]")];
kneeTabs.forEach((tab) => tab.addEventListener("click", () => {
  kneeTabs.forEach((t) => t.setAttribute("aria-selected", String(t === tab)));
  document.querySelectorAll(".knee-panel").forEach((p) => { p.hidden = p.dataset.panel !== tab.dataset.view; });
  knee.setView(tab.dataset.view);
}));

/* ---------- language toggle (DA default, EN via data-en) ---------- */
const i18nEls = [...document.querySelectorAll("[data-en]")];
i18nEls.forEach((el) => { el.dataset.da = el.innerHTML; });
function setLang(lang) {
  root.lang = lang;
  i18nEls.forEach((el) => { el.innerHTML = lang === "en" ? el.dataset.en : el.dataset.da; });
  renderConditions();
  body?.setLang(lang);
  localStorage.setItem("ke-lang", lang);
}
document.querySelector(".lang").addEventListener("click", () => setLang(root.lang === "en" ? "da" : "en"));

const params = new URLSearchParams(location.search);
const startLang = params.get("lang") || localStorage.getItem("ke-lang");
if (startLang === "en") setLang("en");

/* ---------- reveal on scroll ---------- */
const revealTargets = document.querySelectorAll(".section-head, .knee-copy, .about-copy, .about-media, .process-list li, .price, .review-slot, .final-grid > *");
revealTargets.forEach((el) => el.classList.add("reveal"));
const revealObs = new IntersectionObserver((entries) => {
  for (const en of entries) if (en.isIntersecting) { en.target.classList.add("in"); revealObs.unobserve(en.target); }
}, { rootMargin: "0px 0px -10% 0px" });
revealTargets.forEach((el) => revealObs.observe(el));

/* ---------- mobile sticky CTA: show after hero, hide at final CTA ---------- */
const sticky = document.querySelector(".sticky-cta");
const hero = document.querySelector(".hero");
const final = document.querySelector(".final");
let heroGone = false, finalIn = false, chainIn = false;
const upd = () => sticky.classList.toggle("show", heroGone && !finalIn && !chainIn);
new IntersectionObserver(([e]) => { chainIn = e.isIntersecting; upd(); }, { rootMargin: "-40% 0px -40% 0px" }).observe(chain);
new IntersectionObserver(([e]) => { heroGone = !e.isIntersecting; upd(); }).observe(hero);
new IntersectionObserver(([e]) => { finalIn = e.isIntersecting; upd(); }).observe(final);
