// A topping's tool at four moments of a serving (lifted, over the cup, tipping, going back).   node source/dev/tools.mjs <outdir> key,key,...
import { chromium } from '/opt/node-tools/node_modules/playwright/index.mjs';
const [out, keys] = process.argv.slice(2);
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const pg = await b.newPage({ viewport: { width: 640, height: 480 } });
pg.on('pageerror', e => console.log('[pageerror]', e.message));
pg.on('console', m => { if (/ERROR|Error/.test(m.text())) console.log(m.text().slice(0, 300)); });
await pg.goto('http://localhost:8080/index.html');
await pg.waitForFunction(() => { try { return !!window.__ilios.pourInfo().duration; } catch { return false; } }, null, { timeout: 90000 });
await pg.evaluate(() => window.__startToppings()); await pg.waitForFunction(() => window.__bar, null, { timeout: 120000 });
await pg.addStyleTag({ content: '#barstage>:not(#barcanvas),.nav{display:none!important}' });
await pg.evaluate(() => document.querySelector('#bar').scrollIntoView()); await pg.waitForTimeout(400);
for (const k of keys.split(',')) {
  await pg.evaluate(k => { const B = window.__bar; B.pause(true); B.jump(B.xOf(k)); B.render(); }, k);
  await pg.waitForFunction(k => { const e = window.__bar.reliefs.list.find(q => q.key === k); return !e || e.state > 1; }, k, { timeout: 30000 });
  let done = 0;
  for (const [n, f] of [[1, 34], [2, 72], [3, 86], [4, 112]]) {
    await pg.evaluate(([k, d, first]) => { const B = window.__bar; if (first) B.add(k); B.step(d); const t = B.items.find(i => i.def.key === k).tool, p = t.tipWorld(t.restScoop.clone()); B.debugCam([p.x + 0.03, p.y + 0.16, p.z + 0.3], [p.x + 0.03, p.y - 0.005, p.z]); B.reliefs.update(B.camera); B.render(); }, [k, f - done, !done]); done = f;
    await pg.locator('#barcanvas').screenshot({ path: `${out}/${k}-${n}.png` });
  }
  await pg.evaluate(() => { const B = window.__bar; B.debugCam(null); B.step(200); });
}
await b.close();
