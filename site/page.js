// Everything on the page that isn't 3D: the menu, open or closed, the flavor picker and the toppings list. Kept apart from main.js so it
// works without WebGL and before the models have loaded.
import { live } from './hours.js';
import { listHTML } from './bar-list.js';
const $ = s => document.querySelector(s), calm = matchMedia('(prefers-reduced-motion: reduce)');

live();
$('#allbar').innerHTML = listHTML();

/* ---- the bar at the top gets a background as soon as the camera moves in on the machine; on phones its links are a menu */
const nav = $('.nav'), menu = $('#navmenu'), links = $('#navlinks');
const solid = () => nav.classList.toggle('solid', scrollY > innerHeight * .5);
addEventListener('scroll', solid, { passive: true }); solid();
const open = on => { nav.classList.toggle('open', on); menu.setAttribute('aria-expanded', on); menu.textContent = on ? 'Close' : 'Menu'; };
menu.addEventListener('click', () => open(!nav.classList.contains('open')));
links.addEventListener('click', () => open(false));
document.addEventListener('pointerdown', e => { if (!nav.contains(e.target)) open(false); });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && nav.classList.contains('open')) { open(false); menu.focus(); } });

/* ---- flavors: every picture is the same cup, so showing the new one from the bottom up reads as a pour */
const pic = $('#pickpic'), list = [...document.querySelectorAll('#picklist button')], src = b => `2/img/cups/${b.dataset.key}.webp`;
let on = list[0], turn = 0;
new IntersectionObserver((e, io) => { if (e[0].isIntersecting) { io.disconnect(); list.forEach(b => { new Image().src = src(b); }); } }, { rootMargin: '600px' }).observe(pic);
async function pick(b) {
  if (b === on) return;
  on = b; const me = ++turn;
  list.forEach(x => x.setAttribute('aria-pressed', x === b));
  $('#picktext').textContent = b.dataset.text;
  const img = new Image(1100, 1299); img.alt = ''; img.src = src(b);
  try { await img.decode(); } catch { return; }
  if (me !== turn) return;
  pic.append(img);
  const a = calm.matches ? [{ opacity: 0 }, { opacity: 1 }] : [{ clipPath: 'inset(56% 0 0 0)' }, { clipPath: 'inset(0 0 0 0)' }];
  img.animate(a, { duration: calm.matches ? 200 : 800, easing: 'cubic-bezier(.77,0,.175,1)' }).finished.then(() => { while (img.previousElementSibling) img.previousElementSibling.remove(); }).catch(() => {});
}
list.forEach(b => b.addEventListener('click', () => pick(b)));
// back to the machine with that flavor chosen (main.js listens)
$('#pickpour').addEventListener('click', () => {
  scrollTo({ top: 0, behavior: 'instant' });
  dispatchEvent(new CustomEvent('ilios:pour', { detail: +on.dataset.pour }));
});
