"""FOB-01 rev F: clean A4 cut sheets. Outlines only; the front and back faces carry their print."""
import math, io, contextlib
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from shapely.geometry import MultiPolygon
from shapely import affinity
with contextlib.redirect_stdout(io.StringIO()):
    exec(open('/home/claude/fob_case/make_revF.py').read().split('# ---------- JSON')[0])
LG = {l['name']: l for l in L}
pdfmetrics.registerFont(TTFont('MB', '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf'))
pdfmetrics.registerFont(TTFont('CB', '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'))
W, H = A4[0]/mm, A4[1]/mm
c = canvas.Canvas('fob-01-revF-cut-sheets.pdf', pagesize=A4)
CHAR, ORANGE, LIGHT = (0.17, 0.17, 0.19), (1.0, 0.353, 0.122), (0.9, 0.9, 0.92)

def draw(g, ox, oy, fill=None, mirror=False):
    if mirror: g = affinity.scale(g, -1, 1, origin=(0, 0))
    for p in (list(g.geoms) if isinstance(g, MultiPolygon) else [g]):
        pa = c.beginPath()
        for r in [p.exterior, *p.interiors]:
            pts = list(r.coords); pa.moveTo((ox+pts[0][0])*mm, (oy+pts[0][1])*mm)
            for x, y in pts[1:]: pa.lineTo((ox+x)*mm, (oy+y)*mm)
            pa.close()
        c.setStrokeColorRGB(0, 0, 0); c.setLineWidth(0.3)
        if fill: c.setFillColorRGB(*fill)
        c.drawPath(pa, stroke=1, fill=1 if fill else 0, fillMode=0)

def screw(x, y, edge, face):
    r = 1.1; c.setLineWidth(0.25); c.setStrokeColorRGB(*edge); c.setFillColorRGB(*face); c.circle(x*mm, y*mm, r*mm, 1, 1)
    c.setLineWidth(0.35)
    for a in (40, 130):
        dx, dy = .62*r*math.cos(math.radians(a)), .62*r*math.sin(math.radians(a)); c.line((x-dx)*mm, (y-dy)*mm, (x+dx)*mm, (y+dy)*mm)

ob = full.bounds; cw, ch = ob[2]-ob[0], ob[3]-ob[1]
GAP, M = 4.0, 6.0
x_left = (W - (3*cw + 2*GAP))/2
top = H - M
def up(i, r):                     # upright slot, column i, row r
    return x_left - ob[0] + i*(cw + GAP), top - ob[3] - r*(ch + GAP)
y_rot = top - 3*(ch + GAP)        # top edge of the rotated row

def front(ox, oy):
    draw(LG['L11']['g'], ox, oy)
    for s_ in SCREWS_FRONT: screw(ox+s_[0], oy+s_[1], (.4, .4, .43), (.86, .86, .87))
    c.setFillColorRGB(.2, .2, .22); c.setFont('MB', 5.2); c.drawCentredString((ox+FOB_TXT[0])*mm, (oy+FOB_TXT[1])*mm, 'FOB-01')
    pts = []
    for k in range(61):
        y = -18 + 36*k/60; Hh = 14.0 if y >= 4 else 22.0
        f = math.cos(math.pi/2*min(1.0, abs(y-4)/Hh))**2
        if f > 0.04: pts.append((X1 - 1.5 - 1.4*f - 1.0, y))
    c.setStrokeColorRGB(.2, .2, .22); c.setLineWidth(0.57)
    pa = c.beginPath(); pa.moveTo((ox+pts[0][0])*mm, (oy+pts[0][1])*mm)
    for x, y in pts[1:]: pa.lineTo((ox+x)*mm, (oy+y)*mm)
    c.drawPath(pa, stroke=1, fill=0)

def back(ox, oy):
    draw(LG['L1']['g'], ox, oy, CHAR, mirror=True)
    for s_ in SCREWS_FRONT: screw(ox-s_[0], oy+s_[1], (.75, .75, .78), CHAR)
    c.setStrokeColorRGB(*LIGHT); c.setLineWidth(0.45)
    for r in (1.6, 3.0, 4.4): c.arc((ox-3-r)*mm, (oy+2-r)*mm, (ox-3+r)*mm, (oy+2+r)*mm, -50, 100)
    c.setFillColorRGB(*LIGHT); c.setFont('CB', 6); c.drawCentredString((ox+4.5)*mm, (oy+1.2)*mm, 'TAP')
    c.setFont('MB', 6); c.drawCentredString(ox*mm, (oy-12)*mm, 'FOB-01')
    c.setFillColorRGB(.7, .7, .74); c.setFont('MB', 4.2); c.drawCentredString(ox*mm, (oy-15.5)*mm, 'SN 0001 · REV F')

def rotated(fn, x_left_edge):
    # part turned 90 deg (ring to the left), top edge on y_rot
    c.saveState()
    cx = x_left_edge + ch/2; cy = y_rot - cw/2
    c.translate(cx*mm, cy*mm); c.rotate(90)
    fn(-(ob[0]+ob[2])/2, -(ob[1]+ob[3])/2)
    c.restoreState()

# 4 rows, all upright, packed by each part's real size, in stacking order
rows = [['L1', 'L2', 'L3'], ['L4', 'L5', 'L6'], ['L7', 'L8', 'L9'], ['L10', 'L11', 'SKIN_RING']]
bnds = {n: (affinity.scale(LG[n]['g'], -1, 1, origin=(0, 0)) if n == 'L1' else LG[n]['g']).bounds for r in rows for n in r}
heights = [max(bnds[n][3]-bnds[n][1] for n in r) for r in rows]
y = H - (H - (sum(heights) + GAP*(len(rows)-1)))/2
for r, hgt in zip(rows, heights):
    widths = [bnds[n][2]-bnds[n][0] for n in r]
    x = (W - (sum(widths) + GAP*(len(r)-1)))/2
    for n, w_ in zip(r, widths):
        b0 = bnds[n]; ox = x - b0[0]; oy = y - b0[3]
        if n == 'L1': back(ox, oy)
        elif n == 'L11': front(ox, oy)
        elif n == 'SKIN_RING': draw(LG[n]['g'], ox, y - hgt/2 - (b0[1]+b0[3])/2, ORANGE)
        else: draw(LG[n]['g'], ox, oy)
        x += w_ + GAP
    y -= hgt + GAP
c.showPage(); c.save(); print('ok', round(y, 1))
