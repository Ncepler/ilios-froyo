"""Checks a finished swirl mesh: closed, one piece, inside the paper and resting on it, clear of the rim.   python check_swirl.py swirl.npz"""
import sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from swirl import FOOT, cup_inner

d = np.load(sys.argv[1]); v, f = d["v"].astype(float), d["f"].astype(np.int64)
e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
_, c = np.unique(e[:, 0] * len(v) + e[:, 1], return_counts=True)
k, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(v),) * 2))
size = np.bincount(lab)
t = v[f]; vol = np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6000
y, r = v[:, 1] + FOOT, np.hypot(v[:, 0], v[:, 2])
m = y < 83.5
over = (r - cup_inner(y))[m].max()
bead = np.hypot(r - 57.4, y - 83.1)[~m].min() - 1.65 if (~m).any() else 9
res = {"open or shared edges": (int((c != 2).sum()), (c != 2).sum() == 0), "pieces": (int(k), k == 1),
       "largest piece share": (round(size.max() / size.sum(), 4), size.max() / size.sum() > 0.999),
       "volume ml (outward normals)": (round(vol, 1), vol > 0),
       "deepest into paper mm": (round(over, 2), over < 0.1), "rests on paper (gap mm)": (round(max(-over, 0), 2), over > -0.6), "clearance to rim bead mm": (round(bead, 2), bead > -0.1),
       "peak over rim mm": (round(y.max() - 84, 1), 35 < y.max() - 84 < 75)}
for n, (x, ok) in res.items():
    print("ok  " if ok else "FAIL", n, x)
sys.exit(not all(ok for _, ok in res.values()))
