"""Path-trace one filled bowl from where a customer stands (Cycles). Colour comes out scene-linear with an alpha, plus a depth
map: the page (site/bowl-relief.js) lays the picture over relief made from that depth and tone maps it with everything else.

    python shoot.py key out.exr [--az 0] [--w 640] [--spp 96] [--png]
"""
import argparse
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

import hd
import vessel
from specs import SPECS

ap = argparse.ArgumentParser()
ap.add_argument('keys'); ap.add_argument('out')          # out: a directory
ap.add_argument('--az', default='0'); ap.add_argument('--w', type=int, default=640); ap.add_argument('--h', type=int, default=0)
ap.add_argument('--spp', type=int, default=96); ap.add_argument('--png', action='store_true')
ap.add_argument('--el', type=float, default=0.0); ap.add_argument('--threads', type=int, default=0)
ap.add_argument('--zoom', type=float, default=1.0)
A = ap.parse_args()

DIST, FOV = 0.85, 17.0            # the lens every bowl is shot with; the page projects with the same numbers
AIM = (0.0, 0.050, 0.0)
ASPECT = 0.625
BACK = 'mango dates raspberry blueberries honeydew pineapple mms brownies chips krispies cookies dough worms'.split()       # the back row is seen flatter
WARM = ('pistachio', 'nutella', 'biscoff', 'cinnamon')


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c) + (1.0,)


class Mat:
    def __init__(s, name, **kw):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.nt = s.m.node_tree
        s.b = next(n for n in s.nt.nodes if n.type == 'BSDF_PRINCIPLED')
        for k, v in kw.items():
            s.b.inputs[k.replace('_', ' ')].default_value = v

    def n(s, t, **kw):
        x = s.nt.nodes.new('ShaderNode' + t)
        for k, v in kw.items():
            if k.startswith('p_'):
                setattr(x, k[2:], v)
            else:
                x.inputs[k.replace('_', ' ')].default_value = v
        return x

    def l(s, a, b):
        s.nt.links.new(a, s.b.inputs[b] if isinstance(b, str) else b)

    def noise(s, scale, detail=3, rough=0.55):
        c = s.n('TexCoord'); x = s.n('TexNoise', Scale=scale, Detail=detail, Roughness=rough)
        s.l(c.outputs['Object'], x.inputs['Vector']); return x.outputs[0]

    def rng(s, x, a0, a1, lo, hi):
        r = s.n('MapRange')
        for k, v in zip(('From Min', 'From Max', 'To Min', 'To Max'), (a0, a1, lo, hi)):
            r.inputs[k].default_value = v
        s.l(x, r.inputs['Value']); return r.outputs[0]

    def math(s, op, a, b):
        r = s.n('Math', p_operation=op)
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                r.inputs[i].default_value = v
            else:
                s.l(v, r.inputs[i])
        return r.outputs[0]

    def bump(s, h, dist, k=1.0, prev=None):
        b = s.n('Bump', Strength=k, Distance=dist); s.l(h, b.inputs['Height'])
        if prev:
            s.l(prev, b.inputs['Normal'])
        return b.outputs[0]


# how each family takes the light: sss = scatter distance (m), wet = coat, bump = (scale 1/m, depth m, strength)
LOOK = {
    'strawberry': dict(sss=.0011, wet=.22, bump=(900, .00012, .5), radius=(1, .2, .15)),
    'mango': dict(sss=.0022, wet=.25, bump=(700, .00012, .5), radius=(1, .55, .15)),
    'pineapple': dict(sss=.0035, wet=.5, bump=(800, .00015, .5), radius=(1, .72, .3)),
    'honeydew': dict(sss=.0045, wet=.55, bump=(900, .0001, .4), radius=(.9, 1, .7)),
    'kiwi': dict(sss=.0030, wet=.5, bump=(900, .0001, .4), radius=(.7, 1, .25)),
    'blueberries': dict(sss=.0006, wet=.0, bump=(1500, .00004, .4), radius=(.6, .5, 1)),
    'grapes': dict(sss=.0050, wet=.3, bump=(600, .00005, .3), radius=(.8, 1, .4)),
    'dates': dict(sss=.0012, wet=.14, bump=(900, .00012, .6), radius=(1, .5, .25)),
    'figs': dict(sss=.0018, wet=.25, bump=(1100, .00012, .6), radius=(1, .5, .45)),
    'gummies': dict(gummy=.0032), 'worms': dict(gummy=.0032),
    'sour': dict(sss=.0015, wet=0, bump=(2600, .0002, .9)),
    'krispies': dict(sss=.0009, wet=.1, radius=(1, .85, .7), bump=(1500, .0001, .5)),
    'mms': dict(sss=.0004, wet=.5, bump=(500, .00004, .3)),
    'chips': dict(sss=.0003, wet=.1, bump=(700, .00005, .5)), 'chunks': dict(sss=.0004, wet=.1, bump=(700, .00006, .5)),
    'jimmies': dict(sss=.0004, wet=.2), 'sprinkles': dict(sss=.0006, wet=.25),
    'oreo': dict(sss=.0002, bump=(1700, .0003, .9)), 'brownies': dict(sss=.0004, bump=(1100, .0003, .9)), 'rainbow': dict(sss=.0009, bump=(1500, .0003, .9)),
    'pistachio': dict(sss=.0012, wet=.25, bump=(1500, .0002, .6), radius=(1, .9, .4)), 'cinnamon': dict(sss=.001, wet=.2),
    'coconut': dict(sss=.0007, wet=0, radius=(1, .97, .92), bump=(1500, .00008, .5)),
}


def piece_mat(key):
    k = dict(sss=.0009, wet=0.0, bump=(1300, .00015, .7), radius=(1, .55, .3)); k.update(LOOK.get(key, {}))
    M = Mat('piece-' + key)
    at = M.n('Attribute', p_attribute_name='col'); ro = M.n('Attribute', p_attribute_name='rough')
    oi = M.n('ObjectInfo')
    hs = M.n('HueSaturation'); M.l(at.outputs['Color'], hs.inputs['Color'])            # no two pieces quite alike
    M.l(M.rng(oi.outputs['Random'], 0, 1, .82, 1.16), hs.inputs['Value'])
    r2 = M.math('FRACT', M.math('MULTIPLY', oi.outputs['Random'], 57.3), 0.0)
    M.l(M.rng(r2, 0, 1, .492, .508), hs.inputs['Hue']); M.l(M.rng(r2, 0, 1, .92, 1.08), hs.inputs['Saturation'])
    M.l(hs.outputs[0], 'Base Color')
    if 'gummy' in k:                                      # gelatine: clear, coloured through its depth, a little cloudy
        M.l(ro.outputs['Fac'], 'Roughness')
        M.b.inputs['IOR'].default_value = 1.42
        M.b.inputs['Transmission Weight'].default_value = .22
        M.b.inputs['Subsurface Weight'].default_value = 1.0
        M.b.inputs['Subsurface Radius'].default_value = (1, 1, 1)
        M.b.inputs['Subsurface Scale'].default_value = k['gummy']
        M.l(M.bump(M.noise(420, 2), .0001, .35), 'Normal')
        return M.m
    M.l(ro.outputs['Fac'], 'Roughness')
    M.b.inputs['Subsurface Weight'].default_value = 1.0 if k['sss'] > .0008 else .5
    M.b.inputs['Subsurface Radius'].default_value = k.get('radius', (1, .6, .35))
    M.b.inputs['Subsurface Scale'].default_value = k['sss']
    if k['wet']:                                          # juice: a thin wet film, patchy
        M.l(M.rng(M.noise(260, 3), .4, .62, k['wet'] * .25, k['wet']), 'Coat Weight')
        M.b.inputs['Coat Roughness'].default_value = .16; M.b.inputs['Coat IOR'].default_value = 1.34
    if k.get('bump'):
        sc_, d, st = k['bump']; slow = M.bump(M.noise(230, 2, .5), .0011, .3); nb = M.bump(M.noise(sc_, 5, .65), d, st, slow); M.l(nb, 'Normal'); M.l(slow, 'Coat Normal')
    return M.m


def to_b(V):
    return np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)


def mesh(name, V, F, mat, attrs=None):
    me = bpy.data.meshes.new(name); F = np.asarray(F, np.int32); k = F.shape[1]
    me.vertices.add(len(V)); me.vertices.foreach_set('co', to_b(np.asarray(V, np.float32)).ravel())
    me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, k, dtype=np.int32))
    me.update(calc_edges=True)
    for nm, (ty, dat) in (attrs or {}).items():
        at = me.attributes.new(nm, ty, 'POINT'); at.data.foreach_set('color' if ty == 'FLOAT_COLOR' else 'value', dat.astype(np.float32).ravel())
    me.materials.append(mat); me.shade_smooth()
    return me


def add(name, me, col=None):
    o = bpy.data.objects.new(name, me); (col or bpy.context.scene.collection).objects.link(o); return o


def ceramic():
    M = Mat('Glaze', Base_Color=(.80, .79, .765, 1), Roughness=.22, Coat_Weight=.35, Coat_Roughness=.08, IOR=1.5)
    M.b.inputs['Subsurface Weight'].default_value = .25; M.b.inputs['Subsurface Scale'].default_value = .002
    M.l(M.bump(M.noise(38, 2), .0009, .25), 'Normal')
    return M.m


def lights():
    sc = bpy.context.scene

    def sun(d, e, col, ang):
        L = bpy.data.lights.new('sun', 'SUN'); L.energy = e; L.color = lin(col)[:3]; L.angle = math.radians(ang)
        o = add('sun', L); v = Vector((d[0], -d[2], d[1])); o.rotation_euler = (-v).to_track_quat('-Z', 'Y').to_euler()
    sun((-.6, 1.6, 1.3), 2.5, '#fff1e0', 14)              # the page's key light, softened to the size of a real downlight cluster
    sun((.8, .9, -1.6), .8, '#e6edff', 24)                # the cool light over the back wall, on the far edges
    w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
    # a room to reflect: warm walls, a bright ceiling with rows of downlight panels
    tc = nt.nodes.new('ShaderNodeTexCoord'); sp = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Generated'], sp.inputs[0])
    rp = nt.nodes.new('ShaderNodeValToRGB'); mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs[1].default_value = -1; mr.inputs[2].default_value = 1
    nt.links.new(sp.outputs[2], mr.inputs[0]); nt.links.new(mr.outputs[0], rp.inputs[0])
    e = rp.color_ramp.elements; e[0].position = .35; e[0].color = (.19, .175, .16, 1); e[1].position = .95; e[1].color = (.60, .59, .57, 1)
    m = e.new(.52); m.color = (.34, .32, .30, 1)
    nt.links.new(rp.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .85
    pm = bpy.data.materials.new('panel'); pm.use_nodes = True; nt = pm.node_tree; nt.nodes.clear()
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value = lin('#fff8ee'); em.inputs[1].default_value = 2.6
    ou = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(em.outputs[0], ou.inputs[0])
    for x, z in ((-.7, .2), (.15, .5), (.8, -.1), (-.2, -.9)):
        s = .17; add('panel', mesh('panel', np.array([(x - s, 1.5, z - s), (x + s, 1.5, z - s), (x + s, 1.5, z + s), (x - s, 1.5, z + s)]), [(0, 1, 2, 3)], pm)).visible_camera = False
    cm = Mat('Quartz', Base_Color=(.74, .73, .715, 1), Roughness=.35).m
    c = add('counter', mesh('counter', np.array([(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1.)]), [(0, 3, 2, 1)], cm)); c.visible_camera = False


def quats(I):
    q = I / np.linalg.norm(I, axis=1, keepdims=True); return q


def heap(key):
    """the settled pieces, as instances sharing a mesh per variant"""
    ps = hd.pieces(SPECS[key].get('pieces', key)); mt = piece_mat(key)
    me = [mesh(f'{key}{i}', p['V'], p['F'], mt, dict(col=('FLOAT_COLOR', np.c_[p['C'][:, :3], np.ones(len(p['V']))]), rough=('FLOAT', np.clip(p['C'][:, 3], .05, 1)))) for i, p in enumerate(ps)]
    d = np.load(os.path.join(hd.CACHE, f'heap-{key}.npz')); C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
    for r in d['inst']:
        o = add('p', me[int(r[0])])
        from mathutils import Quaternion
        R = C @ Quaternion((r[7], r[4], r[5], r[6])).to_matrix() @ C.transposed()
        o.matrix_world = Matrix.Translation((r[1], -r[3], r[2])) @ R.to_4x4()


def scene(key):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lights()
    import contents
    contents.build(key, sys.modules[__name__])


def camera(az, el):
    sc = bpy.context.scene; c = bpy.data.cameras.new('c'); o = add('c', c); sc.camera = o
    a, e = math.radians(az), math.radians(el); aim = Vector((AIM[0], -AIM[2], AIM[1]))
    o.location = aim + DIST * Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    o.rotation_euler = (aim - o.location).to_track_quat('-Z', 'Y').to_euler()
    c.sensor_fit = 'HORIZONTAL'; c.angle = math.radians(FOV) / A.zoom; c.clip_start = .05


def render(path):
    sc = bpy.context.scene; r = sc.render; r.engine = 'CYCLES'; c = sc.cycles
    r.resolution_x, r.resolution_y = A.w, A.h or int(round(A.w * ASPECT)); r.film_transparent = True
    if A.threads:
        r.threads_mode = 'FIXED'; r.threads = A.threads
    c.samples = A.spp; c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.use_denoising = True
    c.max_bounces = 10; c.diffuse_bounces = 5; c.glossy_bounces = 4; c.transmission_bounces = 8
    c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 4
    vl = sc.view_layers[0]; vl.use_pass_z = True
    if A.png:
        sc.view_settings.view_transform = 'Standard'
        r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'
    else:
        r.image_settings.media_type = 'MULTI_LAYER_IMAGE'; r.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
    r.filepath = path if A.png else path[:-4] + '.part.exr'; bpy.ops.render.render(write_still=True)
    if not A.png:
        os.replace(r.filepath, path)


def level():
    """how high the middle of the pile stands (the utensil rests there, the flag stands there)"""
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); h = []
    for x in np.linspace(-.03, .03, 9):
        for y in np.linspace(-.03, .03, 9):
            ok, p, *_ = sc.ray_cast(dg, (x, y, .3), (0, 0, -1))
            if ok:
                h.append(p[2])
    return round(float(np.median(h)), 4)


if __name__ == '__main__':
    import json
    import time
    os.makedirs(A.out, exist_ok=True)
    for k in A.keys.split(','):
        t = time.time(); scene(k); el = A.el or (18.0 if k in BACK else 19.0 if k in WARM else 22.5)
        json.dump(dict(el=el, top=level()), open(os.path.join(A.out, k + '.json'), 'w'))
        for az in map(float, A.az.split(',')):
            f = os.path.join(os.path.abspath(A.out), f'{k}_{az:+.0f}.' + ('png' if A.png else 'exr'))
            if os.path.exists(f):
                continue                                             # an interrupted run picks up where it stopped
            t = time.time(); camera(az, el); render(f); print(f'{k} {az:+.0f} {time.time() - t:.0f}s', flush=True)
