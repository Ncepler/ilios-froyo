"""The shop's own pictures (site/assets/shop), cut out of screenshots of its Instagram posts.

    python source/shop/pictures.py DIR      (needs numpy, scipy, pillow)

DIR holds the six 924x2000 screenshots: 7 profile photo, 8 caryatids, 10 mosaic floor, 11 palm and leopard, 12 columns. They are not in
the repo. When the shop sends the original files, save those over the .webp files instead: they will be sharper.
"""
import sys, numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as nd
D, OUT = sys.argv[1], 'site/assets/shop/'
shot = lambda n: Image.open(f'{D}/{n}.jpg').convert('RGB')

def bounds(im):                                  # first and last row of the post: everything round it is white
    a = np.asarray(im).astype(int); busy = (a.min(2) < 235).mean(1) > .85
    lab, n = nd.label(busy); s = nd.sum(busy, lab, range(1, n + 1)); r = np.where(lab == 1 + int(np.argmax(s)))[0]; return r[0] + 2, r[-1] - 2

def cut(n, name, x=(0, 924), y=(0, 0), fix=None):
    im = shot(n); a, b = bounds(im); print(name, a, b)
    if fix: im = fix(im)
    im.crop((x[0], a + y[0], x[1], b - y[1])).save(OUT + name + '.webp', quality=84, method=6)

def patch(im):                                   # the mute button on the palm post: covered with the same rows of the stone beside it
    a = np.asarray(im).copy(); cx, cy, r = 860, 1569, 38; yy, xx = np.mgrid[cy - r:cy + r, cx - r:cx + r]
    k = np.clip((r - np.hypot(xx - cx, yy - cy)) / 4, 0, 1)[..., None]; sx = np.where(xx < cx, xx - 40, 2 * cx - 40 - xx)
    a[yy, xx] = a[yy, xx] * (1 - k) + a[yy, sx] * k; return Image.fromarray(a)

cut(8, 'caryatids', x=(0, 815))
cut(10, 'floor', y=(0, 110))
cut(11, 'palm', fix=patch)
cut(12, 'columns')

# the logo: the gold sun and lettering lifted off their cream disc, at twice the size
im = shot(7).crop((230, 560, 700, 1110)); im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
a = np.asarray(im).astype(float); cream = np.array([255, 254, 243.]); gold = cream[2] - a[..., 2]
yy, xx = np.mgrid[:a.shape[0], :a.shape[1]]; alpha = np.clip((gold - 14) / 70, 0, 1) * (np.hypot(xx / 2 + 230 - 462, yy / 2 + 560 - 838) < 288)    # inside the disc only
body = nd.binary_fill_holes(nd.binary_closing(alpha > .6, iterations=2)); body = nd.binary_erosion(body, iterations=2)
lab, n = nd.label(body); big = lab == 1 + int(np.argmax(nd.sum(body, lab, range(1, n + 1)))); alpha = np.maximum(alpha, big)       # the face stays solid
rgb = np.where(alpha[..., None] > .02, (a - cream * (1 - alpha[..., None])) / np.maximum(alpha[..., None], .02), a).clip(0, 255)
o = Image.fromarray(np.dstack([rgb, alpha * 255]).astype(np.uint8), 'RGBA'); o = o.crop(Image.fromarray(((alpha > .1) * 255).astype(np.uint8)).getbbox())
o.save(OUT + 'logo.webp', quality=90, method=6)
ys = np.where(np.asarray(o)[..., 3].max(1) < 20)[0]; cutrow = ys[0] if len(ys) else o.width
s = o.crop((0, 0, o.width, cutrow)); s = s.crop(s.getbbox()); s.save(OUT + 'sun.webp', quality=90, method=6); print('logo', o.size, 'sun', s.size)
