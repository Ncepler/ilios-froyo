// Adds and undoes every topping, checks the cup comes back exactly as it was. Want: stuck [], every difference 0, errors 0.   node source/dev/bar_undo.mjs
import { chromium } from '/opt/node-tools/node_modules/playwright/index.mjs';
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const pg = await b.newPage({ viewport: { width: 600, height: 400 } }); let bad = 0;
pg.on('console', m => { if (m.type() === 'error') { bad++; console.log(m.text()); } }); pg.on('pageerror', e => { bad++; console.log(e.message); });
await pg.goto('http://localhost:8080/index.html'); await pg.waitForFunction(() => { try { return !!window.__ilios.pourInfo().duration; } catch { return false; } }, null, { timeout: 60000 });
await pg.evaluate(() => window.__startToppings()); await pg.waitForFunction(() => window.__bar, null, { timeout: 60000 });
console.log(await pg.evaluate(async () => {
  const bar = window.__bar; bar.pause(true); const P = bar.photo.pos, p0 = P.slice(), h0 = bar.surf.h.slice(), diff = (a, c) => a.reduce((m, v, i) => Math.max(m, Math.abs(v - c[i])), 0), out = {};
  const run = k => { bar.add(k); let n = 0; while (n < 1500 && (bar.busy || n < 5)) { bar.step(5); n += 5; } };
  const all = bar.items.map(i => i.def.key); out.keys = all.length;
  run('pistachio'); out.pressed_mm = diff(P, p0) * 1000; bar.undo(); out.undone = [diff(P, p0), diff(bar.surf.h, h0)];
  const slow = []; for (const k of all) { const t = performance.now(); run(k); if (bar.busy) slow.push(k); bar.undo(); } out.stuck = slow; out.after = [diff(P, p0), diff(bar.surf.h, h0), bar.added.length];
  run('cookies'); run('nutella'); bar.clear(); out.cleared = [bar.added.length, diff(bar.surf.h, h0)];
  const f0 = bar.photo.flavor; window.__ilios.setP(0); window.__ilios.setFlavor(3); await new Promise(r => setTimeout(r, 1500)); out.flavor = [f0, bar.photo.flavor]; bar.render();
  const n = 20, t = performance.now(); for (let i = 0; i < n; i++) bar.photo.setLoad(bar.surf); out.load_ms = (performance.now() - t) / n;
  return JSON.stringify(out);
})); console.log('errors', bad); await b.close();
