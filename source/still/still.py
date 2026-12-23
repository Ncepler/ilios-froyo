"""One Cycles still of the settled swirl in the Ilios cup. The cup, emblem, marble and wall are the ones already used by
the site; this script only owns the froyo, the light and the lens.

    python still.py swirl.npz out.png [--width 900] [--samples 96] [--clay] [--view hero|macro] [--crop x0,y0,x1,y1]

Runs in Blender's Python (`pip install bpy`) or headless Blender: blender -b -P still.py -- swirl.npz out.png
"""
import argparse
import io
import json
import math
import os
import struct
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("swirl"); ap.add_argument("out")
ap.add_argument("--width", type=int, default=900)
ap.add_argument("--samples", type=int, default=96)
ap.add_argument("--clay", action="store_true")
ap.add_argument("--view", default="hero")
ap.add_argument("--crop", default="")
ap.add_argument("--look", default="AgX - Medium High Contrast")
ap.add_argument("--transform", default="AgX")
ap.add_argument("--exposure", type=float, default=-0.1)
ap.add_argument("--turn", type=float, default=-22.0, help="which side of the swirl faces the lens, degrees")
ap.add_argument("--wb", type=float, default=5750.0)
ap.add_argument("--sss", type=float, default=0.0015)
a = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c) + (1.0,)


def kelvin(k):
    """Linear RGB of a black body, normalised to its largest channel (Tanner Helland's fit)."""
    t = k / 100
    r = 255 if t <= 66 else 329.7 * (t - 60) ** -0.1332
    g = 99.47 * math.log(t) - 161.12 if t <= 66 else 288.1 * (t - 60) ** -0.0755
    b = 255 if t >= 66 else 138.52 * math.log(t - 10) - 305.04
    c = [min(255, max(0, v)) / 255 for v in (r, g, b)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


# ------------------------------------------------------------------ node helpers
class Mat:
    def __init__(self, name, **kw):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.b = next(n for n in self.nt.nodes if n.type == "BSDF_PRINCIPLED")
        self.outn = next(n for n in self.nt.nodes if n.type == "OUTPUT_MATERIAL")
        self.set(**kw)

    def set(self, **kw):
        for k, v in kw.items():
            self.b.inputs[k.replace("_", " ")].default_value = v

    def node(self, t, **inp):
        n = self.nt.nodes.new("ShaderNode" + t)
        for k, v in inp.items():
            n.inputs[k.replace("_", " ")].default_value = v
        return n

    def link(self, x, y):
        self.nt.links.new(x, y)

    def noise(self, scale, detail=3, rough=0.55, stretch=None):
        co = self.node("TexCoord")
        n = self.node("TexNoise", Scale=scale, Detail=detail, Roughness=rough)
        src = co.outputs["Object"]
        if stretch:
            mp = self.node("Mapping", Scale=stretch)
            self.link(src, mp.inputs["Vector"]); src = mp.outputs[0]
        self.link(src, n.inputs["Vector"])
        return n.outputs[0]

    def remap(self, x, lo, hi, a0=0.3, a1=0.7):
        r = self.node("MapRange")
        for i, v in zip(("From Min", "From Max", "To Min", "To Max"), (a0, a1, lo, hi)):
            r.inputs[i].default_value = v
        self.link(x, r.inputs["Value"])
        return r.outputs[0]

    def mixc(self, f, c0, c1):
        r = self.node("ValToRGB")
        r.color_ramp.elements[0].color = c0; r.color_ramp.elements[1].color = c1
        self.link(f, r.inputs[0])
        return r.outputs[0]

    def bump(self, h, dist, strength=1.0, prev=None):
        b = self.node("Bump", Strength=strength, Distance=dist)
        self.link(h, b.inputs["Height"])
        if prev:
            self.link(prev, b.inputs["Normal"])
        return b.outputs[0]


def mesh(name, V, F, mats, uv=None, fm=None):
    me = bpy.data.meshes.new(name)
    F = np.asarray(F, np.int32); k = F.shape[1]
    me.vertices.add(len(V)); me.vertices.foreach_set("co", np.asarray(V, np.float32).ravel())
    me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, k, dtype=np.int32))
    if uv is not None:
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32)[F.ravel()].ravel())
    me.update(calc_edges=True)
    me.validate()
    if fm is not None:
        me.polygons.foreach_set("material_index", np.asarray(fm, np.int32))
    for m in mats:
        me.materials.append(m.m if isinstance(m, Mat) else m)
    me.shade_smooth()
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    return o


# ------------------------------------------------------------------ the existing cup, from the site's own files
def glb_images(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n]); B = b[28 + n:]
    out = {}
    tmp = tempfile.mkdtemp()
    for im in j["images"]:
        v = j["bufferViews"][im["bufferView"]]; o = v.get("byteOffset", 0)
        p = os.path.join(tmp, im["name"] + "." + im["mimeType"].split("/")[1])
        open(p, "wb").write(B[o:o + v["byteLength"]])
        out[im["name"]] = p
    return out


IMG = glb_images(os.path.join(ROOT, "models/ilios-froyo-cup.glb"))


def tex(M, name, data=True):
    n = M.node("TexImage")
    n.image = bpy.data.images.load(IMG.get(name, name), check_existing=True)
    if data:
        n.image.colorspace_settings.name = "Non-Color"
    return n


# cup dimensions and profile: site/cup-dims.js and site/cup.js, metres
H, RT, RB, T, ZB, ZU, BEAD = 0.0840, 0.0480, 0.0370, 0.00055, 0.0068, 0.0060, 0.00145
SL = (RT - RB) / (H - 0.0016 - 0.0015)


def r_out(y): return RB + (y - 0.0015) * SL
def r_in(y): return r_out(max(y, 0.0015)) - T * math.sqrt(1 + SL * SL)


def cup_profile():
    def arc(cx, cy, r, a0, a1, n):
        return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    yt = H - 0.0019
    f = 0.0024
    inside = [(0, ZB), (r_in(ZB) - f, ZB)] + arc(r_in(ZB) - f, ZB + f, f, -math.pi / 2, 0, 8)
    inside += [(r_in(y), y) for y in np.linspace(ZB + 1.3 * f, yt, 24)]
    bead = arc(RT + 0.0003, H - BEAD * 0.55, BEAD, math.radians(205), math.radians(-160), 40)
    out = [(r_out(y), y) for y in np.linspace(yt, 0.0016, 24)]
    foot = arc(RB - 0.00075, 0.0010, 0.00075, 0, -math.pi, 14)
    return inside + bead + out + foot + [(RB - 0.0015, ZU - 0.0004), (RB - 0.0019, ZU), (0, ZU)], len(inside)


def build_cup():
    pts, ni = cup_profile()
    seg, n = 220, len(pts)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(np.array(pts), axis=0).T))]
    V, uv, F, fm = [], [], [], []
    rng = np.random.default_rng(2)
    ph = rng.uniform(0, 6.28, 4)
    for j in range(seg + 1):
        th = j / seg * 2 * math.pi
        # a paper cup that has been held is never perfectly round
        ov = 0.00035 * math.sin(2 * th + ph[0]) + 0.00014 * math.sin(3 * th + ph[1])
        for i, (r, y) in enumerate(pts):
            rr = r + ov * (y / H) ** 2 * (1 if r > 0.02 else 0)
            V.append((rr * math.sin(th), -rr * math.cos(th), y + 0.00012 * math.sin(2 * th + ph[2]) * (y / H) ** 4))
            uv.append((j / seg * 6, s[i] * 20))
    for j in range(seg):
        for i in range(n - 1):
            p, q = j * n + i, (j + 1) * n + i
            F.append((p, q, q + 1, p + 1)); fm.append(1 if i < ni - 1 else 0)
    paper = Mat("Paper", Roughness=0.55, Specular_IOR_Level=0.45)
    for M in (paper, inner := Mat("Paper inside", Roughness=0.36)):
        c = tex(M, "paper_color", False)
        M.link(c.outputs[0], M.b.inputs["Base Color"])
        nm = M.node("NormalMap", Strength=0.35); t = tex(M, "paper_normal")
        M.link(t.outputs[0], nm.inputs["Color"]); M.link(nm.outputs[0], M.b.inputs["Normal"])
        # board lets a little light through its thickness
        tr = M.node("BsdfTranslucent"); mx = M.node("MixShader", Fac=0.10)
        M.link(c.outputs[0], tr.inputs[0]); M.link(M.b.outputs[0], mx.inputs[1]); M.link(tr.outputs[0], mx.inputs[2])
        M.link(mx.outputs[0], M.outn.inputs[0])
    mesh("Cup", V, F, [paper, inner], uv, fm)

    def patch(name, D, yc, lift, mat, k=48):
        cs = math.sqrt(1 + SL * SL); V, uv, F = [], [], []
        for iv in range(k + 1):
            y = yc + (iv / k - 0.5) * D / cs
            for iu in range(k + 1):
                th = (iu / k - 0.5) * D / (r_out(y) + lift)
                ov = (0.00035 * math.sin(2 * th + ph[0]) + 0.00014 * math.sin(3 * th + ph[1])) * (y / H) ** 2
                r = r_out(y) + lift + ov
                V.append((r * math.sin(th), -r * math.cos(th), y)); uv.append((iu / k, iv / k))
        for iv in range(k):
            for iu in range(k):
                p = iv * (k + 1) + iu
                F.append((p, p + 1, p + k + 2, p + k + 1))
        mesh(name, V, F, [mat], uv)

    lab = Mat("Label", Base_Color=lin("#efe5cf"), Roughness=0.5)
    patch("Label", 0.047, 0.0455, 0.00006, lab)
    foil = Mat("Foil")
    c = tex(foil, "emblem_color", False); foil.link(c.outputs[0], foil.b.inputs["Base Color"]); foil.link(c.outputs[1], foil.b.inputs["Alpha"])
    orm = tex(foil, "emblem_orm"); sp = foil.node("SeparateColor"); foil.link(orm.outputs[0], sp.inputs[0])
    foil.link(sp.outputs[1], foil.b.inputs["Roughness"]); foil.link(sp.outputs[2], foil.b.inputs["Metallic"])
    nm = foil.node("NormalMap", Strength=0.6); t = tex(foil, "emblem_normal"); foil.link(t.outputs[0], nm.inputs["Color"]); foil.link(nm.outputs[0], foil.b.inputs["Normal"])
    patch("Emblem", 0.045, 0.0461, 0.00012, foil)


# ------------------------------------------------------------------ froyo
def froyo():
    M = Mat("Froyo", Base_Color=lin("#F4ECDA"), IOR=1.45, Metallic=0.0,
            Subsurface_Weight=1.0, Subsurface_Radius=(1.0, 0.8, 0.55), Subsurface_Scale=a.sss,
            Coat_Weight=0.16, Coat_Roughness=0.17, Coat_IOR=1.34)
    # Some of the skin has begun to melt and is wet, some is still frosted: the gloss is patchy, never even
    wet = M.noise(75, 4, 0.6)
    grain = M.noise(1100, 3, 0.65)
    M.link(M.remap(wet, 0.54, 0.36, 0.35, 0.65), M.b.inputs["Roughness"])
    M.link(M.remap(wet, 0.03, 0.22, 0.42, 0.64), M.b.inputs["Coat Weight"])
    # ice crystals and foam: a fine grain, plus scattered burst air cells
    n = M.bump(grain, 0.0002, 0.9)
    co = M.node("TexCoord"); vo = M.node("TexVoronoi", Scale=430.0)
    M.link(co.outputs["Object"], vo.inputs["Vector"])
    pit = M.remap(vo.outputs["Distance"], 0.0, 1.0, 0.03, 0.17)
    few = M.node("Math"); few.operation = "GREATER_THAN"; few.inputs[1].default_value = 0.86
    sep = M.node("SeparateColor"); M.link(vo.outputs["Color"], sep.inputs[0]); M.link(sep.outputs[0], few.inputs[0])
    mx = M.node("Math"); mx.operation = "MAXIMUM"
    inv = M.node("Math"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    M.link(few.outputs[0], inv.inputs[1]); M.link(inv.outputs[0], mx.inputs[0]); M.link(pit, mx.inputs[1])
    n = M.bump(mx.outputs[0], 0.00022, 0.8, n)
    M.link(n, M.b.inputs["Normal"])
    return M


# ------------------------------------------------------------------ set (as in source/render.py)
def plaster():
    M = Mat("Plaster", Roughness=0.92)
    M.link(M.mixc(M.noise(3, 8, 0.62), lin("#9d958b"), lin("#b9b1a6")), M.b.inputs["Base Color"])
    M.link(M.bump(M.noise(140, 4), 0.002, 0.12), M.b.inputs["Normal"])
    return M


def marble():
    M = Mat("Marble", Subsurface_Weight=0.15, Subsurface_Scale=0.006, Coat_Weight=0.0)
    t = M.node("TexImage"); t.image = bpy.data.images.load(os.path.join(ROOT, "site/assets/tex/marble.jpg"))
    co = M.node("TexCoord"); mp = M.node("Mapping", Scale=(1.6, 1.6, 1.6), Location=(0.31, 0.12, 0))
    M.link(co.outputs["Object"], mp.inputs[0]); M.link(mp.outputs[0], t.inputs[0]); M.link(t.outputs[0], M.b.inputs["Base Color"])
    M.link(M.remap(M.noise(28, 6, 0.65), 0.17, 0.34), M.b.inputs["Roughness"])      # a wiped, used counter
    M.link(M.bump(M.noise(260, 3), 0.0002, 0.05), M.b.inputs["Normal"])
    return M


def area(name, loc, to, sx, sy, watts, k, spread=180):
    d = bpy.data.lights.new(name, "AREA"); d.shape = "RECTANGLE"
    d.size, d.size_y, d.energy, d.color, d.spread = sx, sy, watts, kelvin(k), math.radians(spread)
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (Vector(to) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def plane(name, size, loc, to, mat, seen=True):
    x, y = size[0] / 2, size[1] / 2
    o = mesh(name, [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)], [(0, 1, 2, 3)], [mat])
    o.location = loc; o.rotation_euler = (Vector(to) - Vector(loc)).to_track_quat("Z", "Y").to_euler()
    o.visible_camera = seen
    return o


# ------------------------------------------------------------------ build
d = np.load(a.swirl)
v = d["v"] / 1000
fr = mesh("Froyo", np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1), d["f"], [froyo()])
fr.rotation_euler = (0, 0, math.radians(a.turn))
build_cup()
if a.clay:
    g = Mat("Clay", Base_Color=(0.45, 0.45, 0.45, 1), Roughness=0.6)
    fr.data.materials.clear(); fr.data.materials.append(g.m)

bpy.ops.mesh.primitive_plane_add(size=1); top = bpy.context.object; top.scale = (1.8, 0.62, 1); top.location = (0, 0.08, 0)
bpy.ops.object.transform_apply(scale=True); top.data.materials.append(marble().m)
plane("Wall", (4, 2.4), (0, 0.62, 0.6), (0, -1, 0.6), plaster())

aim = (0, 0, 0.10)
# key: 40 cm softbox, high, behind left: it rakes the grooves and shines through the thin edges
area("Key", (-0.40, 0.38, 0.52), aim, 0.40, 0.40, 15.0, 5000)
area("Strip", (0.42, 0.34, 0.30), aim, 0.05, 0.45, 1.3, 6000)
# the wall behind gets its own light, as in the current render
area("Room", (0.35, -1.1, 1.25), (0, 0.4, 0.15), 1.3, 0.9, 7.5, 4600)
area("Front", (-0.55, -0.85, 0.45), aim, 0.7, 0.7, 1.7, 5000)
card = Mat("Card", Base_Color=(0.86, 0.85, 0.83, 1), Roughness=0.9)
plane("Bounce", (0.42, 0.42), (0.27, -0.24, 0.17), aim, card, seen=False)
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = lin("#cfc8be"); bg.inputs[1].default_value = 0.11

# ------------------------------------------------------------------ lens
cam = bpy.data.cameras.new("Cam"); co = bpy.data.objects.new("Cam", cam); sc.collection.objects.link(co); sc.camera = co
views = {   # target, distance, elevation, azimuth, lens, f-stop, aspect
    "hero": ((0, 0, 0.078), 0.66, 17, 0, 90, 5.0, 1.25),
    "macro": ((0, 0, 0.104), 0.52, 17, 0, 100, 8.0, 0.8),
    "side": ((0, 0, 0.104), 0.52, 14, 100, 100, 11.0, 0.8),
    "back": ((0, 0, 0.104), 0.52, 14, 220, 100, 11.0, 0.8),
}
tgt, dist, el, az, lens, fs, asp = views[a.view]
el, az = math.radians(el), math.radians(az)
co.location = Vector(tgt) + dist * Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
co.rotation_euler = (Vector(tgt) - co.location).to_track_quat("-Z", "Y").to_euler()
cam.lens, cam.clip_start = lens, 0.01
cam.dof.use_dof = True; cam.dof.aperture_fstop = fs; cam.dof.aperture_blades = 9
cam.dof.focus_distance = dist - 0.030                # the front of the swirl

r = sc.render
r.engine = "CYCLES"; r.resolution_x, r.resolution_y = a.width, int(a.width * asp)
if a.crop:
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_min_y, r.border_max_x, r.border_max_y = map(float, a.crop.split(","))
c = sc.cycles
c.samples, c.use_denoising, c.use_adaptive_sampling, c.adaptive_threshold = a.samples, True, True, 0.012
c.max_bounces, c.diffuse_bounces, c.transmission_bounces = 12, 6, 6
c.caustics_reflective = c.caustics_refractive = False
prefs = bpy.context.preferences.addons.get("cycles")
if prefs and sys.platform == "darwin":
    prefs.preferences.compute_device_type = "METAL"; prefs.preferences.get_devices(); c.device = "GPU"
sc.view_settings.view_transform = a.transform
try:
    sc.view_settings.look = a.look
except TypeError:
    pass
sc.view_settings.exposure = a.exposure
sc.view_settings.use_white_balance = True            # the camera is balanced for the room, so white paper reads white
sc.view_settings.white_balance_temperature = a.wb
sc.view_settings.white_balance_tint = 6
r.image_settings.file_format = "PNG"; r.filepath = os.path.abspath(a.out)
bpy.ops.render.render(write_still=True)
