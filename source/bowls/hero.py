"""Pieces modelled for the path-traced bowls, where the live pieces' shapes were too simple: gummy bears, Rice Krispies
treats, mini cookies. Same kit and conventions as source/toppings (metres, Y up)."""
import math

import numpy as np

from hd import soft_piece
from lib import MM, fbm, lin, mix, rot_matrix, sd_capsule, sd_ellipsoid, smax, smin, smoothstep, vnoise, worley

BEAR = ['#c4060c', '#ec5a00', '#f0b400', '#1f8f12', '#ecdfb8', '#d3103c', '#c4060c', '#ec5a00']


def bear(i):
    """the classic: moulded flat at the back, round ears, a snout, arms folded on the belly, stub feet pointing at you"""
    rng = np.random.default_rng(50 + i)
    q = lambda a: np.asarray(a, float) * MM
    s = rng.uniform(.95, 1.06)

    def f(P0):
        P = P0 / s
        P = P + .25 * MM * np.stack([vnoise(P0 / (6 * MM), i), vnoise(P0 / (6 * MM), i + 20), 0 * P0[:, 0]], 1)
        X = P.copy(); X[:, 0] = np.abs(X[:, 0])
        d = sd_ellipsoid(X, q([0, -1.2, 0]), q([5.0, 6.2, 4.0]))                       # belly
        d = smin(d, sd_ellipsoid(X, q([0, 6.2, .2]), q([4.1, 3.9, 3.7])), .9 * MM)        # head
        d = smin(d, sd_ellipsoid(X, q([3.1, 9.3, -.2]), q([1.6, 1.7, 1.2])), .5 * MM)     # ears
        d = smax(d, -sd_ellipsoid(X, q([3.1, 9.4, 1.5]), q([.8, .9, .9])), .4 * MM)
        d = smin(d, sd_ellipsoid(X, q([0, 5.3, 3.5]), q([1.9, 1.5, 1.3])), .6 * MM)       # snout
        d = smin(d, sd_ellipsoid(X, q([0, 6.0, 4.7]), q([.7, .5, .4])), .25 * MM)
        d = smax(d, -sd_ellipsoid(X, q([1.5, 7.1, 3.7]), q([.45, .45, .5])), .3 * MM)     # eyes
        d = smin(d, sd_capsule(X, q([4.6, 1.8, .9]), q([1.9, .3, 3.9]), 1.45 * MM), .45 * MM)   # arms
        d = smin(d, sd_capsule(X, q([3.6, -5.4, .6]), q([3.3, -6.0, 4.0]), 2.0 * MM), .55 * MM)  # legs
        d = smax(d, -sd_ellipsoid(X, q([3.3, -6.0, 6.3]), q([1.1, 1.1, .7])), .3 * MM)
        return smax(d, -(P[:, 2] + 2.7 * MM), .8 * MM) * s                                # the starch mould's open side
    c = lin(BEAR[i % 8])

    def paint(V, N, _):
        t = 1 + .05 * vnoise(V / (5 * MM), i)
        return c[None] * t[:, None], .17 + .07 * np.clip(vnoise(V / (1.6 * MM), 7), 0, 1), 1.0, 1.0
    return soft_piece(f'gummies_{i}', f, q([-8, -10, -5]), q([8, 12, 8]), .34 * MM, paint, cls='jelly')


def krispies(i):
    """a hand-torn cube of toasted rice held together by strings and films of marshmallow: every kernel is there"""
    rng = np.random.default_rng(90 + i)
    h = rng.uniform(7.6, 9.4, 3) * MM
    C, A = [], []
    for _ in range(40000):
        c = rng.uniform(-h, h)
        if np.max(np.abs(c) / h) < .45:
            continue
        if not C or np.min(np.linalg.norm(np.array(C) - c, axis=1)) > 2.55 * MM:
            C.append(c); a = rng.normal(size=3); A.append(a / np.linalg.norm(a))
        if len(C) > 150:
            break
    C, A = np.array(C), np.array(A); n = len(C)
    L = rng.uniform(1.5, 2.5, n) * MM; R = rng.uniform(1.05, 1.45, n) * MM; toast = rng.random(n)
    B = np.cross(A, rng.normal(size=(n, 3))); B /= np.linalg.norm(B, axis=1, keepdims=True)

    def kern(P):
        best = np.full(len(P), 1.0); j = np.zeros(len(P), int)
        for k in range(n):
            q = P - C[k]
            near = np.where(np.einsum('ij,ij->i', q, q) < (6 * MM) ** 2)[0]
            if not len(near):
                continue
            p = q[near]; t = p @ A[k]; b = p @ B[k]
            p = p - np.outer(.12 * t * t / L[k], B[k])                                  # a puffed grain is a little bent
            u = np.clip(t / L[k], -1, 1)
            e = np.sqrt(np.maximum((np.linalg.norm(p - np.outer(t, A[k]), axis=1)) ** 2 + (.35 * (b - 0)) ** 2 * .5, 0))
            prof = R[k] * np.sqrt(np.clip(1 - .55 * u * u, .1, 1))
            d = np.maximum(e - prof, np.abs(t) - L[k]) if False else np.hypot(np.maximum(np.abs(t) - L[k] * .75, 0) * 1.3, e) - prof
            m = d < best[near]; best[near[m]] = d[m]; j[near[m]] = k
        return best, j

    def blister(P):
        w, _, _ = worley(P / (1.05 * MM), i + 3); return smoothstep(.62, .1, w)

    def film(P, d):
        # marshmallow: fills the inside, films over the hollows between grains, thins to nothing outside
        core = np.max(np.abs(P) / h, axis=1)
        return d - .62 * MM * smoothstep(1.02, .72, core + .16 * fbm(P / (4 * MM), 2, i + 9))

    def f(P):
        d, _ = kern(P)
        g = d - .16 * MM * blister(P)
        m = film(P, d) + .1 * MM * vnoise(P / (1.2 * MM), i)
        inner = np.max(np.abs(P) - h * .52, axis=1)
        return smin(smin(g, m, .25 * MM), inner, .8 * MM)
    pale, gold, brown, marsh = lin('#e2bd80'), lin('#cf9a51'), lin('#a86c2c'), lin('#f3e6cb')

    def paint(V, N, _):
        d, j = kern(V); b = blister(V)
        t = np.clip(toast[j] * .8 + .35 * vnoise(V / (1.7 * MM), i + 5), 0, 1)
        col = mix(mix(pale, gold, t), brown, .35 * t * (1 - b))
        col = mix(col, pale * 1.05, .35 * b)
        w = smoothstep(.12 * MM, .42 * MM, d)
        return mix(col, marsh, w), .58 - .24 * w, .3 + .4 * w, .6
    e = h + 3.2 * MM
    return soft_piece(f'krispies_{i}', f, -e, e, .42 * MM, paint)


def cookie(i):
    """a bite-size chocolate chip cookie: domed, cracked, golden at the rim, chips half melted into it"""
    rng = np.random.default_rng(130 + i)
    R = rng.uniform(10, 12) * MM; H = rng.uniform(6.2, 7.6) * MM
    chips = []
    for _ in range(400):
        a, u = rng.uniform(0, 6.28), math.sqrt(rng.random()) * .9
        c = np.array([u * R * math.cos(a), 0, u * R * math.sin(a)])
        c[1] = H * (.74 - .34 * u ** 3) + rng.uniform(-1.3, -.2) * MM
        if all(np.linalg.norm(c - q[0]) > 4.3 * MM for q in chips):
            chips.append((c, rng.uniform(1.25, 2.15) * MM, rot_matrix(*rng.uniform(-.9, .9, 3)), rng.uniform(.7, 1.1)))
        if len(chips) >= rng.integers(7, 11):
            break
    for a in rng.uniform(0, 6.28, 3):                                                  # and a few showing at the side and underneath
        chips.append((np.array([.8 * R * math.cos(a), -.5 * MM, .8 * R * math.sin(a)]), 1.7 * MM, np.eye(3), .8))

    def cracks(P):
        W = P + 1.1 * MM * np.stack([vnoise(P / (3 * MM), i + k) for k in range(3)], 1)
        a, b, _ = worley(W * [1, .3, 1] / (5.6 * MM), i + 9); return smoothstep(.2, .02, b - a)

    def dough(P):
        th = np.arctan2(P[:, 2], P[:, 0]); r = np.hypot(P[:, 0], P[:, 2])
        rr = R * (1 + .055 * vnoise(np.stack([np.cos(th) * 1.3, np.sin(th) * 1.3, 0 * th], 1), i))
        u = r / rr
        top = H * (.74 - .34 * np.clip(u, 0, 1.2) ** 3)
        d = np.maximum(P[:, 1] - top, 0) * 0 + smax(smax(r - rr, P[:, 1] - top, 1.7 * MM), -P[:, 1] - .18 * H + .6 * MM * u ** 4, 1.5 * MM)
        up = smoothstep(0, .3 * H, P[:, 1])
        d = d + up * (.62 * MM * cracks(P) * smoothstep(1.05, .5, u)) - .5 * MM * fbm(P / (3.6 * MM), 3, i + 30) * (.35 + .65 * up)
        w, _, _ = worley(P / (1.1 * MM), i + 40)
        return d + .16 * MM * smoothstep(.5, .1, w) + .1 * MM * vnoise(P / (.7 * MM), i + 41)      # open crumb

    def choc(P):
        d = np.full(len(P), 1.)
        for c, r, M, k in chips:
            q = (P - c) @ M
            d = np.minimum(d, sd_ellipsoid(q, 0, (r, r * k * .8, r * .92)) + .22 * r * vnoise(P / (1.6 * MM), i + 50))
        return d
    f = lambda P: smin(dough(P), choc(P), .28 * MM)
    pale, gold, tan, brown = lin('#dcb377'), lin('#c78f4b'), lin('#a96c30'), lin('#7d4719')
    dk, dk2 = lin('#23110a'), lin('#3d2113')

    def paint(V, N, _):
        r = np.hypot(V[:, 0], V[:, 2]) / R; up = smoothstep(-.1, .7, N[:, 1]); n = fbm(V / (2.6 * MM), 3, i + 60)
        col = mix(pale, gold, smoothstep(.25, .95, r + .3 * n))
        col = mix(col, tan, smoothstep(.75, 1.05, r + .2 * n) * .8)
        col = mix(col, pale * 1.08, cracks(V) * up * .6)
        under = mix(tan, brown, smoothstep(.35, 1.0, r + .45 * n))
        w, _, _ = worley(V / (1.1 * MM), i + 40)
        under = mix(under, gold, .45 * smoothstep(.45, .1, w))
        col = mix(under, col, smoothstep(-.55, .1, N[:, 1]))
        col = col * (1 + .14 * vnoise(V / (.8 * MM), i + 61))[:, None]
        dc, dd = choc(V), dough(V)
        col = mix(col, brown, .5 * smoothstep(.7 * MM, 0, dc))
        w = smoothstep(.1 * MM, -.08 * MM, dc - dd)
        return mix(col, mix(dk, dk2, .5 + .5 * n), w), .82 - .42 * w, .2, .6
    e = R * 1.15
    return soft_piece(f'cookies_{i}', f, [-e, -.35 * H, -e], [e, H, e], .36 * MM, paint, flat=True)


def nut(i):
    """a chip of pistachio: green inside, a scrap of purple skin"""
    rng = np.random.default_rng(170 + i); r = np.array([1.5, 1.0, 1.2]) * rng.uniform(.8, 1.3, 3) * MM; n = rng.normal(size=(3, 3)); n /= np.linalg.norm(n, axis=1, keepdims=True)

    def f(P):
        d = sd_ellipsoid(P, 0, r)
        for q in n:
            d = smax(d, P @ q - .45 * r.mean(), .15 * MM)
        return d + .08 * MM * vnoise(P / (.6 * MM), i)

    def paint(V, N, _):
        t = .5 + .5 * vnoise(V / (1.2 * MM), i); s = smoothstep(.25 * MM, 0, -sd_ellipsoid(V, 0, r))
        return mix(mix(lin('#8fa63a'), lin('#b7c45e'), t), lin('#6b4450'), s * .7), .55, .4, .6
    return soft_piece(f'nuts_{i}', f, -r * 1.3, r * 1.3, .2 * MM, paint)


PIECES = {'nuts': (nut, 6), 'gummies': (bear, 8), 'krispies': (krispies, 6), 'cookies': (cookie, 6)}
