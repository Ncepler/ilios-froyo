"""What the bar loads for the visitor's cup: site/assets/cup/{froyo,cup}.bin (the settled swirl and the paper bowl as light meshes, in the
cup's own frame), one picture per flavour and one of the bowl (webp), and cup.json (the lens).   python pack.py swirl.npz <exr dir> <out dir>"""
import glob
import json
import os
import sys

import meshoptimizer as mo
import numpy as np
import OpenEXR
from PIL import Image
from scipy import ndimage

SCALE = 2.0
swirl, src, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
lens = json.load(open(os.path.join(src, 'lens.json'))); man = dict(**lens, scale=SCALE, mesh={}, pictures=[])


def write(name, V, F):
    F = np.ascontiguousarray(F, np.uint32).reshape(-1); lo, hi = V.min(0), V.max(0)
    q = np.round((V - lo) / (hi - lo) * 65535).astype('<u2')
    with open(os.path.join(out, name + '.bin'), 'wb') as f:
        f.write(q.tobytes() + b'\0' * (-q.nbytes % 4) + F.astype('<u4').tobytes())
    man['mesh'][name] = dict(verts=len(V), index=int(F.size), lo=[round(float(x), 6) for x in lo], hi=[round(float(x), 6) for x in hi]); print(name, len(V), F.size // 3)


d = np.load(swirl); V, F = np.ascontiguousarray(d['v'] / 1000, np.float32), np.ascontiguousarray(d['f'], np.uint32).reshape(-1)
keep = V[F.reshape(-1, 3)][:, :, 1].min(1) > .030; F = np.ascontiguousarray(F.reshape(-1, 3)[keep]).reshape(-1)                       # what is under the fill is never seen
o = np.zeros_like(F); n = mo.simplify(o, F, V, F.size, len(V), 12, 46000 * 3, .02, 0); u, i = np.unique(o[:n], return_inverse=True)
write('froyo', V[u], i)
c = np.load(os.path.join(src, 'cupmesh.npz')); F = c['F']; t = c['V'][F].astype(float)
write('cup', c['V'], F if np.einsum('ij,ij->i', t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() > 0 else F[:, ::-1])                       # faces outward

for f in sorted(glob.glob(os.path.join(src, '*.exr'))):
    k = os.path.basename(f)[:-4]
    with OpenEXR.File(f) as e:
        px = np.asarray(next(v.pixels for p in e.parts for q, v in p.channels.items() if 'Combined' in q and v.pixels.ndim == 3), float)
    a = np.clip(px[..., 3], 0, 1); rgb = px[..., :3] / np.maximum(a, 1e-3)[..., None]; ok = a > .97
    ij = ndimage.distance_transform_edt(~ok, return_distances=False, return_indices=True); rgb = rgb[ij[0], ij[1]]                          # colour runs on past the edge
    v = np.clip(rgb / SCALE, 0, 1); v = np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055)
    Image.fromarray((v * 255 + .5).astype(np.uint8)).save(os.path.join(out, k + '.webp'), quality=88, method=6); man['pictures'].append(k)
    print(k, os.path.getsize(os.path.join(out, k + '.webp')) // 1024, 'KB', 'peak', round(float(np.percentile(rgb[ok], 99.9)), 2))
json.dump(man, open(os.path.join(out, 'cup.json'), 'w'), separators=(',', ':'))
