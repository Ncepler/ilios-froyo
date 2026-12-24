// The cup turning once while a new flavor pours in. Plain WebGL, no libraries. At rest the page shows the ordinary picture; this canvas
// only covers it for the turn, and draws exactly that picture at 0 and 360 degrees. Data: source/site2/spin.py.
const VERT = `
attribute vec3 p, n; attribute vec2 k; attribute float s;
uniform mat4 cam; uniform vec3 lo, size; uniform float turn, rest; uniform vec4 crop;
varying vec4 q; varying vec3 a, b; varying vec3 v;
vec3 ry(vec3 x, float t) { float c = cos(t), d = sin(t); return vec3(x.x * c + x.z * d, x.y, -x.x * d + x.z * c); }
void main() {
  vec3 w = lo + p * size; q = cam * vec4(ry(w, rest), 1.);                  // where the picture saw it
  vec4 g = cam * vec4(ry(w, rest + turn), 1.);
  gl_Position = vec4(g.xy * crop.xy + g.w * crop.zw, g.zw);
  a = ry(n, rest); b = ry(n, rest + turn); v = vec3(k, s);
}`;
const FRAG = `
precision highp float;
uniform sampler2D map0, map1, map2, map3; uniform float edge[4]; uniform vec3 A[4], B[4]; uniform float L[10]; uniform float scale, high; uniform int many;
varying vec4 q; varying vec3 a, b; varying vec3 v;
float light(vec3 n, float o) { return L[9] + o * (L[0] + L[1]*n.x + L[2]*n.y + L[3]*n.z + L[4]*n.x*n.y + L[5]*n.y*n.z + L[6]*(3.*n.y*n.y-1.) + L[7]*n.x*n.z + L[8]*(n.x*n.x-n.z*n.z)); }
vec3 lin(vec3 c) { return mix(c / 12.92, pow((c + .055) / 1.055, vec3(2.4)), step(.04045, c)); }
void main() {
  vec2 uv = q.xy / q.w * .5 + .5; float y = gl_FragCoord.y / high; vec3 pic = texture2D(map0, uv).rgb, ca = A[0], cb = B[0];
  if (many > 1 && y < edge[1]) { pic = texture2D(map1, uv).rgb; ca = A[1]; cb = B[1]; }
  if (many > 2 && y < edge[2]) { pic = texture2D(map2, uv).rgb; ca = A[2]; cb = B[2]; }
  if (many > 3 && y < edge[3]) { pic = texture2D(map3, uv).rgb; ca = A[3]; cb = B[3]; }
  vec3 m = normalize(a), r = normalize(b); float now = max(light(r, v.y), .04);
  vec3 seen = lin(pic) * scale * clamp(now / max(light(m, v.y), .04), .55, 1.7);     // the picture, relit for where it has turned to
  vec3 c = mix(mix(ca, cb, smoothstep(-.1, .1, v.z)) * now, seen, v.x) * 1.12;
  c = mix(c, 1. - exp(-(c - .6) / .4) * .4, step(.6, c));                            // same shoulder as the still pictures (cutouts.mjs)
  gl_FragColor = vec4(mix(c * 12.92, 1.055 * pow(c, vec3(1. / 2.4)) - .055, step(.0031308, c)), 1.);
}`;
const HALF = { raspberrytwist: ['raspberry', 'vanilla'], coffeetwist: ['coffee', 'vanilla'] };
// the still pictures' crop (pack.py), out of 2000
const X0 = 349, X1 = 1652, Y0 = 291, Y1 = 1830, SX = 2000 / (X1 - X0), SY = 2000 / (Y1 - Y0), OFF = SY * ((Y0 + Y1) / 2000 - 1);
export const TOP = .14;                                                       // headroom over the picture: the tip leans back and rises as it goes round
const CROP = [SX, SY / (1 + TOP), SX * (1 - (X0 + X1) / 2000), (OFF + 1) / (1 + TOP) - 1];

function camera(m) {                                                          // perspective * look-at, column by column
  const sub = (a, b) => a.map((x, i) => x - b[i]), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], unit = a => a.map(x => x / Math.hypot(...a)), cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const z = unit(sub(m.eye, m.aim)), x = unit(cross([0, 1, 0], z)), y = cross(z, x), f = 1 / Math.tan(m.fov * Math.PI / 360), n = .3, r = 1.2, A = (r + n) / (n - r), B = 2 * r * n / (n - r), e = m.eye;
  return new Float32Array([f * x[0], f * y[0], A * z[0], -z[0], f * x[1], f * y[1], A * z[1], -z[1], f * x[2], f * y[2], A * z[2], -z[2], -f * dot(x, e), -f * dot(y, e), -A * dot(z, e) + B, dot(z, e)]);
}

export async function load(box, keys) {
  const canvas = document.createElement('canvas'), gl = canvas.getContext('webgl', { alpha: true, antialias: true });
  if (!gl) return null;
  const ok = r => { if (!r.ok) throw new Error(r.url); return r; }, image = async s => { const i = new Image(); i.src = s; await i.decode(); return i; };
  const pics = [...keys, 'cup'];
  const [m, bin, ...imgs] = await Promise.all([fetch('img/cups/spin.json').then(ok).then(r => r.json()), fetch('img/cups/spin.bin').then(ok).then(r => r.arrayBuffer()), ...pics.map(k => image(`../assets/cup/${k}.webp`))]);
  const prog = gl.createProgram();
  for (const [t, s] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]]) { const h = gl.createShader(t); gl.shaderSource(h, s); gl.compileShader(h); if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(h)); gl.attachShader(prog, h); }
  gl.linkProgram(prog); if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog)); gl.useProgram(prog);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Uint8Array(bin, 0, m.verts * 12), gl.STATIC_DRAW);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(bin, m.verts * 12, m.index), gl.STATIC_DRAW);
  for (const [name, n, type, at] of [['p', 3, gl.UNSIGNED_SHORT, 0], ['k', 2, gl.UNSIGNED_BYTE, 6], ['n', 3, gl.BYTE, 8], ['s', 1, gl.BYTE, 11]]) { const l = gl.getAttribLocation(prog, name); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, n, type, true, 12, at); }
  const U = n => gl.getUniformLocation(prog, n), u = Object.fromEntries(['turn', 'high', 'many', 'edge', 'A', 'B', 'L'].map(n => [n, U(n)])), tex = {};
  gl.uniformMatrix4fv(U('cam'), false, camera(m)); gl.uniform3fv(U('lo'), m.lo); gl.uniform3fv(U('size'), m.hi.map((h, i) => h - m.lo[i])); gl.uniform1f(U('rest'), m.turn); gl.uniform4fv(U('crop'), CROP); gl.uniform1f(U('scale'), m.scale);
  [0, 1, 2, 3].forEach(i => gl.uniform1i(U('map' + i), i)); gl.enable(gl.DEPTH_TEST); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
  pics.forEach((k, i) => { tex[k] = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex[k]); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, imgs[i]); for (const [a, b] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, a, b); });
  Object.assign(canvas.style, { position: 'absolute', left: 0, bottom: 0, width: '100%', height: `${100 * (1 + TOP)}%`, pointerEvents: 'none' });
  const spin = { canvas, ok: true, full: 1 + TOP };
  canvas.addEventListener('webglcontextlost', () => { spin.ok = false; });                     // the page goes back to the plain pour

  // layers: [{ key, edge }] oldest first, edge = how high that flavor has got, in picture heights (all the way is 1 + TOP). turn in radians.
  spin.draw = (layers, turn) => {
    const s = Math.min(devicePixelRatio || 1, 2), w = Math.round(box.clientWidth * s), high = box.clientHeight * s, h = Math.round(high * (1 + TOP));
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; } gl.viewport(0, 0, w, h);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.uniform1f(u.turn, turn); gl.uniform1f(u.high, high);
    const put = (t, i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t); }, four = f => new Float32Array([0, 1, 2, 3].flatMap(i => f(layers[Math.min(i, layers.length - 1)])));
    layers.forEach((l, i) => put(tex[l.key], i)); for (let i = layers.length; i < 4; i++) put(tex[layers[0].key], i);
    gl.uniform1i(u.many, layers.length); gl.uniform1fv(u.edge, four(l => [l.edge])); gl.uniform1fv(u.L, m.light.froyo);
    gl.uniform3fv(u.A, four(l => m.tint[(HALF[l.key] || [l.key])[0]])); gl.uniform3fv(u.B, four(l => m.tint[(HALF[l.key] || [l.key, l.key])[1]]));
    gl.drawElements(gl.TRIANGLES, m.froyo, gl.UNSIGNED_SHORT, 0);
    put(tex.cup, 0); gl.uniform1i(u.many, 1); gl.uniform1fv(u.L, m.light.cup); const c = new Float32Array([...m.tint.cup, 0, 0, 0, 0, 0, 0, 0, 0, 0]); gl.uniform3fv(u.A, c); gl.uniform3fv(u.B, c);
    gl.drawElements(gl.TRIANGLES, m.index - m.froyo, gl.UNSIGNED_SHORT, m.froyo * 2);
  };
  spin.draw([{ key: keys[0], edge: 1 }], 0);                                 // compiles and uploads now, not on the first click
  return spin;
}
