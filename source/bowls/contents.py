"""What stands on the counter for each topping: the vessel, and what is in it."""
import math
import os

import bpy
import numpy as np

import hd
import vessel
from lib import MM, fbm, lin, mix, rot_matrix, smoothstep, vnoise, worley
from specs import SPECS


def attrs(col, rough):
    n = len(col); return dict(col=('FLOAT_COLOR', np.c_[col, np.ones(n)]), rough=('FLOAT', np.broadcast_to(rough, n).copy()))


def spline(x, n):
    """x (pieces, points, 3) -> (pieces, n, 3), Catmull-Rom through the points"""
    m = x.shape[1]; t = np.linspace(0, m - 1, n); i = np.minimum(t.astype(int), m - 2); f = (t - i)[None, :, None]
    P = np.concatenate([2 * x[:, :1] - x[:, 1:2], x, 2 * x[:, -1:] - x[:, -2:-1]], 1)
    a, b, c, d = P[:, i], P[:, i + 1], P[:, i + 2], P[:, i + 3]
    return .5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def sweep(C, W, rw, rb, nphi, power=1.0):
    """tubes along C (n, u, 3) with width direction W, half sizes rw, rb (n, u) -> V, F (closed by pinched ends), u, phi"""
    n, u, _ = C.shape
    T = unit(np.gradient(C, axis=1)); W = unit(W - (W * T).sum(-1, keepdims=True) * T); B = np.cross(T, W)
    ph = np.arange(nphi) / nphi * 2 * math.pi; c, s = np.cos(ph), np.sin(ph)
    c, s = np.sign(c) * np.abs(c) ** power, np.sign(s) * np.abs(s) ** power
    V = C[:, :, None] + (rw[:, :, None] * c)[..., None] * W[:, :, None] + (rb[:, :, None] * s)[..., None] * B[:, :, None]
    j = np.arange(u - 1)[:, None] * nphi; k = np.arange(nphi)[None]; k1 = (k + 1) % nphi
    F = np.stack([j + k, j + k1, j + nphi + k1, j + nphi + k], -1).reshape(-1, 4)[:, ::-1]
    F = (F[None] + np.arange(n)[:, None, None] * u * nphi).reshape(-1, 4)
    U = np.broadcast_to(np.linspace(0, 1, u)[None, :, None], V.shape[:3]).ravel(); PH = np.broadcast_to(ph, V.shape[:3]).ravel()
    return V.reshape(-1, 3), F, U, PH


def ends(u, L, r):
    """radius profile of a rounded end: 1 in the middle, a half circle at both tips"""
    s = np.linspace(0, 1, u) * L; q = np.clip(np.minimum(s, L - s) / r, 0, 1); return np.sqrt(np.clip(1 - (1 - q) ** 2, .0004, 1))


def tips(u, sharp=3):
    t = np.linspace(-1, 1, u); return .5 + .5 * np.sign(t) * (1 - (1 - np.abs(t)) ** sharp) if sharp else .5 + .5 * t


def core(K, y, dome, col, kind='organic'):
    """what is underneath the loose layer: only ever seen as darkness in a gap"""
    r = np.linspace(.0001, vessel.wall_at(kind, y) * .93, 20); V, F = vessel.lathe([(q, y + dome * max(0, 1 - (q / .088) ** 2)) for q in r], 64)
    K.add('core', K.mesh('core', V, F[:, ::-1], K.Mat('core', Base_Color=(*(np.asarray(lin(col)) * .5), 1), Roughness=.9).m))


def _per(n, u, nphi, a):
    return np.repeat(a, u * nphi, axis=0)


RAIN = ['#e23a5c', '#f2b81e', '#3f9fdc', '#5cb63e', '#ee7a22', '#f4efe6', '#8d63c4']


def soft(key, K):
    from soft import CFG
    d = np.load(os.path.join(hd.CACHE, f'soft-{key}.npz')); x = d['x']; n = len(x); rng = np.random.default_rng(5); c = CFG[key]
    core(K, c['core'], c.get('dome', .012), dict(worms='#7a3a10', sour='#6a2030', coconut='#efe6d2', jimmies='#2a160c', sprinkles='#b98a80')[key], c['bowl'])
    up = np.array([0, 1., 0])
    if key == 'worms':
        u, p = 110, 22; L = (x.shape[1] - 1) * c['ds']; C = spline(x, 400)[:, (tips(u, 1.35) * 399).astype(int)]
        s = tips(u, 1.35) * L; q = np.clip(np.minimum(s, L - s) / .0036, 0, 1); r = .0039 * np.sqrt(np.clip(1 - (1 - q) ** 2, .0004, 1))
        ring = np.abs(np.sin(math.pi * s / .0031)) ** .55
        r = r * (.90 + .10 * ring); W = np.cross(up, unit(np.gradient(C, axis=1)))
        V, F, U, PH = sweep(C, W + 1e-6, np.tile(r, (n, 1)), np.tile(r * .9, (n, 1)), p)
        pal = [('#c9141a', '#efb90e'), ('#e8630c', '#2f9a1c'), ('#dfae0a', '#c9141a'), ('#2f9a1c', '#efb90e'), ('#1f6ec2', '#d62a5c'), ('#c9141a', '#2f9a1c')]
        w = rng.integers(0, len(pal), n); A = np.array([lin(q[0]) for q in pal])[w]; B = np.array([lin(q[1]) for q in pal])[w]
        t = smoothstep(.42, .58, U + .03 * vnoise(V / (3 * MM), 3))
        V = V + .00010 * vnoise(V / (2.2 * MM), 9)[:, None]
        me = K.mesh(key, V, F, K.piece_mat(key), attrs(_per(n, u, p, A) * (1 - t[:, None]) + _per(n, u, p, B) * t[:, None], .2)); K.add(key, me)
    elif key == 'sour':
        nu, nv = int(d['nu']), int(d['nv']); y = x.reshape(n, nv, nu, 3); u = 64
        mid = spline(y[:, 1], u); a = spline(y[:, 0], u); b = spline(y[:, 2], u); Wd = b - a
        fr = np.array([[-1, 1], [-.93, 1], [-.6, 1], [-.2, 1], [.2, 1], [.6, 1], [.93, 1], [1, 1], [1, -1], [.93, -1], [.6, -1], [.2, -1], [-.2, -1], [-.6, -1], [-.93, -1], [-1, -1]], float)
        p = len(fr); T = unit(np.gradient(mid, axis=1)); W = unit(Wd - (Wd * T).sum(-1, keepdims=True) * T); N = np.cross(T, W); hw = .0044
        off = fr[:, 0][None, None, :, None] * hw * W[:, :, None] + fr[:, 1][None, None, :, None] * .00095 * N[:, :, None] * (1 - .35 * (np.abs(fr[:, 0]) > .99))[None, None, :, None]
        sag = ((mid - (a + b) / 2)[:, :, None] * (1 - fr[:, 0] ** 2)[None, None, :, None]) * .6
        V = ((a + b)[:, :, None] / 2 + sag + off).reshape(-1, 3)
        j = np.arange(u - 1)[:, None] * p; k = np.arange(p)[None]; k1 = (k + 1) % p
        F = np.stack([j + k, j + k1, j + p + k1, j + p + k], -1).reshape(-1, 4)[:, ::-1]; cap = np.array([[q, p - 1 - q, p - 2 - q, q + 1] for q in range(p // 2 - 1)]); F = np.concatenate([F, cap[:, ::-1], cap + (u - 1) * p])
        F = (F[None] + np.arange(n)[:, None, None] * u * p).reshape(-1, 4)
        V = V + .00022 * np.stack([vnoise(V / (.8 * MM), q) for q in range(3)], 1)
        st = np.array([lin(q) for q in ('#c40612', '#ea5400', '#f0b400', '#2b9417', '#1457b8')])      # rainbow belts: five stripes along the strip
        across = np.tile(fr[:, 0], n * u); sid = np.clip((across + 1) / 2 * 5, 0, 4.999)
        i0 = np.clip(np.round(sid - .5).astype(int), 0, 4); col = st[i0]
        f, _, h = worley(V / (.55 * MM), 3); sug = smoothstep(.75, .2, f) * (h > .25)
        col = mix(col, lin('#fbf5ec'), .02 + .10 * sug)
        me = K.mesh(key, V, F, K.piece_mat(key), attrs(col, .62)); K.add(key, me)
        # the sugar itself: crystals stuck all over
        Fi = F[rng.integers(0, len(F), 110000)]; w = rng.dirichlet((1, 1, 1, 1), len(Fi)); P = (V[Fi] * w[:, :, None]).sum(1)
        P = P[P[:, 1] > .05]; m = len(P); e = rng.uniform(.10, .23, (m, 3)) * MM; Q = rng.normal(size=(m, 3, 3)); Q = np.linalg.qr(Q)[0]
        cu = np.array([[i, j_, k_] for i in (-1, 1) for j_ in (-1, 1) for k_ in (-1, 1)], float); cf = np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])
        SV = (P[:, None] + np.einsum('mij,mkj->mki', Q, cu[None] * e[:, None])).reshape(-1, 3); SF = (cf[None] + 8 * np.arange(m)[:, None, None]).reshape(-1, 4)
        M = K.Mat('sugar', Base_Color=(.93, .91, .88, 1), Roughness=.12, IOR=1.55); M.b.inputs['Transmission Weight'].default_value = .55
        o = K.mesh('sugar', SV, SF, M.m); o.shade_flat(); K.add('sugar', o)
    elif key == 'coconut':
        u, p = 14, 8; C = spline(x, u); W = rng.normal(size=(n, 1, 3)) * np.ones((1, u, 1)) + .8 * np.sin(np.linspace(0, 4, u))[None, :, None] * rng.normal(size=(n, 1, 3))
        w = rng.uniform(.55, 1.0, (n, 1)) * MM; pr = np.sin(np.linspace(.12, math.pi - .12, u)) ** .35 * (1 + .12 * rng.normal(size=(n, u)))
        V, F, U, _ = sweep(C, W, w * pr, np.full((n, u), .24 * MM) * pr, p, .8)
        t = rng.random(n); col = mix(lin('#f3ede0'), lin('#e9dcc0'), t * .8); col = np.repeat(col, u * p, axis=0); col = mix(col, lin('#d9b98a'), .35 * (np.repeat(rng.random(n), u * p) > .94))
        K.add(key, K.mesh(key, V, F, K.piece_mat(key), attrs(col, .6)))
    else:
        u, p = 9, 9; C = spline(x, 60)[:, (tips(u, 2.2) * 59).round().astype(int)]; L = 3 * c['ds'] + .0004
        r = rng.uniform(.52, .66, (n, 1)) * MM * np.tile([.18, .72, .95, 1, 1, 1, .95, .72, .18], (n, 1))
        V, F, U, _ = sweep(C, np.broadcast_to(rng.normal(size=(n, 1, 3)), C.shape), r, r, p)
        if key == 'jimmies':
            col = mix(lin('#2c150b'), lin('#4a2817'), rng.random(n) ** 1.5)
        else:
            col = np.array([lin(q) for q in RAIN])[rng.integers(0, 7, n)] * rng.uniform(.88, 1.08, (n, 1))
        K.add(key, K.mesh(key, V, F, K.piece_mat(key), attrs(np.repeat(col, u * p, axis=0), .38)))
        if 'balls' in d:
            B, rb = d['balls'], d['rb']; m = len(B); bm = __import__('bmesh').new(); __import__('bmesh').ops.create_icosphere(bm, subdivisions=2, radius=1.0)
            iv = np.array([v.co for v in bm.verts]); fc = np.array([[v.index for v in f.verts] for f in bm.faces])
            BV = (B[:, None] + iv[None] * rb[:, None, None]).reshape(-1, 3); BF = (fc[None] + len(iv) * np.arange(m)[:, None, None]).reshape(-1, 3)
            col = np.array([lin(q) for q in RAIN])[rng.integers(0, 7, m)] * rng.uniform(.9, 1.08, (m, 1))
            K.add('balls', K.mesh('balls', BV, BF, K.piece_mat(key), attrs(np.repeat(col, len(iv), axis=0), .42)))


# ------------------------------------------------------------------ the warm station
LIFT = .02                                       # the pans stand on the warming plate


def pan(K):
    M = K.Mat('pan', Base_Color=(.80, .78, .74, 1), Roughness=.30, Coat_Weight=.3, Coat_Roughness=.12)
    a = np.linspace(0, math.pi, 10)
    prof = [(.0001, .0), (.083, .0), (.086, .0012)] + [(.086 + .0155 * t ** .8, .0012 + .044 * t) for t in np.linspace(.03, 1, 20)]
    c = prof[-1]; prof += [(c[0] - .0013 + .0013 * math.cos(q), c[1] + .0013 * math.sin(q)) for q in a[1:]]
    prof += [(.0987 - .0155 * (1 - t) ** 1 * 1.0, .0445 * t + .004) for t in np.linspace(.97, .08, 20)] + [(.080, .0042), (.0001, .0042)]
    V, F = vessel.lathe(prof, 220); V[:, 1] += LIFT; K.add('pan', K.mesh('pan', V, F, M.m))
    # blond wood handle, going away from you, on a steel collar
    w = K.Mat('wood', Roughness=.5); n = w.n('TexNoise', Scale=60, Detail=5, Roughness=.6); co = w.n('TexCoord'); mp = w.n('Mapping'); mp.inputs['Scale'].default_value = (4, .35, 4)
    w.l(co.outputs['Object'], mp.inputs['Vector']); w.l(mp.outputs[0], n.inputs['Vector']); rp = w.n('ValToRGB'); e = rp.color_ramp.elements
    e[0].position, e[1].position = .36, .66; e[0].color = K.lin('#a9753f'); e[1].color = K.lin('#d3a56b'); w.l(n.outputs[0], rp.inputs[0]); w.l(rp.outputs[0], 'Base Color')
    s = np.linspace(0, 1, 40); C = np.stack([0 * s, LIFT + .036 + .030 * s, -.099 - .165 * s], 1)[None]
    r = .0085 + .0045 * smoothstep(0, .5, s) ; r = r * np.sqrt(np.clip(1 - np.clip((s - .93) / .072, 0, 1) ** 2, .01, 1))
    V, F, _, _ = sweep(C, np.array([[[1., 0, 0]]]) * np.ones((1, 40, 1)), r[None] * 1.25, r[None] * .8, 28); K.add('handle', K.mesh('handle', V, F, w.m))


def field(R, fn, nr=300, na=720, power=.7):
    """a surface y = fn(x, z) over a disc"""
    r = np.linspace(.0003, 1, nr) ** power * R; a = np.arange(na) / na * 2 * math.pi
    X = (r[:, None] * np.cos(a)).ravel(); Z = (r[:, None] * np.sin(a)).ravel(); Y = fn(X, Z)
    i = np.arange(nr - 1)[:, None] * na; j = np.arange(na)[None]; k = (j + 1) % na
    F = np.stack([i + j, i + k, i + na + k, i + na + j], -1).reshape(-1, 4)
    return np.stack([X, Y, Z], 1), F


def P2(X, Z, s, k=0.):
    return np.stack([X / s, 0 * X + k, Z / s], 1)


def strokes(X, Z, seed, n, amp, wid):
    """a spoon has been through this: overlapping curved troughs with a raised lip each side, later ones cut the earlier"""
    rng = np.random.default_rng(seed); h = np.zeros(len(X))
    for q in range(n):
        a0 = rng.uniform(0, 6.283); r0 = rng.uniform(.012, .066); da = rng.uniform(1.2, 2.6) * rng.choice([-1, 1]); w = wid * rng.uniform(.75, 1.3); dr = rng.uniform(-.02, .02)
        r = np.hypot(X, Z); a = (np.arctan2(Z, X) * np.sign(da) - a0) % 6.283; t = a / abs(da)
        d = (r - (r0 + dr * t)) / w; m = smoothstep(0, .12, t) * smoothstep(1.0, .72, t) * smoothstep(2.2, 1.3, np.abs(d))
        prof = -np.exp(-(d * 1.05) ** 4 * 1.0) * 1.0 + .75 * np.exp(-((np.abs(d) - 1.28) / .28) ** 2) + .07 * np.sin(d * 9 + q)
        h = h * (1 - m) + (h * .25 + amp * prof) * m
        e = np.exp(-(((t - 1) * abs(da) * r / (w * .8)) ** 2 + (d / 1.0) ** 2)); h += amp * 1.1 * e        # what the spoon pushed up where it left
    return h


def spread(key, K):
    nut = key == 'nutella'; y0 = LIFT + .0305; R = .0935
    def fn(X, Z):
        r = np.hypot(X, Z); h = strokes(X, Z, 4 if nut else 13, 12, .0040 if nut else .0030, .0125 if nut else .015)
        h += .0012 * fbm(P2(X, Z, .02), 2, 8) + .0030 * smoothstep(.078, .0935, r) * (.6 + .5 * vnoise(np.stack([X / .03, 0 * X, Z / .03], 1), 5))   # rides up the wall unevenly
        if not nut:
            f, _, q = worley(P2(X, Z, .0022), 4); h += .00012 * smoothstep(.5, .1, f) * (q > .6)
        return y0 + h
    V, F = field(R, fn, 420, 1100)
    M = K.Mat(key, Roughness=.2 if nut else .24, IOR=1.45, Coat_Weight=.12, Coat_Roughness=.16)
    M.b.inputs['Base Color'].default_value = (*lin('#47200f'), 1) if nut else (*lin('#a96a2b'), 1)
    M.b.inputs['Subsurface Weight'].default_value = .6 if nut else 1.0; M.b.inputs['Subsurface Scale'].default_value = .0008 if nut else .0022; M.b.inputs['Subsurface Radius'].default_value = (1, .5, .25)
    M.l(M.rng(M.noise(60, 3), .35, .65, .24, .40), 'Roughness'); M.l(M.bump(M.noise(900 if nut else 1400, 3), .00006 if nut else .00016, .35), 'Normal')
    K.add(key, K.mesh(key, V, F[:, ::-1], M.m))


def pistachio(K):
    y0 = LIFT + .031; rng = np.random.default_rng(3)
    def fn(X, Z):
        r = np.hypot(X, Z); P = P2(X, Z, 1.)
        h = .0085 * fbm(P / .034, 3, 3) + .0032 * fbm(P / .009, 3, 5) + .010 * np.clip(1 - (r / .08) ** 2, 0, 1)
        s = np.hypot((X - .030) / 1.0, (Z - .030) / 1.15) / .027                               # where the disher last went in
        h -= .017 * np.sqrt(np.clip(1 - s * s, 0, 1)); h += .0035 * np.exp(-((s - 1.08) / .13) ** 2)
        a = np.abs(vnoise(P / .0042, 9)); h += .0008 * a - .004 * smoothstep(.080, .094, r)
        return y0 + h
    V, F = field(.0932, fn, 380, 1000)
    n = fbm(V / .008, 3, 4); col = mix(mix(lin('#8c9838'), lin('#a9b552'), .5 + .6 * n), lin('#6f7030'), smoothstep(.1, .6, fbm(V / .0035, 2, 6)) * .5)
    k = K.piece_mat('pistachio'); K.add('cream', K.mesh('cream', V, F[:, ::-1], k, attrs(col, .34 + .12 * n)))
    # kataifi: toasted shredded pastry folded through it, thousands of short crisp curls half drowned in the cream
    m, u, p = 1900, 16, 6; a = rng.uniform(0, 6.283, m); r = .087 * np.sqrt(rng.random(m)); th = rng.uniform(0, 6.283, m); L = rng.uniform(.006, .022, m) * .5
    t = np.linspace(-1, 1, u); k1, k2 = rng.normal(0, 60, m), rng.normal(0, 2200, m); s = t[None] * L[:, None]
    hx = th[:, None] + k1[:, None] * s + k2[:, None] * s * s
    dx = np.cos(hx) * L[:, None] * (t[1] - t[0]); dz = np.sin(hx) * L[:, None] * (t[1] - t[0])
    X = r[:, None] * np.cos(a)[:, None] + np.cumsum(dx, 1) - dx.sum(1, keepdims=True) / 2; Z = r[:, None] * np.sin(a)[:, None] + np.cumsum(dz, 1) - dz.sum(1, keepdims=True) / 2
    lift = rng.uniform(-.0008, .0005, (m, 1)) + rng.normal(0, .07, (m, 1)) * s + rng.normal(0, 14, (m, 1)) * s * s + .0004 * np.sin(s * 900 + rng.uniform(0, 6, (m, 1)))
    Y = fn(X.ravel(), Z.ravel()).reshape(X.shape); Y = .5 * Y + .5 * Y.mean(1, keepdims=True) + np.clip(lift, -.001, .0035)
    ok = np.hypot(X, Z).max(1) < .090; C = np.stack([X, Y, Z], -1)[ok]; m = len(C)
    rr = rng.uniform(.34, .62, (m, 1)) * MM * (1 - .35 * t[None] ** 4) * (1 + .1 * rng.normal(size=(m, u)))
    V, F, U, _ = sweep(C, np.broadcast_to(rng.normal(size=(m, 1, 3)), C.shape), rr, rr * .7, p)
    gold = mix(lin('#c98f42'), lin('#96571f'), rng.random(m)); wet = (rng.random(m) < .45)[:, None]; gold = np.where(wet, .22 * gold + .78 * lin('#a0a34a'), gold)
    c = np.repeat(gold, u * p, axis=0); c = mix(c, lin('#7a4517'), smoothstep(.8, 1, np.abs(2 * U - 1)) * .7)
    K.add('kataifi', K.mesh('kataifi', V, F, k, attrs(c, .45)))
    # chopped pistachio
    ps = hd.pieces('nuts'); d = []
    for q in range(230):
        a, r = rng.uniform(0, 6.283), .084 * math.sqrt(rng.random()); p_ = ps[rng.integers(len(ps))]; x, z = r * math.cos(a), r * math.sin(a)
        v = (p_['V'] * rng.uniform(.5, 1.1)) @ rot_matrix(*rng.uniform(0, 6.28, 3)).T + [x, fn(np.array([x]), np.array([z]))[0] + .0006, z]; d.append((v, p_['F'], p_['C']))
    o = np.cumsum([0] + [len(q[0]) for q in d]); C = np.concatenate([q[2] for q in d])
    K.add('nuts', K.mesh('nuts', np.concatenate([q[0] for q in d]), np.concatenate([q[1] + o[i] for i, q in enumerate(d)]), k, attrs(C[:, :3], C[:, 3])))


def cinnamon(K):
    y0 = LIFT + .0295; rng = np.random.default_rng(8); ps = hd.pieces('cinnamon'); at = []
    for _ in range(4000):
        a, r = rng.uniform(0, 6.283), .076 * math.sqrt(rng.random()); q = (r * math.cos(a), r * math.sin(a))
        if all(math.hypot(q[0] - s[0], q[1] - s[1]) > .0265 for s in at):
            at.append(q)
        if len(at) == 24:
            break
    k = K.piece_mat('cinnamon'); rad = .0125
    for i, (x, z) in enumerate(at):
        p = ps[i % len(ps)]; R = rot_matrix(rng.normal(0, .16), rng.uniform(0, 6.28), rng.normal(0, .16)); V = p['V'] * 1.12 @ R.T + [x, y0 + .0022 + rng.uniform(-.001, .0018), z]
        K.add('roll', K.mesh('roll', V, p['F'], k, attrs(p['C'][:, :3], p['C'][:, 3])))
    A = np.array(at)
    def fn(X, Z):
        D = np.min(np.hypot(X[:, None] - A[None, :, 0], Z[:, None] - A[None, :, 1]), 1); r = np.hypot(X, Z)
        return y0 + .0026 * np.exp(-np.maximum(D - rad, 0) / .0022) + .0011 * fbm(P2(X, Z, .013), 2, 4) + .002 * smoothstep(.080, .0932, r)
    V, F = field(.0932, fn, 360, 900)
    M = K.Mat('icing', Base_Color=(*lin('#f3e9d6'), 1), Roughness=.22, Coat_Weight=.4, Coat_Roughness=.1); M.b.inputs['Subsurface Weight'].default_value = 1; M.b.inputs['Subsurface Scale'].default_value = .0025; M.b.inputs['Subsurface Radius'].default_value = (1, .9, .75)
    n = fbm(V / .012, 3, 7); D = np.min(np.hypot(V[:, None, 0] - A[None, :, 0], V[:, None, 2] - A[None, :, 1]), 1)
    col = mix(lin('#f3e9d6'), lin('#cf9a5c'), np.clip(smoothstep(.0055, 0, D - rad) * (.35 + .5 * n), 0, .55))      # cinnamon sugar bleeding into it
    t = M.n('Attribute', p_attribute_name='col'); M.l(t.outputs['Color'], 'Base Color')
    K.add('icing', K.mesh('icing', V, F[:, ::-1], M.m, attrs(col, .2)))


def raspberry(K):
    def rr(hx, hz, r, n=14):
        P = []
        for sx, sz, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
            for a in np.radians(np.linspace(a0, a0 + 90, n)):
                P.append((sx * (hx - r) + r * math.cos(a), sz * (hz - r) + r * math.sin(a)))
        return np.array(P)
    def loft(rings, name, mat):
        m = len(rings[0][0]); V = np.concatenate([np.stack([q[:, 0], np.full(m, y), q[:, 1]], 1) for q, y in rings]); F = []
        for i in range(len(rings) - 1):
            j = np.arange(m); k = (j + 1) % m; F.append(np.stack([i * m + j, i * m + k, (i + 1) * m + k, (i + 1) * m + j], 1))
        K.add(name, K.mesh(name, V, np.concatenate(F), mat))
    w = K.Mat('board', Roughness=.45); n = w.n('TexNoise', Scale=45, Detail=6); co = w.n('TexCoord'); mp = w.n('Mapping'); mp.inputs['Scale'].default_value = (.3, 5, 3); w.l(co.outputs['Object'], mp.inputs['Vector']); w.l(mp.outputs[0], n.inputs['Vector'])
    rp = w.n('ValToRGB'); e = rp.color_ramp.elements; e[0].position, e[1].position = .35, .68; e[0].color = K.lin('#7d4d26'); e[1].color = K.lin('#b57f49'); w.l(n.outputs[0], rp.inputs[0]); w.l(rp.outputs[0], 'Base Color')
    loft([(rr(.0001, .0001, .00005), 0.), (rr(.110, .080, .006), 0.), (rr(.111, .081, .006), .001), (rr(.111, .081, .006), .011), (rr(.110, .080, .006), .012), (rr(.0001, .0001, .00005), .012)], 'board', w.m)
    g = K.ceramic(); a = np.linspace(0, math.pi, 9)
    out = [(rr(.0001, .0001, .00005), .012), (rr(.095, .065, .016), .012), (rr(.097, .067, .018), .0135)] + [(rr(.097 + .003 * t, .067 + .003 * t, .018), .0135 + .030 * t) for t in np.linspace(.1, 1, 6)]
    out += [(rr(.0978 + .0022 * math.cos(q), .0678 + .0022 * math.cos(q), .0165), .0436 + .0022 * math.sin(q)) for q in a[1:]] + [(rr(.0950 - .002 * t, .0650 - .002 * t, .0145), .043 - .026 * t) for t in np.linspace(.1, 1, 6)] + [(rr(.0001, .0001, .00005), .017)]
    loft(out, 'dish', g)
    nx, nz = 620, 420; X, Z = np.meshgrid(np.linspace(-.0940, .0940, nx), np.linspace(-.0640, .0640, nz)); X, Z = X.ravel(), Z.ravel(); P = P2(X, Z, 1.)
    ed = np.minimum(.0940 - np.abs(X), .0640 - np.abs(Z)); f, _, h = worley(P / .0055, 3); f2, _, h2 = worley(P / .0030, 9)
    pulp = smoothstep(.42, .05, f) * (h > .42); seed = smoothstep(.30, .18, f2) * (h2 > .80)
    Y = .0385 + .0008 * fbm(P / .02, 3, 2) + .0011 * pulp + .00055 * seed + .0016 * np.exp(-np.maximum(ed, 0) / .0016)
    i = (np.arange(nz - 1)[:, None] * nx + np.arange(nx - 1)[None]).ravel(); F = np.stack([i, i + 1, i + nx + 1, i + nx], 1)
    M = K.Mat('sauce', Roughness=.13, IOR=1.38); M.b.inputs['Subsurface Weight'].default_value = 1; M.b.inputs['Subsurface Scale'].default_value = .003; M.b.inputs['Subsurface Radius'].default_value = (1, .12, .12)
    t = M.n('Attribute', p_attribute_name='col'); M.l(t.outputs['Color'], 'Base Color')
    col = mix(mix(lin('#a80818'), lin('#c8142a'), .5 + .7 * fbm(P / .012, 3, 5)), lin('#d8324a'), pulp * .45); col = mix(col, lin('#c98a4a'), seed * .75)
    K.add('sauce', K.mesh('sauce', np.stack([X, Y, Z], 1), F, M.m, attrs(col, .1)))


def build(key, K):
    s = SPECS[key]; kind = s['bowl']
    if kind == 'tray':
        return raspberry(K)
    if kind == 'skillet':
        pan(K)
        return pistachio(K) if key == 'pistachio' else cinnamon(K) if key == 'cinnamon' else spread(key, K)
    V, F = vessel.bowl(kind)
    K.add('bowl', K.mesh('bowl', V, F, K.ceramic()))
    soft(key, K) if s.get('soft') else K.heap(key)
