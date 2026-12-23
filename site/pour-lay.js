// The pour on the page: soft serve laid from the star spout into the cup, as a server with a practised hand does it.
//
// The line the rope ends up on is given (assets/pour/path.json, from source/pour/path.py): a layer round the bottom of the bowl, a turn piled
// up in the middle, then the swirl the shop serves (source/still/swirl.py), including how it sagged when it settled. What is worked
// out here is how it gets there. The rope hangs from the spout in the curve a paste makes: it leaves straight down and touches down
// along the coil it is making. It is thin in the air and swells to its laid thickness as it lands (same volume), and once down
// it stays (its load is under the yield stress). At the end the spout pulls up out of the plume; the valve shuts, so the rope still hanging is
// drawn into a neck and snaps, and what is left turns over from the base up, under its own weight, into the hook.
//
// Recorded at 240 Hz in the same form as pour-sim.js's record, so scrolling scrubs it exactly in both directions. No three.js.

import { CUP } from './cup-dims.js';

const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

export const LAY = {
  FX: 1.10, FY: 0.91,       // a laid coil is wider and lower than the round rope
  LIFT_MIN: CUP.H + 0.006,  // the spout's cap never goes inside the cup
  V_FILL: 0.17, V_LAY: 0.125,   // m/s of rope laid, in the bowl and in the swirl
  R_AIR: 0.0078,    // the rope's radius in the air
  CLEAR_LAY: 0.021, // spout over the coil being laid
  PULL: 0.30,       // seconds of pulling away before it snaps
  PULL_H: 0.034,    // how far the spout rises in that time
  IN: 0.009,        // rope followed inside the spout
  REST: 1.4,        // seconds recorded after the break (the page lowers the cup in this time)
  rec: 1 / 240,
};

// path: { ds, swirl, plume, p, sag, r, n }: node spacing; the first node of the swirl and of its plume; per node position, sag, radius, ridge direction
export function layPour(path, opt = {}) {
  const P = { ...LAY, DS: path.ds, ...opt }, K = layer(P, path), m = path.r.length, dt = P.rec;
  const emitT = new Float64Array(m), frozenT = new Float64Array(m).fill(Infinity), frames = [], tmp = [0, 0, 0];
  let N = K.nozzle, n = 0, ff = 0, valveCloseT = -1, releaseT = -1, swirlT = -1;
  for (let k = 0, t = 0; t < 20; t = ++k * dt) {
    N = K.step(dt, N, t);
    if (K.closeT >= 0 && valveCloseT < 0) valveCloseT = K.closeT;
    if (K.relT >= 0 && releaseT < 0) releaseT = K.relT;
    while (n < K.count()) emitT[n++] = t;
    while (ff < n && K.done(ff)) frozenT[ff++] = t;
    if (swirlT < 0 && ff > path.swirl) swirlT = t;
    const ids = new Uint16Array(n - ff), pos = new Float32Array((n - ff) * 3);
    for (let i = ff; i < n; i++) { ids[i - ff] = i; K.at(i, tmp); pos.set(tmp, (i - ff) * 3); }
    frames.push({ t, n, ff, N: [N[0], N[1], N[2]], top: K.top(), ids, pos });
    if (releaseT >= 0 && t >= releaseT + P.REST) break;
  }
  return {
    params: P, count: m, duration: frames[frames.length - 1].t, emitT, frozenT, rad: Float32Array.from(path.r), final: Float32Array.from(K.X),
    path0: 0, pathN: path.n, frames, valveCloseT, releaseT, swirlT,
  };
}

// Lengths along the rope are in metres of laid rope; S is how much of it has touched down.
function layer(P, path) {
  const { ds, p, sag, r, plume } = path, m = r.length, X = new Float64Array(m * 3), END = (m - 1) * ds;
  for (let i = 0; i < m * 3; i++) X[i] = p[i] + sag[i];
  const at = (s, o) => {             // the line at s
    const f = Math.min(m - 1.001, Math.max(0, s / ds)), i = Math.floor(f), w = f - i;
    for (let k = 0; k < 3; k++) o[k] = X[i * 3 + k] * (1 - w) + X[i * 3 + 3 + k] * w;
    return o;
  };
  const rAt = s => { const f = Math.min(m - 1.001, Math.max(0, s / ds)), i = Math.floor(f); return r[i] + (r[i + 1] - r[i]) * (f - i); };
  const A = [0, 0, 0], B = [0, 0, 0], C = [0, 0, 0];
  const SF = (plume + 11) * ds;      // the plume stands by itself up to here; past it the rope still hangs from the spout when it closes
  const KN = 48, cur = new Float64Array((KN + 1) * 3), arc = new Float64Array(KN + 1);
  const g = u => smooth(0, 0.013 + 0.022 * smooth(plume * ds - 0.02, SF, S), u);      // (it swells over a longer way where the plume is drawn up)
  let S = 0, M = 0, L = 0, tEnd = -1, tRel = -1, N0 = null, pull = 0, nz = null, c = 0, h0 = 0, up = 0, tUp = 0;
  const spout = (s, o) => {          // where the spout goes when the rope is touching down at s
    at(s, A); const up = smooth(plume * ds - 0.03, SF, s);
    const y = Math.max(P.LIFT_MIN, A[1] + rAt(s) + P.CLEAR_LAY);
    at(s + 0.011 * (1 - up), B);
    o[0] = B[0]; o[1] = y; o[2] = B[2]; return o;
  };
  const hang = N => {                // the curve from the touchdown up to the spout
    const s0 = Math.max(0, S); at(s0, A); at(s0 + 0.004, B); at(s0 - 0.004, C);
    let tx = B[0] - C[0], ty = B[1] - C[1], tz = B[2] - C[2]; const tl = Math.hypot(tx, ty, tz); tx /= tl; ty /= tl; tz /= tl;
    const d = Math.hypot(N[0] - A[0], N[1] - A[1], N[2] - A[2]), a = d * 0.42, b = d * 0.5;
    L = 0;
    for (let k = 0; k <= KN; k++) {
      const u = k / KN, v = 1 - u, w0 = v * v * v, w1 = 3 * v * v * u, w2 = 3 * v * u * u, w3 = u * u * u, o = k * 3;
      cur[o] = w0 * A[0] + w1 * (A[0] + tx * a) + w2 * N[0] + w3 * N[0];
      cur[o + 1] = w0 * A[1] + w1 * (A[1] + ty * a) + w2 * (N[1] - b) + w3 * N[1];
      cur[o + 2] = w0 * A[2] + w1 * (A[2] + tz * a) + w2 * N[2] + w3 * N[2];
      if (k) L += Math.hypot(cur[o] - cur[o - 3], cur[o + 1] - cur[o - 2], cur[o + 2] - cur[o - 1]);
      arc[k] = L;
    }
  };
  const lam = u => 1 + Math.max(0, (rAt(S + u) / P.R_AIR) ** 2 - 1) * g(u);       // how far the rope is drawn out, u of rope past the touchdown
  const weight = u => { const k = (S + u - SF) / (END - SF); return 0.35 * g(u) + 2.2 * Math.max(0, k) ** 2; };
  const DU = 0.0005, IN = P.IN;      // (the rope is followed from a little way up inside the spout, so its end never shows)
  let inside = IN;
  const reach = (u) => {             // distance along the hanging curve of the point u of rope past the touchdown
    let a = 0; const k = Math.floor(u / DU);
    for (let j = 0; j < k; j++) a += (lam((j + 0.5) * DU) + c * weight((j + 0.5) * DU)) * DU;
    return a + (lam(u) + c * weight(u)) * (u - k * DU);
  };
  const along = (a, o) => {
    if (a > L) { o[0] = cur[KN * 3]; o[1] = cur[KN * 3 + 1] + a - L; o[2] = cur[KN * 3 + 2]; return o; }      // still up in the spout
    a = Math.max(0, a); let k = 1; while (k < KN && arc[k] < a) k++;
    const w = (a - arc[k - 1]) / Math.max(1e-9, arc[k] - arc[k - 1]);
    for (let q = 0; q < 3; q++) o[q] = cur[(k - 1) * 3 + q] * (1 - w) + cur[k * 3 + q] * w;
    return o;
  };
  // the snapped end: from the shape it hung in to the shape it settles in, by turning each link from one to the other from the base up
  const iF = Math.ceil(SF / ds), nT = m - iF, tail = new Float64Array(nT * 3); let from = null, now = 0;
  const TAU = k => 0.30 + 0.62 * (k / nT) ** 1.3;
  const relax = () => {
    const a = now - tRel; at((iF - 1) * ds, A); let x = A[0], y = A[1], z = A[2];
    for (let k = 0; k < nT; k++) {
      const o = k * 3, w = smooth(0, 1, a / TAU(k)), wl = 1 - Math.exp(-a * 9) * (1 - w);
      let fx = X[(iF + k) * 3] - X[(iF + k - 1) * 3], fy = X[(iF + k) * 3 + 1] - X[(iF + k - 1) * 3 + 1], fz = X[(iF + k) * 3 + 2] - X[(iF + k - 1) * 3 + 2];
      const lf = Math.hypot(fx, fy, fz), hl = Math.hypot(from[o], from[o + 1], from[o + 2]) || 1e-9;
      let dx = from[o] / hl * (1 - w) + fx / lf * w, dy = from[o + 1] / hl * (1 - w) + fy / lf * w, dz = from[o + 2] / hl * (1 - w) + fz / lf * w;
      const l = Math.hypot(dx, dy, dz), len = hl * (1 - wl) + lf * wl;
      x += dx / l * len; y += dy / l * len; z += dz / l * len; tail[o] = x; tail[o + 1] = y; tail[o + 2] = z;
    }
  };
  // where the lay starts: with the first point of the line just leaving the spout
  const init = () => { S = -0.05; for (let k = 0; k < 40; k++) { nz = spout(S, [0, 0, 0]); hang(nz); let u = 0, a = 0; while (a < L + IN) { a += lam(u + DU / 2) * DU; u += DU; } M = u; S = -M; } };
  init(); N0 = nz.slice();
  const K = {
    closeT: -1, relT: -1,
    top: () => { let h = CUP.ZB; for (let i = 0; i < m && i * ds <= S; i += 2) h = Math.max(h, X[i * 3 + 1] + P.FY * r[i]); return h; },
    X, nozzle: N0,
    rad: i => r[i],
    count: () => Math.min(m, Math.max(1, Math.floor((S + M) / ds + 1e-6) + 1)),
    done: i => (i < iF ? i * ds <= S : tRel >= 0 && now - tRel >= TAU(i - iF)),
    at(i, o) {
      if (tRel >= 0 && i >= iF) { o[0] = tail[(i - iF) * 3]; o[1] = tail[(i - iF) * 3 + 1]; o[2] = tail[(i - iF) * 3 + 2]; return o; }
      if (i * ds <= S || i < iF && tRel >= 0) { o[0] = X[i * 3]; o[1] = X[i * 3 + 1]; o[2] = X[i * 3 + 2]; return o; }
      return along(reach(i * ds - S), o);
    },
    step(dt, N, t) {
      now = t;
      if (tRel >= 0) { relax(); return [N[0], N[1] + (t - tRel < 0.12 ? 0.1 * dt : 0), N[2], 0]; }
      const slow = P.V_FILL / P.V_LAY + (1 - P.V_FILL / P.V_LAY) * smooth(path.swirl * ds - 0.06, path.swirl * ds + 0.06, S) - 0.45 * smooth(plume * ds - 0.05, SF, S);
      S = Math.min(SF, S + P.V_LAY * slow * smooth(-0.02, 0.25, t) * dt);
      if (S >= SF && tEnd < 0) up += 0.075 * Math.min(1, (t - (tUp = tUp || t)) / 0.15) * dt;      // the plume is drawn up
      const w = spout(S, C.slice()), k = 1 - Math.exp(-dt * 30); w[1] += up;
      for (let q = 0; q < 3; q++) nz[q] += (w[q] - nz[q]) * k;
      if (tEnd >= 0) { const a = (t - tEnd) / P.PULL; pull = P.PULL_H * a * a * (3 - 2 * Math.min(1, a)); inside = IN * (1 - smooth(0, 0.8, a)); if (a >= 1) {
        hang([nz[0], h0 + P.PULL_H, nz[2]]); solve(); from = new Float64Array(nT * 3); const a0 = [0, 0, 0], a1 = [0, 0, 0]; at((iF - 1) * ds, a0);
        for (let i = 0; i < nT; i++) { along(reach((iF + i) * ds - S), a1); for (let q = 0; q < 3; q++) { from[i * 3 + q] = a1[q] - a0[q]; a0[q] = a1[q]; } }
        tRel = K.relT = t; relax(); return [nz[0], h0 + P.PULL_H, nz[2], 0]; } nz[1] = h0 + pull; }
      hang(nz);
      if (tEnd < 0) {
        let u = 0, a = 0; while (a < L + IN && S + u < END) { a += lam(u + DU / 2) * DU; u += DU; }
        M = u;
        if (S + M >= END - 1e-9) { tEnd = K.closeT = t; h0 = nz[1]; }
      }
      if (tEnd >= 0) solve();
      return [nz[0], nz[1], nz[2], tEnd < 0 ? 1 : 0];
    },
  };
  // the valve is shut: the same rope hangs over a longer way, so it is drawn out, most of all at the spout
  function solve() {
    M = END - S; c = 0; const a0 = reach(M); let w = 0; for (let u = DU / 2; u < M; u += DU) w += weight(u) * DU; c = Math.max(-0.2, (L + inside - a0) / w);
  }
  return K;
}
