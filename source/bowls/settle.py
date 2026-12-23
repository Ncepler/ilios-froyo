"""Pour a bowl full of pieces and let them come to rest: Blender's rigid bodies, every piece in one simulation, dropped as a
narrow column so the pile mounds up by itself. Pieces that roll off the rim are gone, as they would be.

    python settle.py key[,key...]      -> $BOWL_CACHE/heap-<key>.npz   (v, p(3), q(xyzw)) in the page's frame, metres
"""
import math
import os
import sys

import bpy  # noqa: I001
import numpy as np
from mathutils import Matrix, Quaternion

import hd
from specs import SPECS
from vessel import inner_surface, wall_at

K = 20.0      # simulated twenty times life size: Bullet's tolerances are made for objects of a metre, not of a centimetre


def clear():
    if bpy.context.scene.rigidbody_world:
        bpy.ops.rigidbody.world_remove()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)


def hull(V, m=36):
    from scipy.spatial import ConvexHull
    P = V[ConvexHull(V).vertices]
    if len(P) > m:                      # farthest-point thinning
        keep = [int(np.argmax(np.linalg.norm(P - P.mean(0), axis=1)))]
        d = np.linalg.norm(P - P[keep[0]], axis=1)
        while len(keep) < m:
            k = int(np.argmax(d)); keep.append(k)
            d = np.minimum(d, np.linalg.norm(P - P[k], axis=1))
        P = P[keep]
    h = ConvexHull(P)
    return P, h.simplices, h.volume


def settle(key):
    sp = SPECS[key]
    rng = np.random.default_rng(sum(map(ord, key)))
    ps = hd.pieces(sp.get('pieces', key))
    hs = [hull(p['V'].astype(float)) for p in ps]
    w = np.array(sp.get('w', [1] * len(ps)), float); w /= w.sum()
    vol = float(np.dot(w, [h[2] for h in hs])); r = float(np.dot(w, [np.linalg.norm(p['V'], axis=1).max() for p in ps]))
    kind = sp['bowl']; H = {'organic': .07, 'hobnail': .085}[kind]
    depth = sp.get('depth', max(0.022, 2.5 * r))                    # only this much of the top is simulated; the rest is never seen
    floor = max(0.012, H - depth)
    clear()
    sc = bpy.context.scene
    bpy.ops.rigidbody.world_add()
    rw = sc.rigidbody_world; rw.substeps_per_frame = 6; rw.solver_iterations = 14
    sc.render.fps = 60; rw.point_cache.frame_end = 400; sc.gravity = (0, 0, -9.81 * K)

    def body(o, kind_, shape, fr):
        bpy.context.view_layer.objects.active = o
        bpy.ops.rigidbody.object_add()
        b = o.rigid_body; b.type = kind_; b.collision_shape = shape; b.friction = fr; b.restitution = 0.02
        b.use_margin = True; b.collision_margin = 0.0002 * K
        return b
    V, F = inner_surface(kind, floor)
    me = bpy.data.meshes.new('bowl'); me.from_pydata((np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1) * K).tolist(), [], F.tolist())
    ob = bpy.data.objects.new('bowl', me); sc.collection.objects.link(ob); body(ob, 'PASSIVE', 'MESH', 0.9)
    Rw = wall_at(kind, 0.8 * H)
    cavity = math.pi * Rw ** 2 * (H - floor) * 0.94 + math.pi * Rw ** 2 * sp.get('over', 0.02) * 0.5
    n = int(cavity * sp.get('phi', 0.6) / vol * sp.get('more', 1.0))
    n = min(n, sp.get('max', 1500))
    shrink = sp.get('shrink', 0.97)                                 # soft pieces press into one another a little
    bm = []
    for P, S, _ in hs:
        m = bpy.data.meshes.new('h'); m.from_pydata((np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1) * K * shrink).tolist(), [], S.tolist()); bm.append(m)
    # the pour: a loose column over the middle
    step = 1.75 * r; Rc = Rw * sp.get('column', 0.62); slots = []
    z = H * 0.55 + 2 * r if False else floor + r * 1.2
    while len(slots) < n:
        g = np.arange(-Rc, Rc + step, step)
        ring = [(x + rng.uniform(-.1, .1) * step, y + rng.uniform(-.1, .1) * step, z) for x in g for y in g if math.hypot(x, y) < Rc]
        rng.shuffle(ring); slots += ring; z += step
    ids = rng.choice(len(ps), n, p=w); obs = []
    for i in range(n):
        o = bpy.data.objects.new(f'p{i}', bm[ids[i]]); sc.collection.objects.link(o)
        o.location = np.array(slots[i]) * K; o.rotation_mode = 'QUATERNION'
        q = rng.normal(size=4); o.rotation_quaternion = Quaternion(q / np.linalg.norm(q))
        b = body(o, 'ACTIVE', 'CONVEX_HULL', sp.get('mu', 0.7)); b.mass = 1.0
        b.linear_damping = 0.08; b.angular_damping = 0.25; obs.append(o)
    frames = sp.get('frames', 115)
    for f in range(1, frames + 1):
        sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    C = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))
    out = []
    for i, o in enumerate(obs):
        m = o.evaluated_get(dg).matrix_world
        t = np.array(m.translation) / K; p = np.array([t[0], t[2], -t[1]])
        if p[1] < floor - 0.01 or np.hypot(p[0], p[2]) > wall_at(kind, H) * 1.0:
            continue
        q = (C @ m.to_3x3().normalized() @ C.transposed()).to_quaternion()
        out.append([ids[i], *p, q.x, q.y, q.z, q.w])
    out = np.array(out)
    np.savez(os.path.join(hd.CACHE, f'heap-{key}.npz'), inst=out, floor=floor)
    print(key, f'{n} dropped, {len(out)} in the bowl, top {1000 * np.percentile(out[:, 2], 98):.0f} mm (rim {1000 * H:.0f})', flush=True)


if __name__ == '__main__':
    import time
    for k in sys.argv[1].split(','):
        t = time.time(); settle(k); print(f'  {time.time() - t:.0f}s', flush=True)
