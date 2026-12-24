// The /2/ page's cups and bowls, as transparent pictures.
//   cd site && python3 -m http.server 8080      (then, from the repo root)
//   node source/site2/cutouts.mjs OUTDIR        -> OUTDIR/<flavour>.png, then: python3 source/site2/pack.py OUTDIR
// The six flavour pictures in site/assets/cup are path-traced, but have no transparency; the meshes they belong to give the exact outline.
import { createRequire } from 'module';
import { writeFileSync, mkdirSync } from 'fs';
const { chromium } = createRequire('/opt/node-tools/node_modules/')('playwright');
const out = process.argv[2] || 'cutouts', PX = 2000; mkdirSync(out, { recursive: true });
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage(); p.on('pageerror', e => console.log('ERR', e.message)); p.on('console', m => m.type() === 'error' && console.log(m.text()));
await p.route('**/cutout.html', r => r.fulfill({ contentType: 'text/html', body: `<script type="importmap">{"imports":{"three":"/vendor/three/three.module.min.js"}}</script>` }));
await p.goto('http://localhost:8080/cutout.html');
const shots = await p.evaluate(async PX => {
  const THREE = await import('three');
  const base = '/assets/cup', m = await (await fetch(base + '/cup.json')).json(), L = new THREE.TextureLoader();
  const geo = async n => {
    const d = m.mesh[n], buf = await (await fetch(`${base}/${n}.bin`)).arrayBuffer(), nb = d.verts * 6, q = new Uint16Array(buf, 0, d.verts * 3), P = new Float32Array(d.verts * 3);
    for (let i = 0; i < P.length; i++) { const k = i % 3; P[i] = d.lo[k] + q[i] / 65535 * (d.hi[k] - d.lo[k]); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setIndex(new THREE.BufferAttribute(new Uint32Array(buf, nb + (4 - nb % 4) % 4, d.index), 1)); return g;
  };
  const R = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true }); R.setSize(PX, PX); R.setClearColor(0, 0); R.toneMapping = THREE.NoToneMapping;
  const cam = new THREE.PerspectiveCamera(m.fov, 1, 0.1, 2); cam.position.set(...m.eye); cam.lookAt(...m.aim);
  const S = new THREE.Scene(), mat = () => new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { map: { value: null } },
    vertexShader: 'varying vec4 q; void main(){ q = gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }',
    // the pictures are stored at half brightness; a gentle shoulder keeps the whites from clipping
    fragmentShader: `uniform sampler2D map; varying vec4 q; void main(){ vec3 c = texture2D(map, q.xy/q.w*.5+.5).rgb * ${m.scale.toFixed(1)} * 1.12; c = mix(c, 1. - exp(-(c-.6)/.4)*.4, step(.6, c)); gl_FragColor = vec4(c,1.);
      #include <colorspace_fragment>
    }` });
  const f = new THREE.Mesh(await geo('froyo'), mat()), c = new THREE.Mesh(await geo('cup'), mat()); for (const o of [f, c]) { o.rotation.y = m.turn; o.frustumCulled = false; S.add(o); }
  const tex = async k => { const t = await L.loadAsync(`${base}/${k}.webp`); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; };
  c.material.uniforms.map.value = await tex('cup');
  const o = {}; for (const k of m.pictures.filter(k => k !== 'cup')) { f.material.uniforms.map.value = await tex(k); R.render(S, cam); o[k] = R.domElement.toDataURL('image/png'); }
  return o;
}, PX);
for (const [k, v] of Object.entries(shots)) writeFileSync(`${out}/${k}.png`, Buffer.from(v.split(',')[1], 'base64'));
await b.close(); console.log(Object.keys(shots).join(' '));
