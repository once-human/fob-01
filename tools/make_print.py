"""FOB-01 rev F: A4 print set in a technical-drawing style. 3 sheets: cards, boards, design drawing."""
import math, io, contextlib
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from shapely.geometry import MultiPolygon, Point, box
from shapely import affinity

with contextlib.redirect_stdout(io.StringIO()):
    exec(open('/home/claude/fob_case/make_revF.py').read().split('# ---------- JSON')[0])
LG = {l['name']: l for l in L}

FD = '/usr/share/fonts/truetype/dejavu/'
for n, f in [('C', 'DejaVuSansCondensed.ttf'), ('CB', 'DejaVuSansCondensed-Bold.ttf'), ('CO', 'DejaVuSansCondensed-Oblique.ttf'),
             ('M', 'DejaVuSansMono.ttf'), ('MB', 'DejaVuSansMono-Bold.ttf')]:
    pdfmetrics.registerFont(TTFont(n, FD + f))

PW_, PH_ = A4[0]/mm, A4[1]/mm
INK = (0.13, 0.14, 0.16); BLUE = (0.16, 0.33, 0.62); GRID = (0.80, 0.85, 0.91); GREY = (0.55, 0.56, 0.6)
CHAR = (0.17, 0.17, 0.19); ORANGE = (1.0, 0.353, 0.122); PAPER = (0.96, 0.95, 0.92)
c = canvas.Canvas('fob-01-revF-print-set.pdf', pagesize=A4)
c.setTitle('FOB-01 rev F · print set'); c.setAuthor('Onkar Yaglewad')
SHEETS = 3

def col(rgb, stroke=True, fill=True):
    if stroke: c.setStrokeColorRGB(*rgb)
    if fill: c.setFillColorRGB(*rgb)
def txt(x, y, s, size=7, font='C', rgb=INK, anchor='l'):
    col(rgb, False); c.setFont(font, size)
    {'l': c.drawString, 'c': c.drawCentredString, 'r': c.drawRightString}[anchor](x*mm, y*mm, s)
def line(x1, y1, x2, y2, w=0.25, rgb=INK, dash=None):
    col(rgb, True, False); c.setLineWidth(w); c.setDash(list(dash), 0) if dash else c.setDash()
    c.line(x1*mm, y1*mm, x2*mm, y2*mm); c.setDash()
def path(g, ox, oy, w=0.3, rgb=INK, fill=None, mirror=False):
    if mirror: g = affinity.scale(g, -1, 1, origin=(0, 0))
    ps = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
    for p in ps:
        if p.is_empty: continue
        pa = c.beginPath()
        for r in [p.exterior, *p.interiors]:
            pts = list(r.coords); pa.moveTo((ox+pts[0][0])*mm, (oy+pts[0][1])*mm)
            for x, y in pts[1:]: pa.lineTo((ox+x)*mm, (oy+y)*mm)
            pa.close()
        col(rgb, True, False); c.setLineWidth(w)
        if fill: c.setFillColorRGB(*fill)
        c.drawPath(pa, stroke=1, fill=1 if fill else 0, fillMode=0)

def grid():
    col(GRID, True, False)
    for i in range(0, int(PW_)+1, 5):
        c.setLineWidth(0.35 if i % 25 == 0 else 0.12); c.line(i*mm, 32*mm, i*mm, PH_*mm)
    for j in range(32, int(PH_)+1, 5):
        c.setLineWidth(0.35 if (j-32) % 25 == 0 else 0.12); c.line(0, j*mm, PW_*mm, j*mm)

def title_block(n, title, print_on, copies):
    col((1, 1, 1)); c.rect(0, 0, PW_*mm, 32*mm, stroke=0, fill=1)
    line(8, 30, PW_-8, 30, 0.8)
    # cells
    xs = [8, 98, 136, 156, 177, PW_-8]
    for x in xs[1:-1]: line(x, 6, x, 30, 0.3)
    line(8, 6, PW_-8, 6, 0.3)
    txt(10, 24.5, 'FOB-01', 15, 'CB'); txt(10, 19, 'paper + board key fob for a hacked BSW051', 6.5, 'CO', GREY)
    txt(10, 13.5, title, 7, 'CB'); txt(10, 9, f'print on: {print_on}', 5.8, 'C', BLUE)
    txt(100, 26, 'PROJECT', 5, 'CB', GREY); txt(100, 21.5, 'FOB-01 · personal', 7, 'C')
    txt(100, 16.5, 'DRAWN', 5, 'CB', GREY); txt(100, 12, 'O. Yaglewad', 7, 'C'); txt(100, 8, '30.11.2026 · Pune', 5.8, 'C', GREY)
    txt(138, 26, 'REV', 5, 'CB', GREY); txt(138, 19.5, 'F', 16, 'CB')
    txt(138, 12, 'SCALE', 5, 'CB', GREY); txt(138, 8, '1:1 · mm', 6.5, 'C')
    txt(158, 26, 'SHEET', 5, 'CB', GREY); txt(158, 19.5, f'{n}/{SHEETS}', 13, 'CB')
    txt(158, 12, 'COPIES', 5, 'CB', GREY); txt(158, 8, copies, 6.5, 'C')
    txt(179, 26, 'LEGEND', 5, 'CB', GREY)
    line(179, 22.5, 186, 22.5, 0.5); txt(187.5, 21.8, 'cut', 5.5)
    line(179, 18.5, 186, 18.5, 0.25, GREY, (3, 1, 0.6, 1)); txt(187.5, 17.8, 'centre', 5.5)
    line(179, 14.5, 186, 14.5, 0.25, BLUE, (1.2, 1.2)); txt(187.5, 13.8, 'reference', 5.5)
    c.setLineWidth(0.4); col(INK, True, False); c.circle(182.5*mm, 9.5*mm, 1.3*mm); line(180.5, 9.5, 184.5, 9.5, 0.2); line(182.5, 7.5, 182.5, 11.5, 0.2)
    txt(187.5, 8.8, 'pin', 5.5)
    # 50 mm check bar
    line(10, 3, 60, 3, 0.6); line(10, 2, 10, 4, 0.6); line(60, 2, 60, 4, 0.6)
    txt(62, 2.3, 'print at 100% / actual size · this bar must measure 50 mm', 5.5, 'CO', GREY)

def dims(g, ox, oy, below=True, left=True):
    x0, y0, x1, y1 = g.bounds
    if below:
        y = oy + y0 - 4
        line(ox+x0, oy+y0-1, ox+x0, y-1.5, 0.15, BLUE); line(ox+x1, oy+y0-1, ox+x1, y-1.5, 0.15, BLUE)
        line(ox+x0-1.5, y, ox+x1+1.5, y, 0.2, BLUE)
        for x in (x0, x1): line(ox+x-0.8, y-0.8, ox+x+0.8, y+0.8, 0.45, BLUE)
        txt(ox+(x0+x1)/2, y+0.8, f'{x1-x0:.1f}', 5.5, 'M', BLUE, 'c')
    if left:
        x = ox + x0 - 4
        line(ox+x0-1, oy+y0, x-1.5, oy+y0, 0.15, BLUE); line(ox+x0-1, oy+y1, x-1.5, oy+y1, 0.15, BLUE)
        line(x, oy+y0-1.5, x, oy+y1+1.5, 0.2, BLUE)
        for y in (y0, y1): line(x-0.8, oy+y-0.8, x+0.8, oy+y+0.8, 0.45, BLUE)
        c.saveState(); c.translate((x-0.8)*mm, (oy+(y0+y1)/2)*mm); c.rotate(90); txt(0, 0, f'{y1-y0:.1f}', 5.5, 'M', BLUE, 'c'); c.restoreState()

def construction(g, ox, oy):
    x0, y0, x1, y1 = g.bounds
    for (a, b, cc, d) in [(x0-2, y0, x1+2, y0), (x0-2, y1, x1+2, y1), (x0, y0-2, x0, y1+2), (x1, y0-2, x1, y1+2)]:
        line(ox+a, oy+b, ox+cc, oy+d, 0.12, BLUE, (1.2, 1.2))
    line(ox, oy+y0-3, ox, oy+y1+3, 0.15, GREY, (3, 1, 0.6, 1)); line(ox+x0-3, oy, ox+x1+3, oy, 0.15, GREY, (3, 1, 0.6, 1))

def pin(x, y):
    c.setLineWidth(0.3); col(INK, True, False); c.circle(x*mm, y*mm, 0.9*mm)
    line(x-2, y, x+2, y, 0.15); line(x, y-2, x, y+2, 0.15)

def bubble(x, y, s, tx, ty):
    line(x, y, tx, ty, 0.15, INK)
    col((1, 1, 1)); c.setLineWidth(0.4); col(INK, True, False); c.circle(x*mm, y*mm, 2.6*mm, stroke=1, fill=0)
    txt(x, y-1.1, s, 6, 'CB', INK, 'c')

def screw(x, y, d=2.2, rgb=INK):
    r = d/2; c.setLineWidth(0.25); col(rgb, True, False); col((0.86, 0.86, 0.87) if rgb == INK else CHAR, False, True)
    c.circle(x*mm, y*mm, r*mm, stroke=1, fill=1)
    for a in (40, 130):
        dx, dy = 0.62*r*math.cos(math.radians(a)), 0.62*r*math.sin(math.radians(a))
        line(x-dx, y-dy, x+dx, y+dy, 0.35, rgb)

def part(name, ox, oy, title, sub, fill=None, mirror=False, ring=False, wall_label=True):
    g = LG[name]['g']
    construction(g if not mirror else affinity.scale(g, -1, 1, origin=(0, 0)), ox, oy)
    path(g, ox, oy, 0.35, INK, fill, mirror)
    dims(g if not mirror else affinity.scale(g, -1, 1, origin=(0, 0)), ox, oy)
    if ring:
        hx = HOLE_C[0]*(-1 if mirror else 1); pin(ox+hx, oy+HOLE_C[1])
    if wall_label:
        txt(ox - 8, oy + Y0 + 1.6, name, 4.5, 'MB', GREY if not fill else (0.8, 0.8, 0.82), 'c')
    x0, y0, x1, y1 = g.bounds
    bubble(ox + x0 - 2, oy + y1 + 3.5, name.replace('L', ''), ox + x0 + 3, oy + y1 - 4)
    txt(ox + (x0+x1)/2 - 4 + 4, oy + y0 - 10.5, title, 7, 'CB', INK, 'c')
    txt(ox + (x0+x1)/2, oy + y0 - 14, sub, 5.6, 'C', GREY, 'c')

# ---------------- layout helpers
ob = full.bounds
COLX = [12 + 7 - ob[0] + i*63 for i in range(3)]
ROWY = [PH_ - 30 - ob[3] - r*104 for r in range(2)]

# ================= SHEET 1: faces + cards
grid()
txt(10, PH_-10, 'SHEET 1 · FACES & CARDS', 11, 'CB'); txt(10, PH_-14.5, 'Front, back and the thin card layers. The front and back are printed: these are the finished faces.', 6.5, 'CO', GREY)
# L11 front with its print
ox, oy = COLX[0], ROWY[0]
part('L11', ox, oy, 'L11 · FRONT FACE', 'white card · window 35 × 41 · dish lens 1.4', wall_label=False)
for s in SCREWS_FRONT: screw(ox+s[0], oy+s[1])
txt(ox+FOB_TXT[0], oy+FOB_TXT[1], 'FOB-01', 5.2, 'MB', INK, 'c')
hl = []
for k in range(61):
    y = 4.0 - 22 + 36*k/60; H = 14.0 if y >= 4.0 else 22.0
    f = math.cos(math.pi/2*min(1.0, abs(y-4.0)/H))**2
    if f > 0.04: hl.append((X1 - 1.5 - 1.4*f - 1.0, y))
for (x1_, y1_), (x2_, y2_) in zip(hl, hl[1:]): line(ox+x1_, oy+y1_, ox+x2_, oy+y2_, 0.2)
# L1 back, printed charcoal with light text (seen from behind)
ox, oy = COLX[1], ROWY[0]
part('L1', ox, oy, 'L1 · BACK FACE (seen from behind)', 'printed charcoal · TAP over the NFC tag', fill=CHAR, mirror=True, ring=True, wall_label=False)
for s in SCREWS_FRONT: screw(ox-s[0], oy+s[1], 2.2, (0.75, 0.75, 0.78))
col((0.9, 0.9, 0.92), True, False); c.setLineWidth(0.45)
for r in (1.6, 3.0, 4.4): c.arc((ox-3-r)*mm, (oy+2-r)*mm, (ox-3+r)*mm, (oy+2+r)*mm, -50, 100)
txt(ox+4.5, oy+1.2, 'TAP', 6, 'CB', (0.92, 0.92, 0.94), 'c')
txt(ox, oy-12, 'FOB-01', 6, 'MB', (0.92, 0.92, 0.94), 'c')
txt(ox, oy-15.5, 'SN 0001 · PROTO REV F', 4.2, 'M', (0.7, 0.7, 0.74), 'c')
txt(ox, oy-18.5, '30.11.2026 · O.Y.', 4.2, 'M', (0.7, 0.7, 0.74), 'c')
# L2 NFC well
ox, oy = COLX[2], ROWY[0]
part('L2', ox, oy, 'L2 · NFC WELL', 'charcoal card · 26 mm well for the tag', ring=True)
txt(ox+NFC_C[0], oy+NFC_C[1]-1, 'NFC Ø26', 5, 'M', BLUE, 'c')
# L9, L10, orange skin
ox, oy = COLX[0], ROWY[1]; part('L9', ox, oy, 'L9 · FRONT ROLL', 'white card · inset 0.5 · dish 1.8')
ox, oy = COLX[1], ROWY[1]; part('L10', ox, oy, 'L10 · FRONT ROLL', 'white card · inset 1.0 · dish 1.6')
ox, oy = COLX[2], ROWY[1]
g = LG['SKIN_RING']['g']; construction(g, ox, oy); path(g, ox, oy, 0.35, INK, ORANGE); pin(ox+HOLE_C[0], oy+HOLE_C[1])
txt(ox, oy + 12, 'ORANGE · RING SKIN', 7, 'CB', INK, 'c'); txt(ox, oy + 8.5, 'glue on the L4 ring face', 5.6, 'C', GREY, 'c')
# notes box
nx, ny = COLX[2] - 27, ROWY[1] - 8
for k, s in enumerate(['NOTES', '1  cut inner shapes first, outline last', '2  3-4 light passes, fresh blade, steel rule',
                       '3  pencil through ⊕ to line up the ring layers', '4  L1 prints dark: let it dry 10 min before cutting']):
    txt(nx, ny - k*4.2, s, 6 if k else 6.5, 'CB' if k == 0 else 'C', INK if k == 0 else (0.3, 0.3, 0.33))
title_block(1, 'faces & cards · L11 L1 L2 L9 L10 + orange skin', '250-300 gsm white card, or paper on cereal-box card', '1 (+1 spare)')
c.showPage()

# ================= SHEET 2: board layers
grid()
txt(10, PH_-10, 'SHEET 2 · BOARD LAYERS', 11, 'CB'); txt(10, PH_-14.5, 'Cut the sheet along the dashed line: top row onto charcoal board, bottom row onto white board.', 6.5, 'CO', GREY)
rows = [[('L3', 'wall + ring · dish tail 0.5', True), ('L4', 'wall + ring · ridges · dish 1.5', True), ('L5', 'ring shoulder · button window · dish 2.0', True)],
        [('L6', '0.6 reveal · button window · ridges', True), ('L7', 'thumb tip · button window · dish 2.0', False), ('L8', 'ridges · dish 1.6', False)]]
for r, row in enumerate(rows):
    for k, (n, sub, rg) in enumerate(row):
        mat = 'charcoal board 2.0' if r == 0 else 'white board 2.0'
        part(n, COLX[k], ROWY[r], f'{n} · {mat.upper()}', sub, ring=rg)
yc = (ROWY[0] + ob[1] - 17 + ROWY[1] + ob[3] + 6)/2
line(4, yc, PW_-4, yc, 0.4, GREY, (3, 2)); txt(PW_-6, yc+1.2, '✂ cut here', 6, 'CO', GREY, 'r')
txt(10, yc+1.2, 'ABOVE: charcoal / black mount board', 6, 'CB', BLUE); txt(10, yc-3.3, 'BELOW: white mount board', 6, 'CB', BLUE)
title_block(2, 'board layers · L3-L5 charcoal · L6-L8 white', 'plain paper, then glue onto 2 mm mount board', '1')
c.showPage()

# ================= SHEET 3: design drawing
grid()
txt(10, PH_-10, 'SHEET 3 · GENERAL ARRANGEMENT', 11, 'CB'); txt(10, PH_-14.5, 'FOB-01 rev F: front elevation, section through the button, details and stack. For the wall, not for cutting.', 6.5, 'CO', GREY)
# front elevation 1:1
ox, oy = 62, PH_ - 80
construction(full, ox, oy); path(full, ox, oy, 0.5); path(pocket, ox, oy, 0.15, GREY); path(window, ox, oy, 0.3)
for s in SCREWS_FRONT: screw(ox+s[0], oy+s[1])
txt(ox+FOB_TXT[0], oy+FOB_TXT[1], 'FOB-01', 5.2, 'MB', INK, 'c')
for (x1_, y1_), (x2_, y2_) in zip(hl, hl[1:]): line(ox+x1_, oy+y1_, ox+x2_, oy+y2_, 0.2)
dims(full, ox, oy)
txt(ox, oy + ob[3] + 9, 'FRONT ELEVATION  1:1', 7.5, 'CB', INK, 'c')
callouts = [('1', (HOLE_C[0]-4, HOLE_C[1]+5), (-34, 44), 'ring Ø15 · hole Ø7 · band 4.75'),
            ('2', (X1-2.8, -9), (33, -10), 'thumb dish · cos² lens 36 long'),
            ('3', (X1-1, BTN_Y), (33, 2), 'button window 7 × 6 (L5-L7)'),
            ('4', (17.5, 15), (33, 20), 'window 35 × 41 R6'),
            ('5', (X0+0.3, -8), (-38, -4), 'grip ridges 0.6'),
            ('6', (HOLE_C[0]+3.2, HOLE_C[1]-2.3), (33, 40), 'gate 1.6 @ 4:30, 30° up'),
            ('7', (-22, -30), (-38, -30), 'heel R16')]
for n, (px, py), (bx, by), s in callouts:
    bubble(ox+bx, oy+by, n, ox+px, oy+py)
    if bx > 0: txt(ox+bx+4, oy+by-1, s, 5.4, 'C', INK, 'l')
    else: txt(ox+bx, oy+by-6, s, 5.2, 'C', INK, 'c')
# section through the button (y = 0): 1:1 across, thickness 2:1
sx, sy, S = 128 - X0, PH_ - 150, 2.0
txt(sx + (X0+X1)/2, sy + 36, 'SECTION A-A AT THE BUTTON', 7.5, 'CB', INK, 'c')
txt(sx + (X0+X1)/2, sy + 32.5, '1:1 across · thickness 2:1', 5, 'CO', GREY, 'c')
z = 0.0
for l in L:
    if l['name'].startswith('SKIN'): continue
    t = l['t']
    seg = l['g'].intersection(box(-60, -0.05, 60, 0.05))
    segs = [] if seg.is_empty else (list(seg.geoms) if hasattr(seg, 'geoms') else [seg])
    fillc = CHAR if l['mat'].startswith('char') else (0.98, 0.97, 0.94)
    for sg in segs:
        a_, _, b_, _ = sg.bounds
        col(INK, True, False); c.setLineWidth(0.2); col(fillc, False, True)
        c.rect((sx + a_)*mm, (sy + z*S)*mm, (b_-a_)*mm, (t*S)*mm, stroke=1, fill=1)
    txt(sx + X0 - 2.5, sy + (z + t/2)*S - 0.9, l['name'], 4.4, 'M', GREY, 'r')
    z += t
wz0, wz1 = 0.8, 13.8
for (x1_, y1_, x2_, y2_) in [(-21, wz0, 21, wz0), (-21, wz1, 21, wz1), (-21, wz0, -21, wz1), (21, wz0, 21, wz1)]:
    line(sx + x1_, sy + y1_*S, sx + x2_, sy + y2_*S, 0.25, BLUE, (1.2, 1.2))
txt(sx, sy + 7*S - 1, 'watch + cover', 5.2, 'CO', BLUE, 'c')
col(INK, True, False); c.setLineWidth(0.3); col((0.6, 0.6, 0.63), False, True)
c.rect((sx + 21.0)*mm, (sy + 5.8*S)*mm, 1.0*mm, (3.2*S)*mm, stroke=1, fill=1)
bubble(sx + X1 + 8, sy + 36, '3', sx + 22.2, sy + 7.4*S)
txt(sx + X1 + 8, sy + 30, 'button', 5.2, 'C', INK, 'c')
line(sx + X1 + 3, sy, sx + X1 + 3, sy + 14*S, 0.2, BLUE)
for zz in (0, 14*S): line(sx + X1 + 2.2, sy + zz - 0.8, sx + X1 + 3.8, sy + zz + 0.8, 0.45, BLUE)
c.saveState(); c.translate((sx + X1 + 5.2)*mm, (sy + 7*S)*mm); c.rotate(90); txt(0, 0, '14.0', 5.5, 'M', BLUE, 'c'); c.restoreState()
# dish profile detail 2:1
dx, dy = 118, PH_ - 222
txt(dx + 28, dy + 44, 'DETAIL B · THUMB DISH PROFILE  2:1', 7.5, 'CB', INK, 'c')
line(dx, dy, dx, dy + 40, 0.3); txt(dx - 1, dy + 40, 'edge', 4.6, 'C', GREY, 'r')
for name, D, yp, ins, rgb in [('L5', 2.0, 0, 0, CHAR), ('L7', 2.0, 2.0, 0, BLUE), ('L11', 1.4, 4.0, 1.5, ORANGE)]:
    pts = []
    for k in range(73):
        y = yp - 22 + 36*k/72; H = 14.0 if y >= yp else 22.0
        f = math.cos(math.pi/2*min(1.0, abs(y-yp)/H))**2
        pts.append((dx - (ins + D*f)*2*4, dy + 20 + (y - 0)*0.55*2/2))
    for (a1, b1), (a2, b2) in zip(pts, pts[1:]): line(a1 + 30, b1, a2 + 30, b2, 0.35, rgb)
    txt(dx + 32, pts[-1][1] - 2 if name != 'L5' else pts[0][1] + 1, name, 4.8, 'MB', rgb)
txt(dx + 28, dy - 4, 'depth ×8 for clarity · peak climbs 4 mm back to front', 4.8, 'CO', GREY, 'c')
# BOM / stack table
tx, ty = 12, PH_ - 160
txt(tx, ty, 'STACK  (back → front)', 7.5, 'CB')
rows = [('L1', '0.4', 'charcoal card', 'back face · print'), ('L2', '0.4', 'charcoal card', 'NFC well Ø26'),
        ('L3', '2.0', 'charcoal board', 'wall · ring'), ('L4', '2.0', 'charcoal board', 'ring · ridges · orange skin'),
        ('L5', '2.0', 'charcoal board', 'ring shoulder · window'), ('L6', '2.0', 'white board', '0.6 reveal · window'),
        ('L7', '2.0', 'white board', 'thumb tip · window'), ('L8', '2.0', 'white board', 'ridges'),
        ('L9', '0.4', 'white card', 'front roll 0.5'), ('L10', '0.4', 'white card', 'front roll 1.0'),
        ('L11', '0.4', 'white card', 'front face · print')]
for k, (a, b, m, j) in enumerate(rows):
    y = ty - 5 - k*4.1
    txt(tx, y, a, 5.6, 'MB'); txt(tx + 9, y, b, 5.6, 'M'); txt(tx + 17, y, m, 5.6, 'C'); txt(tx + 42, y, j, 5.6, 'C', GREY)
    line(tx, y - 1.3, tx + 92, y - 1.3, 0.1, GREY)
txt(tx, ty - 5 - 11*4.1 - 1, 'total 14.0 · footprint 49.9 × 68.9 · watch + cover est. 42 × 50 × 13', 5.6, 'CO', BLUE)
# notes
nx, ny = 12, PH_ - 222
for k, s in enumerate(['NOTES', '· every layer does a job: depth, soft edge, dish, window, ring, NFC, colour split',
                       '· hang from the top: a cord through the ring, then a clip. The gate is never where it pulls',
                       '· the thumb lands in the dish and slides down onto the watch button',
                       '· sizes are estimates until the watch is measured',
                       '· ring + hole wall soaked in watered-down Fevicol']):
    txt(nx, ny - k*4.2, s, 5.6 if k else 6.5, 'CB' if k == 0 else 'C', INK if k == 0 else (0.3, 0.3, 0.33))
title_block(3, 'general arrangement · elevation, section, details', 'plain paper · reference, pin it up', '1')
c.showPage()
c.save()
print('ok')
