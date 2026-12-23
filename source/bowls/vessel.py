"""The bar's vessels: the wavy white bowls, the hobnail bowls, the skillets and the sauce tray. The bowls follow
bowlGeometry in site/bar-heap.js (same rim, same wave), so the live page's outline, shadow and hit area still fit."""
import math

import numpy as np

SEED = 2.3
DIM = {'organic': dict(R=0.102, H=0.070, b=0.060, p=1.2), 'hobnail': dict(R=0.095, H=0.085, b=0.055, p=0.8)}


def r_outer(kind, t):
    d = DIM[kind]
    return d['b'] + (d['R'] - d['b']) * np.sin(np.clip(t, 0, 1) * math.pi / 2) ** d['p']


def wall_at(kind, y):
    d = DIM[kind]
    return float(r_outer(kind, y / d['H'])) - 0.0055


def wave(kind, a, t, seed=SEED):
    if kind != 'organic':
        return 1.0 + 0 * a, 0 * a
    return 1 + 0.06 * np.sin(3 * a + seed) * t * t, 0.007 * np.sin(5 * a + seed * 2) * t * t


def lathe(prof, seg, kind=None, H=1.0, extra=None):
    """prof: [(r, y)] top-to-bottom or any order; returns V, quads; the wavy rim is applied when kind is given"""
    a = np.arange(seg) / seg * 2 * math.pi
    V = []
    for r, y in prof:
        t = np.clip(y / H, 0, 1.05)
        k, dy = wave(kind, a, t) if kind else (1.0, 0.0)
        rr = r * k + (extra(r, y, a) if extra else 0)
        V.append(np.stack([rr * np.cos(a), y + dy + 0 * a, rr * np.sin(a)], 1))
    V = np.concatenate(V); F = []
    for i in range(len(prof) - 1):
        j = np.arange(seg); k = (j + 1) % seg
        F.append(np.stack([i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j], 1))
    return V, np.concatenate(F)


def bowl(kind, seg=360):
    """the whole bowl: 5 mm stoneware with a soft round lip, a flat floor inside and a foot"""
    d = DIM[kind]; H = d['H']; T = 0.0052
    out = [(d['b'] * 0.0 + 0.0001, 0.0015), (d['b'] - 0.008, 0.0015), (d['b'] - 0.006, 0.0)]
    n = 60
    out += [(float(r_outer(kind, t)), t * H) for t in np.linspace(0.012, 0.955, n)]
    ro = float(r_outer(kind, 0.965)); c = ro - T / 2                      # the lip: a half round
    out += [(c + T / 2 * math.cos(x), 0.965 * H + T / 2 * 1.0 * math.sin(x)) for x in np.linspace(0.0, math.pi, 14)]
    out += [(float(r_outer(kind, t)) - T, t * H) for t in np.linspace(0.955, 0.16, n)]
    rf = float(r_outer(kind, 0.16)) - T
    out += [(rf - 0.010 * math.sin(x), 0.16 * H - (0.16 * H - 0.0055) * (1 - math.cos(x))) for x in np.linspace(0.2, math.pi / 2, 8)]
    out += [(0.0001, 0.0055)]
    extra = None
    if kind == 'hobnail':
        def extra(r, y, a):                       # rows of glazed beads on the outside only
            t = y / H
            if not 0.06 < t < 0.93 or r < float(r_outer(kind, t)) - 0.002:
                return 0.0
            row = t * 10.0; ri = round(row)
            col = a / (2 * math.pi) * 34 + (ri % 2) * 0.5
            q = ((row - ri) * 1.0) ** 2 + ((col - np.round(col)) * 1.05) ** 2
            return 0.0030 * np.sqrt(np.clip(1 - q / 0.23, 0, 1)) ** 1.2
        out2 = [p for p in out[:3]] + [(float(r_outer(kind, t)), t * H) for t in np.linspace(0.012, 0.955, 260)] + out[3 + n:]
        return lathe(out2, 1020, None, H, extra)
    return lathe(out, seg, kind, H)


def inner_surface(kind, floor):
    """the collision surface: the inside wall from `floor` up, closed underneath, with a little of the lip"""
    H = DIM[kind]['H']
    prof = [(0.0001, floor)] + [(wall_at(kind, y) if y < H else wall_at(kind, H) + (y - H) * 1.5 + 0.004, y) for y in np.linspace(floor, H * 1.02, 14)]
    V, F = lathe(prof, 96, kind, H)
    return V, F[:, ::-1]
