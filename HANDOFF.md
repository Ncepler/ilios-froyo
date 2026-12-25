# Handoff

Where the project stands, for whoever picks it up next. How everything works is in [README.md](README.md); what the shop is
really like is in [docs/ILIOS-FIELD-NOTES.md](docs/ILIOS-FIELD-NOTES.md). Last updated 25 December 2026.

## State

On 25 December the main page was revamped (information sections, real logo and pictures) and the story section of `/2/` rebuilt around the
shop's own look. Both are on the work branch, waiting for the owner to look before publishing.

**Pushing to `main` publishes the site** (`.github/workflows/static.yml` puts `site/` on GitHub Pages). `main` was last updated
on 24 December with the new `/2/`; the Halloween page was deleted then, at the owner's request. Work happens on `claude/ilios-froyo-physics-tg8ol2`; push to `main` only when asked.

| Piece | Where | State |
|---|---|---|
| Photoreal still | `source/still/`, `renders/cup-still.jpg` | swirl approved |
| Toppings in the bowls | `source/bowls/`, `site/bowl-relief.js` | redone |
| Cup and froyo at the bar | `source/cup/`, `site/cup-photo.js` | redone, six flavours |
| The pour in the hero | `source/pour/`, `site/pour-lay.js`, `site/pour-light.js` | redone |
| Spoons, tongs, scoops | `site/utensils.js` | redone |
| Second page, `/2/` | `site/2/index.html`, `source/site2/` | redesigned and published 24 December |

## Open items

None of these has been asked for yet; the owner said "not now" to the first.

1. Granola and cookie dough are darker on the tool and in the cup than in their bowls. The falling pieces are lit live and the bowls are
   path-traced pictures, so the piece colours need matching (`site/bar-pieces.js`, `source/toppings/`).
2. Some bowls have a jagged edge where the food meets the rim, worst on the Nutella and Biscoff pans. It comes from the relief grid
   stretching across the step in depth (`site/bowl-relief.js`).
3. Never tried on a real phone, only at phone size in headless Chromium. Check that the pour and the bar run smoothly.
4. The raspberry ladle is steel. The field notes only say "ladle"; the owner has not confirmed it.
5. The hero's cup and machine are still lit the older, flatter way, which shows more next to the new froyo.
6. The still has no figs, granola or honey on it; mentioned, never requested.

"Before this goes to the client" in the README also still applies (flavour list, real logo file).

## What the owner wants

- Photoreal, judged by eye: render, open the picture, list what looks fake, fix it, repeat.
- The swirl natural, not "too perfect": one or two folds, then a leaning ridged plume with a small hook. **It is approved; don't reshape it.**
- No uniform gloss, floating pieces, cloned pieces or razor-sharp edges. Don't guess at the brand; follow the field notes.
- One piece at a time, then stop and show it. They asked for no multi-agent work. No pull request unless asked.

## Checking a change

Serve the site first: `cd site && python3 -m http.server 8080`. The scripts import Playwright from `/opt/node-tools/node_modules`.

| Command | Want |
|---|---|
| `node source/validate_pour.mjs` (and `--fallback`) | `"pass": true` (doesn't need the server) |
| `node source/dev/bar_undo.mjs` | 33 keys, `stuck` empty, all differences 0, errors 0 |
| `node source/dev/flavours.mjs DIR` | six pictures, `same: true` |
| `node source/dev/heroscroll.mjs PREFIX 1400 900 0.45 0.6 0.7 0.79` | look at the pour |
| `node source/dev/tools.mjs DIR kiwi,nutella` | look at a tool through a serving |
| `node source/dev/bowls.mjs DIR key,key` / `bar_add.mjs` | look at a bowl / the cup with toppings on |

## Things that will bite

- **Pour light and pour path belong together.** Change `pour-lay.js` or `path.json` and `light.webp` no longer fits. The page then lights the
  froyo live instead of failing, so it is easy to miss. Rebake with stages, bake, pack (README, "The hero: the pour").
- **The bake's inputs are not in the repo** (too big). `path.py` needs the swirl twice, settled and unsettled, with the same voxel size:
  `swirl.py served settled.npz --tau 330 --time 0.09` and `swirl.py served unsettled.npz --no-settle`. The raw light (`light*.npy`)
  is not kept either, so even a change to `pack.py` alone means a full bake.
- The bake needs `embreex`. Blender was far too slow for this one.
- The light was traced for the middle spout and is used for all six flavours.
- `utensils.js` keeps one shape per kind of tool in a cache shared by every bowl; the keys must not clash (`spoon:` prefix), or the whole
  bar fails to load.
- The bar's bowls look stretched from camera angles the visitor never gets; judge them from the page's own camera.
