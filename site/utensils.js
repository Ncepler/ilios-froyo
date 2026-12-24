// The serving tools on the topping bar: wooden spoon, one-piece steel tongs, steel serving spoon, ladle, disher, the clear
// scoop and the white Chinese soup spoon.
//
// Each is one swept shape: a cross-section carried along a bent centre line, so a spoon's bowl runs into its neck and its handle
// the way it is carved or pressed, with rounded edges and a real thickness. In metres, the working end at the origin, its open
// side up (+y), the handle running back along +z. Steel shows only what it reflects, so the tools carry a small room of
// their own to mirror (toolRoom), and near the food they pick up its colour.

import * as THREE from 'three';

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const mix = (a, b, t) => a + (b - a) * t;

// path: [[z, h], ...] the centre line in a plane; at(z, s, S) -> { w: half width, t: thickness, d: how far the middle is dished
// below the edges, k: how flat the dish's floor is, e: edge (1 round bar, small: sheet), tooth: scallops at an end }.
// flat: the plane is z-x and the width stands up in y (tongs); otherwise the plane is z-y and the width lies in x.
function sweep(path, at, { n = 90, m = 40, flat = false } = {}) {
  const curve = new THREE.CatmullRomCurve3(path.map(([z, h]) => new THREE.Vector3(0, h, z)), false, 'centripetal');
  const S = curve.getLength(), P = [], I = [], p = new THREE.Vector3(), g = new THREE.Vector3();
  curve.arcLengthDivisions = 400; curve.updateArcLengths();
  for (let i = 0; i <= n; i++) {
    // closer together toward both ends, where the outline turns round
    const f = i / n, v = clamp(mix(f, 0.5 - 0.5 * Math.cos(f * Math.PI), 0.75));
    curve.getPointAt(v, p); curve.getTangentAt(v, g);
    const c = at(p.z, v * S, S), nz = -g.y, nh = g.z;              // the open side
    for (let j = 0; j < m; j++) {
      const a = j / m * Math.PI * 2, cu = Math.cos(a), su = Math.sin(a), u = Math.sign(cu) * Math.pow(Math.abs(cu), 0.9);
      const off = Math.sign(su) * Math.pow(Math.abs(su), c.e) * c.t / 2 - (c.d || 0) * (1 - Math.pow(Math.abs(u), c.k || 2));
      const along = (c.tooth || 0) * Math.abs(Math.cos(u * Math.PI * 2));
      const z = p.z + nz * off + g.z * along, h = p.y + nh * off + g.y * along;
      if (flat) P.push(h, u * c.w, z); else P.push(u * c.w, h, z);
    }
  }
  const quad = (a, b, c, d) => (flat ? I.push(a, c, b, b, c, d) : I.push(a, b, c, b, d, c));
  for (let i = 0; i < n; i++) for (let j = 0; j < m; j++) quad(i * m + j, i * m + (j + 1) % m, (i + 1) * m + j, (i + 1) * m + (j + 1) % m);
  // the ends, closed straight across the thickness
  for (const [r, s] of [[0, 1], [n, 0]]) for (let j = 0; j < m / 2; j++) {
    const a = r * m + j, b = r * m + (j + 1), c = r * m + (m - j) % m, d = r * m + (m - j - 1);
    if (s) quad(a, c, b, d); else quad(a, b, c, d);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); geo.setIndex(I); geo.computeVertexNormals();
  return geo;
}
// an outline that closes round at both ends of the sweep: r0, r1 = how long each rounding is
const ends = (s, S, r0, r1) => Math.sqrt(clamp(1 - (1 - clamp(s / r0)) ** 2)) * Math.sqrt(clamp(1 - (1 - clamp((S - s) / r1)) ** 2));

// a spoon: an oval bowl (half length a, half width bw, depth D) that narrows into a neck and a handle
function spoonShape({ a, bw, D, k = 2, t, e, line, handle, blend = 0.5 }) {
  const path = [[-a, 0], [-a * 0.5, 0], [0, 0], [a * 0.5, 0], [a * 0.95, 0], ...line];
  return sweep(path, (z, s, S) => {
    const q = clamp(1 - (z / a) ** 2), oval = z < a ? Math.pow(q, 0.5) : 0, H = handle(z, s, S), in_ = smooth(a * blend, a * 1.25, z);
    const w = Math.max(1e-4, z < 0 ? bw * oval : Math.hypot(bw * oval * (1 - 0.15 * in_), H.w * smooth(a * 0.2, a * 1.1, z)));
    return { w: w * ends(s, S, 1e-5, 0.007), t: mix(t * (0.35 + 0.65 * Math.pow(q, 0.2)), H.t, in_) * (0.25 + 0.75 * ends(s, S, 0.001, 0.005)), d: D * Math.pow(q, 0.75) * (z < a ? 1 : 0) + (H.d || 0) * in_, k, e: mix(e, H.e, in_) };
  });
}

const made = new Map(), once = (k, f) => { if (!made.has(k)) made.set(k, f()); return made.get(k); };      // one shape per kind, however many bowls use it

function spoonFor(type) {
  if (type === 'spoon') return { a: 0.031, bw: 0.0215, D: 0.0105, geo: spoonShape({ a: 0.031, bw: 0.0215, D: 0.0105, t: 0.0036, e: 0.6,
    line: [[0.045, 0.0012], [0.09, 0.008], [0.15, 0.0165], [0.222, 0.024]],
    handle: (z, s, S) => ({ w: 0.0052 + 0.0022 * smooth(0.06, 0.21, z), t: 0.0082, e: 1 }) }) };
  if (type === 'metal') return { a: 0.034, bw: 0.0235, D: 0.0115, geo: spoonShape({ a: 0.034, bw: 0.0235, D: 0.0115, t: 0.0014, e: 0.35,
    line: [[0.045, 0.004], [0.065, 0.0125], [0.1, 0.021], [0.15, 0.0265], [0.205, 0.024]],
    handle: z => ({ w: 0.0042 + 0.0056 * smooth(0.07, 0.2, z), t: mix(0.0034, 0.0019, smooth(0.05, 0.12, z)), e: 0.45, d: -0.0011 * smooth(0.07, 0.12, z) }) }) };
  if (type === 'ladle') return { a: 0.0255, bw: 0.0255, D: 0.0165, geo: spoonShape({ a: 0.0255, bw: 0.0255, D: 0.0165, t: 0.0014, e: 0.35, blend: 0.8,
    line: [[0.033, 0.006], [0.048, 0.022], [0.082, 0.043], [0.125, 0.062], [0.158, 0.073], [0.17, 0.0725], [0.174, 0.0655], [0.169, 0.06]],
    handle: z => ({ w: 0.0044 + 0.0022 * smooth(0.05, 0.15, z), t: 0.0026, e: 0.5 }) }) };
  if (type === 'soup') return { a: 0.035, bw: 0.0235, D: 0.0145, geo: spoonShape({ a: 0.035, bw: 0.0235, D: 0.0145, k: 3.4, t: 0.0036, e: 0.7, blend: 0.45,
    line: [[0.043, 0.004], [0.06, 0.0165], [0.085, 0.032], [0.108, 0.04]],
    handle: z => ({ w: 0.0094 - 0.0016 * smooth(0.05, 0.1, z), t: 0.0036, e: 0.7, d: 0.0042 * (1 - smooth(0.08, 0.108, z)) }) }) };
  return null;
}

// one strip of steel bent round on itself: gap = half the opening between the tips
function tongsGeometry(gap) {
  const arm = [[-0.017, gap - 0.0045], [-0.009, gap], [0.012, gap + 0.0035], [0.05, gap * 0.8 + 0.0062], [0.1, gap * 0.5 + 0.0082], [0.15, gap * 0.18 + 0.0104], [0.17, 0.0118]];
  const path = [...arm, [0.1805, 0.0086], [0.1845, 0], [0.1805, -0.0086], ...arm.slice().reverse().map(([z, x]) => [z, -x])];
  return sweep(path, (z, s, S) => {
    const q = Math.min(s, S - s), paddle = 1 - smooth(0.02, 0.044, q);
    return { w: (mix(0.0064, 0.0056, smooth(0.13, 0.17, z)) + 0.0044 * paddle) * (0.62 + 0.38 * Math.sqrt(clamp(q / 0.008))), t: 0.0013, e: 0.3,
      d: 0.0032 * paddle - 0.0024 * smooth(0.03, 0.05, q) * (1 - 0.6 * smooth(0.14, 0.17, z)), k: 2, tooth: (s < S / 2 ? -1 : 1) * 0.0022 * (1 - smooth(0, 0.006, q)) };
  }, { n: 170, m: 24, flat: true });
}

// ------------------------------------------------------------------ what the steel mirrors
export function toolRoom(renderer) {
  const s = new THREE.Scene(), mk = (w, h, d, x, y, z, c, k = 1) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), side: THREE.DoubleSide })); m.position.set(x, y, z); s.add(m); };
  mk(10, 0.1, 8, 0, -1, 0, '#e2ddd6', 0.85);                    // the lit counter
  mk(10, 0.1, 8, 0, 2.6, 0, '#dcd6cc', 0.62);                   // ceiling
  mk(10, 4, 0.1, 0, 0.8, -4, '#ddd5c8', 0.7);                  // limewash behind the line
  mk(10, 0.5, 0.1, 0, -0.45, -3.8, '#6b5442', 0.45);             // its oak
  mk(10, 4, 0.1, 0, 0.8, 4, '#5b5854', 0.45);                    // the room behind you, darker
  mk(2.2, 1.9, 0.1, 2.2, 1.0, 3.9, '#e8eefc', 2.6); mk(1.6, 1.3, 0.1, -2.6, 1.2, 3.9, '#fff0da', 1.7); mk(10, 0.35, 0.1, 0, -0.5, 3.9, '#2b2825', 0.4);             // the shop window
  mk(0.1, 4, 8, -5, 0.8, 0, '#8f8a83', 0.5); mk(0.1, 4, 8, 5, 0.8, 0, '#716d67', 0.45);
  for (let i = -2; i <= 2; i++) { mk(0.55, 0.05, 0.55, i * 1.7, 2.5, 0.9, '#ffe3bd', 16); mk(1.1, 0.05, 0.22, i * 1.9 + 0.6, 2.5, -1.7, '#ffe9cc', 7); }
  const g = new THREE.PMREMGenerator(renderer), t = g.fromScene(s, 0.012).texture; g.dispose();
  s.traverse(o => { if (o.isMesh) { o.geometry.dispose(); o.material.dispose(); } });
  return t;
}

// ------------------------------------------------------------------ materials
const NOISE = `
float tH(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yzx + 33.33); return fract((p.x + p.y) * p.z); }
float tN(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(tH(i), tH(i + vec3(1,0,0)), f.x), mix(tH(i + vec3(0,1,0)), tH(i + vec3(1,1,0)), f.x), f.y), mix(mix(tH(i + vec3(0,0,1)), tH(i + vec3(1,0,1)), f.x), mix(tH(i + vec3(0,1,1)), tH(i + vec3(1,1,1)), f.x), f.y), f.z); }`;

// shared by them all: position in the tool's own frame, and the food's colour thrown up onto (or mirrored in) the working end
function patch(mat, uni, { color = '', rough = '', normal = '', out = '' }) {
  mat.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, uni);
    sh.vertexShader = 'varying vec3 vTp;\n' + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n vTp = position;');
    sh.fragmentShader = ('varying vec3 vTp; uniform vec3 uFood; uniform float uNear, uSeed;\n' + NOISE + '\n' + sh.fragmentShader)
      .replace('#include <color_fragment>', '#include <color_fragment>\n vec3 tp = vTp * 1000.0 + uSeed;\n' + color)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n' + rough)
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + normal)
      .replace('#include <opaque_fragment>', `
        vec3 tR = inverseTransformDirection(reflect(-normalize(vViewPosition), normal), viewMatrix), tNw = inverseTransformDirection(normal, viewMatrix);
        float tClose = uNear * (1.0 - smoothstep(0.012, 0.085, vTp.z));
        ` + out + '\n#include <opaque_fragment>');
  };
  return mat;
}
const MIRROR = 'outgoingLight = mix(outgoingLight, uFood * 0.55, 0.8 * tClose * smoothstep(0.12, -0.45, tR.y));';
const BOUNCE = 'outgoingLight = mix(outgoingLight, outgoingLight * (0.55 + uFood), 0.6 * tClose * smoothstep(0.3, -0.7, tNw.y));';

export function toolMaterial(kind, env, food, seed) {
  const uni = { uFood: { value: new THREE.Color(food) }, uNear: { value: 1 }, uSeed: { value: seed } };
  let m;
  if (kind === 'wood') m = patch(new THREE.MeshPhysicalMaterial({ color: '#ffffff', roughness: 0.58, envMap: env, envMapIntensity: 0.42, specularIntensity: 0.7 }), uni, {
    // beech: long even grain, a few darker growth bands wandering across it, short flecks; the bowl is a shade darker from years of fruit
    color: `float gW = tN(tp * vec3(0.09, 0.09, 0.011)) * 5.0, gB = 0.5 + 0.5 * sin((tp.x * 0.75 + tp.y * 1.3) + gW * 2.4);
      float gF = tN(tp * vec3(4.2, 4.2, 0.11)), gS = tN(tp * vec3(9.0, 9.0, 0.5));
      vec3 wd = mix(vec3(0.60, 0.385, 0.205), vec3(0.385, 0.205, 0.088), 0.20 + 0.42 * gB * gB * gB + 0.36 * (gF - 0.4));
      wd *= 1.0 - 0.26 * smoothstep(0.72, 0.92, gS); wd *= 0.93 + 0.14 * tN(tp * 0.06);
      float used = 1.0 - smoothstep(-0.004, 0.046, vTp.z + 0.012 * tN(tp * 0.25)); wd = mix(wd, wd * mix(vec3(0.72), uFood * 1.15 + 0.25, 0.4), used * 0.75);
      diffuseColor.rgb = wd;`,
    rough: 'roughnessFactor = clamp(roughnessFactor + 0.22 * (gF - 0.5) - 0.12 * used, 0.2, 1.0);',
    normal: 'normal = normalize(normal + 0.10 * vec3(gF - 0.5, gS - 0.5, 0.0));', out: BOUNCE });
  else if (kind === 'steel') m = patch(new THREE.MeshStandardMaterial({ color: '#d3d0ca', metalness: 1, roughness: 0.17, envMap: env, envMapIntensity: 1.05 }), uni, {
    // satin polish: fine lines along the length, softer patches from the dishwasher
    color: 'float bL = 0.5 * (tN(tp * vec3(11.0, 11.0, 0.07)) + tN(tp * vec3(5.0, 5.0, 0.03))), bP = tN(tp * vec3(0.16, 0.16, 0.09));',
    rough: 'roughnessFactor = clamp(roughnessFactor + 0.07 * (bL - 0.5) + 0.12 * (bP - 0.45), 0.08, 0.6);',
    normal: 'normal = normalize(normal + 0.012 * (bL - 0.5) * vec3(1.0, 1.0, 0.0));', out: MIRROR });
  else if (kind === 'ceramic') m = patch(new THREE.MeshPhysicalMaterial({ color: '#efece5', roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.06, envMap: env, envMapIntensity: 0.42 }), uni, { out: BOUNCE });
  else if (kind === 'grip') m = patch(new THREE.MeshPhysicalMaterial({ color: '#17171a', roughness: 0.5, envMap: env, envMapIntensity: 0.6 }), uni, { color: 'float gG = tN(tp * 2.6);', rough: 'roughnessFactor += 0.16 * (gG - 0.5);' });
  else if (kind === 'clear') {
    // moulded polycarbonate: nearly nothing face on, milky toward its edges, and the lamps in it
    m = patch(new THREE.MeshPhysicalMaterial({ color: '#e9eef0', roughness: 0.1, transparent: true, depthWrite: false, envMap: env, envMapIntensity: 0.9 }), uni, {
      out: `float tE = pow(1.0 - abs(dot(normal, normalize(vViewPosition))), 2.2), tA = 0.10 + 0.62 * tE, tS = min(1.0, dot(totalSpecular, vec3(0.45)));
        outgoingLight = (totalDiffuse * tA * 0.8 + totalSpecular) / max(tA + tS, 0.02); diffuseColor.a = clamp(tA + tS, 0.0, 0.95);` });
  }
  m.userData.near = uni.uNear; m.customProgramCacheKey = () => 'tool-' + kind;
  return m;
}

// ------------------------------------------------------------------ the tools
// body gets the meshes; returns { scoop: where a serving rides, lip: where a sauce leaves, a, b: a line along it for its
// shadow, r, grip(0 open .. 1 shut), fill(0..1), near(0..1) }
export function buildUtensil(type, body, { env, food = '#b08050', sauce = null, seed = 0 }) {
  const mats = [], mat = k => { const m = toolMaterial(k, env, food, seed); mats.push(m.userData.near); return m; };
  const mesh = (g, m) => { const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; body.add(o); return o; };
  const out = { scoop: [0, -0.002, 0], lip: null, a: [0, 0, 0.01], b: [0, 0.02, 0.2], r: 0.0075, grip() {}, fill() {}, near(k) { mats.forEach(u => (u.value = k)); } };
  const spoon = once('spoon:' + type, () => spoonFor(type));
  if (spoon) {
    mesh(spoon.geo, mat(type === 'spoon' ? 'wood' : type === 'soup' ? 'ceramic' : 'steel'));
    if (type === 'ladle') out.b = [0, 0.074, 0.165];
    if (type === 'soup') { out.a = [0, 0, 0]; out.b = [0, 0.04, 0.105]; out.r = 0.011; }
    if (sauce) {
      // what it carries: level with the rim, standing a little proud in the middle
      const g = new THREE.SphereGeometry(1, 40, 16).scale(spoon.bw * 0.93, 0.0036, spoon.a * 0.93).translate(0, -0.0022, 0);
      const f = mesh(g, new THREE.MeshPhysicalMaterial({ color: sauce.color, roughness: sauce.rough, clearcoat: sauce.coat, clearcoatRoughness: 0.08, envMap: env, envMapIntensity: 0.5 }));
      f.visible = false; out.lip = [-spoon.bw * 0.96, 0, 0];
      out.fill = k => { f.visible = k > 0.02; const s = Math.cbrt(Math.max(k, 1e-3)); f.scale.set(s, k, s); f.position.set(-spoon.bw * 0.9 * (1 - s), -spoon.D * 0.45 * (1 - k), 0); };
    }
  } else if (type === 'tongs') {
    const o = mesh(once(type, () => {
      const g = tongsGeometry(0.0195), c = tongsGeometry(0.0085);
      g.morphAttributes.position = [c.attributes.position]; g.morphAttributes.normal = [c.attributes.normal];
      return g;
    }), mat('steel'));
    out.grip = k => { o.morphTargetInfluences[0] = k; };
    out.a = [0, 0, 0]; out.b = [0, 0, 0.18]; out.r = 0.013; out.scoop = [0, -0.004, -0.002]; out.spread = [0.7, 1.7, 1.7];
  } else if (type === 'disher') {
    const R = 0.0225, st = mat('steel'), prof = [];
    for (let i = 0; i <= 20; i++) { const a = i / 20 * Math.PI / 2; prof.push([Math.max(1e-5, Math.sin(a) * R), -Math.cos(a) * R]); }
    prof.push([R + 0.0007, 0.0006], [R + 0.0002, 0.0012], [R - 0.0009, 0.0007]);
    for (let i = 20; i >= 0; i--) { const a = i / 20 * Math.PI / 2; prof.push([Math.max(1e-5, Math.sin(a) * (R - 0.0012)), -Math.cos(a) * (R - 0.0012)]); }
    const cup = mesh(new THREE.LatheGeometry(prof.map(p => new THREE.Vector2(...p)), 56), st); cup.material.side = THREE.DoubleSide;
    // the sweeper blade lying in the cup, its shaft, the thumb lever and the grip
    const bl = []; for (let i = 0; i <= 14; i++) { const a = -Math.PI * 0.47 + i / 14 * Math.PI * 0.94; bl.push([Math.sin(a) * (R - 0.0021), -Math.cos(a) * (R - 0.0021)]); }
    mesh(sweep(bl, () => ({ w: 0.0042, t: 0.0008, e: 0.3 }), { n: 40, m: 16 }), st);
    mesh(sweep([[0.0215, -0.001], [0.035, 0.0005], [0.062, 0.005]], (z, s, S) => ({ w: mix(0.0062, 0.0042, smooth(0.022, 0.034, z)), t: 0.0074, e: 0.9 }), { n: 24, m: 24 }), st);
    mesh(sweep([[0.036, 0.0075], [0.046, 0.0125], [0.06, 0.0165], [0.078, 0.0205], [0.092, 0.0275]], (z, s, S) => ({ w: mix(0.0034, 0.0078, smooth(0.05, 0.08, z)) * ends(s, S, 0.003, 0.006), t: 0.0016, e: 0.35 }), { n: 40, m: 20 }), st);
    mesh(sweep([[0.053, 0.003], [0.075, 0.0075], [0.115, 0.0165], [0.158, 0.026]], (z, s, S) => { const k = ends(s, S, 0.004, 0.009), b = Math.sin(clamp(s / S) * Math.PI); return { w: (0.0078 + 0.0022 * b + 0.0012 * smooth(0.12, 0.155, z)) * k, t: (0.0150 + 0.0035 * b) * k, e: 0.85 }; }, { n: 70, m: 32 }), mat('grip'));
    out.scoop = [0, 0.001, 0]; out.b = [0, 0.024, 0.15]; out.r = 0.0105;
  } else if (type === 'scoop') {
    const D = 0.027, cm = mat('clear'), back = cm.clone(); back.onBeforeCompile = cm.onBeforeCompile; back.customProgramCacheKey = cm.customProgramCacheKey; back.side = THREE.BackSide;
    const parts = [
      sweep([[-0.042, -0.019], [-0.03, -0.0125], [-0.012, -0.0035], [0.004, 0], [0.02, 0], [0.032, 0]], (z, s, S) => { const b = smooth(0.021, 0.0318, z), y = z < 0.004 ? 0.019 * Math.pow(clamp((0.004 - z) / 0.046), 1.25) : 0; return { w: 0.0245 - 0.0035 * b + 0.001 * smooth(0, -0.04, z), t: 0.0019, d: (D - y) * (1 - Math.pow(b, 3)), k: 5, e: 0.35 }; }, { n: 60, m: 64 }),
      sweep([[0.0295, -0.005], [0.045, -0.0035], [0.085, 0.004], [0.128, 0.011]], (z, s, S) => ({ w: (0.0072 + 0.0014 * smooth(0.06, 0.12, z)) * ends(s, S, 1e-5, 0.008), t: 0.0095 * (0.3 + 0.7 * ends(s, S, 1e-5, 0.007)), e: 0.75 }), { n: 40, m: 28 }),
    ];
    for (const g of parts) [back, cm].forEach((m, i) => { const o = mesh(g, m); o.castShadow = false; o.renderOrder = 4 + i; });
    out.scoop = [0, -0.0235, -0.004]; out.b = [0, 0.01, 0.12]; out.r = 0.005;
  }
  return out;
}

// how each lies in its bowl: up = the handle's rise, sink = how far below the top of the heap the rim of its working end is
export const REST = {
  spoon: { up: 0.36, sink: 0.002, roll: 0.12 }, tongs: { up: 0.27, sink: -0.005, roll: -0.3 }, scoop: { up: 0.3, sink: -0.015, roll: 0.1 }, soup: { up: 0.16, sink: 0.001, roll: 0.14 },
  ladle: { up: 0.07, sink: -0.0035, roll: 0.05 }, metal: { up: 0.2, sink: -0.0035, roll: 0.1 }, disher: { up: 0.4, sink: 0.006, roll: 0.1 },
};
