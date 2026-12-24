"""The mosaic in the story section of /2/: the shop's own sun, laid in tile on a fan-pattern floor.

    python source/site2/mosaic.py logo-screenshot.png     (needs numpy, scipy, pillow)

The picture given is a screenshot of the shop's Instagram profile photo (1170x2532). It is only read for the sun's outline and the
colour under each tile, and is not in the repo. With a real logo file, change SUN (centre and radius of the sun in the picture).
"""
import sys, numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as nd
from scipy.spatial import cKDTree

W, H, R = 1800, 1500, 610                    # size of the picture, radius of the sun in it
SUN = (583.0, 991.0, 256.0)
rng = np.random.default_rng(7)
src = Image.open(sys.argv[1]).convert('RGB')
k = R / SUN[2]
logo = src.transform((W, H), Image.AFFINE, (1 / k, 0, SUN[0] - W / 2 / k, 0, 1 / k, SUN[1] - H / 2 / k), Image.BICUBIC)
L = np.asarray(logo.filter(ImageFilter.GaussianBlur(1)).filter(ImageFilter.UnsharpMask(9, 130, 0))).astype(float)      # sharpened, so the eyes read as open
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); dx, dy = xx - W / 2, yy - H / 2; rad = np.hypot(dx, dy)
sun = (L[..., 0] - L[..., 2] > 42) & (rad < R * 1.03)
sun = nd.binary_fill_holes(nd.binary_opening(sun, iterations=2)); lab, n = nd.label(sun); sun = lab == lab[H // 2, W // 2]
face = rad < R * .455

def rows(cx, cy, r0, r1, t, a0=0, a1=2 * np.pi):   # tiles in rows round a centre
    out = []
    for i, r in enumerate(np.arange(r0, r1, t)):
        m = max(1, round((a1 - a0) * max(r, 1) / t)); a = a0 + (np.arange(m) + .5 + rng.uniform(-.25, .25)) * (a1 - a0) / m
        out.append(np.c_[cx + r * np.cos(a), cy + r * np.sin(a)])
    p = np.concatenate(out); return p + rng.normal(0, t * .07, p.shape)

seeds, region = [], np.zeros((H, W), int)
def add(mask, pts):                                # one patch of tiles, cut to its own outline
    region[mask] = len(seeds); seeds.append(pts)
# the floor: fans laid like fish scales, each over the one above it
A, T = 208, 25
for j in range(-1, int(H / A) + 3):
    for i in range(-1, int(W / A / 2) + 2):
        cx, cy = i * 2 * A + (j % 2) * A, j * A; m = np.hypot(xx - cx, yy - cy) < A * 1.02
        if m.any(): add(m, rows(cx, cy, 9, A * 1.02, T))
halo = nd.distance_transform_edt(~sun)
ring = (halo < 24) & ~sun                          # one row of tiles following the sun's outline, as mosaic layers do
edge = np.argwhere(np.abs(halo - 12) < .6)[:, ::-1]; edge = edge[rng.permutation(len(edge))]; keep = []
tree_pts = np.empty((0, 2)); grid = {}
for p in edge:
    c = (p // 21).astype(int)
    if all(np.hypot(*(q - p)) > 21 for a in (-1, 0, 1) for b in (-1, 0, 1) for q in grid.get((c[0] + a, c[1] + b), [])): grid.setdefault(tuple(c), []).append(p); keep.append(p)
add(ring, np.array(keep, float))
add(sun & ~face, rows(W / 2, H / 2, R * .46, R * 1.05, 17))
add(face, rows(W / 2, H / 2, 4, R * .455, 8.2))

tile = np.zeros((H, W), int); gap = np.zeros((H, W)); base = 0; centres = []
for r, s in enumerate(seeds):
    m = region == r
    if not m.any(): continue
    q = np.c_[xx[m], yy[m]]; d, ix = cKDTree(s).query(q, k=2)
    sep = np.hypot(*(s[ix[:, 0]] - s[ix[:, 1]]).T); g = (d[:, 1] ** 2 - d[:, 0] ** 2) / (2 * sep)      # distance to the joint between two tiles
    tile[m] = base + ix[:, 0]; gap[m] = np.minimum(g, nd.distance_transform_edt(m)[m]); base += len(s); centres.append(s)
C = np.concatenate(centres); cy, cx = np.clip(C[:, 1].astype(int), 0, H - 1), np.clip(C[:, 0].astype(int), 0, W - 1); N = len(C)

mean = np.stack([nd.mean(L[..., c], tile, np.arange(N)) for c in range(3)], 1); mean = np.nan_to_num(mean)
gold = nd.mean(sun.astype(float), tile, np.arange(N)) > .5; inface = nd.mean(face.astype(float), tile, np.arange(N)) > .5
stone = np.array([[226, 217, 201], [214, 206, 193], [202, 198, 190], [234, 222, 200], [190, 191, 190], [219, 201, 176], [208, 211, 210]], float)
col = stone[rng.choice(len(stone), N, p=[.27, .22, .13, .17, .07, .08, .06])] + rng.normal(0, 5, (N, 1)) + rng.normal(0, 2, (N, 3))
lum = mean @ [.3, .59, .11]; lo, hi = np.percentile(lum[inface], [2, 98]); v = np.clip((lum - lo) / (hi - lo), 0, 1)
ramp = np.array([[74, 42, 14], [150, 92, 30], [205, 140, 48], [240, 188, 88], [255, 226, 150]], float)
g = np.stack([np.interp(v * 4, range(5), ramp[:, c]) for c in range(3)], 1) + rng.normal(0, 1, (N, 1)) * np.where(inface, 5, 13)[:, None]
col[gold] = g[gold]
# light: each tile sits at its own slight tilt, with a soft worn edge and a joint of dark mortar
tx, ty = rng.normal(0, 1, (2, N)); tilt = ((xx - C[tile, 0]) * tx[tile] + (yy - C[tile, 1]) * ty[tile]) * .35
grain = nd.gaussian_filter(rng.normal(0, 1, (H, W)), 1.1) * 7 + nd.gaussian_filter(rng.normal(0, 1, (H, W)), 5) * 22
img = col[tile] + (tilt + grain)[..., None]
bev = np.clip(gap / 5, 0, 1); hgt = nd.gaussian_filter(bev, .8); sy, sx = np.gradient(hgt); img += (-(sx + sy) * 70)[..., None]
j = np.where(face & sun, .55, 1.45); a = np.clip(gap - j + .5, 0, 1)[..., None]
mortar = np.where((sun)[..., None], [92, 58, 26], [128, 113, 95]) + grain[..., None]
img = mortar * (1 - a) + img * a
Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save('site/2/img/mosaic.webp', quality=70, method=6)
