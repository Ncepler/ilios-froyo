"""The baked light as one picture for the page: a band of 64 rows per moment, a column per node of the rope.   python pack.py <dir> <site/assets/pour>"""
import json
import sys

import numpy as np
from PIL import Image

D, out = sys.argv[1:3]; J = json.load(open(f'{D}/stages.json')); n, R = J['count'], J['ring']; TOP = 2.6
A = np.zeros((len(J['st']) * R, n, 3), np.float32)
for k in range(len(J['st'])):
    L = np.load(f'{D}/light{k}.npy')[:J['st'][k]['out']].transpose(1, 0, 2); A[k * R:(k + 1) * R, :L.shape[1]] = L
    # what has not left the spout yet: as light as the rope now hanging in the air (not as it will be once it lies on a coil, one side in the dark)
    m = L.shape[1]; air = np.median(L[:, -14:-6] if m > 24 else L[:, :max(2, m // 2)], axis=1); air = np.maximum(air, .45 * air.max(0))[:, None]; A[k * R:(k + 1) * R, m:] = air
    if m < n:      # (and the spout's own shadow on the last of it would travel down with the rope: faded out)
        w = np.clip((np.arange(m) - (m - 13)) / 8, 0, 1)[None, :, None]; w = w * w * (3 - 2 * w); A[k * R:(k + 1) * R, :m] = L * (1 - w) + air * w
Image.fromarray((np.sqrt(np.clip(A / TOP, 0, 1)) * 255 + .5).astype(np.uint8)).save(f'{out}/light.webp', quality=90, method=6)
json.dump(dict(top=TOP, ring=R, count=n, t=[round(s['t'], 4) for s in J['st']]), open(f'{out}/light.json', 'w'), separators=(',', ':'))
import os; print(A.shape, os.path.getsize(f'{out}/light.webp') // 1024, 'KB; clipped', (A > TOP).mean())
