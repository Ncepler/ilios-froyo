/* When the shop is open, for both pages (/ and /2/). Change the hours here and nowhere else in the scripts.
   Google reads its own copy in the JSON-LD at the top of each page's index.html. */
export const HOURS = { 0: [17, 22], 1: null, 2: [17, 22], 3: [17, 22], 4: [17, 22], 5: [17, 22], 6: [17, 22] };   // 24h, Sunday = 0
/* Days that differ from the usual week: [opens, closes] or null for closed. Past dates drop off by themselves. */
export const HOLIDAYS = { '2026-12-24': [12, 17], '2026-12-25': null, '2026-12-26': [15, 22], '2026-12-27': [15, 22] };
const NAMES = { '2026-12-25': 'Christmas Day' };

const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
export const fmt = h => h === 12 ? 'noon' : (h % 12 || 12) + (h < 12 ? ' am' : ' pm');
export const span = h => h ? `${h[0] < 12 === h[1] < 12 && h[0] !== 12 ? h[0] % 12 : fmt(h[0])} to ${fmt(h[1])}` : 'Closed';
/* A "wall" time is the clock in New York written as if it were UTC, so days can be added to it safely. */
const NY = new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric', hourCycle: 'h23' });
const wall = ms => { const p = Object.fromEntries(NY.formatToParts(ms).map(x => [x.type, +x.value])); return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second); };
const real = w => { let t = w; for (let i = 0; i < 2; i++) t = w - (wall(t) - t); return t; };
const HOUR = 36e5, DAY = 24 * HOUR, iso = d => new Date(d).toISOString().slice(0, 10), hoursOn = d => iso(d) in HOLIDAYS ? HOLIDAYS[iso(d)] : HOURS[new Date(d).getUTCDay()];

/* text: "Open now, until 10 pm". opens: when the doors open next (ms), 0 while they are open. t: how far through the day's hours we are,
   0 to 1, below 0 before opening and above 1 after closing. day: the hours t is measured on. next: the hours of the next opening. */
export function status() {
  const w = wall(Date.now()), today = w - w % DAY, now = (w - today) / HOUR, h = hoursOn(today); let text, t = -.02, next = today, opens = 0;
  if (h && now >= h[0] && now < h[1]) { text = `Open now, until ${fmt(h[1])}`; t = (now - h[0]) / (h[1] - h[0]); }
  else {
    if (!h || now >= h[1]) { do next += DAY; while (!hoursOn(next)); if (h) t = 1.02; }
    const n = hoursOn(next)[0]; opens = real(next + n * HOUR);
    text = next === today ? `Opens today at ${fmt(n)}` : `Closed. Back ${next - today === DAY ? 'tomorrow' : DAYS[new Date(next).getUTCDay()]} at ${fmt(n)}`;
  }
  const days = Object.keys(HOLIDAYS).filter(k => k >= iso(today) && Date.parse(k) - today < 14 * DAY);
  return { text, t, opens, day: t > 1 ? h : hoursOn(next), next: hoursOn(next), holidays: days, special: days.includes(iso(today)), today: iso(today), weekday: new Date(today).getUTCDay() };
}

/* Keeps a page up to date: [data-status] gets the text, [data-count] a countdown to the next opening, #holiday the special days and
   #hours [data-day] a mark on today. The countdown turns into "Open now" on the second. onStatus(s) runs on every update. */
export function live(onStatus) {
  const $$ = s => [...document.querySelectorAll(s)]; let opens = 0;
  function update() {
    const s = status(), box = document.querySelector('#holiday'); opens = s.opens;
    $$('[data-status]').forEach(e => { if (e.textContent !== s.text) e.textContent = s.text; });
    if (box) {
      box.hidden = !s.holidays.length;
      box.querySelector('dl').innerHTML = s.holidays.map(k => `<div${k === s.today ? ' class="is-today"' : ''}><dt>${NAMES[k] || new Date(k).toLocaleString('en-US', { weekday: 'long', month: 'short', day: 'numeric', timeZone: 'UTC' })}</dt><dd>${span(HOLIDAYS[k])}</dd></div>`).join('');
    }
    $$('#hours [data-day]').forEach(e => e.classList.toggle('is-today', !s.special && +e.dataset.day === s.weekday));
    onStatus && onStatus(s);
  }
  function tick() {
    if (opens && Date.now() >= opens) update();
    const s = Math.ceil((opens - Date.now()) / 1000), d = Math.floor(s / 86400), n = x => String(x).padStart(2, '0');
    const parts = [[d, 'd'], [n(Math.floor(s / 3600) % 24), 'h'], [n(Math.floor(s / 60) % 60), 'm'], [n(s % 60), 's']].slice(d ? 0 : 1);
    $$('[data-count]').forEach(e => { e.hidden = !opens; if (opens) e.innerHTML = '<span>Opens in</span>' + parts.map(([v, u]) => `<span><b>${v}</b><i>${u}</i></span>`).join(''); });
  }
  const both = () => { update(); tick(); };
  both(); setInterval(tick, 1000); setInterval(both, 60000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) both(); });
}
