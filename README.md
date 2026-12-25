# Ilios Froyo: the pour, the cup, and the topping bar

A client concept site for **Ilios Froyo** (organic Greek frozen yogurt, 1355 Old Northern Blvd, Roslyn NY).
Everything is generated from code: the models, the textures, the gold sun emblem, the froyo, the toppings and the
renders. No stock images, no AI images.

What the shop actually serves, how its room is laid out and the order of its topping bar are in
[`docs/ILIOS-FIELD-NOTES.md`](docs/ILIOS-FIELD-NOTES.md) (researched from the shop's and customers' TikToks and
local press, October 2026). The site follows those notes.

Picking this up? Start with [`HANDOFF.md`](HANDOFF.md): where things stand, what is open, how to check a change.

## What's in here

```
site/                       the website: plain HTML + ES modules, no build step (three.js r169 vendored)
  index.html                page, styles, copy
  main.js                   the hero: machine, room, flavor picker, scroll timeline, camera
  pour-lay.js               the pour: how the rope hangs, lands, necks and snaps (no three.js, also runs headless)
  pour-light.js             its path-traced light, read back per vertex (assets/pour)
  pour-sim.js               the older simulated pour, now a fallback
  pour.js                   draws the rope as star-ridged soft serve, scrubbable both ways
  froyo.js / shade.js       the six flavours and the soft-serve material (wrapped light, pores, twist, bean specks)
  cup.js / cup-dims.js      the real-size Ilios cup, built in code
  bar.js                    "Top it off": the topping bar, live (scene, utensils, physics, sauces, swipe mode)
  utensils.js               the serving tools: spoons, tongs, ladle, disher, clear scoop (shapes, steel/wood/clear materials, how each rests)
  cup-photo.js              the visitor's cup at the bar: the settled swirl and bowl, wearing path-traced pictures
  bowl-relief.js            the filled bowls: path-traced pictures projected onto relief built from their depth maps
  bar-heap.js               the bowl shapes, and plain live heaps (only used if the pictures are missing)
  bar-pieces.js             topping materials, loader for the modelled pieces, procedural fallbacks
  post.js                   the bar's ambient-occlusion pass and tone mapping
  bar-list.js               plain-text bar list, used when WebGL is off
  2/                        option two: the whole site with no 3D (one HTML file + img/), see below
  assets/models/            machine, room, cup materials, topping-v2 pieces (glTF, meshopt)
  assets/bowls/             every filled bowl from three angles (webp), its depth (bin) and the lens they were shot with
models/                     the same GLBs for use elsewhere (plus Draco versions)
renders/                    Cycles product renders
docs/ILIOS-FIELD-NOTES.md   flavors, toppings, store layout, directions, sources
source/
  toppings/                 the topping pieces: a signed-distance modelling kit, one module per family (see its README)
  build_toppings.py         builds the pieces that fall into the cup into a packed GLB
  bowls/                    fills the bowls with physics and photographs them: hd, settle, soft, contents, shoot, develop
  pour/                     the line the pour is laid along, and its light: path, stages, bake, pack
  dev/bowls.mjs             photographs bowls of the live bar; dev/bar_add.mjs adds toppings and photographs the cup
  dev/bar_undo.mjs, flavours.mjs, heroscroll.mjs, tools.mjs
                            checks and pictures of the bar and the hero (see HANDOFF.md)
  dev/pieces.mjs            renders the pieces lab (site/_pieces.html) to a PNG, for judging pieces
  validate_pour.mjs         headless checks on the site's pour -> physics_report.json
  build.py / tex.py         Blender: cup, machine, room, materials, textures -> GLB
  toppings.py               the first, simpler topping pieces (toppings.glb, now only a fallback)
  render.py                 Cycles product renders
  still/                    the photoreal froyo still: settled swirl + Cycles (see "The still")
  clearance.py              dispenser clearance check (written against the earlier baked pour)
  mpm.py, validate.py, bake_web.py, analyze.py, sim.py
                            earlier pour pipelines (MLS-MPM bake, elastic rope), superseded; kept for reference
```

Preview locally (it has to be served; opening `index.html` from disk won't load the models):

```
cd site && python3 -m http.server 8080
# open http://localhost:8080
```

## Option two: `site/2/` (no 3D)

A second, complete version of the site to pitch side by side with the 3D one, served at `/2/`. One small WebGL moment, the cup's turn. The shop is
named after the sun and opens at five, so the page is one evening there: golden hour in the hero, orange along the
topping bar, olive at the warm station, night at Visit, and the sun again in the footer. The headings follow a visit:
Pull (flavors), Top (toppings), Weigh. One typeface, Commissioner, a flared Greek and Latin family.

- `site/2/index.html` holds the page, styles and script (no build step, no libraries).
- **Daily edits** are in the HTML: each flavor is one `<li class="fl">` (`data-key` picks the cup, `data-sky` the colour
  behind it); add `class="soon"` to a topping that's not out today. Usual hours live in `HOURS` in `site/hours.js` (shared with the main page) and in the
  hours list on each page. **Holidays and one-off days** go in `HOLIDAYS` right below it (and in the JSON-LD at the top of both pages, for Google); past dates drop off by
  themselves. The headline ("at five"), the open/closed text, the countdown to the next opening and the sun's arc all follow these and the clock in New York.
- **Pictures:** `img/cups/` are the path-traced cups from `site/assets/cup/` cut out by their own meshes, all in exactly
  the same place, so revealing one over another reads as a pour. `img/bowls/` are the bar's bowls from
  `site/assets/bowls/`. To rebuild both, serve the site, then `node source/site2/cutouts.mjs DIR` and
  `python3 source/site2/pack.py DIR`.
- **The menu:** `site/2/menu.js` and `menu.css`, the layered drawer from the menu-navigations set: sheets of colour fall from the top,
  golden hour to night. Links and sheet colours are in `index.html` at `layered(`; the same links are in the footer. `index.html`'s script is a
  module, so undeclared variables are errors.
- **The turn:** picking a flavor pours it in while the cup makes one full turn and the colour spreads, all in `TIME` (900 ms).
  `site/2/spin.js` draws the real swirl and cup only during the turn, and matches the still picture at both ends. Without WebGL,
  or with reduced motion, the plain pour runs instead. `source/site2/spin.py` makes its data (`img/cups/spin.*`) from the settled
  swirl, which is not in the repo (see "Things that will bite" in HANDOFF.md).
- **Our story** uses the shop's own Instagram pictures and logo, `site/assets/shop/` (see "The shop's pictures" below). `og.jpg` is a shot of the hero.
- The other loose pictures in `site/2/img/` are from the first design and no longer used; the suns in them are not the shop's logo.
- **Before launch:** make `og:image` absolute.

## The hero: the pour

Screen one is the shop's station: the machine in its limewash niche with the gold sun on the wall. Pick one of the
six flavors on the machine signs (Sweet Harbor Coffee, Coffee + Vanilla Bean twist, Organic Vanilla Bean, Raspberry,
Raspberry + Vanilla Bean twist, Organic Original Tart). The header sign re-letters for the machine that pours it, and
the matching handle pulls. Then pull, either by dragging the handle or by scrolling. The rope of froyo leaves the
star spout, bends and falls, and lands in the cup, which circles under the spout so the coils are laid in rings,
fills the cup in layers, builds the swirl over the rim, then the valve closes, the cup drops away and the tail
breaks and curls into the tip. Scrolling back runs it backwards exactly.

**How it moves** (`site/pour-lay.js`, about 0.1 s on page load):

- The line the rope ends up on is given, not simulated: `source/pour/path.py` writes a layer round the bottom of the bowl, a turn piled up
  in the middle, and then the approved swirl from the still (`source/still/swirl.py`) with the sag it settled to. So the hero ends in the same
  swirl the topping bar starts from.
- What is worked out is how it gets there. The rope leaves the spout straight down and touches down along the coil it is making; it is thin in
  the air and swells to its laid thickness as it lands (same volume). The hand keeps the spout about 2 cm over the coil and its cap out
  of the cup, slows for the plume, and draws it up.
- The valve shuts, the spout rises, and the rope still hanging is drawn into a neck and snaps. What is left turns over from the base up into
  the hook in about a second.
- Recorded at 240 Hz, only the nodes still moving, so any scroll position is an exact state, forwards or back.
- `site/pour-sim.js` is the older, fully simulated pour (a chain of nodes with contact). The page uses it only if `path.json` can't be fetched.

**How it's drawn** (`site/pour.js`): an 8-point star cross-section swept along the rope, round in the air and wider and lower once it lands.
The ridges roll once round the rope per turn, wander a little, and no two are the same height.

**How it's lit** (`site/pour-light.js`, `site/froyo.js`): the soft light is path-traced ahead of time at 47 moments of the pour, inside the real
machine, room and cup (`source/pour/bake.py`), with bounces between coils and a little spread inside the paste. It is stored by place on the
rope (`site/assets/pour/light.webp`, node across, angle down) and faded between moments. One file serves every flavour: it holds light for
froyo that keeps 94, 65 and 30% of what falls on it, and the shader picks between them per colour. Only the shine is live, patchy
as on the real thing; grain and vanilla seeds ride in the paste. Without the file the froyo is lit live, as it used to be.

To change the shape or the light: `path.py`, then, with the site served on :8080, `node source/pour/stages.mjs DIR`, `python source/pour/bake.py
DIR 0,1,...,46 --spp 160` (split over the cores), `python source/pour/pack.py DIR site/assets/pour`. The page checks that light and rope belong together.

**Checks:** `node source/validate_pour.mjs physics_report.json` runs the same code and fails if the rope stretches over 5%, any coil ends up
outside the paper or under the floor, the spout's cap enters the cup, anything jumps, the swirl height is off, or scrubbing isn't exact
(`--fallback` checks the simulated pour). Current result: 585 nodes, 1.23 m of rope, stretch p99 0.7%, peak 6.7 cm over the rim, pass.

**The cup** (`site/cup.js`): the shop's white paper bowl, measured off photos of its own servings: 11.6 cm across the rolled
rim, 6 cm deep, a gentle taper, with the gold sun and ILIOS FROYO printed straight onto the paper (`source/cup/emblem.py`).

## The cup at the bar: `source/cup/`

The cup you carry along the topping bar wears path-traced pictures of itself. The swirl and the bowl are real meshes; each point
looks itself up in a picture taken from the bar's own eye point (`site/cup-photo.js`), so the froyo keeps its translucency and
soft shadows, still turns and hides things properly, and the picture stays stuck to it when a scoop presses it down. Toppings
cast soft shadows into it through a height map. If any of it is missing, the bar falls back to the drawn cup and the poured rope.

```
python source/still/swirl.py served swirl.npz --tau 330 --time 0.09        # about 2 min
python source/cup/shoot.py swirl.npz shots cup,coffee,coffeetwist,vanilla,raspberry,raspberrytwist,tart --w 1000 --spp 48
python source/cup/pack.py swirl.npz shots site/assets/cup
node source/dev/bar_add.mjs out.png none 1440 800 own raspberrytwist       # look at it with the page's camera
```

## The still: `source/still/`

A photoreal still of the plain swirl (`renders/cup-still.jpg`), rendered offline in Cycles. The site doesn't use it.

```
pip install bpy numpy scipy numba scikit-image      # Python 3.13, bpy 5.3
python source/still/swirl.py served swirl.npz --tau 330 --time 0.09    # ridged solid, then settling (about 2 min)
python source/still/check_swirl.py swirl.npz        # closed, one piece, inside the paper, clear of the rim
python source/still/still.py swirl.npz out.png --width 1200 --samples 72
```

- **The swirl's path** is drawn, not simulated, after photos of the shop's own cups: a chunky fold or two, then one
  thick ridged plume that leans over into a small hook (`served_rope`; `FOLDS` and `PLUME` set its shape, `SEED` the
  hand's wobble). To use the site's pour simulation instead:
  `node source/still/pour_dump.mjs rope.json`, then `swirl.py rope.json swirl.npz --tau 250 --time 0.17`.
- **Settling:** the laid swirl is treated as a yield-stress foam (620 kg/m3) in a 3D material-point simulation.
  Under its own weight it flows only where the load passes the yield stress. `--tau` sets how firm the froyo is. At 330 Pa
  the folds hold and the plume's tip sags about 4 mm; the simulated pour slumps at 250 and visibly melts at 145.
- **Set by hand, not simulated:** the plume's taper and hook, and the drag lines and tears in the ridges.
- **Material:** random-walk subsurface scattering at 1.5 mm, with uneven wet and frosted patches.
- The cup, emblem, marble and wall are the site's own.

## Top it off: the topping bar

`site/bar.js` loads as you near it. It is the shop's line (see the field notes): one long quartz counter behind a low
glass guard, the bowls in two staggered rows in the order you meet them after the machines, then the warm station,
then the register under the gold sun. Your cup sits on the counter in front of the glass, the way it does in the
shop, and scrolling slides it down the line. The strip at the top (Fruit, Candy & Crunch, Warm, Pay) shows where
you are.

- **33 toppings**, each clickable where it sits. Fresh fruit and sauce: strawberries, golden mango, granola (nut
  free, gluten free), dates, fresh figs, raspberry sauce, kiwi, blueberries, green grapes, honeydew, coconut,
  pineapple. Candy and crunch: gummy bears, M&M's, rainbow sprinkles, brownie bites, rainbow cookies, chocolate
  chips, chocolate sprinkles, Rice Krispies treats, Oreo crumble, mini cookies, Biscoff cookies, cookie dough,
  sour strips, gummy worms, chocolate chunks. Warm: pistachio kataifi (the thick filling in its skillet, served with
  a disher), Nutella, Biscoff cookie butter, cinnamon rolls (mini rolls in icing), honey, olive oil + sea salt.
- **Each one has its own utensil** (wooden spoon, tongs, scoop, soup spoon, ladle, disher, the honey jar, the oil
  jug). Click and it dips into the bowl, lifts a serving, carries it over the cup and tips it in.
- **In order.** Toppings go on in the order you click, on top of what's already there. Nothing is redone: a
  drizzle added last runs over the toppings already on.
- **The food is modelled, not decorated boxes** (`source/toppings/`, 29 families, 183 pieces). Each piece is a signed
  distance field meshed with marching cubes, so every vertex knows its depth below the original skin and is coloured
  by it: a strawberry is a whole seeded berry cut by planes (dice, wedges, halves, slices), with red flesh and a pale
  core on the cut faces; kiwi shows its core, rays and a ring of seeds; gummy bears are smooth unions of ellipsoids
  with glossy translucent jelly; M&M's carry the printed "m"; rainbow cookies have their seven layers; the cinnamon
  rolls have a spiral and pooled icing; kataifi and coconut are swept strands and ribbons. Every variant of a family
  is different (size, cut, ripeness). One shader per surface class (matte, wet fruit, candy shell, chocolate, jelly)
  adds gloss, a micro bump and light passing through thin or translucent parts.
- **Bowls are filled by physics, then photographed.** Finer versions of the same pieces are poured into each bowl and left to
  come to rest (`source/bowls/`): Blender's rigid bodies for chunky pieces, a small soft-body solver for worms, sour belts,
  coconut and sprinkles. Each full bowl is then path-traced in Cycles from three places along the line, with light passing
  through fruit and gummies, and saved with its depth. The page turns the depth into a surface, projects the pictures back
  onto it and blends them by where you stand (`site/bowl-relief.js`), so bowls turn as you walk past and the spoons stand
  in the food. The pictures are linear light and go through the page's own tone mapping. They load as you approach.
  What falls into the cup is still real geometry, 184 pieces in one 4.3 MB file (`source/toppings/pack.py`).
- **Lighting:** one warm key light with a soft shadow, a cool rim from behind, a little sky and room reflection, and a
  screen-space ambient-occlusion pass (`site/post.js`) for the contact shadows in every crease. The glass guard is a
  reflection-only layer: clear glass has no body colour, and it used to veil the bowls behind it. Weak devices drop
  the AO, then the soft shadows, by themselves.
- **Physics in the cup:** pieces fall onto the froyo's real surface (a height map of the simulated swirl), slide off steep
  spots, never perch on another piece's tip, and stay inside the paper. Sauces are laid along the spoon's path,
  sag between high points under gravity and run down where the swirl is steep, with drips. The pistachio dollop
  presses the swirl's tip down and slumps over it. Undo and Start over rebuild the surface.
- No WebGL: the bar becomes a plain list of everything on it, by station.

## Everything else on the page

Under the bar: the warm toppings and the whole bar as a list, a flavor picker ("Pour this one" goes back to the machine with that flavor),
our story, whether the shop is open with a countdown and hours, questions, and the footer. All of it is `site/page.js`, which works without
WebGL. Open/closed, the countdown and the holiday hours come from `site/hours.js`, shared with `/2/`.

**The shop's pictures** (`site/assets/shop/`): the logo and four Instagram posts, cut out of screenshots by `source/shop/pictures.py` (the
screenshots are not in the repo). `logo.webp` is also the sun on the wall, on the machine's sign and behind the register (`wallLogo` and
`setSign` in `main.js`), in place of the models' redrawn suns, whose rays were wavy. Ask the shop for the original files and for its
permission before launch: the ruins and palm pictures may be stock or someone else's work.

- Rendered live in WebGL (three.js r169, vendored in `site/vendor/three`, MIT). No video files.
- Scroll is eased (frame-rate independent) and the render loop rests once it catches up.
- Phones get the same scenes with portrait framing. On a phone the topping bar is one screen tall and you move along
  it by swiping left and right (the counter follows your finger and coasts), the way you'd walk the line, instead of
  scrolling down to go right; the station strip jumps between sections. Reduced motion gets the finished frame with
  no scrubbing. If WebGL fails, the hero shows a still render and the bar shows its list.

## Using the models elsewhere

The GLBs in `models/` are glTF 2.0 with PBR materials (metal/roughness, clearcoat, sheen, normal maps) and drop into
three.js, `<model-viewer>`, Babylon, Spline, Framer and Webflow (via model-viewer). Scale is real-world metres, Y up,
front facing +Z.

```html
<script type="module" src="https://unpkg.com/@google/model-viewer@3.5.0/dist/model-viewer.min.js"></script>
<model-viewer src="ilios-softserve-machine.glb" camera-controls shadow-intensity="1"
  environment-image="neutral" exposure="1.1" alt="Ilios soft-serve machine" style="width:100%;height:520px"></model-viewer>
```

| File | Node | What it is |
|---|---|---|
| machine | `HandleL` / `HandleC` / `HandleR` | draw handle pivots (left flavor, twist, right flavor). Rotate on X from 0 to 0.96 rad to pull |
| machine | `Spout0..2` / `SpoutStar0..2` | the three spouts; exit points are in `site/assets/pour-path.json` (`nozzlesMachine`) |
| machine | `SignFace` | the header sign (the site re-letters it per machine on a canvas) |
| cup | `Cup` / `Emblem` / `CupSeam` | the earlier, smaller cup model (6.2 cm tall). The site now builds the real-size cup in `site/cup.js` and only takes its materials |

## Regenerating the models

Needs Blender as a Python module (`pip install bpy==4.2.0 "numpy<2" pillow scipy` on Python 3.11), plus
`@gltf-transform/cli` for compression.

```
python source/tex.py   /tmp/tex
python source/build.py /tmp/tex /tmp/out
python source/render.py /tmp/tex /tmp/out cup_hero 128 1600     # also: cup_top, cup_macro, machine, machine_pull
npx gltf-transform optimize /tmp/out/ilios-softserve-machine.glb site/assets/models/ilios-softserve-machine.glb \
    --compress meshopt --texture-compress webp --texture-size 2048 --simplify false --flatten false --join false
```

The toppings that fall into the cup (needs `scikit-image meshoptimizer`), then the filled bowls (needs `bpy numba OpenEXR`
as well; the shoot takes about an hour on 4 cores and resumes where it stopped):

```
python source/build_toppings.py /tmp/full && cp /tmp/full.glb site/assets/models/toppings-v2.glb
export BOWL_CACHE=/tmp/bowls
python source/bowls/hd.py strawberry mango ...        # the fine pieces
python source/bowls/settle.py strawberry,mango,...    # rigid piles;  soft.py worms,sour,coconut,jimmies,sprinkles
PY=python source/bowls/shoot_all.sh /tmp/exr 4
python source/bowls/develop.py /tmp/exr site/assets/bowls
```

Keep `--flatten false --join false` for the machine (they would merge away the handle pivots). For the
pour, see "How it's lit" above.

## Before this goes to the client

- **Copy:** flavors, toppings, hours and owners are from the shop's own posts and signs and from local press (see
  the field notes). Flavors rotate (a banana rotation has been seen), so confirm the current list before launch.
- **Emblem:** the sun face is a faithful redraw of the cup, not the client's vector file. If they can send the real
  logo (SVG/AI), swap it into `tex.py` (`sun_emblem`) and rebuild.
- **Machine:** modelled from photos and videos of the shop's station. Faceplate stickers are generic stand-ins; no
  third-party logos are reproduced.
