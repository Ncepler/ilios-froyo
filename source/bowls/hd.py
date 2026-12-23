"""The topping pieces at still quality: the same modelling kit as the live pieces (source/toppings) without their triangle
budget, plus the pieces that are modelled only for the path-traced bowls (hero.py). Cached as npz.

    pieces(key) -> [dict(V, F, N, col, rough, ao, sss, spec, cls, r)]      metres, Y up, centred
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'toppings'), HERE]
CACHE = os.environ.get('BOWL_CACHE', '/tmp/ilios-bowls')
FINE = 0.5


# (edge softness, lumpiness), mm: a knife leaves an edge, but a pile of cut fruit has none that are sharp
SOFT = dict(strawberry=(.32, .35), mango=(1.0, .45), pineapple=(.55, .35), honeydew=(.5, .3), kiwi=(.7, .35), dates=(.55, .5), figs=(.35, .3),
            brownies=(.55, .5), rainbow=(.38, .28), chunks=(.2, .06), grapes=(.3, .15), blueberries=(.2, .1), biscoffbits=(.16, .08), oreo=(.12, .1))


def soft_piece(name, f, lo, hi, vox, paint, cls='matte', flat=False):
    """mesh the solid from a slightly blurred field (rounds every edge by about the softness), then paint it"""
    import lib
    from scipy import ndimage
    from skimage import measure
    so, lump = SOFT.get(name.rsplit('_', 1)[0], (.12, .05))
    seed = sum(map(ord, name))
    lo, hi = np.asarray(lo, float) - 3 * vox, np.asarray(hi, float) + 3 * vox
    n = np.ceil((hi - lo) / vox).astype(int) + 1
    G = np.stack(np.meshgrid(*[lo[a] + np.arange(n[a]) * vox for a in range(3)], indexing='ij'), -1).reshape(-1, 3)
    vol = f(G) + lump * lib.MM * lib.fbm(G / (4.2 * lib.MM), 3, seed)
    vol = np.clip(vol.reshape(tuple(n)), -4 * lib.MM, 4 * lib.MM)
    vol = ndimage.gaussian_filter(vol, so * lib.MM / vox)
    lab, k = ndimage.label(vol < 0)
    if k > 1:                                          # crumbs that came off
        keep = 1 + int(np.argmax(ndimage.sum(vol < 0, lab, np.arange(1, k + 1))))
        vol = np.where((vol < 0) & (lab != keep), 1e-6, vol)
    V, F, _, _ = measure.marching_cubes(vol, 0.0, spacing=(vox,) * 3)
    V = V + lo; F = F.astype(np.int64)
    N = lib.vertex_normals(V, F)
    if np.einsum('ij,ij->i', N[::7], lib.grad(f, V[::7], vox)).mean() < 0:
        F = F[:, ::-1].copy(); N = -N
    rgb, rough, sss, spec = paint(V, N, f)
    one = np.ones(len(V))
    Vc = V - (V.min(0) + V.max(0)) / 2
    return dict(name=name, V=Vc.astype(np.float32), N=N.astype(np.float32), F=F.astype(np.uint32),
                COLOR_0=np.c_[rgb, rough * one].astype(np.float32), _DATA=np.stack([one, sss * one, spec * one], 1).astype(np.float32),
                extras=dict(cls=cls, flat=flat, r=float(np.linalg.norm(Vc, axis=1).max())))


def _patch():
    """drop the budgets: finer cells, no coarsening to fit a triangle count"""
    import baked
    import baked2
    import candy
    import fruit
    import lib
    if getattr(lib, '_hd', False):
        return fruit, candy, baked, baked2
    lib._hd = True
    piece = lambda name, f, lo, hi, voxel, paint, **kw: soft_piece(name, f, lo, hi, voxel * FINE, paint, **{k: v for k, v in kw.items() if k in ('cls', 'flat')})
    for m in (fruit, candy, baked, baked2):
        if hasattr(m, 'piece'):
            m.piece = piece
    fruit._mk = lambda name, f, lo, hi, voxel, paint, budget=0, **kw: piece(name, f, lo, hi, voxel, paint, **kw)
    baked._bake = lambda name, f, lo, hi, vox, paint, **kw: piece(name, f, lo, hi, float(np.min(vox)), paint, **kw)
    candy.fit_voxel = lambda f, lo, hi, v0, max_tris, grow=1.04, pad=2: v0 * FINE
    return fruit, candy, baked, baked2


def build(key):
    mods = _patch()
    try:
        import hero
        if key in hero.PIECES:
            fn, n = hero.PIECES[key]
            return [fn(i) for i in range(n)]
    except ImportError:
        pass
    for m in mods:
        if key in m.PIECES:
            s = m.PIECES[key]
            return [s['fn'](i) for i in range(s['n'])]
    raise KeyError(key)


def pieces(key, redo=False):
    os.makedirs(CACHE, exist_ok=True)
    f = os.path.join(CACHE, f'pieces-{key}.npz')
    if redo or not os.path.exists(f):
        d = {}
        ps = build(key)
        for i, p in enumerate(ps):
            d[f'V{i}'], d[f'F{i}'], d[f'C{i}'], d[f'D{i}'], d[f'N{i}'] = p['V'], p['F'], p['COLOR_0'], p['_DATA'], p['N']
        np.savez(f, n=len(ps), cls=ps[0]['extras']['cls'], **d)
    d = np.load(f)
    return [dict(V=d[f'V{i}'], F=d[f'F{i}'].astype(np.int32), C=d[f'C{i}'], D=d[f'D{i}'], N=d[f'N{i}'], cls=str(d['cls'])) for i in range(int(d['n']))]


if __name__ == '__main__':
    import time
    for k in sys.argv[1:]:
        t = time.time()
        ps = pieces(k, True)
        print(k, len(ps), 'variants', [len(p['F']) for p in ps], f'{time.time() - t:.0f}s', flush=True)
