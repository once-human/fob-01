"""FOB-01 rev F: asymmetric pebble + integral belt-loop hook + stepped thumb dish.
mm, origin = watch-pocket centre, +y up, front view (screen facing you)."""
import json, math
from shapely.geometry import box, Point, Polygon, MultiPolygon, LineString
from shapely.ops import unary_union
from shapely import affinity
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm

# ---- inputs (ESTIMATES until measured) ----
WC_W, WC_H, WC_T = 42.0, 50.0, 13.0
DISP_W, DISP_H = 29.0, 35.0
BTN_Y, BTN_H = 0.0, 8.0                    # button centre height + size (unknown: assumed middle)
CARD, BOARD, CHART = 0.4, 2.0, 0.15

PW, PH = WC_W + 0.4, WC_H + 0.4            # silicone gives the grip
POCKET_R = 10.0
WL, WR, WB, WT = 3.0, 4.5, 4.0, 2.5        # walls
X0, X1 = -PW/2 - WL, PW/2 + WR
Y0, Y1 = -PH/2 - WB, PH/2 + WT

def rrect(w, h, r, cx=0.0, cy=0.0):
    return box(cx-w/2+r, cy-h/2+r, cx+w/2-r, cy+h/2-r).buffer(r, quad_segs=24)

def corners_rect(x0, y0, x1, y1, r_bl, r_br, r_tr, r_tl, n=24):
    pts = []
    for (cx, cy, r, a0) in [(x1-r_br, y0+r_br, r_br, -90), (x1-r_tr, y1-r_tr, r_tr, 0),
                            (x0+r_tl, y1-r_tl, r_tl, 90), (x0+r_bl, y0+r_bl, r_bl, 180)]:
        for k in range(n+1):
            a = math.radians(a0 + 90*k/n); pts.append((cx + r*math.cos(a), cy + r*math.sin(a)))
    return Polygon(pts)

pocket = rrect(PW, PH, POCKET_R)
body = corners_rect(X0, Y0, X1, Y1, 16, 12, 8, 10)
# ---- hook: closed ring at the top centre, growing out of the body ----
T = Y1
BCX = (X0 + X1)/2
RING_C = (BCX, Y1 + 4.5)                  # outer circle centre, on the body's centreline
HOLE_C = (BCX, Y1 + 3.75)                 # hole sits 0.75 lower: 4.75 mm top band
RING_RO, RING_RI = 7.5, 3.5
GATE_W, GATE_ANG = 1.6, -45.0           # side gate at 3 o clock, far from the 12 o clock hanging point
ring_disc = Point(*RING_C).buffer(RING_RO, quad_segs=32)
ring_hole = Point(*HOLE_C).buffer(RING_RI, quad_segs=32)
def with_ring(g, ymax=None, fil=6.0):
    d = ring_disc if ymax is None else ring_disc.intersection(box(-50, -100, 50, ymax))
    out = unary_union([g, d]).buffer(fil, quad_segs=24).buffer(-fil, quad_segs=24)
    if ymax is not None: out = out.buffer(-2.0, quad_segs=16).buffer(2.0, quad_segs=16).union(g)
    return out.difference(ring_hole).difference(gate).buffer(-0.4, quad_segs=8).buffer(0.4, quad_segs=8)
_ga, _up = math.radians(GATE_ANG), math.radians(30.0)       # enters the hole at 4:30, runs outward 30 deg UP to air
_e = (HOLE_C[0] + (RING_RI - 1.0)*math.cos(_ga), HOLE_C[1] + (RING_RI - 1.0)*math.sin(_ga))
gate = LineString([_e, (_e[0] + 14*math.cos(_up), _e[1] + 14*math.sin(_up))]).buffer(GATE_W/2, cap_style=2)
full = with_ring(body)
# ---- features ----
window = rrect(DISP_W + 6, DISP_H + 6, 6)                      # 35 x 41 R6
# --- thumb-print lens: x_cut(y) = X1 - inset - D*cos^2(90deg*(y-yp)/H), H 14 above / 22 below the peak
def lens(D, yp, inset):
    if D <= 0: return Polygon()
    pts = []
    for k in range(121):
        y = yp - 22 + 36*k/120
        H = 14.0 if y >= yp else 22.0
        f = math.cos(math.pi/2*min(1.0, abs(y-yp)/H))**2
        pts.append((X1 - inset - D*f, y))
    return Polygon(pts + [(X1 + 6, yp + 14), (X1 + 6, yp - 22)]).buffer(0)
# --- grip ridges on the left edge (index finger pushes back against the thumb): 0.6 deep, y -20..+6, 3 mm cos^2 ramps
def ridge_cut(inset):
    pts = []
    for k in range(101):
        y = -20 + 26*k/100
        g = min(1.0, (y + 20)/3, (6 - y)/3)
        g = math.sin(math.pi/2*max(0.0, g))**2
        pts.append((X0 + inset + 0.6*g, y))
    return Polygon([(X0 - 6, 6)] + pts[::-1] + [(X0 - 6, -20)]).buffer(0)
# --- captive floating key (replaces the 9 mm slot)
KEY_WIN = box(PW/2 - 0.5, BTN_Y - 3.5, X1 + 2, BTN_Y + 3.5)        # 7.0 tall window for the 6.6 cap (L5-L7)
FLANGE_REC = box(PW/2 - 0.01, BTN_Y - 6.2, PW/2 + 1.2, BTN_Y + 6.2)  # 12.4 x 1.2 recess on the inner wall (L4-L8): 0.8 flange + bump + 0.2
NFC_C, NFC_D = (0.0, 2.0), 26.0
nfc_well = Point(*NFC_C).buffer(NFC_D/2, quad_segs=32)
def body_layer(inset):
    return body.buffer(-inset, quad_segs=24) if inset else body

# stack back -> front: (name, t, material, geometry)
L = []
def add(n, t, mat, g, note=""): L.append(dict(name=n, t=t, mat=mat, g=g, note=note))
ring = lambda g: g.difference(pocket)
# thumb dish per layer: (depth D, peak height yp). The peak climbs 0 -> 4 mm from back to front.
DISH = {"L3": (0.5, 0.0), "L4": (1.5, 0.0), "L5": (2.0, 0.0), "L6": (1.4, 1.0), "L7": (2.0, 2.0), "L8": (1.6, 3.0),
        "L9": (1.8, 3.6), "L10": (1.6, 3.8), "L11": (1.4, 4.0)}
def wall(inset=0.0, ring_ymax="none", D=0, yp=0.0, ridges=False, key=False, recess=False):
    base = body_layer(inset)
    if ring_ymax == "full": g = with_ring(base)
    elif ring_ymax == "none": g = base
    else: g = with_ring(base, ymax=ring_ymax)
    g = ring(g).difference(lens(D, yp, inset))
    if ridges: g = g.difference(ridge_cut(inset))
    if key: g = g.difference(KEY_WIN)
    if recess: g = g.difference(FLANGE_REC)
    return g
add("L1", CARD, "char_card", with_ring(body_layer(1.0)), "back face · TAP mark over the tag · soft edge")
add("L2", CARD, "char_card", with_ring(body_layer(0.5)).difference(nfc_well), "26 mm NFC tag well · edge step")
add("L3", BOARD, "char_board", wall(0, "full", *DISH["L3"]), "wall + ring · closes the button window from behind · dish tail 0.5")
add("L4", BOARD, "char_board", wall(0, "full", *DISH["L4"], ridges=True), "wall + ring · grip ridges · dish 1.5")
L5_shape = with_ring(body, ymax=HOLE_C[1])
add("SKIN_RING", CHART, "orange", with_ring(body).difference(L5_shape.buffer(0.01)).difference(body.buffer(0.01)), "orange chart on the L4 ring face")
add("L5", BOARD, "char_board", wall(0, HOLE_C[1], *DISH["L5"], key=True), "wall + ring shoulder · button window · dish 2.0")
add("L6", BOARD, "white_board", wall(0.6, T + 2.0, *DISH["L6"], ridges=True, key=True), "0.6 reveal at the colour split · button window · ridges · dish 2.0 incl. reveal")
add("L7", BOARD, "white_board", wall(0, "none", *DISH["L7"], key=True), "dish 2.0 at the thumb tip · button window")
add("L8", BOARD, "white_board", wall(0, "none", *DISH["L8"], ridges=True), "ridges · dish 1.6")
add("L9", CARD, "white_card", wall(0.5, "none", *DISH["L9"]), "closes the button window from the front · dish 1.8")
add("L10", CARD, "white_card", wall(1.0, "none", *DISH["L10"]), "front roll step · dish 1.6")
add("L11", CARD, "front", body_layer(1.5).difference(window).difference(lens(*DISH["L11"], 1.5)), "front face · window · dish 1.4")
# the key: flange (2 cards) + cap (3 cards, top orange), cut as flat parts
KEY_FLANGE = rrect(11.4, 9.0, 1.0)
KEY_CAP = rrect(6.2, 5.2, 1.2)

z = 0.0
for l in L:
    l["z"] = z
    if not l["name"].startswith("SKIN"): z += l["t"]
    else: l["z"] = z; z += 0   # skins are glued faces, ~0.15 mm
TOTAL = z
fb = full.bounds
OUT_W, OUT_H = fb[2]-fb[0], fb[3]-fb[1]

# printed details
SCREWS_FRONT = [(X0 + 7.5, Y0 + 7.0), (X1 - 6.0, Y0 + 6.5)]
SCREW_D = 2.2
RIVET = (0, 0)
FOB_TXT = (0.0, -24.9)
# back prints, as seen from behind (the part itself is mirrored in x)
TAP_C, TAP_R, TAP_ARC = (-3.0, 2.0), (1.6, 3.0, 4.4), (-50, 100)   # arc centre, radii, start + extent (deg)
TAP_TXT, SN_TXT, REV_TXT = (4.5, 1.3), (0.0, -14.0), (0.0, -17.0)
def hairline():
    """0.2 mm charcoal hairline on L11, 1.0 mm inside the dish curve."""
    pts = []
    for k in range(61):
        y = 4.0 - 22 + 36*k/60; H = 14.0 if y >= 4.0 else 22.0
        f = math.cos(math.pi/2*min(1.0, abs(y-4.0)/H))**2
        if f > 0.04: pts.append((X1 - 1.5 - 1.4*f - 1.0, y))
    return pts

# ---- checks ----
def mw(g, skip_right=True):
    pts = [pocket.exterior.interpolate(k/600, normalized=True) for k in range(600)]
    return min(g.exterior.distance(p) for p in pts if not (skip_right and p.x > 15))
watch_ratio = (WC_W*WC_H)/full.area
checks = {"footprint (mm)": f"{OUT_W:.1f} x {OUT_H:.1f} (cap 50 x 70)",
          "thickness (mm)": f"{TOTAL:.2f} (cap 14.2)",
          "watch : body area": f"{watch_ratio:.2f} (target >= 0.6)",
          "ring": f"top centre, outer {2*RING_RO:.0f} mm, hole {2*RING_RI:.1f} mm, side gate, top band {RING_C[1]+RING_RO-HOLE_C[1]-RING_RI:.2f} mm, {2*CARD+2*BOARD:.1f} mm thick",
          "hole bottom above body top": f"{HOLE_C[1]-RING_RI-Y1:.2f} mm",
  "gate": f"{GATE_W} mm, enters at 4:30 ({_e[1]-Y1+1.0*math.sin(-_ga):.1f} mm above body top), runs 30 deg up to air; lips R0.4",
          "min wall at the ridges (left)": f"{mw(body.difference(ridge_cut(0))):.2f}",
  "dish": "cos^2 lens along the right edge, 36 mm long, peak tilts y 0 -> +4 from back to front, max cut-back 2.9 (L11)",
          "window": f"{DISP_W+6:.0f} x {DISP_H+6:.0f} R6 over a {DISP_W:.0f} x {DISP_H:.0f} display",
          "front lip over pocket": f"{(PW-(DISP_W+6))/2:.1f} mm sides, {(PH-(DISP_H+6))/2:.1f} mm top/bottom"}
for k, v in checks.items(): print(f"{k:28s} {v}")

# ---- JSON ----
def pj(g):
    ps = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
    return [{"o": [[round(x, 2), round(y, 2)] for x, y in p.exterior.coords[:-1]],
             "h": [[[round(x, 2), round(y, 2)] for x, y in r.coords[:-1]] for r in p.interiors]} for p in ps if p.area > 0.5]
json.dump({"layers": [dict(name=l["name"], t=l["t"], mat=l["mat"], z=l["z"], geom=pj(l["g"])) for l in L],
           "fb": list(full.bounds), "screws": SCREWS_FRONT, "rivet": RIVET, "rivet_z": 0,
           "fob": FOB_TXT, "watch": {"w": WC_W, "h": WC_H, "t": WC_T, "z": 2*CARD, "sw": DISP_W, "sh": DISP_H},
           "win": [DISP_W+6, DISP_H+6, 6], "total": TOTAL, "size": [round(OUT_W, 1), round(OUT_H, 1), round(TOTAL, 1)],
           "btn_y": BTN_Y, "x1": X1, "checks": checks}, open("revF.json", "w"))

byname_skin = next(l["g"] for l in L if l["name"] == "SKIN_RING")
# ---- full-precision model data for the Blender build (blender/build_fob.py) ----
def pj4(g):
    ps = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
    return [{"o": [[round(x, 4), round(y, 4)] for x, y in p.exterior.coords[:-1]],
             "h": [[[round(x, 4), round(y, 4)] for x, y in r.coords[:-1]] for r in p.interiors]} for p in ps if p.area > 0.01]
json.dump({"rev": "F",
           "inputs": dict(WC_W=WC_W, WC_H=WC_H, WC_T=WC_T, DISP_W=DISP_W, DISP_H=DISP_H, BTN_Y=BTN_Y, BTN_H=BTN_H,
                          CARD=CARD, BOARD=BOARD, CHART=CHART),
           "pocket": dict(w=PW, h=PH, r=POCKET_R), "walls": dict(l=WL, r=WR, b=WB, t=WT),
           "body": dict(x0=X0, x1=X1, y0=Y0, y1=Y1),
           "layers": [dict(name=l["name"], t=l["t"], mat=l["mat"], z=round(l["z"], 4), note=l["note"], geom=pj4(l["g"])) for l in L],
           "total": round(TOTAL, 4), "fb": [round(v, 4) for v in full.bounds],
           "ring": dict(c=RING_C, hole_c=HOLE_C, ro=RING_RO, ri=RING_RI, gate_w=GATE_W, gate_ang=GATE_ANG),
           "key_win": [round(v, 4) for v in KEY_WIN.bounds], "key_win_layers": ["L5", "L6", "L7"],
           "nfc": dict(c=NFC_C, d=NFC_D),
           "window": dict(w=DISP_W + 6, h=DISP_H + 6, r=6),
           "watch": dict(w=WC_W, h=WC_H, t=WC_T, z=2*CARD, sw=DISP_W, sh=DISP_H, btn_y=BTN_Y),
           "print": {"front": dict(screws=SCREWS_FRONT, screw_d=SCREW_D, fob=FOB_TXT, fob_pt=5.5,
                                   hairline=[[round(x, 4), round(y, 4)] for x, y in hairline()], hairline_w=0.2),
                     "back_seen_from_behind": dict(tap_c=TAP_C, tap_r=TAP_R, tap_arc=TAP_ARC, tap_arc_pt=0.45,
                                                   tap_txt=TAP_TXT, tap_pt=6, sn_txt=SN_TXT, sn="SN 0001",
                                                   rev_txt=REV_TXT, rev="PROTO REV F", small_pt=4.5)},
           "solids": {"full": pj4(full), "body": pj4(body), "shoulder": pj4(L5_shape), "above_ring": pj4(full.buffer(1.0, join_style=2).difference(L5_shape)), "rise": pj4(with_ring(body_layer(0.6), ymax=T + 2.0)),
                      "skin": pj4(byname_skin), "skin_cap": pj4(byname_skin.buffer(-0.1, join_style=2)), "pocket": pj4(pocket), "window": pj4(window), "ridge": pj4(ridge_cut(0)),
                      "nfc": pj4(nfc_well), "dish": {n: dict(D=d, yp=y, z=next(l["z"] for l in L if l["name"] == n),
                                                          t=next(l["t"] for l in L if l["name"] == n)) for n, (d, y) in DISH.items()}},
           "checks": checks}, open("revF_model.json", "w"), indent=1)

# ---- PDF ----
c = canvas.Canvas("fob-01-revF-template.pdf", pagesize=A4)
PWD, PHD = A4[0]/mm, A4[1]/mm
def draw(g, ox, oy, lw=.3):
    ps = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
    c.setLineWidth(lw)
    for p in ps:
        pa = c.beginPath()
        for r in [p.exterior, *p.interiors]:
            pts = list(r.coords); pa.moveTo((ox+pts[0][0])*mm, (oy+pts[0][1])*mm)
            for x, y in pts[1:]: pa.lineTo((ox+x)*mm, (oy+y)*mm)
            pa.close()
        c.drawPath(pa, stroke=1, fill=0)
def ct(x, y, t, s=7, b=False, g=0, font=None):
    c.setFillGray(g); c.setFont(font or ("Helvetica-Bold" if b else "Helvetica"), s); c.drawCentredString(x*mm, y*mm, t); c.setFillGray(0)
def screw(x, y, d=2.2):
    r = d/2; c.setStrokeGray(.45); c.setFillGray(.85); c.setLineWidth(.25); c.circle(x*mm, y*mm, r*mm, 1, 1); c.setLineWidth(.35)
    for ang in (40, 130):
        dx, dy = .62*r*math.cos(math.radians(ang)), .62*r*math.sin(math.radians(ang)); c.line((x-dx)*mm, (y-dy)*mm, (x+dx)*mm, (y+dy)*mm)
    c.setStrokeGray(0); c.setFillGray(0)
def head(t, s):
    c.setFont("Helvetica-Bold", 13); c.drawString(12*mm, (PHD-14)*mm, t); c.setFont("Helvetica", 8); c.drawString(12*mm, (PHD-20)*mm, s)
    c.setLineWidth(.6); c.line(12*mm, (PHD-27)*mm, 62*mm, (PHD-27)*mm)
    for x in (12, 62): c.line(x*mm, (PHD-29)*mm, x*mm, (PHD-25)*mm)
    c.setFont("Helvetica", 7); c.drawString(65*mm, (PHD-28)*mm, "must measure exactly 50 mm")
COLW, ROWH = OUT_W + 14, OUT_H + 24
def pos(i): return 12 - fb[0] + (i % 3)*COLW, PHD - 40 - fb[3] - (i // 3)*ROWH
byname = {l["name"]: l for l in L}
def part(i, n, label, sub):
    ox, oy = pos(i); draw(byname[n]["g"], ox, oy); ct(ox, oy+fb[1]-6, label, 8, True); ct(ox, oy+fb[1]-10, sub, 6.5); return ox, oy

head("FOB-01 rev F · sheet 1 · cards + orange skins (1:1)", "Print at 100% / Actual size. Front: print directly on off-white card. Back: print on charcoal card (or print white, glue onto charcoal).")
ox, oy = part(0, "L11", "L11  FRONT · off-white card", byname["L11"]["note"])
for s in SCREWS_FRONT: screw(ox+s[0], oy+s[1], SCREW_D)
ct(ox+FOB_TXT[0], oy+FOB_TXT[1], "FOB-01", 5.5, font="Courier-Bold", g=.25)
hl = hairline()
c.setStrokeGray(.2); c.setLineWidth(.2*mm); pth = c.beginPath(); pth.moveTo((ox+hl[0][0])*mm, (oy+hl[0][1])*mm)
for x, y in hl[1:]: pth.lineTo((ox+x)*mm, (oy+y)*mm)
c.drawPath(pth, stroke=1, fill=0); c.setStrokeGray(0)
ox, oy = pos(1); bk = affinity.scale(byname["L1"]["g"], -1, 1, origin=(0, 0)); draw(bk, ox, oy)
c.setStrokeGray(.2); c.setLineWidth(.45)
for r in TAP_R: c.arc((ox+TAP_C[0]-r)*mm, (oy+TAP_C[1]-r)*mm, (ox+TAP_C[0]+r)*mm, (oy+TAP_C[1]+r)*mm, *TAP_ARC)
ct(ox+TAP_TXT[0], oy+TAP_TXT[1], "TAP", 6, True, .2); ct(ox+SN_TXT[0], oy+SN_TXT[1], "SN 0001", 4.5, font="Courier", g=.3)
ct(ox+REV_TXT[0], oy+REV_TXT[1], "PROTO REV F", 4.5, font="Courier", g=.3)
ct(ox, oy+fb[1]-6, "L1  BACK · charcoal card (seen from behind)", 8, True); ct(ox, oy+fb[1]-10, "full outline + hook", 6.5)
part(2, "L2", "L2 · charcoal card", byname["L2"]["note"])
part(3, "L9", "L9 · off-white card", byname["L9"]["note"])
part(4, "L10", "L10 · off-white card", byname["L10"]["note"])
ox, oy = pos(5); draw(byname["SKIN_RING"]["g"], ox, oy)
ct(ox, oy+fb[1]-6, "ORANGE chart skin", 8, True); ct(ox, oy+fb[1]-10, "glue on L4's ring face", 6.5)
c.showPage()

head("FOB-01 rev F · sheet 2 · board layers (1:1)", "Print at 100%. Stick on 2 mm mount board with low-tack tape, cut in 3-4 light passes, peel the paper off.")
for i, (n, lab) in enumerate([("L3", "charcoal board"), ("L4", "charcoal board"), ("L5", "charcoal board"),
                              ("L6", "white board"), ("L7", "white board"), ("L8", "white board")]):
    ox, oy = part(i, n, f"{n} · {lab}", byname[n]["note"])

c.showPage()

head("FOB-01 rev F · sheet 3 · dimensions & build", "A key fob first, a watch second. Pebble body, thumb dish at the button, a small ring that takes a ball chain or cord.")
rows = [("Footprint", f"{OUT_W:.1f} x {OUT_H:.1f} mm, {TOTAL:.1f} mm thick"),
        ("Body", f"pebble, corners R16 heel / R12 / R8 / R10, walls L3 R4.5 B4 T2.5 (thick right cheek for the dish)"),
        ("Hook", f"ring, top centre: {2*RING_RO:.0f} mm outer, {2*RING_RI:.0f} mm hole, 4.75 mm top band; {GATE_W} mm gate entering at 4:30, angled 30 deg up"),
        ("Hook build", "ring in L1-L4 (4.8 mm); L5 shoulders up to the hole centre, L6 rises 2 mm: it grows out of the body"),
        ("Thumb dish", "36 mm cos2 lens on the right edge, 2.0 deep at L5-L7, peak tilts up 4 mm toward the face"),
        ("Button", "the watch's own button, reached through a 7 x 6 window (L5-L7) at the bottom of the dish"),
        ("Window", f"{DISP_W+6:.0f} x {DISP_H+6:.0f} R6 over the display; lip holds the watch"),
        ("NFC", "26 mm well through L2 so the tag lies flush; TAP printed over it on the back"),
        ("Colours", "back half charcoal, front half off-white with a 0.6 reveal at the split; orange on the ring face"),
        ("Ridges", "L4, L6, L8: 0.6 mm on the left edge y -20..+6, where the index finger pushes back"),
        ("Print", "front: 2 screws, FOB-01, a hairline tracing the dish; back: TAP over the tag, SN, REV")]
y = PHD - 34
for k, v in rows:
    c.setFont("Helvetica-Bold", 9); c.drawString(12*mm, y*mm, k); c.setFont("Helvetica", 9); c.drawString(42*mm, y*mm, v); y -= 6.2
y -= 4; c.setFont("Helvetica-Bold", 11); c.drawString(12*mm, y*mm, "Build"); y -= 7
for s in ["1. Measure watch + cover (W, H, T) and where the button sits. Regenerate if different.",
          "2. NFC: test the tag on L2 against the watch with your phone BEFORE gluing. Anti-metal tag if it fails.",
          "3. Glue the orange skin on L4's ring face. Soak the ring + hole wall in watered-down Fevicol.",
          "4. Wrap the watch in one layer of paper, stack L3-L10 around it so the watch aligns them. Glue, press 15 min.",
          "5. Glue L1 + L2 to the back. Brush the ring with watered-down Fevicol, let it dry hard.",
          "6. Drop the watch in so its button sits in the window, glue L9-L11. Sand the dish smooth.",
          "7. Squeeze a 2 mm cord in through the 1.6 mm gate (down, then up). Hanging, it rides at 12 o'clock, far from it."]:
    c.setFont("Helvetica", 9); c.drawString(12*mm, y*mm, s); y -= 6
draw(full, 125, 58, .4); draw(pocket, 125, 58, .2); draw(window, 125, 58, .2)
ct(125, 58+fb[1]-5, "front view 1:1", 7)
c.save()
