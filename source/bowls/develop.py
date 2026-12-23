"""Turn the path-traced frames into what the page loads: site/assets/bowls/<key>_<n>.webp (colour, sRGB of radiance / SCALE, with
alpha), <key>.bin (depth grids, uint16) and bowls.json (the lens and the views).

    python develop.py <exr dir> <out dir>
"""
import glob
import json
import os
import re
import sys

import numpy as np
import OpenEXR
from PIL import Image
from scipy import ndimage

SCALE, GW, GH, NEAR, FAR = 1.7, 144, 90, 0.60, 1.15
LIFT = {'coconut': (1.42, 1.45, 1.50)}          # printed lighter: fresh coconut is white, its own small shadows greyed it (food only, by height)
src, out = sys.argv[1:3]
os.makedirs(out, exist_ok=True)


def read(f):
    with OpenEXR.File(f) as e:
        c = e.parts[0].channels if len(e.parts) == 1 else {k: v for p in e.parts for k, v in p.channels.items()}
        rgba = next(v.pixels for k, v in c.items() if 'Combined' in k and v.pixels.ndim == 3)
        z = next(v.pixels for k, v in c.items() if 'Depth' in k or k.endswith('.Z') or 'Z' == k)
    return np.asarray(rgba, float), np.asarray(z if z.ndim == 2 else z[..., 0], float)


views = {}
for f in sorted(glob.glob(os.path.join(src, '*.exr'))):
    k, az = re.match(r'(\w+)_([+-]\d+)\.exr', os.path.basename(f)).groups(); views.setdefault(k, []).append((int(az), f))
man = {}
mp = os.path.join(out, 'bowls.json')
if os.path.exists(mp):
    man = json.load(open(mp))['bowls']
for k, vs in views.items():
    vs.sort(); grids = []
    for i, (az, f) in enumerate(vs):
        c, z = read(f); a = np.clip(c[..., 3:], 0, 1); rgb = c[..., :3] / np.maximum(a, 1e-3)
        solid = a[..., 0] > .6
        if k in LIFT:                                           # the shreds are the finely textured part of the frame; the glazed bowl is smooth
            g = rgb.mean(2); g = np.where(solid, g, 0); tex = ndimage.gaussian_filter(np.abs(g - ndimage.gaussian_filter(g, 1.5)), 5) / (ndimage.gaussian_filter(g, 5) + 1e-3)
            yy, xx = np.mgrid[:g.shape[0], :g.shape[1]]
            m = np.clip((tex - .035) / .03, 0, 1) * (yy < g.shape[0] * .50); rgb = rgb * (1 + m[..., None] * (np.array(LIFT[k]) - 1))
        ij = ndimage.distance_transform_edt(~solid, return_distances=False, return_indices=True)          # bleed colour and depth outward past the edge
        rgb = np.where(solid[..., None], rgb, rgb[ij[0], ij[1]]); z = z[ij[0], ij[1]]
        v = np.clip(rgb / SCALE, 0, 1); v = np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055)
        im = np.concatenate([v, a], 2); Image.fromarray((im * 255 + .5).astype(np.uint8), 'RGBA').save(os.path.join(out, f'{k}_{i}.webp'), quality=84, method=6, alpha_quality=90)
        H, W = z.shape; y = (np.arange(GH) / (GH - 1) * (H - 1)); x = (np.arange(GW) / (GW - 1) * (W - 1))
        zz = ndimage.median_filter(z, 5)
        g = zz[np.round(y).astype(int)[:, None], np.round(x).astype(int)[None]]
        grids.append(np.clip((g - NEAR) / (FAR - NEAR) * 65535, 0, 65535).astype('<u2'))
    np.stack(grids).tofile(os.path.join(out, f'{k}.bin'))
    side = read(vs[0][1])[0].shape
    man[k] = dict(az=[v[0] for v in vs], el=json.load(open(os.path.join(src, k + '.json')))['el'], top=json.load(open(os.path.join(src, k + '.json')))['top'])
    print(k, [os.path.getsize(os.path.join(out, f'{k}_{i}.webp')) // 1024 for i in range(len(vs))], 'KB', flush=True)
json.dump(dict(fov=17.0, dist=.85, aim=[0, .05, 0], aspect=800 / 500, scale=SCALE, grid=[GW, GH], near=NEAR, far=FAR, bowls=man), open(mp, 'w'), separators=(',', ':'))
