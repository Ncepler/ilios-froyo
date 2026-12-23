// Add toppings the way a visitor does and photograph the cup.  node source/dev/bar_add.mjs <out.png> key,key,...|none [w h] [own] [flavour]   (own: the page's camera, not a close one)
import { chromium } from '/opt/node-tools/node_modules/playwright/index.mjs';
const [out, keys, w = 900, h = 700, own, flavor] = process.argv.slice(2);
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const pg = await b.newPage({ viewport: { width: +w, height: +h } });
pg.on('console', m => { if (['error', 'warning'].includes(m.type()) && !/GPU stall|parallel_shader/.test(m.text())) console.log('[console]', m.text().slice(0, 300)); });
pg.on('pageerror', e => console.log('[pageerror]', e.message));
pg.on('requestfailed', r => console.log('[failed]', r.url()));
await pg.goto((process.env.SITE || 'http://localhost:8080') + '/index.html');
await pg.waitForFunction(() => { try { return !!window.__ilios.pourInfo().duration; } catch { return false; } }, null, { timeout: 90000 });
await pg.evaluate(() => window.__startToppings());
await pg.waitForFunction(() => window.__bar, null, { timeout: 120000 });
await pg.addStyleTag({ content: '#barstage>:not(#barcanvas),.nav{display:none!important}' });
await pg.evaluate(() => document.querySelector('#bar').scrollIntoView());
await pg.waitForTimeout(400);
const r = await pg.evaluate(async ([ks, own, flavor]) => {
  const bar = window.__bar; bar.pause(true);
  if (flavor && bar.photo) await bar.photo.setFlavor(flavor);
  for (const k of ks) { bar.jump(bar.xOf(k)); bar.add(k); let n = 0; while (n < 1500 && (bar.busy || n < 5)) { bar.step(5); n += 5; } }
  const c = bar.camera.position, it = bar.items.find(i => i.def.key === (ks[ks.length - 1] || (own ? '' : 'strawberry')));
  if (!ks.length) bar.jump(own ? 0.1 : bar.xOf('strawberry'));
  if (!own) bar.debugCam([it.x, 0.30, 0.62], [it.x - 0.01, 0.09, 0.28]); bar.reliefs.update(bar.camera); bar.render();
  return { added: bar.added, busy: bar.busy };
}, [keys === 'none' ? [] : keys.split(','), !!own, flavor]);
console.log(JSON.stringify(r));
await pg.waitForFunction(() => window.__bar.reliefs.list.every(e => !e.show && e.state !== 1 || e.state > 1), null, { timeout: 20000 }).catch(() => {});
await pg.waitForTimeout(700);
await pg.evaluate(() => { const b = window.__bar; b.reliefs.update(b.camera); b.render(); });
await pg.locator('#barcanvas').screenshot({ path: out });
await b.close();
