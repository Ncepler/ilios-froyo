// The filled bowls on the bar, as path-traced pictures laid over real relief.
//
// Each bowl was filled by physics and photographed offline (source/bowls: settle.py, soft.py, shoot.py) from three places along
// the line, with a depth map for every picture. Here the depth map becomes a surface and the pictures are projected back onto it
// from where they were taken, blended by where you stand now. So a bowl keeps its light, its translucency and every small shadow,
// still turns properly as you walk past, and still hides or is hidden by the spoon standing in it. The pictures are
// scene-linear light, so they go through the same tone mapping as the rest of the bar.

import * as THREE from 'three';

const VERT = `
varying vec3 vP; varying vec2 vUv0;
void main() { vP = position; vUv0 = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;

const FRAG = `
uniform sampler2D mapA, mapB, depB; uniform float mixB, scale, gain, glow; uniform vec2 zr, tanF;
uniform vec3 camB, rB, uB, fB; uniform vec3 toolA, toolB; uniform float toolR;
varying vec3 vP; varying vec2 vUv0;
// how much of the light the utensil standing in the bowl keeps off this point: the lamp's ray against the handle, a soft capsule
float toolShade(vec3 p) {
  if (toolR <= 0.0) return 1.0;
  vec3 L = normalize(vec3(-0.6, 1.6, 1.3)), d = toolB - toolA, w = p - toolA;
  float b = dot(L, d), c = dot(d, d), e = dot(L, w), f = dot(d, w), den = max(c - b * b, 1e-6);
  float s = clamp((f - b * e) / den, 0.0, 1.0), t = max(b * s - e, 0.0);
  float gap = length(w + L * t - d * s);
  return 1.0 - 0.52 * (1.0 - smoothstep(toolR * 0.55, toolR * 1.35 + t * 0.12, gap)) * step(0.0005, t + toolR);
}
void main() {
  vec4 a = texture2D(mapA, vUv0);
  #ifdef ALPHA_TO_COVERAGE
    float cov = clamp((a.a - 0.5) / max(fwidth(a.a), 1e-4) + 0.5, 0.0, 1.0);
    if (cov <= 0.0) discard;
  #else
    float cov = 1.0; if (a.a < 0.5) discard;
  #endif
  vec3 col = a.rgb;
  if (mixB > 0.0) {
    vec3 q = vP - camB; float z = dot(q, fB);
    vec2 uv = vec2(dot(q, rB) / (z * tanF.x), dot(q, uB) / (z * tanF.y)) * 0.5 + 0.5;
    vec4 b = texture2D(mapB, uv);
    float zb = mix(zr.x, zr.y, texture2D(depB, vec2(uv.x, 1.0 - uv.y)).r);
    // only where the second picture saw this very point, not something in front of it
    float ok = step(0.95, b.a) * smoothstep(0.0075, 0.003, abs(zb - z));
    col = mix(col, b.rgb, mixB * ok);
  }
  gl_FragColor = vec4(col * scale * gain * toolShade(vP) * (1.0 + glow), cov);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

// the same relief for the crease map (post.js): its normal from the slope of the surface, alpha 0 so the picture is left alone
const AO_MAT = new THREE.ShaderMaterial({
  side: THREE.DoubleSide, blending: THREE.NoBlending, uniforms: { mapA: { value: null } },
  vertexShader: 'varying vec3 vV; varying vec2 vUv0; void main() { vUv0 = uv; vec4 p = modelViewMatrix * vec4(position, 1.0); vV = p.xyz; gl_Position = projectionMatrix * p; }',
  fragmentShader: 'uniform sampler2D mapA; varying vec3 vV; varying vec2 vUv0; void main() { if (texture2D(mapA, vUv0).a < 0.5) discard; vec3 n = normalize(cross(dFdx(vV), dFdy(vV))); gl_FragColor = vec4(n * 0.5 + 0.5, 0.0); }',
});

export class BowlReliefs {
  constructor(manifest, base, { onReady, anisotropy = 4 } = {}) {
    this.m = manifest; this.base = base; this.onReady = onReady; this.anisotropy = anisotropy; this.list = [];
    this.loader = new THREE.TextureLoader();
  }

  has(key) { return !!(this.m && this.m.bowls && this.m.bowls[key]); }

  top(key) { return this.m.bowls[key].top; }

  // shell: the plain bowl that stands in (and is clicked, and throws the shadow) until the pictures are here
  add(key, group, shell) {
    const e = { key, group, shell, d: this.m.bowls[key], state: 0, views: null, mesh: null, cur: -1 };
    this.list.push(e);
    return e;
  }

  async load(e) {
    e.state = 1;
    const M = this.m, url = f => `${this.base}/${f}`;
    try {
      const [bin, ...tex] = await Promise.all([
        fetch(url(e.key + '.bin')).then(r => { if (!r.ok) throw new Error('bowl ' + e.key); return r.arrayBuffer(); }),
        ...e.d.az.map((_, i) => this.loader.loadAsync(url(`${e.key}_${i}.webp`))),
      ]);
      const [gw, gh] = M.grid, D = new Uint16Array(bin), tx = Math.tan(M.fov * Math.PI / 360), ty = tx / M.aspect;
      e.views = e.d.az.map((az, i) => {
        const a = az * Math.PI / 180, el = e.d.el * Math.PI / 180, aim = new THREE.Vector3(...M.aim);
        const cam = new THREE.Vector3(Math.sin(a) * Math.cos(el), Math.sin(el), Math.cos(a) * Math.cos(el)).multiplyScalar(M.dist).add(aim);
        const f = aim.clone().sub(cam).normalize(), r = new THREE.Vector3().crossVectors(f, new THREE.Vector3(0, 1, 0)).normalize(), u = new THREE.Vector3().crossVectors(r, f);
        const map = tex[i];
        map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = this.anisotropy; map.generateMipmaps = true; map.minFilter = THREE.LinearMipmapLinearFilter;
        const n = gw * gh, P = new Float32Array(n * 3), U = new Float32Array(n * 2), Z = new Float32Array(n), off = i * n;
        for (let y = 0, k = 0; y < gh; y++) for (let x = 0; x < gw; x++, k++) {
          const t = D[off + k] / 65535, z = M.near + t * (M.far - M.near), sx = x / (gw - 1), sy = 1 - y / (gh - 1);
          const px = (2 * sx - 1) * tx * z, py = (2 * sy - 1) * ty * z;
          P[k * 3] = cam.x + r.x * px + u.x * py + f.x * z; P[k * 3 + 1] = cam.y + r.y * px + u.y * py + f.y * z; P[k * 3 + 2] = cam.z + r.z * px + u.z * py + f.z * z;
          U[k * 2] = sx; U[k * 2 + 1] = sy; Z[k] = t;
        }
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.BufferAttribute(U, 2)); g.setIndex(this.index(gw, gh));
        g.computeBoundingSphere();
        const half = new Uint16Array(n); for (let k = 0; k < n; k++) half[k] = THREE.DataUtils.toHalfFloat(Z[k]);
        const dep = new THREE.DataTexture(half, gw, gh, THREE.RedFormat, THREE.HalfFloatType); dep.minFilter = dep.magFilter = THREE.LinearFilter; dep.needsUpdate = true;
        return { az: a, cam, f, r, u, map, g, dep };
      });
      const mat = new THREE.ShaderMaterial({
        vertexShader: VERT, fragmentShader: FRAG, side: THREE.DoubleSide, alphaToCoverage: true,
        // soft edges by coverage; the frame's own alpha stays 1, or the page would shine through them
        blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.ZeroFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor,
        uniforms: { mapA: { value: null }, mapB: { value: null }, depB: { value: null }, mixB: { value: 0 }, scale: { value: M.scale }, gain: { value: 1 }, glow: { value: 0 },
          zr: { value: new THREE.Vector2(M.near, M.far) }, tanF: { value: new THREE.Vector2(tx, ty) }, camB: { value: new THREE.Vector3() }, rB: { value: new THREE.Vector3() }, uB: { value: new THREE.Vector3() }, fB: { value: new THREE.Vector3() },
          toolA: { value: new THREE.Vector3() }, toolB: { value: new THREE.Vector3() }, toolR: { value: 0 } },
      });
      mat.userData.noAO = true;            // the pictures already hold every contact shadow
      e.mesh = new THREE.Mesh(e.views[0].g, mat);
      e.mesh.raycast = () => {};
      e.group.add(e.mesh);
      if (e.shell) e.shell.traverse(o => { if (o.isMesh) o.material = SHELL; });
      e.state = 2;
      this.onReady && this.onReady(e);
    } catch (err) { e.state = 3; console.warn('Bowl picture missing', e.key, err.message); }      // the plain bowl stays
  }

  index(w, h) {
    if (this._ix) return this._ix;
    const a = new Uint16Array((w - 1) * (h - 1) * 6); let o = 0;
    for (let y = 0; y < h - 1; y++) for (let x = 0; x < w - 1; x++) { const k = y * w + x; a[o++] = k; a[o++] = k + w; a[o++] = k + 1; a[o++] = k + 1; a[o++] = k + w; a[o++] = k + w + 1; }
    return (this._ix = new THREE.BufferAttribute(a, 1));
  }

  // called by the ambient-occlusion pass once the rest of the scene is in its depth buffer
  drawForAO(renderer, camera, stage) {
    for (const e of this.list) {
      if (e.state !== 2 || !e.show) continue;
      if (!e.ao) { e.ao = new THREE.Mesh(e.mesh.geometry, AO_MAT.clone()); e.ao.matrixAutoUpdate = false; stage.add(e.ao); }
      e.ao.geometry = e.mesh.geometry; e.ao.material.uniforms.mapA.value = e.mesh.material.uniforms.mapA.value;
      e.ao.matrix.copy(e.mesh.matrixWorld);
    }
    for (const e of this.list) if (e.ao) e.ao.visible = e.show;
    if (stage.children.length) renderer.render(stage, camera);
  }

  // every frame, before drawing: load what is coming up, and choose the pictures that match where the camera is
  update(camera) {
    const c = camera.position;
    for (const e of this.list) {
      const dx = c.x - e.group.position.x, dz = c.z - e.group.position.z;
      if (e.state === 0 && Math.abs(dx) < 1.25) this.load(e);
      if (e.state !== 2) continue;
      e.show = e.mesh.visible = Math.abs(dx) < 1.6;      // show: the crease pass hides the mesh itself while it works
      if (!e.mesh.visible) continue;
      const az = Math.atan2(dx, dz), V = e.views, n = V.length;
      let i = 0; while (i < n - 2 && az > V[i + 1].az) i++;
      const t = n > 1 ? Math.min(1, Math.max(0, (az - V[i].az) / (V[i + 1].az - V[i].az))) : 0;
      const near = t < 0.5 ? i : i + 1, other = t < 0.5 ? i + 1 : i, k = t < 0.5 ? t : 1 - t, u = e.mesh.material.uniforms;
      const s = THREE.MathUtils.smoothstep(k, 0.12, 0.5) * 0.5;
      e.mesh.geometry = V[near].g; u.mapA.value = V[near].map; u.mixB.value = n > 1 ? s : 0;
      if (n > 1) { const B = V[other]; u.mapB.value = B.map; u.depB.value = B.dep; u.camB.value.copy(B.cam); u.rB.value.copy(B.r); u.uB.value.copy(B.u); u.fB.value.copy(B.f); }
      if (e.tool) {
        // the utensil's shadow across the food, from where its two ends are right now
        e.tool(u.toolA.value, u.toolB.value); e.group.worldToLocal(u.toolA.value); e.group.worldToLocal(u.toolB.value);
        u.toolR.value = u.toolA.value.length() < 0.35 ? e.toolR : 0;
      }
    }
  }
}

// the stand-in once its picture is up: not drawn, still clickable, still throws its shadow on the counter
const SHELL = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false });
SHELL.userData.noAO = true;

// a soft dark patch where a bowl's foot meets the counter
let _blob = null;
export function contactShadow(rx, rz) {
  if (!_blob) {
    const c = document.createElement('canvas'); c.width = c.height = 128;
    const x = c.getContext('2d'), g = x.createRadialGradient(64, 64, 20, 64, 64, 64);
    g.addColorStop(0, 'rgba(40,30,22,0.62)'); g.addColorStop(0.45, 'rgba(40,30,22,0.42)'); g.addColorStop(0.75, 'rgba(40,30,22,0.12)'); g.addColorStop(1, 'rgba(40,30,22,0)');
    x.fillStyle = g; x.fillRect(0, 0, 128, 128);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
    _blob = new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 });
  }
  const m = new THREE.Mesh(new THREE.PlaneGeometry(rx * 2, rz * 2).rotateX(-Math.PI / 2), _blob);
  m.position.y = 0.0006; m.raycast = () => {};
  return m;
}
