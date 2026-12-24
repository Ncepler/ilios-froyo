"""The cup that turns when you change flavor on /2/: site/2/img/cups/spin.bin + spin.json.

    python3 source/site2/spin.py SWIRL.npz        (the settled swirl from source/still/swirl.py; needs embreex, scipy)

The flavour pictures only show the front of the cup. This packs the same two meshes with what is needed to draw the rest of the way
round: a normal, how open to the light each point is, which half of a twist it is, and whether the picture saw it. The light itself is
fitted to the pictures (9 spherical harmonics), so the back is lit like the front. Triangles no turn of the cup ever shows are dropped.
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import sparse
from scipy.spatial import cKDTree
from embreex import rtcore_scene as rs
from embreex.mesh_construction import TriangleMesh

here = os.path.dirname(os.path.abspath(__file__)); A = os.path.join(here, '../../site/assets/cup'); OUT = os.path.join(here, '../../site/2/img/cups')
m = json.load(open(A + '/cup.json')); rng = np.random.default_rng(1)


def load(name):
    d = m['mesh'][name]; b = open(f'{A}/{name}.bin', 'rb').read(); n = d['verts'] * 6; lo, hi = np.array(d['lo']), np.array(d['hi'])
    return lo + np.frombuffer(b, '<u2', d['verts'] * 3).reshape(-1, 3) / 65535 * (hi - lo), np.frombuffer(b, '<u4', d['index'], n + (4 - n % 4) % 4).reshape(-1, 3).astype(np.int64)


unit = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
roty = lambda V, t: np.stack([V[..., 0] * np.cos(t) + V[..., 2] * np.sin(t), V[..., 1], -V[..., 0] * np.sin(t) + V[..., 2] * np.cos(t)], -1)
Vf, Ff = load('froyo'); Vc, Fc = load('cup'); nf = len(Vf); V, F = np.r_[Vf, Vc], np.r_[Ff, Fc + nf]
fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N = np.zeros_like(V)
for k in range(3): np.add.at(N, F[:, k], fn)
N[nf:] = N[nf:][(lambda t: (t.query(Vc)[1]))(cKDTree(Vc))]; N = unit(N)
scene = rs.EmbreeScene(); TriangleMesh(scene, V[F].astype(np.float32))
clear = lambda o, d: scene.run(o.astype(np.float32), d.astype(np.float32), query='OCCLUDED') == -1

eye = roty(np.array(m['eye']), -m['turn'])                                               # in the cup's own frame
E = 2.5e-4; O = V + N * E
def sees(t):
    e = roty(eye, -t) if t else eye; d = e - V; return clear(O, unit(d)) & ((unit(d) * N).sum(1) > 0)
seen = sees(0); ever = np.zeros(len(V), bool)
for t in np.linspace(0, 2 * np.pi, 72, endpoint=False): ever |= sees(t)
ao = np.zeros(len(V)); R = 160
for _ in range(R): ao += clear(O, unit(N + unit(rng.normal(size=V.shape)) * .999))
ao /= R

e = np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]; W = sparse.coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(V),) * 2).tocsr(); W.data[:] = 1
deg = np.maximum(np.asarray(W.sum(1)).ravel(), 1); soft = lambda x, n: x if n == 0 else soft((x + W @ x) / (1 + deg), n - 1)
see = np.clip((soft(seen.astype(float), 3) - .45) / .5, 0, 1); see *= seen; see = soft(see, 1); ao = soft(ao, 1)
face = (unit(eye - V) * N).sum(1); see *= np.clip((face - .04) / .2, 0, 1)
d = np.load(sys.argv[1]); side = np.full(len(V), 0.); side[:nf] = d['side'][cKDTree(d['v'] / 1000).query(Vf)[1]]; print('side', side[:nf].min(), side[:nf].max())

# where each point is in the pictures
P = roty(V, m['turn']) - np.array(m['eye']); z = unit(np.array(m['aim']) - np.array(m['eye'])); x = unit(np.cross(z, [0, 1, 0])); y = np.cross(x, z); f = 1 / np.tan(np.radians(m['fov'] / 2))
w = P @ z; uv = np.stack([P @ x / w * f, P @ y / w * f], 1) * [.5, -.5] + .5
def photo(k):
    a = np.asarray(Image.open(f'{A}/{k}.webp').convert('RGB')) / 255.; a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4) * m['scale']
    q = np.clip((uv * a.shape[0]).astype(int), 0, a.shape[0] - 1); return a[q[:, 1], q[:, 0]]
def sh(n): x, y, z = n.T; return np.stack([np.ones_like(x), x, y, z, x * y, y * z, 3 * y * y - 1, x * z, x * x - z * z], 1)
Nw = roty(N, m['turn']); lum = np.array([.2126, .7152, .0722]); fit = {}; tint = {}; fr = np.arange(len(V)) < nf
for name, sel, k in (('froyo', fr, 'vanilla'), ('cup', ~fr, 'cup')):
    p = photo(k); L = p @ lum; ok = sel & (see > .9)
    if name == 'cup': ok &= p.min(1) > .55 * p.max(1)                                    # not the printed sun
    B = np.c_[sh(Nw) * ao[:, None], np.ones(len(V))]; q = B[ok]; c = np.linalg.solve(q.T @ q + np.eye(10) * ok.sum() * 2e-3, q.T @ L[ok])
    print(name, ok.sum(), 'light fit error', round(float(np.abs(q @ c - L[ok]).mean() / L[ok].mean()), 3)); fit[name] = [round(float(v), 4) for v in c]
    if name == 'cup': tint['cup'] = (p[ok].mean(0) / L[ok].mean()).round(4).tolist()
    else:
        for j in ('vanilla', 'coffee', 'raspberry', 'tart'): tint[j] = (photo(j)[ok].mean(0) / L[ok].mean()).round(4).tolist()

keep = ever | (W @ ever > 0); F2 = F[keep[F].any(1) & ever[F].any(1)]; isf = F2[:, 0] < nf; F2 = np.r_[F2[isf], F2[~isf]]; u, i = np.unique(F2, return_inverse=True); i = i.reshape(-1)
assert len(u) < 65536
lo, hi = V[u].min(0), V[u].max(0); r = np.zeros(len(u), [('p', '<u2', 3), ('see', 'u1'), ('ao', 'u1'), ('n', 'i1', 3), ('side', 'i1')])
r['p'] = np.round((V[u] - lo) / (hi - lo) * 65535); r['see'] = np.round(see[u] * 255); r['ao'] = np.round(ao[u] * 255); r['n'] = np.round(N[u] * 127); r['side'] = np.clip(np.round(side[u] * 127), -127, 127)
buf = r.tobytes(); assert r.itemsize == 12
open(OUT + '/spin.bin', 'wb').write(buf + i.astype('<u2').tobytes())
json.dump(dict(eye=m['eye'], aim=m['aim'], fov=m['fov'], turn=m['turn'], scale=m['scale'], verts=len(u), froyo=int(isf.sum() * 3), index=len(i), lo=lo.round(6).tolist(), hi=hi.round(6).tolist(), light=fit, tint=tint), open(OUT + '/spin.json', 'w'), separators=(',', ':'))
print(len(F), '->', len(F2), 'triangles', len(u), 'points', os.path.getsize(OUT + '/spin.bin') // 1024, 'KB'); print(tint)
