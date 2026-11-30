"""FOB-01 rev F: the A4 print set for the paper build. 3 sheets, every part 1:1, each part carrying its own print.

    cd tools && python3 make_print_set.py      ->  ../site/print/fob-01-revF-print-set.pdf

Sheet 1  print on off-white card   L11 front (+ a spare), L9, L10
Sheet 2  print on white card       L1 back and L2, printed charcoal; the orange ring skin; stack order + build steps
Sheet 3  print on plain paper      L3-L8, stick onto 2 mm mount board and cut through

All geometry comes from make_revF.py, so it follows the watch numbers at the top of that file.
"""
import contextlib, io, math, os, sys

with contextlib.redirect_stdout(io.StringIO()):
    import make_revF as G                    # builds the geometry (and rewrites its own outputs, quietly)
from shapely import affinity
from shapely.geometry import MultiPolygon
from shapely.ops import unary_union
from reportlab.pdfgen import canvas
from reportlab.pdfgen.canvas import FILL_EVEN_ODD
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "print", "fob-01-revF-print-set.pdf")
PW, PH = A4[0] / mm, A4[1] / mm
MARGIN = 7.0
SHEETS = 3
DATE = "30.11.2026"

INK = (0.13, 0.13, 0.15)
CONSTR = (0.72, 0.72, 0.75)                # construction lines
NOTE = (0.38, 0.38, 0.42)                  # handwritten-style notes
CHAR = (0x2b / 255, 0x2c / 255, 0x30 / 255)
ORANGE = (1.0, 0x5a / 255, 0x1f / 255)

c = canvas.Canvas(OUT, pagesize=A4)
c.setTitle("FOB-01 rev F, A4 print set")
c.setAuthor("Onkar Yaglewad")
L = {l["name"]: l for l in G.L}
FB = G.full.bounds                          # x0, y0, x1, y1 of body + ring


# ------------------------------------------------------------------ drawing primitives (mm)
def P(x, y):
    return x * mm, y * mm


def path(g, ox, oy):
    p = c.beginPath()
    for poly in (g.geoms if isinstance(g, MultiPolygon) else [g]):
        for ring in [poly.exterior, *poly.interiors]:
            pts = list(ring.coords)
            p.moveTo(*P(ox + pts[0][0], oy + pts[0][1]))
            for x, y in pts[1:]:
                p.lineTo(*P(ox + x, oy + y))
            p.close()
    return p


def stroke_g(g, ox, oy, col=INK, w=0.3, dash=None):
    c.setStrokeColorRGB(*col); c.setLineWidth(w); c.setDash(dash or [])
    c.drawPath(path(g, ox, oy), stroke=1, fill=0)
    c.setDash([])


def fill_g(g, ox, oy, col):
    c.setFillColorRGB(*col)
    c.drawPath(path(g, ox, oy), stroke=0, fill=1, fillMode=FILL_EVEN_ODD)


def line(x0, y0, x1, y1, col=INK, w=0.3, dash=None):
    c.setStrokeColorRGB(*col); c.setLineWidth(w); c.setDash(dash or [])
    c.line(*P(x0, y0), *P(x1, y1))
    c.setDash([])


def text(x, y, s, size=6.5, font="Helvetica", col=INK, align="l"):
    c.setFillColorRGB(*col); c.setFont(font, size)
    {"l": c.drawString, "c": c.drawCentredString, "r": c.drawRightString}[align](*P(x, y), s)


def hatch(g, ox, oy, step=1.6, col=CONSTR, w=0.25):
    if g.is_empty:
        return
    c.saveState()
    c.clipPath(path(g, ox, oy), stroke=0, fill=0, fillMode=FILL_EVEN_ODD)
    x0, y0, x1, y1 = g.bounds
    c.setStrokeColorRGB(*col); c.setLineWidth(w)
    k = x0 - (y1 - y0)
    while k < x1:
        c.line(*P(ox + k, oy + y0), *P(ox + k + (y1 - y0), oy + y1))
        k += step
    c.restoreState()


def tick(x, y, s=1.1, col=INK):
    line(x - s, y - s, x + s, y + s, col, 0.45)


def dim_h(x0, x1, y, label, ext_from=None, col=INK):
    """Architectural dimension: extension lines, slash ticks, the number on top."""
    if ext_from is not None:
        for x in (x0, x1):
            line(x, ext_from, x, y - 1.2 if y < ext_from else y + 1.2, CONSTR, 0.2)
    line(x0 - 1.5, y, x1 + 1.5, y, col, 0.25)
    tick(x0, y, col=col); tick(x1, y, col=col)
    text((x0 + x1) / 2, y + 0.8, label, 5.8, "Courier", col, "c")


def dim_v(y0, y1, x, label, ext_from=None, col=INK):
    if ext_from is not None:
        for y in (y0, y1):
            line(ext_from, y, x - 1.2 if x < ext_from else x + 1.2, y, CONSTR, 0.2)
    line(x, y0 - 1.5, x, y1 + 1.5, col, 0.25)
    tick(x, y0, col=col); tick(x, y1, col=col)
    c.saveState(); c.translate(*P(x - 0.8, (y0 + y1) / 2)); c.rotate(90)
    c.setFillColorRGB(*col); c.setFont("Courier", 5.8); c.drawCentredString(0, 0, label); c.restoreState()


def bubble(x, y, s, r=2.1, col=INK, fill=(1, 1, 1)):
    c.setStrokeColorRGB(*col); c.setFillColorRGB(*fill); c.setLineWidth(0.35)
    c.circle(*P(x, y), r * mm, stroke=1, fill=1)
    text(x, y - 0.75, s, 5.6 if len(s) < 3 else 4.8, "Helvetica-Bold", col, "c")


def callout(px, py, tx, ty, lines, align="l"):
    """A leader from a point on the part to a short handwritten-style note."""
    c.setFillColorRGB(*NOTE); c.circle(*P(px, py), 0.35 * mm, stroke=0, fill=1)
    knee = tx - 2 if align == "l" else tx + 2
    line(px, py, knee, ty, NOTE, 0.25); line(knee, ty, tx - 0.6 if align == "l" else tx + 0.6, ty, NOTE, 0.25)
    for i, s in enumerate(lines):
        text(tx, ty - 0.9 - i * 2.6, s, 5.6, "Helvetica-Oblique", NOTE, align)


def wrap(s, n):
    out, cur = [], ""
    for w in s.split():
        if len(cur) + len(w) + 1 > n:
            out.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    return out + ([cur] if cur else [])


def construction(g, ox, oy, over=5.0):
    """Light construction lines that run past the part, and centre lines through the pocket and the ring."""
    x0, y0, x1, y1 = g.bounds
    for y in (y0, y1):
        line(ox + x0 - over, oy + y, ox + x1 + over, oy + y, CONSTR, 0.18)
    for x in (x0, x1):
        line(ox + x, oy + y0 - over, ox + x, oy + y1 + over, CONSTR, 0.18)
    dd = [7, 1.6, 1.2, 1.6]
    line(ox + x0 - 2, oy, ox + x1 + 2, oy, CONSTR, 0.2, dd)
    line(ox, oy + y0 - 2, ox, oy + y1 + 2, CONSTR, 0.2, dd)


def screw(x, y, d):
    r = d / 2
    c.setStrokeColorRGB(.45, .45, .47); c.setFillColorRGB(.84, .84, .85); c.setLineWidth(.25)
    c.circle(*P(x, y), r * mm, 1, 1)
    c.setLineWidth(.35)
    for ang in (40, 130):
        dx, dy = .62 * r * math.cos(math.radians(ang)), .62 * r * math.sin(math.radians(ang))
        c.line(*P(x - dx, y - dy), *P(x + dx, y + dy))


# ------------------------------------------------------------------ sheet furniture
def frame(n, title, sub, material):
    x0, y0, x1, y1 = MARGIN, MARGIN, PW - MARGIN, PH - MARGIN
    for (a, b, cc, d) in ((x0 - 3, y0, x1 + 3, y0), (x0 - 3, y1, x1 + 3, y1), (x0, y0 - 3, x0, y1 + 3), (x1, y0 - 3, x1, y1 + 3)):
        line(a, b, cc, d, INK, 0.5)                                  # frame lines overshoot the corners, like a hand-drawn sheet
    for i in range(1, 4):                                            # zone ticks outside the frame, 1-4 across, A-F down
        x = x0 + (x1 - x0) * i / 4
        line(x, y1, x, y1 + 2.5, INK, 0.3); line(x, y0, x, y0 - 2.5, INK, 0.3)
    for i in range(4):
        text(x0 + (x1 - x0) * (i + .5) / 4, y1 + 1.2, str(i + 1), 5, "Helvetica", NOTE, "c")
    for i in range(1, 6):
        y = y0 + (y1 - y0) * i / 6
        line(x0, y, x0 - 2.5, y, INK, 0.3); line(x1, y, x1 + 2.5, y, INK, 0.3)
    for i in range(6):
        text(x0 - 2.6, y1 - (y1 - y0) * (i + .5) / 6, "ABCDEF"[i], 5, "Helvetica", NOTE, "c")
    # heading
    text(x0 + 6, y1 - 10, f"FOB-01  ·  {title}", 13, "Helvetica-Bold")
    text(x0 + 6, y1 - 15.5, sub, 7.2, "Helvetica", NOTE)
    text(x0 + 6, y1 - 20.5, material, 7.6, "Helvetica-Bold", ORANGE if n == 2 else INK)
    # scale check: 50 mm with 10 mm ticks
    sx, sy = x1 - 62, y1 - 12
    line(sx, sy, sx + 50, sy, INK, 0.6)
    for k in range(6):
        line(sx + 10 * k, sy, sx + 10 * k, sy + (2.2 if k in (0, 5) else 1.2), INK, 0.4)
    text(sx + 25, sy - 3.4, "50 mm. Measure it. Print at 100 % / actual size", 5.6, "Helvetica-Oblique", NOTE, "c")
    # title block
    bw, bh = 104, 24
    bx, by = x1 - bw, y0
    c.setStrokeColorRGB(*INK); c.setLineWidth(0.45); c.rect(*P(bx, by), bw * mm, bh * mm)
    for yy in (by + 8, by + 16):
        line(bx, yy, x1, yy, INK, 0.25)
    for xx in (bx + 30, bx + 56, bx + 80):
        line(xx, by, xx, by + 16, INK, 0.25)
    text(bx + 2, by + 18.6, "FOB-01  key fob case for a Fire-Boltt BSW051", 7.6, "Helvetica-Bold")
    cells = [("PROJECT", "FOB-01", bx), ("REV", "F", bx + 30), ("SCALE", "1 : 1", bx + 56), ("SHEET", f"{n} / {SHEETS}", bx + 80)]
    cells2 = [("DRAWN", "O. Yaglewad", bx), ("DATE", DATE, bx + 30), ("UNITS", "mm", bx + 56), ("WATCH", "42x50x13 est.", bx + 80)]
    for row, yy in ((cells, by + 8), (cells2, by)):
        for lab, val, xx in row:
            text(xx + 1.5, yy + 5.6, lab, 4.6, "Helvetica", NOTE)
            text(xx + 1.5, yy + 1.8, val, 6.4, "Courier-Bold")
    # legend, bottom left
    lx, ly = x0 + 6, y0 + 18
    line(lx, ly, lx + 8, ly, INK, 0.3); text(lx + 10, ly - 0.9, "cut line", 5.6)
    c.setStrokeColorRGB(*CONSTR); c.setLineWidth(.25)
    for k in range(4):
        line(lx + k * 2, ly - 6, lx + k * 2 + 3, ly - 3, CONSTR, 0.25)
    text(lx + 10, ly - 5.4, "waste: cut away", 5.6)
    bubble(lx + 2, ly - 10.5, "1", r=1.7); bubble(lx + 6.5, ly - 10.5, "2", r=1.7)
    text(lx + 10, ly - 11.4, "cut order: inside shapes first, then the outline", 5.6)


def waste_of(name, g):
    w = unary_union([G.pocket, G.KEY_WIN, G.nfc_well, G.window]).intersection(G.full).difference(g)
    return w.buffer(-0.05).buffer(0.05)


def part(name, ox, oy, title, sub, note=None, mirror=False, fill=None, art=None, dims=False, cutcol=INK):
    g = L[name]["g"]
    w = waste_of(name, g)
    if mirror:
        g, w = affinity.scale(g, -1, 1, origin=(0, 0)), affinity.scale(w, -1, 1, origin=(0, 0))
    construction(g, ox, oy)
    if fill is not None:
        fill_g(g.buffer(0.9, quad_segs=8), ox, oy, fill)            # 0.9 mm bleed so a slightly-off cut never shows white
    hatch(w, ox, oy, col=(0.55, 0.55, 0.6) if fill is not None else CONSTR)
    if art:
        art(ox, oy)
    stroke_g(g, ox, oy, cutcol, 0.3)
    x0, y0, x1, y1 = g.bounds
    big = [p for p in (w.geoms if isinstance(w, MultiPolygon) else [w]) if not w.is_empty and p.area > 60]
    for p in big:
        pt = p.representative_point()
        bubble(ox + pt.x, oy + pt.y + (8 if name == "L11" else 0), "1")
    bubble(ox + x1 + 2.6, oy + y0 + 4, "2")
    if dims:
        dim_h(ox + x0, ox + x1, oy + y0 - 6.5, f"{x1 - x0:.1f}", ext_from=oy + y0)
        dim_v(oy + y0, oy + y1, ox + x0 - 6.5, f"{y1 - y0:.1f}", ext_from=ox + x0)
    ty = oy + y0 - (13 if dims else 6.5)
    text(ox + (x0 + x1) / 2, ty, title, 7.4, "Helvetica-Bold", INK, "c")
    text(ox + (x0 + x1) / 2, ty - 3.2, sub, 5.8, "Helvetica", NOTE, "c")
    if note:
        for i, s in enumerate(wrap(note, 52)):
            text(ox + (x0 + x1) / 2, ty - 6.2 - i * 2.5, s, 5.4, "Helvetica-Oblique", NOTE, "c")


# ------------------------------------------------------------------ printed faces
def front_art(ox, oy):
    for s in G.SCREWS_FRONT:
        screw(ox + s[0], oy + s[1], G.SCREW_D)
    text(ox + G.FOB_TXT[0], oy + G.FOB_TXT[1], "FOB-01", 5.5, "Courier-Bold", (.25, .25, .25), "c")
    hl = G.hairline()
    c.setStrokeColorRGB(.2, .2, .2); c.setLineWidth(.2 * mm)
    p = c.beginPath(); p.moveTo(*P(ox + hl[0][0], oy + hl[0][1]))
    for x, y in hl[1:]:
        p.lineTo(*P(ox + x, oy + y))
    c.drawPath(p, stroke=1, fill=0)


def back_art(ox, oy):
    cx, cy = G.TAP_C
    c.setStrokeColorRGB(.81, .81, .83); c.setLineWidth(.45)
    for r in G.TAP_R:
        c.arc(*P(ox + cx - r, oy + cy - r), *P(ox + cx + r, oy + cy + r), *G.TAP_ARC)
    text(ox + G.TAP_TXT[0], oy + G.TAP_TXT[1], "TAP", 6, "Helvetica-Bold", (.9, .9, .91), "c")
    text(ox + G.SN_TXT[0], oy + G.SN_TXT[1], "SN 0001", 4.5, "Courier", (.66, .67, .69), "c")
    text(ox + G.REV_TXT[0], oy + G.REV_TXT[1], "PROTO REV F", 4.5, "Courier", (.66, .67, .69), "c")


LIGHT_CUT = (0.72, 0.72, 0.75)              # cut line on top of the charcoal print

# ================================================================== sheet 1: front cards
frame(1, "front cards", "The off-white face of the fob. The print IS the finish: screws, FOB-01 and the dish hairline are on the part.",
      "PRINT ON: off-white card, 250-300 gsm, printed side up")
C1, C2, R1, R2 = 44.0, 142.0, 213.0, 101.0
part("L11", C1, R1, "L11  FRONT FACE", "off-white card 0.4  ·  printed side out", L["L11"]["note"], art=front_art, dims=True)
callout(C1 + G.X1 - 3.0, R1 + 4.0, C1 + 33, R1 + 18, ["thumb dish:", "the hairline traces it"])
callout(C1 + G.FOB_TXT[0] + 6, R1 + G.FOB_TXT[1] + 0.6, C1 + 33, R1 - 34, ["printed, not real:", "two screws + FOB-01"])
part("L11", C2, R1, "L11  SPARE", "same part, in case the window cut slips", art=front_art)
part("L9", C1, R2, "L9", "off-white card 0.4", L["L9"]["note"])
part("L10", C2, R2, "L10", "off-white card 0.4", L["L10"]["note"])
callout(C2 + G.X1 - 1.0, R2 + 2.0, C2 + 33, R2 + 18, ["each card steps in", "0.5 mm: a soft front edge"])
c.showPage()

# ================================================================== sheet 2: back cards + orange skin + build
frame(2, "back cards + ring skin", "Your printer lays down the charcoal, so plain white card works. Cut on the light line; the dark runs 0.9 mm past it.",
      "PRINT ON: white card, 250-300 gsm (charcoal card works too)")
C1b = 45.0
part("L1", C1b, R1, "L1  BACK FACE", "printed charcoal  ·  shown as seen from behind", L["L1"]["note"], mirror=True, fill=CHAR,
     art=back_art, cutcol=LIGHT_CUT, dims=True)
callout(C1b - G.TAP_C[0] - 4.5, R1 + G.TAP_C[1] + 3, C1b + 33, R1 + 22, ["TAP sits right over", "the NFC tag"])
part("L2", C2, R1, "L2", "printed charcoal  ·  seen from behind", L["L2"]["note"], mirror=True, fill=CHAR, cutcol=LIGHT_CUT)
callout(C2 - G.NFC_C[0] + 11, R1 + G.NFC_C[1] - 8, C2 + 33, R1 - 18, ["26 mm NFC well:", "test the tag with your", "phone before gluing"])

# orange skin, drawn inside a dashed ghost of L4 so it's clear where it goes
sk = L["SKIN_RING"]["g"]
ox, oy = C1b, 86.0
stroke_g(L["L4"]["g"], ox, oy, CONSTR, 0.3, [2, 1.5])
fill_g(sk.buffer(0.9, quad_segs=8), ox, oy, ORANGE)
stroke_g(sk, ox, oy, INK, 0.3)
bubble(ox + sk.bounds[2] + 3, oy + sk.bounds[3] - 2, "2")
text(ox + 0.75, oy + G.Y0 - 6.5, "ORANGE RING SKIN", 7.4, "Helvetica-Bold", INK, "c")
text(ox + 0.75, oy + G.Y0 - 9.7, "glue onto the ring face of L4 (dashed). Or cut it from orange chart paper", 5.8, "Helvetica", NOTE, "c")
callout(ox + 4, oy + G.HOLE_C[1] + 5.5, ox + 33, oy + 40, ["the only orange: where", "your finger hooks the ring"])

# stack order: a section through the fob, 4x thickness
sx, sy, sw, k = 124.0, 104.0, 30.0, 3.4
text(sx, sy + 14.0 * k + 9, "STACK  ·  back to front  ·  section, 3.4x in thickness", 6.4, "Helvetica-Bold")
tone = {"char_card": CHAR, "char_board": (0.36, 0.36, 0.39), "white_board": (0.93, 0.92, 0.89),
        "white_card": (0.97, 0.96, 0.93), "front": (0.97, 0.96, 0.93), "orange": ORANGE}
where = {"char_card": "sheet 2", "char_board": "sheet 3", "white_board": "sheet 3", "white_card": "sheet 1", "front": "sheet 1"}
last = -1e9
for l in G.L:
    if l["name"].startswith("SKIN"):
        continue
    y = sy + l["z"] * k
    c.setFillColorRGB(*tone[l["mat"]]); c.setStrokeColorRGB(*INK); c.setLineWidth(.3)
    c.rect(*P(sx, y), sw * mm, l["t"] * k * mm, stroke=1, fill=1)
    mat = {"char_card": "charcoal card", "char_board": "charcoal board 2", "white_board": "white board 2",
           "white_card": "off-white card", "front": "off-white card"}[l["mat"]]
    mid = y + l["t"] * k / 2
    ly = max(mid, last + 2.5)                                    # thin cards: spread the labels, lead back to the bar
    last = ly
    line(sx + sw, mid, sx + sw + 2.5, ly, NOTE, 0.2)
    text(sx + sw + 3.2, ly - 0.8, f"{l['name']:4s} {mat} · {where[l['mat']]}", 5.2, "Courier")
y4 = sy + (L["L4"]["z"] + L["L4"]["t"]) * k
c.setFillColorRGB(*ORANGE); c.rect(*P(sx - 6, y4 - 0.5), 5 * mm, 1.0 * mm, stroke=0, fill=1)
text(sx - 6.6, y4 - 0.9, "skin", 5, "Helvetica-Oblique", NOTE, "r")
wz0, wz1 = sy + G.CARD * 2 * k, sy + (G.CARD * 2 + G.WC_T) * k
line(sx - 3, wz0, sx - 3, wz1, NOTE, 0.3, [1.5, 1])
line(sx - 4, wz0, sx - 2, wz0, NOTE, 0.3); line(sx - 4, wz1, sx - 2, wz1, NOTE, 0.3)
c.saveState(); c.translate(*P(sx - 4.6, (wz0 + wz1) / 2)); c.rotate(90)
c.setFillColorRGB(*NOTE); c.setFont("Helvetica-Oblique", 5.2); c.drawCentredString(0, 0, "watch in its cover, 13"); c.restoreState()
dim_v(sy, sy + G.TOTAL * k, sx + sw + 50, f"{G.TOTAL:.1f}")
line(sx - 7, sy + 6.8 * k, sx + sw + 1, sy + 6.8 * k, ORANGE, 0.4, [1, 1])
text(sx - 7.5, sy + 6.8 * k - 0.8, "colour line", 5, "Helvetica-Oblique", NOTE, "r")

steps = ["BUILD",
         "1  Measure the watch in its cover: width, height, thickness, where the",
         "   crown sits. Drawn for 42 x 50 x 13. Off by 1-2 mm? Regenerate first.",
         "2  Test the NFC tag in L2's well against the watch with your phone.",
         "3  Cut every part: inside shapes (1) first, outlines (2) last,",
         "   3-4 light passes with a fresh blade.",
         "4  Glue the orange skin onto L4's ring face. Soak ring + hole in",
         "   watered-down Fevicol.",
         "5  Wrap the watch in one layer of paper. Stack L3-L10 around it,",
         "   glue, press under books 15 min.",
         "6  Glue L1 + L2 on the back. Let it dry hard.",
         "7  Unwrap, drop the watch in with its crown in the window, glue L11.",
         "8  Sand the dish smooth; one nail-file pass on every edge."]
for i, s in enumerate(steps):
    text(108, 92 - i * 3.3, s, 6.4 if i == 0 else 5.6, "Helvetica-Bold" if i == 0 else "Helvetica", INK if i == 0 else (0.25, 0.25, 0.28))
c.showPage()

# ================================================================== sheet 3: board layers
frame(3, "board layers", "Stick this sheet onto 2 mm mount board with low-tack tape or a glue stick, cut through both, peel the paper off.",
      "PRINT ON: plain paper  ·  L3-L5 onto charcoal board, L6-L8 onto white board")
cols = (43.5, 107.0, 170.5)
for i, (n, board) in enumerate([("L3", "charcoal"), ("L4", "charcoal"), ("L5", "charcoal"),
                                ("L6", "white"), ("L7", "white"), ("L8", "white")]):
    ox, oy = cols[i % 3], (R1 if i < 3 else R2)
    part(n, ox, oy, f"{n}  ·  {board} board 2.0", "", L[n]["note"])
c.showPage()
c.save()
print("wrote", os.path.relpath(OUT))
