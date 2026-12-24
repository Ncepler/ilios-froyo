"""Crops and packs the /2/ page's transparent pictures.   python3 source/site2/pack.py CUTOUTDIR   (from cutouts.mjs)"""
import sys, glob, os
from PIL import Image
root = os.path.join(os.path.dirname(__file__), '..', '..', 'site')
for f in glob.glob(sys.argv[1] + '/*.png'):                       # every cup cropped the same, so one can be laid exactly over another
    im = Image.open(f).convert('RGBA').crop((349, 291, 1652, 1830)).resize((1100, 1299), Image.LANCZOS)
    im.save(f'{root}/2/img/cups/{os.path.basename(f)[:-4]}.webp', quality=88, alpha_quality=95, method=6)
PANS = {'pistachio', 'nutella', 'biscoff', 'cinnamon'}
for f in glob.glob(f'{root}/assets/bowls/*_1.webp'):
    k = os.path.basename(f)[:-7]; im = Image.open(f).convert('RGBA'); x0, y0, x1, y1 = im.getchannel('A').getbbox()
    if k in PANS: im = im.crop((x0, y0, x1, y1))                  # full size; the handle runs off the top edge
    else: im = im.crop((20, 5, 780, 500)).resize((520, 339), Image.LANCZOS)   # same crop for all: they share one counter line
    im.save(f'{root}/2/img/bowls/{k}.webp', quality=84, method=6)
    if k in PANS or x0 < 20 or x1 > 780 or y0 < 5 or y1 > 500: print(k, (x0, y0, x1, y1), im.size)
