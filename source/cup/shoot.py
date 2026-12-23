"""Path-trace the visitor's cup for the bar: the paper bowl alone, then the froyo alone in each flavour (each lit as if the other were
there), from the bar's own eye point. The page lays the pictures back over the real swirl and cup (site/cup-photo.js).

    python shoot.py swirl.npz <out dir> cup,vanilla,... [--w 800] [--spp 64] [--png] [--threads 1]      ('all': froyo in its cup, a look)
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'bowls'))
ap = argparse.ArgumentParser()
ap.add_argument('swirl'); ap.add_argument('out'); ap.add_argument('what')
ap.add_argument('--w', type=int, default=800); ap.add_argument('--spp', type=int, default=64); ap.add_argument('--threads', type=int, default=0)
ap.add_argument('--png', action='store_true'); ap.add_argument('--zoom', type=float, default=1.0); ap.add_argument('--up', type=float, default=0.0); ap.add_argument('--flavor', default='vanilla')
A = ap.parse_args()
sys.argv = ['shoot', 'x', A.out, '--w', str(A.w), '--h', str(A.w), '--spp', str(A.spp), '--threads', str(A.threads), '--zoom', str(A.zoom)] + (['--png'] if A.png else [])
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

import shoot as K  # noqa: E402

H, RT, RB, T, ZB, ZU, BEAD = .0600, .0570, .0485, .00060, .0058, .0050, .00165          # site/cup-dims.js
SL = (RT - RB) / (H - .0031)
EYE, AIM, FOV = (.025, .37, .54), (0, .058, 0), 17.0                                     # the bar's camera, relative to the cup
TURN = -.12                                                                              # how the cup is turned on the counter (bar.js)
FL = {'coffee': ('#bd9c7c', '#bd9c7c', 0), 'coffeetwist': ('#bd9c7c', '#f5ecd9', .8), 'vanilla': ('#f5eddc', '#f5eddc', 1), 'raspberry': ('#de94a4', '#de94a4', 0),
      'raspberrytwist': ('#de94a4', '#f5ecd9', .8), 'tart': ('#f6f4ee', '#f6f4ee', 0)}
r_out = lambda y: RB + (y - .0015) * SL
lin = K.lin


def turn(V):
    c, s = math.cos(TURN), math.sin(TURN); return np.stack([V[:, 0] * c + V[:, 2] * s, V[:, 1], -V[:, 0] * s + V[:, 2] * c], 1)


def oval(th, y):
    """a paper bowl that has been held is never quite round"""
    return (.00045 * np.sin(2 * th + 1.1) + .00016 * np.sin(3 * th + 4.0)) * (y / H) ** 2


def cup():
    arc = lambda cx, cy, r, a0, a1, n: [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    ri = lambda y: r_out(y) - T
    yt = H - .0021; f = .0022
    P = [(0, ZB), (ri(ZB) - f, ZB)] + arc(ri(ZB) - f, ZB + f, f, -math.pi / 2, 0, 8) + [(ri(y), y) for y in np.linspace(ZB + 1.3 * f, yt, 24)]
    ni = len(P)
    P += arc(RT + .0004, H - BEAD * .55, BEAD, math.radians(205), math.radians(-160), 40) + [(r_out(y), y) for y in np.linspace(yt, .0016, 24)]
    P += arc(RB - .00075, .0010, .00075, 0, -math.pi, 14) + [(RB - .0015, ZU - .0004), (RB - .0019, ZU), (0, ZU)]
    n, seg = len(P), 256; P = np.array(P); th = np.arange(seg + 1) / seg * 2 * np.pi
    R = P[None, :, 0] + oval(th[:, None], P[None, :, 1]) * (P[None, :, 0] > .02)
    V = np.stack([R * np.sin(th)[:, None], np.broadcast_to(P[None, :, 1], R.shape), R * np.cos(th)[:, None]], -1).reshape(-1, 3)
    j, i = np.meshgrid(np.arange(seg), np.arange(n - 1), indexing='ij'); p = (j * n + i).ravel(); F = np.stack([p, p + n, p + n + 1, p + 1], 1)
    np.savez(os.path.join(A.out, 'cupmesh.npz'), V=V.astype(np.float32), F=np.r_[F[:, [0, 1, 2]], F[:, [0, 2, 3]]].astype(np.int32))
    obs = []
    for nm, sel, rough in (('inside', i.ravel() < ni - 1, .34), ('paper', i.ravel() >= ni - 1, .52)):
        M = K.Mat(nm, Base_Color=lin('#f4f4f2'), Roughness=rough, IOR=1.46)
        # coated board: faint fibre mottling in the colour, a softly uneven surface, and some light coming through its thickness
        r = M.n('ValToRGB'); r.color_ramp.elements[0].color = lin('#eeedea'); r.color_ramp.elements[1].color = lin('#f7f7f6'); M.l(M.noise(420, 5, .65), r.inputs[0]); M.l(r.outputs[0], 'Base Color')
        M.l(M.bump(M.noise(1500, 4), .00006, .5, M.bump(M.noise(55, 2), .0005, .22)), 'Normal')
        tr = M.n('BsdfTranslucent'); mx = M.n('MixShader', Fac=.10); out = next(q for q in M.nt.nodes if q.type == 'OUTPUT_MATERIAL')
        M.l(r.outputs[0], tr.inputs[0]); M.l(M.b.outputs[0], mx.inputs[1]); M.l(tr.outputs[0], mx.inputs[2]); M.l(mx.outputs[0], out.inputs[0])
        obs.append(K.add(nm, K.mesh(nm, turn(V), F[sel], M.m)))
    # the lap of the board where the wall is glued, round the back; and the sun, printed straight on the paper
    D, yc, k = .0480, .0288, 64; cs = math.sqrt(1 + SL * SL); u, v = np.meshgrid(np.linspace(0, 1, k + 1), np.linspace(0, 1, k + 1)); y = yc + (v - .5) * D / cs
    t = (u - .5) * D / r_out(y); R = r_out(y) + oval(t, y) + .00005
    V = np.stack([R * np.sin(t), y, R * np.cos(t)], -1).reshape(-1, 3); q = (np.arange(k)[:, None] * (k + 1) + np.arange(k)).ravel(); F = np.stack([q, q + 1, q + k + 2, q + k + 1], 1)
    M = K.Mat('Gold ink', Metallic=.55, Roughness=.36, IOR=1.5)
    me = K.mesh('sun', turn(V), F, M.m); me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.stack([u.ravel(), v.ravel()], 1)[F.ravel()].astype(np.float32).ravel())
    im = lambda f, data: (lambda x: (setattr(x, 'image', bpy.data.images.load(os.path.join(HERE, f))), data and setattr(x.image.colorspace_settings, 'name', 'Non-Color'), x)[2])(M.n('TexImage'))
    c = im('sun.png', False); M.l(c.outputs[0], 'Base Color'); M.l(c.outputs[1], 'Alpha'); M.l(M.bump(im('sun-h.png', True).outputs[0], .00016, .9), 'Normal')
    M.l(M.rng(M.noise(900, 3), .35, .65, .28, .46), 'Roughness')
    obs.append(K.add('sun', me)); return obs


def froyo(flavor):
    d = np.load(A.swirl); V = d['v'] / 1000; a, b, bean = FL[flavor]
    M = K.Mat('Froyo', Roughness=.45, IOR=1.4, Subsurface_Weight=1.0, Subsurface_Radius=(1.0, .8, .55), Subsurface_Scale=.0013, Coat_Weight=.16, Coat_Roughness=.17, Coat_IOR=1.33)
    # the two halves of a twist meet in a soft, wandering seam along the ridges
    at = M.n('Attribute', p_attribute_name='side'); sd = M.math('ADD', at.outputs['Fac'], M.rng(M.noise(120, 4, .6), .25, .75, -.30, .30)); f = M.rng(sd, -.10, .10, 0, 1)
    r = M.n('ValToRGB'); r.color_ramp.elements[0].color = lin(a); r.color_ramp.elements[1].color = lin(b); M.l(f, r.inputs[0]); col = r.outputs[0]
    if bean:
        co = M.n('TexCoord'); vo = M.n('TexVoronoi', Scale=420.0); M.l(co.outputs['Object'], vo.inputs['Vector']); sp = M.n('SeparateColor'); M.l(vo.outputs['Color'], sp.inputs[0])
        k = M.math('MULTIPLY', M.math('LESS_THAN', M.math('ADD', vo.outputs['Distance'], M.rng(M.noise(2600, 2), .3, .7, -.05, .05)), .085), M.math('GREATER_THAN', sp.outputs[0], .82)); k = M.math('MULTIPLY', k, f if a != b else 1.0)
        mx = M.n('Mix', p_data_type='RGBA'); M.l(k, mx.inputs[0]); M.l(col, mx.inputs[6]); mx.inputs[7].default_value = lin('#4a3524'); col = mx.outputs[2]
    M.l(col, 'Base Color')
    wet = M.noise(75, 4, .6); M.l(M.rng(wet, .35, .65, .54, .36), 'Roughness'); M.l(M.rng(wet, .42, .64, .03, .20), 'Coat Weight')
    n = M.bump(M.noise(1100, 3, .65), .0002, .8)
    co = M.n('TexCoord'); vo = M.n('TexVoronoi', Scale=430.0); M.l(co.outputs['Object'], vo.inputs['Vector']); sp = M.n('SeparateColor'); M.l(vo.outputs['Color'], sp.inputs[0])
    pit = M.math('MAXIMUM', M.math('LESS_THAN', sp.outputs[0], .86), M.rng(vo.outputs['Distance'], .03, .17, 0, 1)); M.l(M.bump(pit, .00022, .8, n), 'Normal')
    return [K.add('froyo', K.mesh('froyo', turn(V), d['f'], M.m, dict(side=('FLOAT', d['side']))))]


def camera():
    sc = bpy.context.scene; c = bpy.data.cameras.new('c'); o = K.add('c', c); sc.camera = o
    e = Vector((EYE[0], -EYE[2], EYE[1])); t = Vector((AIM[0], -AIM[2], AIM[1] + A.up)); o.location = e; o.rotation_euler = (t - e).to_track_quat('-Z', 'Y').to_euler()
    c.sensor_fit = 'HORIZONTAL'; c.angle = math.radians(FOV) / A.zoom; c.clip_start = .05


os.makedirs(A.out, exist_ok=True)
json.dump(dict(eye=EYE, aim=AIM, fov=FOV, turn=TURN), open(os.path.join(A.out, 'lens.json'), 'w'))
for w in A.what.split(','):
    f = os.path.join(os.path.abspath(A.out), w + ('.png' if A.png else '.exr'))
    if os.path.exists(f):
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True); K.lights(); c = cup(); fr = froyo(w if w in FL else A.flavor); camera()
    for o in (fr if w == 'cup' else c if w in FL else []):
        o.visible_camera = False
    K.render(f); print('shot', w, flush=True)
