"""The gold sun printed on the shop's cups, drawn after photos of them: a ring of thin straight rays, long over short, round an
engraved face, with ILIOS FROYO small underneath.   python emblem.py out_prefix   ->  <p>.png (colour + coverage), <p>-h.png (relief)"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt, gaussian_filter

N, K = 1024, 3
M = N * K
y, x = np.mgrid[0:M, 0:M] / K
cx, cy = 512, 430
dx, dy = x - cx, y - cy
r, a = np.hypot(dx, dy), np.arctan2(dx, -dy)
S = 1.0


def rays(n, off, r0, r1, half):
    """n straight spikes from r0 to r1, half-width `half` (radians) at the root, with a ridge down the middle"""
    u = (a + off) / (2 * np.pi / n); u = (u - np.round(u)) * (2 * np.pi / n)
    t = np.clip((r - r0) / (r1 - r0), 0, 1)
    w = half * r0 / np.maximum(r, 1) * (1 - t) ** .85
    inside = (np.abs(u) < w) & (r >= r0 - 4) & (r < r1)
    return inside, np.clip(1 - np.abs(u) / np.maximum(w, 1e-6), 0, 1) * inside


back, hb = rays(32, np.pi / 32, 205, 318, .060)
front, hf = rays(32, 0, 205, 372, .062)
gap = np.zeros_like(front)
disc = r < 214
h = np.zeros((M, M)); h = np.where(back, .25 + .3 * hb, h); h = np.where(front, .5 + .4 * hf, h)
edge = distance_transform_edt(~front) / K                      # a hair of white paper between a long ray and the short one behind it
ink = (back & (edge > 3.2)) | front
ring = (r > 200) & (r < 214)
ink = np.where(disc, True, ink) & ~((r > 214) & (r < 218))
ink &= ~((r > 193) & (r < 199))
# ---------------------------------------------------------------- the face: a relief, lit by the engraver's lines
g = lambda px, py, sx, sy, t=0: np.exp(-((((dx - px) * np.cos(t) + (dy - py) * np.sin(t)) / sx) ** 2 + ((-(dx - px) * np.sin(t) + (dy - py) * np.cos(t)) / sy) ** 2))
F = .75 * np.sqrt(np.clip(1 - (r / 200) ** 2, 0, 1))
F += .30 * g(0, 18, 17, 62) + .20 * g(0, 62, 31, 17) - .14 * g(-13, 74, 7, 5) - .14 * g(13, 74, 7, 5)       # nose
for s in (-1, 1):
    F += .20 * g(s * 62, -48, 50, 11, s * .16) - .26 * g(s * 60, -20, 42, 21) + .20 * g(s * 60, -15, 27, 13) - .20 * g(s * 60, -15, 31, 2.4) - .05 * g(s * 60, 2, 34, 3)   # brow, socket, lid
    F += .18 * g(s * 92, 52, 38, 34) - .10 * g(s * 48, 82, 8, 34, -s * .5)                                   # cheek, smile line
F += .20 * g(0, 107, 33, 7) + .20 * g(0, 124, 27, 9) - .26 * g(0, 115, 40, 2.6) - .10 * g(0, 91, 6, 10) + .16 * g(0, 160, 36, 20) - .10 * g(0, 140, 30, 5)
hd = np.where(r < 197, F, 0) + ring * .85
h = np.where(disc, hd, h)
gy, gx = np.gradient(gaussian_filter(F, 1.6 * K) * 95 * K / 1.0)
shade = (-gx * .55 - gy * .75) / np.sqrt(1 + gx ** 2 + gy ** 2)
lines = .5 + .5 * np.sin(dy * 2 * np.pi / 6.2 + 1.6 * F * 3)                                                 # fine engraving, heavier where the face turns away
tone = np.clip(.60 + .62 * shade, 0, 1); tone = np.where(lines > tone * 1.5 + .12, tone * .62, tone)
tone = np.where(r < 197, tone, .62 + .3 * (h - .5)); tone = np.where(front | back, np.where(disc, tone, .42 + .42 * np.where(front, hf, hb * .6)), tone)
cov = ink.astype(float)
# ---------------------------------------------------------------- lettering
im = Image.new('L', (M, M), 0); d = ImageDraw.Draw(im)
font = next((p for p in ('/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf') if os.path.exists(p)), None)
for word, sz, yy, sp in (('ILIOS', 62, 862, 24), ('FROYO', 40, 938, 19)):
    f = ImageFont.truetype(font, sz * K) if font else ImageFont.load_default(sz * K)
    w = [d.textlength(c, font=f) for c in word]; X = cx * K - (sum(w) + sp * K * (len(word) - 1)) / 2
    for c, q in zip(word, w):
        d.text((X, yy * K), c, font=f, fill=255, anchor='lm'); X += q + sp * K
t = np.asarray(im) / 255.; cov = np.maximum(cov, t); tone = np.where(t > 0, .62, tone); h = np.maximum(h, t * .5)
c0, c1, c2 = (np.array([int(q[i:i + 2], 16) for i in (1, 3, 5)], float) for q in ('#5f3f14', '#a57734', '#d9b069'))
T = tone[..., None]; col = np.where(T < .5, c0 + (c1 - c0) * T * 2, c1 + (c2 - c1) * (T * 2 - 1))
down = lambda q: q.reshape(N, K, N, K, -1).mean((1, 3))
wsum = down(cov[..., None]); rgb = down(col * cov[..., None]) / np.maximum(wsum, 1e-4); rgb = np.where(wsum > .001, rgb, c1)
Image.fromarray(np.concatenate([rgb, wsum * 255], 2).round().astype(np.uint8), 'RGBA').save(sys.argv[1] + '.png')
Image.fromarray((np.clip(down((gaussian_filter(h, K) * cov)[..., None])[..., 0], 0, 1) * 255).astype(np.uint8)).save(sys.argv[1] + '-h.png')
