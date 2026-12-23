// What the light is worked out on (bake.py): the shop round the machine, as the page shows it, and the page's own froyo at a row of moments.
//   (cd site && python3 -m http.server 8080)  then  node source/pour/stages.mjs <out dir>
import { writeFileSync, mkdirSync } from 'node:fs';
import pw from '/opt/node-tools/node_modules/playwright/index.mjs';
const out = process.argv[2]; mkdirSync(out, { recursive: true });
const b = await pw.chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 300, height: 200 } });
await p.goto('http://localhost:8080/', { waitUntil: 'load' }); await p.waitForFunction(() => window.__ilios?.pour?.(), null, { timeout: 60000 });
const save = (f, s) => writeFileSync(`${out}/${f}`, Buffer.from(s, 'base64'));
const enc = `const enc=a=>{const u=new Uint8Array(a.buffer,a.byteOffset,a.byteLength);let s='';for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode(...u.subarray(i,i+32768));return btoa(s)};`;
const meta = await p.evaluate(e => {
  const enc = new Function(e + 'return enc')(), { scene, THREE, pour, cupObj } = window.__ilios, rope = pour(), rec = rope.rec; window.__ilios.setP(0.5);
  const cup = cupObj(), shop = [], cups = []; const v = new THREE.Vector3(); scene.updateMatrixWorld(true);
  const inv = cup.matrixWorld.clone().invert();
  scene.traverse(o => {
    if (!o.isMesh || !o.visible || o === rope.mesh || !o.geometry.attributes.position) return;
    let q = o, inCup = false, hid = false; while (q) { if (q === cup) inCup = true; if (!q.visible) hid = true; q = q.parent; } if (hid) return;
    const g = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry, P = g.attributes.position, m = [].concat(o.material)[0], n = P.count, I = o.isInstancedMesh ? o.count : 1, M = new THREE.Matrix4();
    if (m.transparent && !inCup) return;
    const a = new Float32Array(n * 3 * I);
    for (let k = 0; k < I; k++) { if (o.isInstancedMesh) { o.getMatrixAt(k, M); M.premultiply(o.matrixWorld); } else M.copy(o.matrixWorld); if (inCup) M.premultiply(inv); for (let i = 0; i < n; i++) v.fromBufferAttribute(P, i).applyMatrix4(M).toArray(a, (k * n + i) * 3); }
    const c = m.color || { r: 1, g: 1, b: 1 };
    (inCup ? cups : shop).push({ name: o.name, col: m.map ? null : [c.r, c.g, c.b], rough: m.roughness ?? 1, metal: m.metalness ?? 0, n: n * I, data: enc(a) });
  });
  // moments: often while a coil is going round in sight, more often through the pull, and until it has settled
  const T = []; const { swirlT, valveCloseT, releaseT, duration } = rec;
  for (let i = 0; i < 8; i++) T.push(0.25 + (swirlT - 0.25) * i / 8);
  for (let i = 0; i < 26; i++) T.push(swirlT + (valveCloseT - swirlT) * i / 26);
  for (let i = 0; i < 5; i++) T.push(valveCloseT + (releaseT - 0.004 - valveCloseT) * i / 4);
  for (const d of [0.06, 0.14, 0.24, 0.36, 0.5, 0.7, 0.95]) T.push(releaseT + d); T.push(duration);
  const st = T.map(t => { rope.setTime(t); const N = rope.visible, nv = ((N - 1) * 2 + 1) * 64, h = rope.handAt(t, [0, 0, 0]), z = window.__ilios.pOfT(t); window.__ilios.setP(z);
    const c = cup.position; let out = N; while (out > 2 && rope.P[(out - 1) * 3 + 1] > h[1] - 1e-4) out--;      // (not those still up in the spout)
    return { t, nodes: N, out, hand: [...h], cup: [c.x, c.y, c.z], pos: enc(rope.pos.slice(0, nv * 3)), m: enc(rope.mm.slice(0, nv)) }; });
  return { shop, cups, st, count: rec.count, ring: 64 };
}, enc);
await b.close();
for (const k of ['shop', 'cups']) meta[k].forEach((o, i) => { save(`${k}${i}.bin`, o.data); delete o.data; });
meta.st.forEach((o, i) => { save(`pos${i}.bin`, o.pos); save(`m${i}.bin`, o.m); delete o.pos; delete o.m; });
writeFileSync(`${out}/stages.json`, JSON.stringify(meta));
console.log(meta.st.length, 'moments;', meta.shop.map(o => `${o.name}:${o.n}`).join(' ').slice(0, 900), '| cup', meta.cups.map(o => `${o.name}:${o.n}`).join(' '));
