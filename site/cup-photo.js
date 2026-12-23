// The visitor's cup at the bar: the real settled swirl and the paper bowl as meshes, wearing path-traced pictures of themselves.
//
// The swirl was settled as a yield-stress paste and photographed offline from the bar's own eye point (source/still/swirl.py,
// source/cup/shoot.py): the froyo once per flavour, the bowl once, each with the other one there in the light but out of the shot.
// Here every point looks itself up in the picture by where it was when the picture was taken, so the picture stays stuck to the froyo
// when a heavy scoop presses it down. What the picture could not see (the far side) gets plain shading in the same colours.
// Toppings darken the froyo beneath them through a height map of everything lying on it.

import * as THREE from 'three';

const VERT = `
attribute vec3 rest; uniform mat4 photo;
varying vec4 vQ; varying vec3 vP, vN;
void main() { vQ = photo * vec4(rest, 1.0); vP = position; vN = normal; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;

const FRAG = `
uniform sampler2D map, seen, load; uniform float scale, hasLoad, loadW, loadY; uniform vec3 mean, eye, sun;
varying vec4 vQ; varying vec3 vP, vN;
vec2 loadAt(vec2 xz) { return texture2D(load, xz / loadW + 0.5).rg * loadY; }      // r: top of whatever lies here, g: the froyo itself
void main() {
  vec2 uv = vQ.xy / vQ.w * 0.5 + 0.5; float z = vQ.z / vQ.w * 0.5 + 0.5;
  vec3 n = normalize(vN);
  // did the camera see this point? softened over a few texels, so the join never shows as a line
  float s = 0.0;
  for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) s += step(z - 0.0035, texture2D(seen, uv + vec2(float(i), float(j)) / 900.0).r);
  s = smoothstep(0.2, 0.9, s / 9.0) * smoothstep(0.02, 0.22, dot(n, normalize(eye - vP)));
  vec3 plain = mean * (0.50 + 0.22 * n.y + 0.42 * max(dot(n, sun), 0.0));
  vec3 col = mix(plain, texture2D(map, uv).rgb * scale, s);
  if (hasLoad > 0.5) {
    // walk toward the lamp under the toppings: soft shadow; and a dark crease where one touches the froyo
    float sh = 0.0;
    for (int i = 1; i <= 9; i++) {
      float t = 0.0022 * float(i) * (1.0 + 0.09 * float(i)); vec3 p = vP + sun * t; vec2 h = loadAt(p.xz);
      sh = max(sh, smoothstep(0.0008, 0.0060, h.r - h.g) * smoothstep(-0.0010 - 0.1 * t, 0.0022 + 0.1 * t, h.r - p.y) * (1.0 - 0.05 * float(i)));
    }
    float cr = 0.0;
    for (int i = 0; i < 8; i++) { float a = float(i) * 0.7854; vec2 h = loadAt(vP.xz + vec2(cos(a), sin(a)) * 0.0034); cr += smoothstep(0.0012, 0.006, h.r - h.g) * smoothstep(-0.001, 0.002, h.r - vP.y); }
    // light that got into the froyo elsewhere comes back out here: its own shadows are warm, not grey
    col *= mix(vec3(1.0), mix(vec3(0.60), pow(mean / max(mean.r, 1e-3), vec3(1.0)) * 0.62, 0.55), sh);
    col *= mix(vec3(1.0), vec3(0.66, 0.62, 0.57), cr / 8.0);
  }
  gl_FragColor = vec4(col, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

// for the crease map (post.js): the surface's own normal, alpha 0 = the picture already has its creases
const AO_MAT = new THREE.ShaderMaterial({
  side: THREE.DoubleSide, blending: THREE.NoBlending,
  vertexShader: 'varying vec3 vN; void main() { vN = normalMatrix * normal; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: 'varying vec3 vN; void main() { gl_FragColor = vec4(normalize(vN) * 0.5 + 0.5, 0.0); }',
});
const DEPTH_MAT = new THREE.MeshBasicMaterial({ colorWrite: false, side: THREE.DoubleSide });

export class CupPhoto {
  // resolves to null when anything is missing: the bar then builds the plain cup and rope
  static async load(base, renderer, flavor) {
    try {
      const m = await fetch(`${base}/cup.json`).then(r => { if (!r.ok) throw new Error('cup.json'); return r.json(); });
      const p = new CupPhoto(m, base, renderer);
      const [gf, gc, cupMap, froyoMap] = await Promise.all([p.geometry('froyo'), p.geometry('cup'), p.picture('cup'), p.picture(flavor)]);
      p.build(gf, gc, cupMap, froyoMap); p.flavor = flavor;
      return p;
    } catch (e) { console.warn('Cup pictures missing', e.message); return null; }
  }

  constructor(m, base, renderer) { this.m = m; this.base = base; this.renderer = renderer; this.loader = new THREE.TextureLoader(); this.maps = {}; }

  picture(key) {
    return this.maps[key] || (this.maps[key] = this.loader.loadAsync(`${this.base}/${key}.webp`).then(t => {
      t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = Math.min(8, this.renderer.capabilities.getMaxAnisotropy());
      // the picture's average colour, for the side it could not see
      const c = document.createElement('canvas'); c.width = c.height = 1; const x = c.getContext('2d', { willReadFrequently: true });
      const w = t.image.width; x.drawImage(t.image, w * 0.35, key === 'cup' ? w * 0.66 : w * 0.38, w * 0.3, w * 0.18, 0, 0, 1, 1);
      const d = x.getImageData(0, 0, 1, 1).data; t.userData.mean = new THREE.Color().setRGB(d[0] / 255, d[1] / 255, d[2] / 255, THREE.SRGBColorSpace);
      return t;
    }));
  }

  async geometry(name) {
    const d = this.m.mesh[name], buf = await fetch(`${this.base}/${name}.bin`).then(r => { if (!r.ok) throw new Error(name); return r.arrayBuffer(); });
    const nb = d.verts * 6, q = new Uint16Array(buf, 0, d.verts * 3), P = new Float32Array(d.verts * 3);
    for (let i = 0; i < P.length; i++) { const k = i % 3; P[i] = d.lo[k] + q[i] / 65535 * (d.hi[k] - d.lo[k]); }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('rest', new THREE.BufferAttribute(P.slice(), 3));
    g.setIndex(new THREE.BufferAttribute(new Uint32Array(buf, nb + (4 - nb % 4) % 4, d.index), 1));
    g.computeVertexNormals();
    return g;
  }

  build(gf, gc, cupMap, froyoMap) {
    const m = this.m, cam = new THREE.PerspectiveCamera(m.fov, 1, 0.45, 0.85), turn = new THREE.Matrix4().makeRotationY(m.turn);
    cam.position.set(...m.eye); cam.lookAt(...m.aim); cam.updateMatrixWorld();
    const photo = new THREE.Matrix4().multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse).multiply(turn);
    const back = turn.clone().invert(), eye = new THREE.Vector3(...m.eye).applyMatrix4(back), sun = new THREE.Vector3(-0.6, 1.6, 1.3).applyMatrix4(back).normalize();
    const mk = (map, side, load) => new THREE.ShaderMaterial({
      vertexShader: VERT, fragmentShader: FRAG, side,
      uniforms: { map: { value: map }, seen: { value: null }, load: { value: load }, hasLoad: { value: 0 }, loadW: { value: 1 }, loadY: { value: 0.2 }, scale: { value: m.scale },
        mean: { value: map.userData.mean.clone().multiplyScalar(m.scale) }, eye: { value: eye }, sun: { value: sun }, photo: { value: photo } },
    });
    this.group = new THREE.Group();
    this.froyo = new THREE.Mesh(gf, mk(froyoMap, THREE.FrontSide, null)); this.cup = new THREE.Mesh(gc, mk(cupMap, THREE.DoubleSide, null));
    for (const o of [this.froyo, this.cup]) {
      o.castShadow = true; o.material.userData.noAO = true; o.raycast = () => {}; o.frustumCulled = false; this.group.add(o);
      // which points the picture saw: this mesh's own depth from the camera that took it
      const rt = new THREE.WebGLRenderTarget(1024, 1024); rt.depthTexture = new THREE.DepthTexture(1024, 1024, THREE.UnsignedIntType);
      const s = new THREE.Scene(), t = new THREE.Mesh(o.geometry, DEPTH_MAT); t.applyMatrix4(turn); s.add(t);
      const R = this.renderer, old = R.getRenderTarget(); R.setRenderTarget(rt); R.clear(); R.render(s, cam); R.setRenderTarget(old);
      o.material.uniforms.seen.value = rt.depthTexture;
      t.geometry = null;
    }
    this.group.rotation.y = 0; this.turn = m.turn;
  }

  // the same fields the drawn rope has, so the bar can press it down and drop things on it
  get pos() { return this.froyo.geometry.attributes.position.array; }
  get nor() { return this.froyo.geometry.attributes.normal.array; }
  get index() { return this.froyo.geometry.index.array; }
  get geometryF() { return this.froyo.geometry; }

  async setFlavor(key) {
    if (key === this.flavor) return;
    this.flavor = key;
    const t = await this.picture(key); if (this.flavor !== key) return;
    const u = this.froyo.material.uniforms; u.map.value = t; u.mean.value.copy(t.userData.mean).multiplyScalar(this.m.scale);
  }

  // surf: the bar's height map (top of everything) and the froyo alone
  setLoad(surf) {
    const { N, S } = surf, u = this.froyo.material.uniforms;
    if (!this.lt) {
      this.lt = new THREE.DataTexture(new Uint16Array(N * N * 2), N, N, THREE.RGFormat, THREE.HalfFloatType); this.lt.minFilter = this.lt.magFilter = THREE.LinearFilter;
      u.load.value = this.lt; u.loadW.value = N * S;
    }
    const d = this.lt.image.data, H = THREE.DataUtils.toHalfFloat; let any = false;
    // smoothed, or its cells would show as steps along the edge of every shadow
    let a = new Float32Array(N * N), b = new Float32Array(N * N);
    for (let i = 0; i < N * N; i++) { a[i] = Math.max(0, surf.h[i] - Math.max(0, surf.f[i])); if (a[i] > 0.0012) any = true; }
    for (let pass = 0; any && pass < 2; pass++) { for (let i = 0; i < N * N; i++) { const x = i % N, l = x ? i - 1 : i, q = x < N - 1 ? i + 1 : i, u = i >= N ? i - N : i, w = i < N * N - N ? i + N : i; b[i] = a[i] * 0.36 + (a[l] + a[q] + a[u] + a[w]) * 0.16; } [a, b] = [b, a]; }
    for (let i = 0; i < N * N; i++) { const f = Math.max(0, surf.f[i]); d[i * 2] = H((f + a[i]) / 0.2); d[i * 2 + 1] = H(f / 0.2); }
    u.hasLoad.value = any ? 1 : 0; this.lt.needsUpdate = true;
  }

  drawForAO(renderer, camera, stage) {
    if (!this.ao) { this.ao = [this.froyo, this.cup].map(o => { const q = new THREE.Mesh(o.geometry, AO_MAT); q.matrixAutoUpdate = false; q.frustumCulled = false; q.userData.src = o; stage.add(q); return q; }); }
    for (const q of this.ao) q.matrix.copy(q.userData.src.matrixWorld);
  }
}
