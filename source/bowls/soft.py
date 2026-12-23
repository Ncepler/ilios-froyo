"""Piles of things that bend: gummy worms, sour belts, coconut, sprinkles. Every piece is a handful of small spheres held
together by distance constraints (a chain, or three chains side by side for a belt); position-based dynamics with friction lets
them fall into the bowl, drape over one another and stop.

    python soft.py key[,key...]    -> $BOWL_CACHE/soft-<key>.npz   x (pieces, points, 3) metres, Y up
"""
import math
import os
import sys

import numpy as np
from numba import njit

import hd
from vessel import DIM, SEED, wall_at

CFG = {   # n pieces, points along, points across, spacing, sphere radius (m), bend stiffness, layer = depth of loose pieces over the hidden core
    'worms': dict(n=175, nu=16, nv=1, ds=.0041, r=.0037, bend=.10, core=.044, bowl='organic', drop=.16, steps=520),
    'sour': dict(n=400, nu=18, nv=3, ds=.0032, r=.00125, bend=.05, core=.050, bowl='organic', drop=.20, steps=520),
    'coconut': dict(n=7000, nu=6, nv=1, ds=.0021, r=.00058, bend=.5, core=.074, bowl='hobnail', drop=.05, steps=300, dome=.024),
    'jimmies': dict(n=17000, nu=4, nv=1, ds=.00115, r=.00055, bend=.95, core=.060, bowl='organic', drop=.03, steps=260, dome=.024),
    'sprinkles': dict(n=9000, nu=4, nv=1, ds=.00115, r=.00055, bend=.95, core=.060, bowl='organic', drop=.03, steps=260, dome=.024, balls=17000, rb=.00085),
}


@njit(cache=True)
def run(x, rad, body, ca, cb, rest, ks, steps, dt, prof, dy, core, dome, wavy, mu, sub_it):
    n = len(x); v = np.zeros_like(x); p0 = x.copy(); h = 2.02 * rad.max(); g = -9.81
    M = 1 << 18; head = np.empty(M, np.int64); nxt = np.empty(n, np.int64)
    pa = np.empty(n * 24, np.int64); pb = np.empty(n * 24, np.int64)
    for s in range(steps):
        damp = .995 if s < steps * .6 else .9
        for i in range(n):
            v[i, 1] += g * dt
            sp = math.sqrt(v[i, 0] ** 2 + v[i, 1] ** 2 + v[i, 2] ** 2); k = damp * min(1., .6 / (sp + 1e-9))
            for a in range(3):
                v[i, a] *= k; p0[i, a] = x[i, a]; x[i, a] += v[i, a] * dt
        head[:] = -1
        for i in range(n):
            q = (int(math.floor(x[i, 0] / h)) * 73856093 ^ int(math.floor(x[i, 1] / h)) * 19349663 ^ int(math.floor(x[i, 2] / h)) * 83492791) & (M - 1)
            nxt[i] = head[q]; head[q] = i
        m = 0
        for i in range(n):
            c0 = int(math.floor(x[i, 0] / h)); c1 = int(math.floor(x[i, 1] / h)); c2 = int(math.floor(x[i, 2] / h))
            for a in range(-1, 2):
                for b in range(-1, 2):
                    for c in range(-1, 2):
                        q = ((c0 + a) * 73856093 ^ (c1 + b) * 19349663 ^ (c2 + c) * 83492791) & (M - 1)
                        j = head[q]
                        while j >= 0:
                            if j > i and body[i] != body[j] and m < len(pa):
                                d = (x[i, 0] - x[j, 0]) ** 2 + (x[i, 1] - x[j, 1]) ** 2 + (x[i, 2] - x[j, 2]) ** 2
                                if d < (1.15 * (rad[i] + rad[j])) ** 2:
                                    pa[m] = i; pb[m] = j; m += 1
                            j = nxt[j]
        for it in range(sub_it):
            for k in range(len(ca)):
                i, j = ca[k], cb[k]
                d0 = x[j, 0] - x[i, 0]; d1 = x[j, 1] - x[i, 1]; d2 = x[j, 2] - x[i, 2]
                L = math.sqrt(d0 * d0 + d1 * d1 + d2 * d2) + 1e-12; w = .5 * ks[k] * (L - rest[k]) / L
                x[i, 0] += w * d0; x[i, 1] += w * d1; x[i, 2] += w * d2; x[j, 0] -= w * d0; x[j, 1] -= w * d1; x[j, 2] -= w * d2
            for k in range(m):
                i, j = pa[k], pb[k]
                d0 = x[j, 0] - x[i, 0]; d1 = x[j, 1] - x[i, 1]; d2 = x[j, 2] - x[i, 2]
                R = rad[i] + rad[j]; L2 = d0 * d0 + d1 * d1 + d2 * d2
                if L2 >= R * R or L2 < 1e-16:
                    continue
                L = math.sqrt(L2); w = .5 * (R - L) / L * .9
                d0 *= w; d1 *= w; d2 *= w
                # friction: undo part of the sliding since the step began
                r0 = (x[j, 0] - p0[j, 0]) - (x[i, 0] - p0[i, 0]); r1 = (x[j, 1] - p0[j, 1]) - (x[i, 1] - p0[i, 1]); r2 = (x[j, 2] - p0[j, 2]) - (x[i, 2] - p0[i, 2])
                nn = d0 * d0 + d1 * d1 + d2 * d2 + 1e-20; t = (r0 * d0 + r1 * d1 + r2 * d2) / nn
                r0 -= t * d0; r1 -= t * d1; r2 -= t * d2; rl = math.sqrt(r0 * r0 + r1 * r1 + r2 * r2) + 1e-12
                f = .5 * min(1., mu * 2 * math.sqrt(nn) / rl)
                x[i, 0] += -d0 + f * r0; x[i, 1] += -d1 + f * r1; x[i, 2] += -d2 + f * r2
                x[j, 0] += d0 - f * r0; x[j, 1] += d1 - f * r1; x[j, 2] += d2 - f * r2
            for i in range(n):
                r = math.hypot(x[i, 0], x[i, 2]) + 1e-12; hit = False
                fl = core + dome * max(0., 1 - (r / .088) ** 2) + rad[i]
                if x[i, 1] < fl and r < .13:
                    x[i, 1] = fl; hit = True
                y = x[i, 1]
                if y < dy * (len(prof) - 1):
                    u = max(0., y / dy); k = min(int(u), len(prof) - 2); w = prof[k] + (prof[k + 1] - prof[k]) * (u - k)
                    if wavy:
                        t = y / .07; w *= 1 + .06 * math.sin(3 * math.atan2(x[i, 2], x[i, 0]) + SEED) * t * t
                    w -= rad[i]
                    if r > w and r < w + .02:
                        x[i, 0] *= w / r; x[i, 2] *= w / r; hit = True
                if hit:
                    for a in range(3):
                        x[i, a] -= .5 * (x[i, a] - p0[i, a]) * (a != 1)
        for i in range(n):
            for a in range(3):
                v[i, a] = (x[i, a] - p0[i, a]) / dt
    return x


def settle(key):
    c = CFG[key]; rng = np.random.default_rng(11); n, nu, nv, ds, r = c['n'], c['nu'], c['nv'], c['ds'], c['r']; m = nu * nv
    kind = c['bowl']; H = DIM[kind]['H']; Rw = wall_at(kind, H * .9)
    dome = c.get('dome', .012); X = np.empty((n, m, 3))
    k = 2 if c['drop'] > .1 else 1
    a = rng.uniform(0, 2 * math.pi, n); rr = Rw * ((.84 if key == 'sour' else .66) if k == 2 else .93) * np.sqrt(rng.random(n))
    ctr = np.stack([rr * np.cos(a), c['core'] + dome * np.clip(1 - (rr / .088) ** 2, 0, 1) + .006 + c['drop'] * np.sort(rng.random(n)), rr * np.sin(a)], 1)
    for i in range(n):                                               # laid out straight-ish, any heading, a little curl
        th = rng.uniform(0, 2 * math.pi); pit = rng.normal(0, .25); s = (np.arange(nu) - (nu - 1) / 2) * ds
        cu = rng.normal(0, 1) * (16 if nu > 8 else 40 if key == 'coconut' else 0)
        w = np.stack([s, 0 * s, cu * s * s], 1); w = w if nv == 1 else np.concatenate([w + [0, 0, (j - (nv - 1) / 2) * ds] for j in range(nv)])
        cy, sy, cp, sp = math.cos(th), math.sin(th), math.cos(pit), math.sin(pit)
        X[i] = w @ np.array([[cp, sp, 0], [-sp, cp, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) + ctr[i]
    con = []
    idx = lambda u, v_: v_ * nu + u
    for v_ in range(nv):
        for u in range(nu):
            for du, dv, kk in ((1, 0, 1.), (2, 0, c['bend']), (3, 0, c['bend'] * .5), (0, 1, 1.), (0, 2, .8), (1, 1, .7), (1, -1, .7)):
                if u + du < nu and 0 <= v_ + dv < nv:
                    con.append((idx(u, v_), idx(u + du, v_ + dv), kk))
    A0 = np.array([q[0] for q in con]); B0 = np.array([q[1] for q in con]); K0 = np.array([q[2] for q in con], float)
    off = np.arange(n)[:, None] * m; ca, cb = (A0 + off).ravel(), (B0 + off).ravel(); x = X.reshape(-1, 3); rest = np.linalg.norm(x[ca] - x[cb], axis=1); ks = np.tile(K0, n)
    rad = np.full(len(x), r); body = np.repeat(np.arange(n), m)
    nb = c.get('balls', 0)
    if nb:
        a = rng.uniform(0, 6.283, nb); q = Rw * .93 * np.sqrt(rng.random(nb))
        b = np.stack([q * np.cos(a), c['core'] + dome * np.clip(1 - (q / .088) ** 2, 0, 1) + .004 + c['drop'] * rng.random(nb), q * np.sin(a)], 1)
        x = np.concatenate([x, b]); rad = np.r_[rad, np.full(nb, c['rb']) * rng.uniform(.85, 1.1, nb)]; body = np.r_[body, n + np.arange(nb)]
    dy = .002; prof = np.array([wall_at(kind, y) for y in np.arange(0, H + dy / 2, dy)])
    x = run(x.copy(), rad, body, ca, cb, rest, ks, c['steps'], 1 / 240, prof, dy, c['core'], dome, kind == 'organic', .6, 5)
    P = x[:n * m].reshape(n, m, 3); ok = (np.abs(P[:, :, 1]).min(1) > .02) & (np.hypot(P[:, :, 0], P[:, :, 2]).max(1) < .112)
    d = dict(x=P[ok], nu=nu, nv=nv)
    if nb:
        B = x[n * m:]; kb = (B[:, 1] > .03) & (np.hypot(B[:, 0], B[:, 2]) < .108); d['balls'] = B[kb]; d['rb'] = rad[n * m:][kb]
    np.savez(os.path.join(hd.CACHE, f'soft-{key}.npz'), **d)
    print(key, ok.sum(), 'of', n, f'top {1000 * np.percentile(P[ok][:, :, 1], 99):.0f} mm', flush=True)


if __name__ == '__main__':
    import time
    for k in sys.argv[1].split(','):
        t = time.time(); settle(k); print(f'  {time.time() - t:.0f}s', flush=True)
