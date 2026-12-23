"""Path-trace how light falls on, and through, the froyo at each moment stages.mjs wrote.   python bake.py <dir> 0,4,8 [--spp 96]

Everything is grey, and the froyo is a different grey in each channel (ALB), so one picture holds the answer for any flavour: light given back /
own colour, for a froyo that keeps 94%, 65% or 30% of what falls on it (the page picks between them, per colour, per point: pale froyo fills
its own creases with bounced light, a dark one does not). Laid out as rope: a column per node, a row per angle round it. Needs embreex."""
import json
import os
import sys

import numpy as np
from embreex import rtcore_scene as rs
from embreex.mesh_construction import TriangleMesh
from scipy.spatial import cKDTree

D = sys.argv[1]; J = json.load(open(f'{D}/stages.json')); SPP = int(sys.argv[sys.argv.index('--spp') + 1]) if '--spp' in sys.argv else 96
ALB = np.array([.94, .65, .30], np.float32); RING = J['ring']; SCATTER = .0008; BOUNCE = 6
SKY = .20
LAMPS = [((.80, 1.20, .85), (0, .30, .25), .16, 36.), ((-1.5, .95, 1.9), (0, .30, .27), .55, 7.)]      # at, aimed at, radius, watts: the ceiling can, the daylight off to the left
rd = lambda f: np.fromfile(f'{D}/{f}.bin', np.float32)
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
shop = [rd(f'shop{i}').reshape(-1, 3, 3) for i in range(len(J['shop']))]
sg = np.concatenate([np.full(len(t), .55 if o['col'] is None else np.dot(o['col'], (.2126, .7152, .0722)), np.float32) for t, o in zip(shop, J['shop'])]); shop = np.concatenate(shop)
cup = next(rd(f'cups{i}').reshape(-1, 3, 3) for i, o in enumerate(J['cups']) if o['name'] == 'Cup')


def basis(n):
    s = np.where(n[:, 2:] >= 0, 1., -1.); a = -1 / (s + n[:, 2:]); b = n[:, :1] * n[:, 1:2] * a
    return np.concatenate([1 + s * n[:, :1] ** 2 * a, s * b, -s * n[:, :1]], 1), np.concatenate([b, s + n[:, 1:2] ** 2 * a, -n[:, 1:2]], 1)


def bake(k):
    rng = np.random.default_rng(k); st = J['st'][k]; c = np.array(st['cup'], np.float32)
    P = rd(f'pos{k}').reshape(-1, RING, 3); n = len(P); a = np.arange((n - 1) * RING).reshape(n - 1, RING); b = np.roll(a, -1, 1)
    V = np.r_[P.reshape(-1, 3), P[0].mean(0)[None], P[-1].mean(0)[None]] + c; e = (n - 1) * RING; r = np.arange(RING); q = np.roll(r, -1)
    F = np.r_[np.stack([a, b, a + RING], 2).reshape(-1, 3), np.stack([b, b + RING, a + RING], 2).reshape(-1, 3), np.stack([np.full(RING, n * RING), r, q], 1), np.stack([np.full(RING, n * RING + 1), e + r, e + q], 1)]
    T = np.concatenate([V[F], cup + c, shop]).astype(np.float32)
    alb = np.concatenate([np.tile(ALB, (len(F), 1)), np.full((len(cup), 3), .84), np.repeat(sg[:, None], 3, 1)]).astype(np.float32)
    T[:len(F)][(V[F][:, :, 1].min(1) - c[1]) > st['hand'][1] - 2e-4] = 0      # (what is still up in the spout does not count)
    N = unit(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]))
    sc = rs.EmbreeScene(); TriangleMesh(sc, T)
    hit = lambda o, d: sc.run(o.astype(np.float32), d.astype(np.float32), query='INTERSECT', output=True)
    # smooth normals of the rope, and which of its points lie inside another coil (those take their light from the nearest one that does not)
    p = P.reshape(-1, 3) + c; dv = P[:, r - 1] - np.roll(P, -1, 1); dl = np.gradient(P, axis=0); nn = unit(np.cross(dv, dl).reshape(-1, 3))
    ctr = P.mean(1); nn *= np.sign(((P - ctr[:, None]).reshape(-1, 3) * nn).sum(1, keepdims=True)) + 1e-9; nn = unit(nn)
    rad = np.linalg.norm(P - ctr[:, None], axis=2).mean(1); tr = cKDTree(ctr); buried = np.zeros(len(p), bool); pl = P.reshape(-1, 3); ring = np.repeat(np.arange(n), RING)
    for i, js in enumerate(tr.query_ball_point(ctr, .03)):
        js = np.array([j for j in js if abs(j - i) > 12])
        if len(js):
            x = pl[i * RING:(i + 1) * RING]; buried[i * RING:(i + 1) * RING] = (np.linalg.norm(x[:, None] - ctr[js][None], axis=2) < .93 * rad[js]).any(1)
    idx = np.flatnonzero(~buried & (ring % 2 == 0)); E = np.zeros((len(idx), 3), np.float64)
    lamp = [(np.array(A), unit(np.array(B, float) - np.array(A)), R, W / (np.pi ** 2 * R * R)) for A, B, R, W in LAMPS]
    for s in range(SPP):
        x, m = p[idx] + nn[idx] * 1.5e-4, nn[idx].copy(); W = np.ones((len(idx), 3)); who = np.arange(len(idx))
        for bn in range(BOUNCE):
            for A, ax, R, L in lamp:                                             # straight from each lamp
                bt, bb = basis(ax[None]); u, h = rng.random(len(x)), rng.random(len(x)) * 2 * np.pi; y = A + R * np.sqrt(u)[:, None] * (np.cos(h)[:, None] * bt + np.sin(h)[:, None] * bb)
                d = y - x; l = np.linalg.norm(d, axis=1); d /= l[:, None]; g = np.maximum(0, (d * m).sum(1)) * np.maximum(0, -(d @ ax)); j = np.flatnonzero(g > 0)
                if len(j):
                    o = hit(x[j], d[j]); free = (o['primID'] < 0) | (o['tfar'] > l[j] - .01); j = j[free]
                    E[who[j]] += W[j] * (L * g[j] * np.pi * R * R / l[j] ** 2 / np.pi)[:, None]
            u, h = rng.random(len(x)), rng.random(len(x)) * 2 * np.pi; bt, bb = basis(m)
            d = np.sqrt(u)[:, None] * (np.cos(h)[:, None] * bt + np.sin(h)[:, None] * bb) + np.sqrt(1 - u)[:, None] * m
            o = hit(x, d); f = o['primID']; miss = f < 0; np.add.at(E, who[miss], W[miss] * SKY); j = np.flatnonzero(~miss)
            f = f[j]; W = W[j] * alb[f]; x = x[j] + d[j] * o['tfar'][j][:, None]; m = N[f]; m = m * -np.sign((m * d[j]).sum(1, keepdims=True)); x = x + m * 1.5e-4; who = who[j]
            if bn > 1:
                z = np.minimum(.95, W.max(1)); keep = rng.random(len(x)) < z; x, m, W, who = x[keep], m[keep], W[keep] / z[keep][:, None], who[keep]
    E /= SPP
    # light spreads a millimetre or so inside before it comes back out: into the creases, round the ridges, across to the coil it touches
    pe = p[idx]; d, j = cKDTree(pe).query(pe, k=48); w = np.exp(-(d / SCATTER) ** 1.3); E = (E[j] * w[..., None]).sum(1) / w.sum(1)[:, None]
    out = np.arange(0, n, 2)[:, None] * RING + r; d, j = cKDTree(pe).query(p[out.ravel()], k=6); w = 1 / (d + 3e-4) ** 2
    L = ((E[j] * w[..., None]).sum(1) / w.sum(1)[:, None]).reshape(-1, RING, 3); np.save(f'{D}/light{k}.npy', L.astype(np.float32))
    print(k, 'points', len(idx), 'buried', buried.mean().round(2), 'light', np.percentile(L, (2, 50, 98), axis=(0, 1)).round(2).tolist(), flush=True)


for k in map(int, sys.argv[2].split(',')):
    if not os.path.exists(f'{D}/light{k}.npy'):
        bake(k)
