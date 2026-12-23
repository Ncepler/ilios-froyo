// Runs the pour (site/pour-sim.js) with the still's parameters and writes the laid rope for swirl.py.
//   node source/still/pour_dump.mjs rope.json ['{"FUSE":0.8}']
import { writeFileSync } from 'node:fs';
import { simulatePour } from '../../site/pour-sim.js';
import { RIM_IN, CUP } from '../../site/cup-dims.js';

// Unlike the page: the spout is held closer, so the rope is laid down instead of dropped and nothing bridges or floats;
// four turns instead of three; and a quick pull-away, which leaves the peak standing for swirl.py to thin and curl.
export const STILL = {
  FUSE: 0.90, CLEAR_SW: 0.011, FX: 1.10, FY: 0.91, R0: 0.0085, SWIRL_TURNS: 4.0,
  PEAK_T: 0.02, NECK_T: 0.10, NECK_RISE: 0.18, TIP_HOLD: 0.1, TAIL_HOLD: 0.02,
};
const [out, extra] = process.argv.slice(2);
const r = simulatePour({ ...STILL, ...(extra ? JSON.parse(extra) : {}) });
writeFileSync(out, JSON.stringify({
  params: r.params, rim: RIM_IN, cup: CUP, swirlT: r.swirlT, releaseT: r.releaseT,
  p: Array.from(r.final), rad: Array.from(r.rad), n: Array.from(r.frameN), t: Array.from(r.emitT),
}));
let top = 0; for (let i = 0; i < r.count; i++) top = Math.max(top, r.final[i * 3 + 1]);
console.log(r.count, 'nodes, peak', ((top - CUP.H) * 100).toFixed(1), 'cm over the rim');
