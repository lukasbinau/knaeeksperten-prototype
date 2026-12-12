// One scroll away from the opening picture plays steps 1-2-3 on a timer; scrolling back to the top resets.
// Everything visual is CSS reacting to body[data-step].
const PLAY = [[0, 1], [4700, 2], [9200, 3]]; // [ms after the scroll, step]
const body = document.body;
const snaps = [...document.querySelectorAll('.snap')];
const copy = [...document.querySelectorAll('[data-s]')];
const tags = [...document.querySelectorAll('[data-from]')];
let step = -1;

function setStep(n) {
  if (n === step) return;
  const stage = document.querySelector('.stage');
  stage.classList.toggle('scan', step === 0 && n === 1);
  step = n;
  body.dataset.step = n;
  copy.forEach(el => el.classList.toggle('on', +el.dataset.s === n));
  tags.forEach(el => el.classList.toggle('on', n >= +el.dataset.from));
}
let timers = null; // null = resting on the opening picture
function read() {
  const started = scrollY > snaps[0].offsetHeight * .5;
  if (started && !timers) timers = PLAY.map(([ms, n]) => setTimeout(setStep, ms, n));
  body.classList.toggle('past', scrollY > snaps[0].offsetHeight * 1.9);
  if (!started) { (timers || []).forEach(clearTimeout); timers = null; setStep(0); }
}
addEventListener('scroll', read, { passive: true });
addEventListener('resize', read);
read();

const menu = document.getElementById('menu');
document.querySelector('.burger').addEventListener('click', () => menu.showModal());
document.querySelector('.close').addEventListener('click', () => menu.close());
menu.addEventListener('click', e => { if (e.target === menu || e.target.closest('a')) menu.close(); });

// Mouse wheel / trackpad: one gesture = one step, however small. Touch uses native scroll-snap.
let lockUntil = 0, lastTime = 0, lastSize = 0;
addEventListener('wheel', e => {
  if (e.ctrlKey || menu.open || !e.deltaY) return;
  const h = snaps[0].offsetHeight, end = snaps.length * h, dir = Math.sign(e.deltaY);
  const inStory = dir > 0 ? scrollY < end - 2 : scrollY <= end + 2;
  if (!inStory) return;
  e.preventDefault();
  const now = performance.now(), size = Math.abs(e.deltaY);
  // a pause, or a push that isn't just trackpad momentum fading out, counts as a new gesture
  const fresh = now - lastTime > 150 || (size >= lastSize && size >= 40);
  lastTime = now; lastSize = size;
  if (!fresh || now < lockUntil) return;
  lockUntil = now + 900;
  const next = Math.max(0, Math.min(snaps.length, Math.round(scrollY / h) + dir));
  scrollTo({ top: next * h, behavior: 'smooth' });
}, { passive: false });
