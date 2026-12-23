"""The line the page's pour is laid along (site/assets/pour/path.json): the bowl's fill, then the approved swirl. Position, radius and ridge direction of the
rope every 2.1 mm, and how far each point sagged when the swirl settled.   python path.py settled.npz unsettled.npz out.json"""
import json
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'still'))
from swirl import FOOT, served_rope  # noqa: E402

DS = 2.1
P, T, N, B, R, S, d = served_rope()
a, b = np.load(sys.argv[1])['v'], np.load(sys.argv[2])['v']
assert a.shape == b.shape
Q = P.copy(); Q[:, 1] -= FOOT
s = np.arange(0, S[-1], DS); s[-1] = S[-1]
p = np.stack([np.interp(s, S, Q[:, k]) for k in range(3)], 1); n = np.stack([np.interp(s, S, N[:, k]) for k in range(3)], 1); r = np.interp(s, S, R)
t = cKDTree(b); U = np.zeros_like(p)
for i, (q, e) in enumerate(zip(p, r)):
    j = t.query_ball_point(q, e * 1.25)
    U[i] = (a[j] - b[j]).mean(0) if len(j) > 20 else np.nan
ok = np.isfinite(U[:, 0]); U = np.stack([np.interp(s, s[ok], U[ok, k]) for k in range(3)], 1); U = gaussian_filter1d(U, 2, axis=0, mode='nearest')
# under the swirl: one layer round the bottom of the bowl from the wall in, a turn piled up in the middle, and out to the first ring
rng = np.random.default_rng(3); FY, RF, k = .91, 9.6, 700
a0 = np.arctan2(p[0, 2], p[0, 0]); u = np.linspace(-3.45, 0, k); c = lambda a, b, v: (lambda q: q * q * (3 - 2 * q))(np.clip((v - a) / (b - a), 0, 1))
wob = lambda a: gaussian_filter1d(rng.normal(size=k + 200), 30)[100:-100] * a * 10
rho = np.interp(u, [-3.45, -2.75, -1.75, -1.35, -.75, 0], [40.0, 38.5, 17.5, 9.0, 9.0, np.hypot(p[0, 0], p[0, 2])]) + wob(.7) * (1 - c(-.3, 0, u))
y = 5.8 + FY * RF * .98 + 16.5 * c(-1.75, -.55, u) + (p[0, 1] - 5.8 - FY * RF * .98 - 16.5) * c(-.6, 0, u) + np.abs(wob(.5)) * c(-3.4, -3.2, u) * (1 - c(-.3, 0, u))
f = np.stack([rho * np.cos(a0 + 2 * np.pi * u), y, rho * np.sin(a0 + 2 * np.pi * u)], 1)
f = np.r_[f[:-1], p[:20]]; f = gaussian_filter1d(f, 12, axis=0, mode='nearest')[:k - 1]; f = np.r_[f, p[:1]]
w = c(k - 60, k, np.arange(k))[:, None]; f = f * (1 - w) + (p[0] + (np.arange(k) - k + 1)[:, None] * (f[-2] - f[-8]) / 6) * w
q = np.r_[0, np.cumsum(np.linalg.norm(np.diff(f, axis=0), axis=1))]; g = np.arange(q[-1], 0, -DS)[::-1][:-1]
f = np.stack([np.interp(g, q, f[:, j]) for j in range(3)], 1); rf = RF + (r[0] - RF) * c(g[-1] - 90, g[-1], g); F = len(f)
f = np.r_[f, p]; f[:F + 12] = gaussian_filter1d(f, 3, axis=0, mode='nearest')[:F + 12]; p = f
# (its ridges: carried back from the first ring, rolling once a turn like the rest)
t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; v = n[0]; m = []
for i in range(F - 1, -1, -1):
    v = v - v @ t[i] * t[i]; v /= np.linalg.norm(v); m.append(v)
m = np.array(m[::-1]); e = -np.interp(np.arange(F) * DS, q, 2 * np.pi * u)[:, None] * -1
n = np.r_[np.cos(e) * m + np.sin(e) * np.cross(t[:F], m), n]; r = np.r_[rf, r]; U = np.r_[np.zeros((F, 3)), U]
# even spacing again, along the settled line (the smoothing bunched it up)
z = p + U; q = np.r_[0, np.cumsum(np.linalg.norm(np.diff(z, axis=0), axis=1))]; M = round(q[-1] / DS); DS = q[-1] / M; g = np.linspace(0, q[-1], M + 1); F = int(np.searchsorted(g, q[F]))
p, U, n = (np.stack([np.interp(g, q, v[:, j]) for j in range(3)], 1) for v in (p, U, n)); r = np.interp(g, q, r); n /= np.linalg.norm(n, axis=1)[:, None]
x = lambda v, k: [round(float(q), k) for q in np.ravel(v)]
base = int(np.argmin(np.linalg.norm(p - np.array([-12.0, 112.5 - FOOT, -7.5]), axis=1)))      # where the plume leaves the last fold
json.dump(dict(ds=round(DS / 1000, 9), swirl=F, plume=base, p=x(p / 1000, 5), sag=x(U / 1000, 5), r=x(r / 1000, 5), n=x(n, 3)), open(sys.argv[3], 'w'), separators=(',', ':'))
print(len(p), 'nodes', round(S[-1]), 'mm; swirl from', F, 'widest', round(max(np.hypot(p[:F,0],p[:F,2])),1), 'biggest step', np.linalg.norm(np.diff(p[:F+3],axis=0),axis=1).max().round(2), 'start', p[0].round(1), 'sag max', np.abs(U).max(0).round(2), 'top', p[:, 1].max().round(1))
