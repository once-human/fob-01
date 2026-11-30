# FOB-01

A paper-and-board key fob that turns an old smartwatch into a small companion you carry around.

The watch inside is a Fire-Boltt BSW051 running FOB OS, my own firmware, which shows a pair of animated eyes in place of a watch face. The strap is gone. FOB-01 is the case that turns it from "a watch without a strap" into an object: something you clip to a bag or a belt loop, hand to someone so they can tap their phone on it, or fidget with while you wait.

Everything is cut by hand from printed templates: card, 2 mm mount board, and a little orange chart paper. No 3D printer, no glue gun, no screws. The screws you see are printed.

**Live preview:** the `site/` folder. Drag the fob to spin it, switch between the assembled view, the empty case, the exploded layers and the back, and open the design review.

---

## What it looks like

- **Pebble body, 49.9 × 68.9 × 14 mm.** It hugs the watch: 3 mm of wall on the left, 4.5 mm on the right where the thumb dish needs material. The bottom-left corner is the softest (R16) and carries the visual weight; the other corners tighten to R12, R8 and R10. The asymmetry is what stops it looking like a watch case.
- **A ring that grows out of the top.** It's 15 mm across with a 7 mm hole, centred on the top edge. The charcoal back layers form the ring, and the next two layers shoulder up into it, so it rises out of the body rather than sitting on it like a tab. The hole sits a little low, which leaves a thick 4.75 mm band at the top where the load pulls.
- **A gate where nothing hangs.** A 1.6 mm gap enters the hole at 4:30 and climbs 30° up to the outside. Whatever you hang rides at 12 o'clock; to get out it would have to drop and then climb, so a cord squeezes in on purpose and stays in.
- **A thumb dish shaped like a thumb.** A 36 mm long, shallow lens along the right edge that fades out smoothly at both ends, about 2 mm deep where the thumb tip lands. Its deepest point climbs 4 mm from back to front, so your thumb lies across the edge at a natural angle. A printed hairline traces it on the front.
- **The button at the bottom of the dish.** The dish leads your thumb straight down to the watch's own button, through a 7 × 6 mm window in the wall.
- **Two-tone edge.** The back half is charcoal, which hides blue dye rubbing off denim. The front half is off-white. Orange shows up only on the ring face, where you hook it. A 0.6 mm step at the colour change keeps the line crisp.
- **A window sized to the display, not the glass.** 35 × 41 mm. The whole touchscreen stays usable, and the case covers the watch bezel, so it reads as one object.
- **Printed details.** Two small screws and `FOB-01` on the front. A tap mark right over the NFC tag (which sits flush in its own well), plus serial number and revision, on the back.
- **Every layer does something.** Depth for the watch, the soft stepped edge, a slice of the thumb dish, the button window, the ring and its shoulders, the NFC well, the colour split. None of them is just padding.

## Building one

You need:

- The cut sheet, `site/print/fob-01-revF-cut-sheets.pdf`: all 12 pieces on one A4 page, in stacking order (left to right, top to bottom), with the front and back faces already printed. Cut the pieces out roughly, glue each onto its material, then cut on the line. The labelled cutting template, `site/print/fob-01-revF-template.pdf`, has the same parts with names and dimensions. Print at **100% / actual size**. Check with a ruler that a part measures 49.9 mm across before cutting.
- Charcoal card and off-white card, 250 to 300 gsm.
- 2 mm mount board: three charcoal layers and three white.
- A scrap of orange chart paper.
- A craft knife with a fresh blade, a steel ruler, a cutting mat, a glue stick and Fevicol.

Then:

1. **Measure your watch, inside its cover:** width, height and thickness, plus where the button sits. The template is drawn for 42 × 50 × 13 mm with the button at mid-height. If yours is different, regenerate the template first (see below). 1 to 2 mm off and the watch won't fit.
2. **Test the NFC sticker** against the back of the watch with your phone before you glue anything. The battery sits right behind it. If the phone won't read it, use an anti-metal NFC tag.
3. **Cut every part.** Stick the printout to the board with low-tack tape. Cut the inside shapes first and the outlines last, using 3 or 4 light passes, not one hard one.
4. **Glue the orange skin onto layer L4's ring face**, then soak the ring and the hole wall in watered-down Fevicol.
5. **Stack the wall layers L3 to L10 around the watch.** Wrap the watch in one layer of paper first, so it aligns the layers for you and still slides out afterwards. Glue them and press under books for 15 minutes.
6. **Glue the two back cards (L1, L2)** and let everything dry hard.
7. **Take the paper wrap off, drop the watch in so its button sits in the window, and glue L9 to L11.** Sand the dish smooth. One light pass with a nail file on all the edges makes the stepped layers read as one soft curve.

Sheet 3 of the template has every dimension and the full stack order.

**Or print the parts with the details already on them.** `site/print/fob-01-revF-print-set.pdf` is three A4 cut sheets, drawn like a working drawing: construction lines, dimensions, cut-order bubbles, waste hatched. Every part carries its own printed details, so nothing is drawn on by hand afterwards.

| Sheet | Print on | Parts |
|---|---|---|
| 1 | off-white card | the front L11 with its screws, `FOB-01` and dish hairline, a spare L11, then L9 and L10 |
| 2 | white card (the sheet prints its own charcoal) | the back cards L1 and L2 with the TAP mark, serial and revision, the orange ring skin, a stack section and the build steps |
| 3 | plain paper, glued onto 2 mm board | the wall layers L3 to L8 |

Print it at 100%, then check the 50 mm bar on each sheet. `tools/make_print_set.py` rebuilds it from the same geometry.

## Making it fit your watch

The whole case is generated from a few numbers at the top of `tools/make_revF.py`:

```python
WC_W, WC_H, WC_T = 42.0, 50.0, 13.0   # watch + cover: width, height, thickness (mm)
DISP_W, DISP_H = 29.0, 35.0           # visible display area
BTN_Y, BTN_H = 0.0, 8.0               # button height from centre, button size
```

Change them and run:

```bash
pip install -r tools/requirements.txt
cd tools && python3 make_revF.py
```

You get a new `fob-01-revF-template.pdf`, a `revF.json` with every layer as geometry, and a printout of the checks: footprint, thickness, the thinnest wall, and how far the front lip overlaps the watch.

`tools/render_frames.py` re-renders the 360° images the preview page uses. It needs Playwright and Chrome.

## The Blender model

`blender/fob-01-revF.blend` is the 3D-printed FOB-01 in Blender (5.3). The paper build needs eleven layers because card and board only come flat. A printer doesn't have that limit, so the printed version is **two parts**, plus a coat of paint:

| Part | Colour | What it does |
|---|---|---|
| Back shell | charcoal | floor, ring and gate, shoulders, NFC well, the lower half of the dish and the grip grooves |
| Front shell | off-white | the window lip, the upper walls, the rest of the dish, the 0.6 mm colour reveal |
| Ring face | orange paint | masked with tape on the back shell, two thin coats, where your finger hooks it |

The NFC tag (a 25 mm NTAG215 sticker) lies in a 0.4 mm well in the back shell's floor. There's 0.8 mm of plastic behind it, and the watch holds it down from the front, so it needs no part of its own.

Every outline is the generator's exact one from `tools/make_revF.py` (1 unit = 1 mm). The thumb dish is one smooth surface through the paper version's steps. The outside edges are rounded (1 mm on the back, 1.5 mm on the front). The screws, `FOB-01`, TAP mark, serial and revision are printed on as decals. The watch sits inside in its cover, with its crown in the window and the eyes on screen. The eleven paper layers are kept in the excluded collection *Paper prototype* for comparison.

Open it and press **Allow Execution** once if Blender asks. Then, in the 3D viewport (or the **FOB-01** tab in the N sidebar):

| Key | View |
|---|---|
| `1` | the case on its own |
| `2` | case + watch, eyes on |
| `3` | the two shells pulled apart, the NFC tag and the watch between them |
| `4` | the back: TAP mark, serial, revision |
| `Space` | a 12 s turntable orbit; the eyes blink and drift while it plays |

The scene is set up for a 9:16 story (1080 × 1920, 30 fps): a paper backdrop sweep, softbox and rim lights, and a 100 mm camera that pulls back when the parts spread. Render with EEVEE, or switch to Cycles for the final.

**Change the size:** edit the numbers at the top of `tools/make_revF.py`, then run `blender/build.sh`. It regenerates the geometry and rebuilds the `.blend`.

**Printing it:** `blender/print/` has one STL per part, already laid flat for the bed: the back shell on its back, the front shell face down. Both are closed solids. The orange is paint, so it isn't in the STLs. A few numbers changed for FDM at 0.2 mm layers:

- **14.8 mm thick, not 14.0.** The floor is 1.2 mm so there's still 0.8 mm of plastic under the 0.4 mm NFC well, and the front lip is 0.8 mm (four layers) instead of three cards.
- **The pocket stays 12.8 mm deep**, so the 13 mm watch cover still squeezes in by 0.2 mm and doesn't rattle.

The watch drops into the back shell and the front shell closes over it at the colour line, the same order as the paper build. Still open: how the two shells hold together (glue for now; a snap or two screws later), and a test print to check the fit.

## How it got here

FOB-01 went through six revisions in one afternoon. Each was judged against a written design review: purpose, size, how it sits in the hand, how it hangs, how it survives being paper, and whether anyone would actually keep carrying it after a week.

| Rev | What it was | Why it changed |
|---|---|---|
| A | A big pebble with a thumb rest and a carabiner-style hook | 57 × 88 mm. Too big: it felt like a heavy case around the watch |
| B | A slim sleeve hugging the watch, with a small tab | Right size, but it just looked like a watch again, and the tab couldn't hold anything without a metal ring |
| C | An asymmetric pebble with an open D hook for belt loops | The body worked. The hook was boxy and carried too much of the size |
| D | Rev C's body with a small ring at the top-left corner | The ring sat on the side, and its gap was at the top, exactly where a hanging chain pulls, so it would slide out |
| E | Rev C's body, a ring growing out of the top centre, gate low on the side | The ring was right; the thumb dish was a small round bite that read as a hole, and some layers did nothing |
| **F** | **A thumb-shaped dish down to the button, ridges where the finger pushes back, and a job for every layer** | **This one** |

The design review for rev F is on the preview page, point by point, with the open items marked.

## What's still open

- **Charging.** Left out of this revision on purpose.
- **The watch dimensions are estimates** until measured. The same goes for the button position.
- **The NFC read** through the back is untested.
- **The button's depth:** it sits about 2.5 mm below the dish surface. Check your thumb reaches it comfortably.
- **How to hang it:** a carabiner straight through the ring turns the fob edge-on. Put a cord or split ring between them so the face points out.

## Repo layout

```
site/
  index.html        live 3D where the browser can draw it, pre-rendered 360° views where it can't, plus the design review
  3d.html           the live WebGL model on its own
  print/            cutting template, and the print set (3 A4 cut sheets with the details on the parts)
blender/
  fob-01-revF.blend the Blender model, lit and set up for a 9:16 orbit
  build_fob.py      builds the .blend from tools/revF_model.json
  fob_controls.py   keys 1-4 and the FOB-01 sidebar tab (embedded in the .blend)
  build.sh          regenerate geometry + rebuild the .blend
  print/            two STLs, one per printed part, laid flat for the bed
tools/
  make_cut.py       the one-page A4 cut sheet
  make_revF.py      the geometry: layers, checks, template PDF, model data
  make_print_set.py the print set PDF: cut sheets with the printed details on every part
  render_frames.py  renders the 360° frames for the preview
  build_site.py     builds the preview page from the model data and the frames
```

---

A personal design-engineering project by Onkar Yaglewad. Provided as-is; build one if you like it.
