"""Froyo swirl for the still: laid rope -> star-ridged solid -> settle under its own weight -> closed mesh.

    node pour_dump.mjs rope.json
    python swirl.py served swirl.npz           # the shop's fold-and-plume (used for the still)
    python swirl.py rope.json swirl.npz [--voxel 0.32] [--no-settle] [--time 0.17] [--tau 250]

1. The rope is either served_rope(), drawn after photos of the shop's cups, or the laid rope from site/pour-sim.js.
2. extrude(): each stretch of rope carries the cross-section of an 8-point star tip. The star keeps the angle it had
   in the spout, which is why the ridges wind slowly round the coil. Its surface has what a real tip leaves: fine
   lengthwise drag lines, slow pulsing of the flow, small tears on the ridge crests.
3. settle(): the merged swirl is a yield-stress foam. A 3D material-point simulation (Jaumann stress rate, von Mises
   yield, Herschel-Bulkley flow) lets it sag: only where the load passes the yield stress does it flow, so the lower
   coils bulge and close their gaps while the top holds. The displacement is carried back to the fine mesh.

Units here are millimetres and Y up, except inside settle() (SI).
"""
import argparse
import json
import time

import numpy as np
from numba import njit, prange
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter, gaussian_filter1d, label, map_coordinates
from skimage.measure import marching_cubes

NECK = 34.0          # length of rope thinned by the pull-away
SNAP = 6             # rope nodes (2.1 mm each) that leave with the spout
LOBES = 8            # the shop's star tip
YCUT = 46.0          # froyo below this is out of sight inside the cup
FOOT = 24.0          # the bowl is 60 mm tall
YSET = 62.0          # and below this the paper holds it: it does not settle further


# ------------------------------------------------------------------ rope
def load_rope(path, step=0.6):
    d = json.load(open(path))
    p = np.array(d["p"]).reshape(-1, 3) * 1000
    r = np.array(d["rad"]) * 1000
    n = np.array(d["n"]).reshape(-1, 3)
    p, r, n = p[:-SNAP], r[:-SNAP], n[:-SNAP]        # what stays on the spout when the neck snaps
    # the constraint solver leaves a little node-to-node jitter: far below what a 18 mm paste rope could hold
    for a in (p, n):
        e = a[[0, -1]].copy()
        a[:] = gaussian_filter1d(a, 2.2, axis=0, mode="nearest")
        a[[0, -1]] = e
    r = gaussian_filter1d(r, 2.0, mode="nearest")
    # the thread that snaps off the star is too thin to stand: it falls over into the curl
    t = p[-1] - p[-4]
    t /= np.linalg.norm(t)
    side = np.array([t[0], 0, t[2]]) + 1e-6
    side /= np.linalg.norm(side)
    rise = np.arctan2(t[1], np.hypot(t[0], t[2]))
    tail = [p[-1]]
    for k in range(1, 9):
        e = rise - 2.1 * (k / 8) ** 1.2
        tail.append(tail[-1] + 1.2 * (np.cos(e) * side + np.array([0, np.sin(e), 0])))
    p = np.r_[p, tail[1:]]; r = np.r_[r, np.full(8, r[-6])]; n = np.r_[n, np.repeat(n[-1:], 8, 0)]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    q = np.arange(0, s[-1], step)
    P = CubicSpline(s, p)(q)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    N = np.stack([np.interp(q, s, n[:, k]) for k in range(3)], 1)
    N -= (N * T).sum(1)[:, None] * T
    N /= np.linalg.norm(N, axis=1)[:, None]
    B = np.cross(T, N)
    R = np.interp(q, s, r)
    # the break: the spout pulls away as the flow dies, so the last few centimetres are drawn out into a neck
    left = s[-1] - q
    R *= np.minimum(1, 0.13 + 0.87 * np.clip(left / NECK, 0, 1) ** 0.7)
    rng = np.random.default_rng(4)
    pulse = gaussian_filter1d(rng.normal(size=len(q)), 9 / step)           # the pump and the hand are not steady
    fine = gaussian_filter1d(rng.normal(size=len(q)), 2.2 / step)
    R = R * (1 + 0.022 * pulse / pulse.std() + 0.006 * fine / fine.std())
    # inside the cup the paste behind pushes each ring out until the paper stops it, so it lies flat against the wall
    gap = cup_inner(P[:, 1]) - np.hypot(P[:, 0], P[:, 2]) - d["params"]["FX"] * R
    near = np.clip((4.5 - gap) / 1.5, 0, 1) * np.clip((80 - P[:, 1]) / 7, 0, 1)
    R = R + gaussian_filter1d(near * np.clip(gap + 0.9, 0, 4), 8 / step)
    return P, T, N, B, R, q, d


SEED = 7
FOLDS = 1.8          # turns laid over the rim before the server pulls away
# the pull-away, from the last fold up to the snapped-off hook: x (right), y (up), z (toward the lens), rope radius
PLUME = np.array([
    (-12.0, 112.5, -7.5, 12.6), (-10.5, 120.0, -9.5, 12.8), (-6.0, 129.0, -9.0, 11.8), (0.5, 137.5, -6.5, 9.6),
    (8.0, 145.0, -4.0, 6.9), (14.5, 149.8, -2.0, 4.4), (19.8, 151.4, -1.0, 2.6), (23.2, 149.4, -0.5, 1.6), (24.0, 146.4, -0.3, 1.0)])


def served_rope(step=0.2):
    """The swirl as the shop serves it (from photos of its cups): a chunky fold or two, then one thick ridged plume that
    leans over and ends in a small hook. The hand is steady but human: coils wander, and the flow is not constant."""
    rng = np.random.default_rng(SEED)
    u = np.linspace(-1.0, FOLDS, 260)
    w = np.clip(u / FOLDS, 0, 1)
    wob = lambda k: gaussian_filter1d(rng.normal(size=len(u) + 400), 26)[200:-200] * k * 12
    rho = 33.5 - 20.5 * w ** 1.05 + wob(1.0)
    y = 84.0 + 15.5 * u - 0.9 * np.clip(u, 0, 9) ** 2 + wob(0.8)
    ph = np.pi + 2 * np.pi * (u - FOLDS) - 0.15                  # the last fold ends at the back left, where the plume starts
    hx = np.stack([rho * np.cos(ph), y, rho * np.sin(ph)], 1)
    r = 11.2 + 0.5 * w + wob(0.35)
    # the coil under those, down in the bowl, that carries the swirl
    ub = np.linspace(-2.0, u[0], 90)[:-1]; b = (u[0] - ub)[:, None]
    phb = np.pi + 2 * np.pi * (ub - FOLDS) - 0.15; rb = rho[0] + 5.0 * np.clip(b[:, 0], 0, 1) ** 1.5; yb = y[0] + 13.0 * (ub - u[0])
    hx = np.r_[np.stack([rb * np.cos(phb), yb, rb * np.sin(phb)], 1), hx]; r = np.r_[np.full(len(ub), r[0]), r]; u = np.r_[ub, u]
    p = np.r_[hx[:-6], PLUME[:, :3]]; r = np.r_[r[:-6], PLUME[:, 3]]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    s0 = s[len(hx) - 7]
    q = np.arange(0, s[-1], step)
    P = CubicSpline(s, p)(q)
    R = np.interp(q, s, r)
    # paste this thick cannot turn a sharp corner; the hook at the very end is thin, so it can
    e = np.clip((s[-1] - q) / 25, 0, 1)[:, None]
    P = P * (1 - e) + gaussian_filter1d(P, 4.5 / step, axis=0, mode="nearest") * e
    R = gaussian_filter1d(R, 4.0 / step, mode="nearest")
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    # the spout does not turn while the cup circles: the star rolls once round the rope per turn, and hardly at all in the pull
    N = np.zeros_like(P); n = np.array([0.0, 1.0, 0.0])
    for i in range(len(P)):
        n = n - n @ T[i] * T[i]; n /= np.linalg.norm(n); N[i] = n
    B = np.cross(T, N)
    roll = 2 * np.pi * np.interp(q, s[:len(hx) - 6], u[:-6]) + 1.1 * np.clip((q - s0) / (s[-1] - s0), 0, 1)
    a = gaussian_filter1d(roll, 6 / step, mode="nearest")[:, None]
    N, B = np.cos(a) * N + np.sin(a) * B, np.cos(a) * B - np.sin(a) * N
    pulse = gaussian_filter1d(rng.normal(size=len(q)), 10 / step)
    R = R * (1 + 0.018 * pulse / pulse.std())
    # what the folds sit on: froyo filling the cup and the middle of the first fold, hidden behind them
    k = q < s0
    core = np.interp(np.arange(0, 400, 0.5), np.maximum.accumulate(P[k, 1]), np.hypot(P[k, 0], P[k, 2]) - 0.3 * R[k])
    return P, T, N, B, R, q, {"params": {"FX": 1.10, "FY": 0.91}, "core": core, "core_top": y[-1] - 3}


# ------------------------------------------------------------------ solid
@njit(cache=True, fastmath=True)
def vnoise(u, v, pu, seed):
    """2D value noise, periodic in u with integer period pu."""
    iu, iv = int(np.floor(u)), int(np.floor(v))
    fu, fv = u - iu, v - iv
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    o = 0.0
    for a in range(2):
        for b in range(2):
            h = (((iu + a) % pu) * 374761393 + (iv + b) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
            h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
            h = (h ^ (h >> 16)) & 0xFFFFFFFF
            o += (h / 4294967295.0 * 2 - 1) * (fu if a else 1 - fu) * (fv if b else 1 - fv)
    return o


@njit(cache=True, fastmath=True)
def section(px, py, pz, i, P, T, N, B, R, S, FX, FY, depth):
    """Signed distance (approximate, mm) from a point to the ridged rope at sample i."""
    dx, dy, dz = px - P[i, 0], py - P[i, 1], pz - P[i, 2]
    a = dx * T[i, 0] + dy * T[i, 1] + dz * T[i, 2]
    dx -= a * T[i, 0]; dy -= a * T[i, 1]; dz -= a * T[i, 2]
    lay = 1 - abs(T[i, 1])                          # a laid coil is a little wider than tall; a hanging one is round
    kx, ky = 1 + (FX - 1) * lay, 1 + (FY - 1) * lay
    ex, ey, ez = dx / kx, dy / ky, dz / kx
    r = np.sqrt(ex * ex + ey * ey + ez * ez) + 1e-9
    th = np.arctan2(dx * B[i, 0] + dy * B[i, 1] + dz * B[i, 2], dx * N[i, 0] + dy * N[i, 1] + dz * N[i, 2])
    s = S[i] + a
    w = th + 0.05 * vnoise(th / 6.2831853 * 5 + 50, s / 14, 5, 7)
    c = abs(np.cos(w * LOBES / 2))
    # round crests, tight valleys (what a pointed star tip leaves after the paste relaxes)
    ridge = np.sqrt(c * c + 0.018) - 0.134
    thin = min(1.0, max(0.0, (R[i] - 1.0) / 5.0))
    rough = min(1.0, max(0.0, (R[i] - 4.2) / 2.2))      # the drawn-out peak is stretched smooth
    A = depth * thin * (1 + 0.25 * vnoise(th / 6.2831853 * 8 + 80, s / 22, 8, 3))
    rad = R[i] * (1 - A * 0.62 + A * ridge)
    u = th / 6.2831853
    rad += 0.12 * rough * vnoise(u * 72 + 720, s / 9, 72, 11)       # lengthwise drag lines
    rad += 0.10 * rough * vnoise(u * 24 + 240, s / 2.3, 24, 12)      # uneven surface
    tear = vnoise(u * 16 + 160, s / 1.5, 16, 13)
    if tear > 0.45:
        rad -= 0.9 * (tear - 0.45) * rough * c ** 4                  # small tears on the crests
    return (r - rad) * min(kx, ky) * 0.97


@njit(parallel=True, cache=True, fastmath=True)
def fill(D, org, h, P, T, N, B, R, S, cells, start, cell, cn, FX, FY, depth, blend, gap):
    nx, ny, nz = D.shape
    for ix in prange(nx):
        x = org[0] + ix * h
        gi = np.zeros(8, np.int64); gd = np.zeros(8)
        cand = np.zeros(8000, np.int64)
        for iy in range(ny):
            y = org[1] + iy * h
            for iz in range(nz):
                z = org[2] + iz * h
                cx, cy, cz = int((x - org[0]) / cell), int((y - org[1]) / cell), int((z - org[2]) / cell)
                m = 0
                for a in range(max(0, cx - 1), min(cn[0], cx + 2)):
                    for b in range(max(0, cy - 1), min(cn[1], cy + 2)):
                        for c in range(max(0, cz - 1), min(cn[2], cz + 2)):
                            k = (a * cn[1] + b) * cn[2] + c
                            for j in range(start[k], start[k + 1]):
                                i = cells[j]
                                d = (x - P[i, 0]) ** 2 + (y - P[i, 1]) ** 2 + (z - P[i, 2]) ** 2
                                if d < 196 and m < 8000:
                                    cand[m] = i; m += 1
                if m == 0:
                    continue
                # nearest sample on each separate pass of the rope
                ng = 0
                for q in range(m):
                    i = cand[q]
                    d = ((x - P[i, 0]) ** 2 + (y - P[i, 1]) ** 2 + (z - P[i, 2]) ** 2) / (R[i] * R[i])
                    hit = -1
                    for g in range(ng):
                        if abs(gi[g] - i) < gap:
                            hit = g
                            break
                    if hit >= 0:
                        if d < gd[hit]:
                            gd[hit] = d; gi[hit] = i
                    elif ng < 8:
                        gi[ng] = i; gd[ng] = d; ng += 1
                best = 1e3
                for g in range(ng):
                    i = gi[g]
                    d = section(x, y, z, i, P, T, N, B, R, S, FX, FY, depth)
                    # past either end of the rope: a rounded cap
                    if i <= 1 or i >= len(R) - 2:
                        a = np.sqrt((x - P[i, 0]) ** 2 + (y - P[i, 1]) ** 2 + (z - P[i, 2]) ** 2) - R[i]
                        d = max(d, a)
                    if g == 0:
                        best = d
                    else:
                        bl = blend * (1 + 6 * min(1.0, max(0.0, (6.6 - min(R[i], R[gi[0]])) / 3.0)))   # soft near the peak
                        t = max(bl - abs(best - d), 0.0) / bl
                        best = min(best, d) - t * t * bl * 0.25
                D[ix, iy, iz] = best


def extrude(rope, h, FX, FY, depth, blend):
    P, T, N, B, R, S, d = rope
    keep = P[:, 1] > YCUT - 12
    lo, hi = P[keep].min(0) - 13, P[keep].max(0) + 13
    lo[[0, 2]] = np.minimum(lo[[0, 2]], -58); hi[[0, 2]] = np.maximum(hi[[0, 2]], 58)      # the whole cup
    lo[1] = YCUT
    dims = np.ceil((hi - lo) / h).astype(int)
    D = np.full(tuple(dims), 5.0, np.float32)
    cell = 14.0
    cn = np.ceil((hi - lo) / cell).astype(int) + 1
    ci = np.floor((P - lo) / cell).astype(int)
    ok = np.all((ci >= 0) & (ci < cn), 1)
    # samples just under the cut still shape what is above it
    under = keep & ~ok
    ci[under] = np.clip(ci[under], 0, cn - 1)
    ok |= under
    idx = np.nonzero(ok)[0]
    key = (ci[idx, 0] * cn[1] + ci[idx, 1]) * cn[2] + ci[idx, 2]
    o = np.argsort(key, kind="stable")
    start = np.searchsorted(key[o], np.arange(np.prod(cn) + 1))
    fill(D, lo, h, P, T, N, B, R, S, idx[o], start, cell, cn, FX, FY, depth, blend, int(24 / (S[1] - S[0])))
    return D, lo


def cup_inner(y):
    # the shop's bowl (site/cup-dims.js), in this file's heights: the rim is at 84, so its foot is at FOOT
    slope = (57.0 - 48.5) / (60.0 - 3.1)
    return 48.5 + (y - FOOT - 1.5) * slope - 0.61


# ------------------------------------------------------------------ settling
@njit(parallel=True, cache=True, fastmath=True)
def mpm(x, X0, steps, dt, dx, n, org, rho, K, G, ty, eta, g, wall_r, wall_top, blocks):
    N = len(x)
    v = np.zeros((N, 3)); C = np.zeros((N, 3, 3)); s = np.zeros((N, 3, 3)); J = np.ones(N)
    vol = (dx / 2) ** 3; m = rho * vol
    gm = np.zeros((n[0], n[1], n[2])); gv = np.zeros((n[0], n[1], n[2], 3))
    inv = 1 / dx
    log = np.zeros(steps // 200 + 1)
    order = np.zeros(N, np.int64)
    nb = n[0] // 4 + 1
    for it in range(steps):
        if it % 400 == 0:                            # bin particles into slabs so slabs can be scattered in parallel
            cnt = np.zeros(nb + 1, np.int64)
            for p in range(N):
                cnt[int((x[p, 0] - org[0]) * inv) // 4 + 1] += 1
            for b in range(nb):
                cnt[b + 1] += cnt[b]
            at = cnt.copy()
            for p in range(N):
                b = int((x[p, 0] - org[0]) * inv) // 4
                order[at[b]] = p; at[b] += 1
        for i in prange(n[0]):
            gm[i] = 0; gv[i] = 0
        for col in range(2):
            for b2 in prange((nb + 1) // 2):
                b = b2 * 2 + col
                if b >= nb:
                    continue
                w = np.zeros((3, 3)); Xp = np.zeros(3); A = np.zeros((3, 3))
                for q in range(cnt[b], cnt[b + 1]):
                    p = order[q]
                    for a in range(3):
                        Xp[a] = (x[p, a] - org[a]) * inv
                    b0, b1, bz = int(Xp[0] - 0.5), int(Xp[1] - 0.5), int(Xp[2] - 0.5)
                    for a in range(3):
                        f = Xp[a] - int(Xp[a] - 0.5)
                        w[0, a] = 0.5 * (1.5 - f) ** 2; w[1, a] = 0.75 - (f - 1) ** 2; w[2, a] = 0.5 * (f - 0.5) ** 2
                    pr = K * (J[p] - 1)
                    k = -dt * vol * J[p] * 4 * inv * inv
                    for a in range(3):
                        for c in range(3):
                            A[a, c] = k * (s[p, a, c] + (pr if a == c else 0.0)) + m * C[p, a, c]
                    for i in range(3):
                        for j in range(3):
                            for l in range(3):
                                wt = w[i, 0] * w[j, 1] * w[l, 2]
                                d0 = (b0 + i - Xp[0]) * dx; d1 = (b1 + j - Xp[1]) * dx; d2 = (bz + l - Xp[2]) * dx
                                gm[b0 + i, b1 + j, bz + l] += wt * m
                                for a in range(3):
                                    gv[b0 + i, b1 + j, bz + l, a] += wt * (m * v[p, a] + A[a, 0] * d0 + A[a, 1] * d1 + A[a, 2] * d2)
        gr = g * min(1.0, it * dt / 0.06)            # weight comes on gently: this is settling, not a drop
        for i in prange(n[0]):
            for j in range(n[1]):
                yy = org[1] + j * dx
                for l in range(n[2]):
                    if gm[i, j, l] <= 0:
                        continue
                    for a in range(3):
                        gv[i, j, l, a] /= gm[i, j, l]
                    gv[i, j, l, 1] -= gr * dt
                    if j < 4:
                        gv[i, j, l] = 0
                    elif yy < wall_top:              # the paper: froyo sticks to it
                        xx, zz = org[0] + i * dx, org[2] + l * dx
                        rr = np.sqrt(xx * xx + zz * zz)
                        if rr > wall_r + (yy - wall_top) * 0.136:
                            gv[i, j, l] = 0
        for ch in prange(64):
          Xp = np.zeros(3); w = np.zeros((3, 3)); Cn = np.zeros((3, 3)); vn = np.zeros(3); S = np.zeros((3, 3))
          for o_ in range(ch * N // 64, (ch + 1) * N // 64):
            p = order[o_]
            for a in range(3):
                Xp[a] = (x[p, a] - org[a]) * inv
            b0, b1, bz = int(Xp[0] - 0.5), int(Xp[1] - 0.5), int(Xp[2] - 0.5)
            Cn[:] = 0; vn[:] = 0
            for a in range(3):
                f = Xp[a] - int(Xp[a] - 0.5)
                w[0, a] = 0.5 * (1.5 - f) ** 2; w[1, a] = 0.75 - (f - 1) ** 2; w[2, a] = 0.5 * (f - 0.5) ** 2
            for i in range(3):
                for j in range(3):
                    for l in range(3):
                        wt = w[i, 0] * w[j, 1] * w[l, 2]
                        d0 = b0 + i - Xp[0]; d1 = b1 + j - Xp[1]; d2 = bz + l - Xp[2]
                        for a in range(3):
                            q = wt * gv[b0 + i, b1 + j, bz + l, a]
                            vn[a] += q
                            Cn[a, 0] += 4 * inv * q * d0; Cn[a, 1] += 4 * inv * q * d1; Cn[a, 2] += 4 * inv * q * d2
            tr = Cn[0, 0] + Cn[1, 1] + Cn[2, 2]
            J[p] = min(1.15, max(0.6, J[p] * (1 + dt * tr)))
            nn = 0.0
            for a in range(3):
                for c in range(3):
                    Dd = 0.5 * (Cn[a, c] + Cn[c, a]) - (tr / 3 if a == c else 0.0)
                    rot = 0.0
                    for e in range(3):
                        rot += 0.5 * (Cn[a, e] - Cn[e, a]) * s[p, e, c] - s[p, a, e] * 0.5 * (Cn[e, c] - Cn[c, e])
                    S[a, c] = s[p, a, c] + dt * (2 * G * Dd + rot)
                    nn += S[a, c] ** 2
            q = np.sqrt(0.5 * nn)
            if q > ty:                               # past yield: relax toward it at the rate the viscosity allows
                q2 = ty + (q - ty) / (1 + G * dt / eta)
                for a in range(3):
                    for c in range(3):
                        S[a, c] *= q2 / q
            for a in range(3):
                v[p, a] = vn[a]
                for c in range(3):
                    s[p, a, c] = S[a, c]; C[p, a, c] = Cn[a, c]
            x[p, 0] += dt * vn[0]; x[p, 1] += dt * vn[1]; x[p, 2] += dt * vn[2]
        if it % 200 == 0:
            t = 0.0
            for p in range(N):
                t += v[p, 0] ** 2 + v[p, 1] ** 2 + v[p, 2] ** 2
            log[it // 200] = np.sqrt(t / N)
    return x, log


def settle(D, lo, h, seconds, tau, dx=1.9e-3):
    rng = np.random.default_rng(1)
    dims = np.array(D.shape) * h / 1000
    a = [np.arange(dx / 4, dims[k], dx / 2) for k in range(3)]
    X = np.stack(np.meshgrid(*a, indexing="ij"), -1).reshape(-1, 3)
    X = X + rng.uniform(-0.2, 0.2, X.shape) * dx / 2
    d = map_coordinates(D, (X * 1000 / h).T, order=1, mode="nearest")
    X = X[(d < 0) & (X[:, 1] > (YSET - lo[1]) / 1000)] + lo / 1000
    pad = 6 * dx
    org = np.array([X[:, 0].min() - pad, YSET / 1000 - 3 * dx, X[:, 2].min() - pad])
    n = np.ceil((X.max(0) - org + pad) / dx).astype(np.int64) + 3
    rho, K, G = 620.0, 4.0e4, 9.0e3
    dt = 0.32 * dx / np.sqrt((K + 4 / 3 * G) / rho)
    steps = int(seconds / dt)
    print(f"settling: {len(X):,} particles, grid {n}, {steps} steps, yield stress {tau} Pa", flush=True)
    t = time.time()
    x, log = mpm(X.copy(), X, steps, dt, dx, n, org, rho, K, G, tau, 14.0, 9.81, cup_inner(84.0) / 1000, 0.0835, 0)
    U = (x - X) * 1000
    print(f"  {time.time() - t:.0f}s; mean speed mm/s: " + " ".join(f"{q * 1000:.1f}" for q in log[::max(1, len(log) // 10)]))
    print(f"  sag: mean {-U[:, 1].mean():.2f} mm, max {-U[:, 1].min():.2f} mm, widest bulge {np.hypot(U[:, 0], U[:, 2]).max():.2f} mm")
    # displacement as a smooth field over the rest shape
    gn = np.ceil(np.array(D.shape) * h / 1.0).astype(int) + 1
    W = np.zeros(gn); F = np.zeros((3, *gn))
    I = tuple(np.round((X * 1000 - lo) / 1.0).astype(int).T)
    np.add.at(W, I, 1.0)
    for k in range(3):
        np.add.at(F[k], I, U[:, k])
    W = gaussian_filter(W, 1.3) + 1e-9
    W2 = gaussian_filter((W > 1e-3).astype(float), 3) + 1e-9
    out = []
    for k in range(3):
        f = gaussian_filter(F[k], 1.3) / W
        far = gaussian_filter(np.where(W > 1e-3, f, 0), 3) / W2
        out.append(np.where(W > 0.02, f, far))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rope"); ap.add_argument("out")
    ap.add_argument("--voxel", type=float, default=0.32)
    ap.add_argument("--depth", type=float, default=0.25)
    ap.add_argument("--blend", type=float, default=0.5)
    ap.add_argument("--time", type=float, default=0.17)
    ap.add_argument("--tau", type=float, default=250.0)
    ap.add_argument("--no-settle", action="store_true")
    a = ap.parse_args()
    rope = served_rope() if a.rope == "served" else load_rope(a.rope)
    pr = rope[-1]["params"]
    h = a.voxel
    t = time.time()
    D, lo = extrude(rope, h, pr["FX"], pr["FY"], a.depth, a.blend)
    # inside the cup the froyo is stopped by the paper
    x = lo[0] + np.arange(D.shape[0]) * h; z = lo[2] + np.arange(D.shape[2]) * h
    rr = np.hypot(x[:, None], z[None])
    core = rope[-1].get("core")
    q = np.random.default_rng(5); level = 71.5 + 2.2 * (lambda g: g / g.std())(gaussian_filter(q.normal(size=rr.shape), 7.5 / h)) * .8
    th = np.arctan2(z[None], x[:, None]); level += 2.4 * np.sin(2.2 * th + rr * .16) * np.clip((rr - 25) / 20, 0, 1)      # it was laid down in coils too
    for j in range(1, D.shape[1]):
        y = lo[1] + j * h
        if core is not None:
            c = core[int(y * 2)]
            if c > 0.5 and y < rope[-1]["core_top"]:
                e = rr - c
                k = np.clip(1 - np.abs(D[:, j] - e) / 2.0, 0, None)
                D[:, j] = np.minimum(D[:, j], e) - k * k * 0.5
        if core is not None and y < 82:                  # under and around the folds the bowl is filled, to an uneven level a finger below the rim
            e = (y - level) * .8
            k = np.clip(1 - np.abs(D[:, j] - e) / 3.0, 0, None)
            D[:, j] = np.minimum(D[:, j], e) - k * k * 0.75
        if y < 83.5:
            D[:, j] = np.maximum(D[:, j], rr - cup_inner(y) + 0.25)
    D[:, 0, :] = 1; D[0] = 1; D[-1] = 1; D[:, :, 0] = 1; D[:, :, -1] = 1; D[:, -1] = 1      # closed
    lab, k = label(D < 0)
    if k > 1:                                        # loose specks from the tears, and pockets sealed inside
        big = np.argmax(np.bincount(lab.ravel())[1:]) + 1
        D[(lab != big) & (lab > 0)] = 0.5
    lab, k = label(D >= 0)
    if k > 1:
        D[(lab > 0) & (lab != lab[0, 0, 0])] = -0.5
    del lab
    print(f"solid {D.shape} in {time.time() - t:.0f}s, volume {(D < 0).sum() * h ** 3 / 1000:.0f} ml", flush=True)
    V, F, _, _ = marching_cubes(D, 0.0, spacing=(h, h, h))
    # which side of the star each point came out of: the two flavours of a twist (0..1), carried along the rope
    P, _, Nn, B, R, S, _ = rope
    from scipy.spatial import cKDTree
    W = V + lo; k = np.arange(0, len(P), 4); dd, ii = cKDTree(P[k]).query(W, k=24); w = dd / R[k][ii]; j = k[ii[np.arange(len(W)), np.argmin(w, 1)]]
    side = ((W - P[j]) * Nn[j]).sum(1) / R[j]
    if not a.no_settle:
        U = settle(D, lo, h, a.time, a.tau)
        c = V.T / 1.0
        V = V + np.stack([map_coordinates(u, c, order=1, mode="nearest") for u in U], 1)
    V = V + lo
    V[:, 1] -= FOOT                                      # out: millimetres above the bowl's foot
    np.savez(a.out, v=V.astype(np.float32), f=F.astype(np.int32), side=side.astype(np.float32))
    print(f"{len(V):,} verts, top {V[:, 1].max() + FOOT - 84:.1f} mm over the rim")


if __name__ == "__main__":
    main()
