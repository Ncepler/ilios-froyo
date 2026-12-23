// The light on the pouring froyo, path-traced ahead of time (source/pour/bake.py) at a row of moments and read back by where each vertex sits on
// the rope: which node along it, which angle round it. Between two moments the light fades from one to the other. light.webp holds light over colour for froyo that keeps 94, 65 or 30% of the light (r, g, b).

import * as THREE from 'three';

export const L = {
  uLight: { value: null }, uBand: { value: new THREE.Vector3() }, uSpan: { value: new THREE.Vector2(1, 1) },     // rows of the two moments and the mix; node count, top
  uSpout: { value: 1 },      // the spout's mouth, in the cup's frame: froyo above it is still inside, out of sight
  uLamp: { value: new THREE.Color(0.93, 0.83, 0.70) },
};
let info = null;

export async function loadPourLight(base) {
  const J = await (await fetch(base + 'light.json')).json(), r = await fetch(base + 'light.webp');
  if (!r.ok) throw new Error('no baked light');
  const im = await createImageBitmap(await r.blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
  const t = new THREE.Texture(im);
  t.flipY = false; t.generateMipmaps = false; t.minFilter = t.magFilter = THREE.NearestFilter; t.colorSpace = THREE.NoColorSpace; t.needsUpdate = true;
  L.uLight.value = t; info = J; return J;
}
// is this light for this rope?
export const lightFits = rec => !!info && info.count === rec.count && Math.abs(info.t[info.t.length - 1] - rec.duration) < 0.02;

export function setLightTime(t, spoutY) {
  L.uSpout.value = spoutY;
  const T = info.t; let k = 0;
  while (k < T.length - 2 && T[k + 1] <= t) k++;
  L.uBand.value.set(k * info.ring, (k + 1) * info.ring, Math.min(1, Math.max(0, (t - T[k]) / (T[k + 1] - T[k]))));
  L.uSpan.value.set(info.count, info.top);
}

export const LIGHT_VERT = `
  uniform sampler2D uLight; uniform vec3 uBand; uniform vec2 uSpan;
  varying vec3 vLit; varying vec3 vPaste; varying float vHigh;
  vec3 litAt(float row, int i, int k) { vec3 c = texelFetch(uLight, ivec2(i, int(row) + k), 0).rgb; return c * c * uSpan.y; }
  vec3 litNode(int i, int k) {
    i = min(i, int(uSpan.x) - 1);
    return mix(litAt(uBand.x, i, k), litAt(uBand.y, i, k), uBand.z);
  }`;
// (vPaste: a place in the paste itself, so grain and specks travel with it as it falls)
export const LIGHT_VERT_MAIN = `
  vHigh = position.y;
  { int j = gl_VertexID / RING, k = gl_VertexID - j * RING, i = j / 2;
    vLit = (j - i * 2 == 0) ? litNode(i, k) : 0.5 * (litNode(i, k) + litNode(i + 1, k));
    float ph = float(k) / float(RING) * 6.2831853; vPaste = vec3(cos(ph) * 0.0105, float(j) * PITCH, sin(ph) * 0.0105); }`;
export const LIGHT_FRAG = `
  uniform vec3 uLamp; uniform float uSpout; varying vec3 vLit; varying vec3 vPaste; varying float vHigh;
  // light over colour for a froyo that keeps a of it, from the three that were traced
  float litFor(float a) {
    float x = 0.94, y = 0.65, z = 0.30;
    return max(0.0, vLit.r * (a - y) * (a - z) / ((x - y) * (x - z)) + vLit.g * (a - x) * (a - z) / ((y - x) * (y - z)) + vLit.b * (a - x) * (a - y) / ((z - x) * (z - y)));
  }`;
