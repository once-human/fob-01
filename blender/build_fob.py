"""FOB-01 rev F in Blender, built from the generator's own geometry.

    blender -b --factory-startup -noaudio -P blender/build_fob.py -- tools/revF_model.json blender/fob-01-revF.blend

tools/make_revF.py is the source of truth. It writes tools/revF_model.json (every layer outline at
0.1 micron precision, the printed details, the watch numbers); this script only extrudes and dresses
that data, so change the numbers at the top of make_revF.py and run blender/build.sh to rebuild.

Units: 1 Blender unit = 1 mm. Stack coordinates match the generator: origin at the watch-pocket
centre, +x right, +y up, z from the back face (0) to the front face (TOTAL).
"""
import bpy, bmesh, json, math, os, struct, sys
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.abspath(argv[0]) if argv else os.path.join(ROOT, "tools", "revF_model.json")
OUT = os.path.abspath(argv[1]) if len(argv) > 1 else os.path.join(HERE, "fob-01-revF.blend")
PRINT_DIR = os.path.join(os.path.dirname(OUT), "print")
D = json.load(open(SRC))

FPS, ORBIT_S, ORBIT_START_DEG = 30, 12, -32.0    # 12 s turntable, starts three-quarter front
EXPLODE_STEP, CAM_LENS, CAM_DIST, CAM_PITCH = 6.0, 100.0, 330.0, 7.0
HOVER = 9.0                                      # gap between the fob and the floor (mm)
MM_PER_PT = 25.4 / 72

sc = bpy.context.scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
for coll in (bpy.data.meshes, bpy.data.cameras, bpy.data.lights, bpy.data.materials, bpy.data.curves):
    for blk in list(coll):
        coll.remove(blk)

us = sc.unit_settings
us.system, us.scale_length, us.length_unit = "METRIC", 0.001, "MILLIMETERS"


# ---------------------------------------------------------------- helpers
def lin(hexcol):
    """sRGB hex -> linear RGBA."""
    h = hexcol.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


def collection(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or sc.collection).children.link(c)
    return c


def empty(name, coll, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), size=8.0, kind="PLAIN_AXES"):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type, ob.empty_display_size = kind, size
    coll.objects.link(ob)
    ob.parent = parent
    ob.location, ob.rotation_euler = loc, rot
    return ob


def mesh_object(name, me, coll, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), mat=None):
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.parent = parent
    ob.location, ob.rotation_euler = loc, rot
    if mat is not None:
        me.materials.append(mat)
    return ob


def curve_mesh(name, rings, depth=0.0):
    """Closed 2D rings (outer + holes, even-odd) -> mesh. depth > 0 gives a solid from z=0 to z=depth."""
    cu = bpy.data.curves.new(name + "_curve", "CURVE")
    cu.dimensions, cu.fill_mode, cu.extrude, cu.resolution_u = "2D", "BOTH", depth / 2, 1
    for ring in rings:
        sp = cu.splines.new("POLY")
        sp.points.add(len(ring) - 1)
        for i, (x, y) in enumerate(ring):
            sp.points[i].co = (x, y, 0.0, 1.0)
        sp.use_cyclic_u = True
    tmp = bpy.data.objects.new("_tmp", cu)
    sc.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    me.name = name
    if depth:
        me.transform(Matrix.Translation((0, 0, depth / 2)))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    if depth:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(30))
    return me


def solid_stats(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    vol = bm.calc_volume(signed=False)
    bad = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return vol, bad


def shoelace(ring):
    return 0.5 * abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1])))


def circle(cx, cy, r, n=64, a0=0.0, a1=360.0, closed=True):
    span = a1 - a0
    m = n if closed else n + 1
    return [(cx + r * math.cos(math.radians(a0 + span * k / n)), cy + r * math.sin(math.radians(a0 + span * k / n)))
            for k in range(m)]


def rrect(w, h, r, cx=0.0, cy=0.0, n=16):
    pts = []
    for (qx, qy, a0) in ((w / 2 - r, -h / 2 + r, -90), (w / 2 - r, h / 2 - r, 0),
                         (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + qx + r * math.cos(a), cy + qy + r * math.sin(a)))
    return pts


def stroke(pts, w):
    """Open polyline -> closed ribbon outline of width w."""
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, len(pts) - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L * w / 2, dx / L * w / 2
        left.append((x + nx, y + ny))
        right.append((x - nx, y - ny))
    return left + right[::-1]


def add_driver(ob, path, index, expr, rig, props):
    fc = ob.driver_add(path, index) if index is not None else ob.driver_add(path)
    drv = fc.driver
    drv.type = "SCRIPTED"
    for var_name, prop in props.items():
        v = drv.variables.new()
        v.name, v.type = var_name, "SINGLE_PROP"
        v.targets[0].id_type, v.targets[0].id, v.targets[0].data_path = "OBJECT", rig, f'["{prop}"]'
    drv.expression = expr
    return drv


# ---------------------------------------------------------------- materials
def node_mat(name):
    m = bpy.data.materials.new(name)
    if m.node_tree is None: m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    return m, nt, bsdf


def paper(name, hexcol, rough=0.88, grain=0.035, fibre=1.6, bump=0.12, edge=0.0):
    """Matte paper/board: colour grain from noise, a whisper of fibre bump, optional darker cut edges."""
    m, nt, bsdf = node_mat(name)
    N, Lk = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = fibre; nz.inputs["Detail"].default_value = 6
    Lk.new(tc.outputs["Object"], nz.inputs["Vector"])
    var = N.new("ShaderNodeMapRange")
    var.inputs["From Min"].default_value, var.inputs["From Max"].default_value = 0.3, 0.7
    var.inputs["To Min"].default_value, var.inputs["To Max"].default_value = 1 - grain, 1 + grain
    Lk.new(nz.outputs["Fac"], var.inputs["Value"])
    val = var.outputs["Result"]
    if edge:
        sep = N.new("ShaderNodeSeparateXYZ"); Lk.new(tc.outputs["Normal"], sep.inputs["Vector"])
        ab = N.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"; Lk.new(sep.outputs["Z"], ab.inputs[0])
        ed = N.new("ShaderNodeMapRange")
        ed.inputs["From Min"].default_value, ed.inputs["From Max"].default_value = 0.3, 0.7
        ed.inputs["To Min"].default_value, ed.inputs["To Max"].default_value = 1 - edge, 1.0
        Lk.new(ab.outputs["Value"], ed.inputs["Value"])
        mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
        Lk.new(val, mul.inputs[0]); Lk.new(ed.outputs["Result"], mul.inputs[1])
        val = mul.outputs["Value"]
    hsv = N.new("ShaderNodeHueSaturation")
    hsv.inputs["Color"].default_value = lin(hexcol)
    Lk.new(val, hsv.inputs["Value"])
    Lk.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    fine = N.new("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = fibre * 9; fine.inputs["Detail"].default_value = 4
    Lk.new(tc.outputs["Object"], fine.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.01
    Lk.new(fine.outputs["Fac"], bp.inputs["Height"])
    Lk.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def plain(name, hexcol, rough=0.5, metal=0.0, coat=0.0, emit=0.0):
    m, nt, bsdf = node_mat(name)
    bsdf.inputs["Base Color"].default_value = lin(hexcol)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if coat:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.03
    if emit:
        bsdf.inputs["Emission Color"].default_value = lin(hexcol)
        bsdf.inputs["Emission Strength"].default_value = emit
    return m


# colours are the ones on the preview site and the template
MAT = {
    "char_card":   paper("Charcoal card 300 gsm", "#2b2c30", rough=0.86, grain=0.03),
    "char_board":  paper("Charcoal mount board 2 mm", "#36373c", rough=0.95, grain=0.05, fibre=1.2, bump=0.2, edge=0.10),
    "white_board": paper("Off-white mount board 2 mm", "#e9e6de", rough=0.95, grain=0.025, fibre=1.2, bump=0.2, edge=0.06),
    "white_card":  paper("Off-white card 300 gsm", "#f2f0ea", rough=0.9, grain=0.02),
    "orange":      paper("Orange chart paper", "#ff5a1f", rough=0.8, grain=0.04, fibre=2.0),
}
MAT["front"] = MAT["white_card"]
INK = {k: plain(f"Print ink {k}", v, rough=0.55) for k, v in {
    "screw": "#d6d6d9", "screw_line": "#7a7b80", "fob": "#404040", "hairline": "#333333",
    "tap": "#cfcfd3", "tap_txt": "#e6e6e9", "small": "#a9aab0"}.items()}
M_SILICONE = plain("Watch cover silicone", "#1f2024", rough=0.55)
M_GLASS = plain("Watch glass (screen off = black)", "#050506", rough=0.04, coat=1.0)
M_CROWN = plain("Watch crown", "#34353b", rough=0.28, metal=0.85)
M_EYES = plain("FOB OS eyes", "#ffffff", rough=0.4, emit=6.0)
M_SWEEP = plain("Backdrop paper", "#cbc6bd", rough=0.95)

# ---------------------------------------------------------------- collections + rig
C_FOB = collection("FOB-01 rev F")
C_CASE = collection("Case layers", C_FOB)
C_PRINT = collection("Printed details", C_FOB)
C_WATCH = collection("Watch (Fire-Boltt BSW051 + cover)", C_FOB)
C_STUDIO = collection("Studio")
C_FDM = collection("3D print · two halves (FDM)")

fb, TOTAL = D["fb"], D["total"]
CX, CY, CZ = (fb[0] + fb[2]) / 2, (fb[1] + fb[3]) / 2, TOTAL / 2
HALF_H = (fb[3] - fb[1]) / 2

rig = empty("FOB-01", C_FOB, size=30, kind="CIRCLE", rot=(0, 0, math.radians(ORBIT_START_DEG)))
for key, val, desc in (("explode", 0.0, "Pull the layers apart in build order (0..1)"),
                       ("watch", 1.0, "Show the watch (1) or the empty case (0)"),
                       ("back", 0.0, "Turn to the back (0..1)")):
    rig[key] = val
    ui = rig.id_properties_ui(key)
    ui.update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0, description=desc)
upright = empty("upright", C_FOB, rig, loc=(0, 0, HOVER + HALF_H), rot=(math.radians(90), 0, 0), size=4)
flip = empty("flip", C_FOB, upright, size=4)
add_driver(flip, "rotation_euler", 1, "b*pi", rig, {"b": "back"})
stack = empty("stack (generator coordinates)", C_FOB, flip, loc=(-CX, -CY, -CZ), size=4)

# ---------------------------------------------------------------- layers
names = [l["name"] for l in D["layers"]]
order = [n for n in names if not n.startswith("SKIN")]          # L1..L11 in stack order
split_after = "L8"                                               # the watch drops in before L9-L11
WATCH = D["watch"]
GAP = WATCH["t"] + 2 * 4.0 - EXPLODE_STEP                        # extra room for the watch in the exploded view


def k_layer(name):
    i = order.index(name)
    return i * EXPLODE_STEP + (GAP if i > order.index(split_after) else 0.0)


K_MID = (k_layer(order[-1]) + k_layer(order[0])) / 2
LABEL = {"char_card": "charcoal card", "char_board": "charcoal board", "white_board": "off-white board",
         "white_card": "off-white card", "front": "off-white card (front)", "orange": "orange chart skin"}
layer_obj, report = {}, []
for l in D["layers"]:
    rings = [r for p in l["geom"] for r in [p["o"], *p["h"]]]
    me = curve_mesh(l["name"], rings, l["t"])
    vol, bad = solid_stats(me)
    area = sum(shoelace(p["o"]) - sum(shoelace(h) for h in p["h"]) for p in l["geom"])
    report.append((l["name"], l["t"], area * l["t"], vol, bad))
    skin = l["name"].startswith("SKIN")
    num = int(l["name"][1:]) if not skin else None
    title = f"L{num:02d} {LABEL[l['mat']]}" if not skin else "L04+ orange chart skin"
    ob = mesh_object(title, me, C_CASE, stack, loc=(0, 0, l["z"]), mat=MAT[l["mat"]])
    for k, v in (("layer", l["name"]), ("thickness_mm", l["t"]), ("z_mm", l["z"]), ("job", l["note"])):
        ob[k] = v
    owner = "L4" if skin else l["name"]                           # the skin is glued to L4 and travels with it
    add_driver(ob, "location", 2, f"{l['z']:.4f} + e*{k_layer(owner) - K_MID:.4f}", rig, {"e": "explode"})
    layer_obj[l["name"]] = ob

# ---------------------------------------------------------------- printed details
P = D["print"]
FONT_DIRS = ["/usr/share/fonts/liberation", "/usr/share/fonts/truetype/liberation", "/usr/share/fonts/TTF",
             "/Library/Fonts", "C:/Windows/Fonts"]


def font(filename):
    for d in FONT_DIRS:
        p = os.path.join(d, filename)
        if os.path.exists(p):
            return bpy.data.fonts.load(p, check_existing=True)
    return None          # Blender's built-in font


def text_mesh(name, body, size_mm, fnt):
    cu = bpy.data.curves.new(name + "_txt", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = body, size_mm, "CENTER", "BOTTOM_BASELINE"
    if fnt:
        cu.font = fnt
    tmp = bpy.data.objects.new("_tmp", cu)
    sc.collection.objects.link(tmp)
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    me.name = name
    return me


F_MONO_B, F_MONO, F_SANS_B = font("LiberationMono-Bold.ttf"), font("LiberationMono-Regular.ttf"), font("LiberationSans-Bold.ttf")
PRINT_LIFT = (0.02, 0.035, 0.05)      # ink layers sit 20-50 microns proud so they never z-fight


def decal(name, me, mat, layer, xy, front=True, lift=0):
    """Place a flat print on the front of L11 or the back of L1 (back prints are given as seen from behind)."""
    host = layer_obj[layer]
    t = host["thickness_mm"]
    if front:
        loc, rot = (xy[0], xy[1], t + PRINT_LIFT[lift]), (0, 0, 0)
    else:
        loc, rot = (-xy[0], xy[1], -PRINT_LIFT[lift]), (0, math.pi, 0)
    ob = mesh_object(name, me, C_PRINT, host, loc=loc, rot=rot, mat=mat)
    return ob


fr = P["front"]
r = fr["screw_d"] / 2
for i, (sx, sy) in enumerate(fr["screws"]):
    decal(f"print · screw {i + 1}", curve_mesh(f"screw{i}", [circle(0, 0, r, 48)]), INK["screw"], "L11", (sx, sy))
    ring_w = 0.25 * MM_PER_PT
    decal(f"print · screw {i + 1} rim", curve_mesh(f"screwrim{i}", [circle(0, 0, r + ring_w / 2, 48), circle(0, 0, r - ring_w / 2, 48)]),
          INK["screw_line"], "L11", (sx, sy), lift=1)
    for ang in (40, 130):
        l = 0.62 * r
        c, s = math.cos(math.radians(ang)) * l, math.sin(math.radians(ang)) * l
        decal(f"print · screw {i + 1} slot {ang}", curve_mesh(f"slot{i}{ang}", [stroke([(-c, -s), (c, s)], 0.35 * MM_PER_PT)]),
              INK["screw_line"], "L11", (sx, sy), lift=2)
decal("print · FOB-01", text_mesh("FOB-01", "FOB-01", fr["fob_pt"] * MM_PER_PT, F_MONO_B), INK["fob"], "L11", fr["fob"])
decal("print · dish hairline", curve_mesh("hairline", [stroke([tuple(p) for p in fr["hairline"]], fr["hairline_w"])]),
      INK["hairline"], "L11", (0, 0))

bk = P["back_seen_from_behind"]
a0, ext = bk["tap_arc"]
for rr_ in bk["tap_r"]:
    arc = circle(0, 0, rr_, 32, a0, a0 + ext, closed=False)
    decal(f"print · tap wave r{rr_}", curve_mesh(f"tap{rr_}", [stroke(arc, bk["tap_arc_pt"] * MM_PER_PT)]),
          INK["tap"], "L1", bk["tap_c"], front=False)
decal("print · TAP", text_mesh("TAP", "TAP", bk["tap_pt"] * MM_PER_PT, F_SANS_B), INK["tap_txt"], "L1", bk["tap_txt"], front=False)
decal("print · serial", text_mesh("SN", bk["sn"], bk["small_pt"] * MM_PER_PT, F_MONO), INK["small"], "L1", bk["sn_txt"], front=False)
decal("print · revision", text_mesh("REV", bk["rev"], bk["small_pt"] * MM_PER_PT, F_MONO), INK["small"], "L1", bk["rev_txt"], front=False)

# ---------------------------------------------------------------- the watch (estimates until measured)
W, PK = WATCH, D["pocket"]
# exploded, the watch floats centred in the gap between L8's top and L9's bottom (STEP + GAP wide)
l8 = layer_obj[split_after]
l8_top = l8["z_mm"] + l8["thickness_mm"] + k_layer(split_after)
k_watch = l8_top + (EXPLODE_STEP + GAP - W["t"]) / 2 - W["z"] - K_MID
watch = empty("watch", C_WATCH, stack, loc=(0, 0, W["z"]), size=6)
watch["note"] = "Fire-Boltt BSW051 in its silicone cover. 42 x 50 x 13 mm and the button height are ESTIMATES."
add_driver(watch, "location", 2, f"{W['z']:.4f} + e*{k_watch:.4f}", rig, {"e": "explode"})
w_r = PK["r"] - (PK["w"] - W["w"]) / 2                           # concentric with the pocket corner
body_me = curve_mesh("watch cover", [rrect(W["w"], W["h"], w_r, n=24)], W["t"])
body = mesh_object("watch · silicone cover", body_me, C_WATCH, watch, mat=M_SILICONE)
bev = body.modifiers.new("soft silicone edge", "BEVEL")
bev.width, bev.segments, bev.limit_method, bev.harden_normals = 1.1, 4, "ANGLE", True
GL_T = 0.6
glass_me = curve_mesh("watch glass", [rrect(W["w"] - 5, W["h"] - 5, 7, n=24)], GL_T)
glass = mesh_object("watch · glass", glass_me, C_WATCH, watch, loc=(0, 0, W["t"] - GL_T + 0.05), mat=M_GLASS)
gb = glass.modifiers.new("glass edge", "BEVEL")
gb.width, gb.segments, gb.limit_method, gb.harden_normals = 0.3, 3, "ANGLE", True

# crown / button: fluted, on the right side at the generator's button height, mid-thickness
CR_R, CR_L, CR_X = 1.7, 2.4, W["w"] / 2 + 0.7
bm = bmesh.new()
n = 96
rings = []
for x in (CR_X - CR_L / 2, CR_X + CR_L / 2):
    rings.append([bm.verts.new((x, W["btn_y"] + (CR_R if k % 2 == 0 else CR_R - 0.08) * math.cos(2 * math.pi * k / n),
                                W["t"] / 2 + (CR_R if k % 2 == 0 else CR_R - 0.08) * math.sin(2 * math.pi * k / n))) for k in range(n)])
for k in range(n):
    bm.faces.new((rings[0][k], rings[0][(k + 1) % n], rings[1][(k + 1) % n], rings[1][k]))
bm.faces.new(rings[0][::-1])
bm.faces.new(rings[1])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
crown_me = bpy.data.meshes.new("watch crown")
bm.to_mesh(crown_me); bm.free()
crown_me.shade_smooth(); crown_me.set_sharp_from_angle(angle=math.radians(50))
crown = mesh_object("watch · crown (its button)", crown_me, C_WATCH, watch, mat=M_CROWN)

# FOB OS eyes: two white pills on black, blinking every 4 s, drifting slowly (as on the preview site)
PX = W["sw"] / 368.0                                             # 368 px across the display
eyes = empty("eyes", C_WATCH, watch, loc=(0, 0, W["t"] + 0.05 + 0.02), size=3)
add_driver(eyes, "location", 0, f"{14 * PX:.4f}*sin(frame*2*pi/{FPS * 6})", rig, {})
add_driver(eyes, "location", 1, f"{-6 * PX:.4f}*cos(frame*2*pi/{FPS * ORBIT_S})", rig, {})
eye_me = curve_mesh("eye", [rrect(80 * PX, 150 * PX, 40 * PX - 1e-3, n=16)])
watch_parts = [body, glass, crown]
for side, ex in (("left", -66 * PX), ("right", 66 * PX)):
    e = mesh_object(f"eye · {side}", eye_me, C_WATCH, eyes, loc=(ex, 0, 0), mat=M_EYES)
    blink = f"(max(8/150, abs(cos(fmod(frame, {FPS * 4})/{FPS * 0.17:.3f}*pi))) if fmod(frame, {FPS * 4}) < {FPS * 0.17:.3f} else 1)"
    add_driver(e, "scale", 1, blink, rig, {})
    watch_parts.append(e)
for ob in watch_parts:
    add_driver(ob, "hide_viewport", None, "w < 0.5", rig, {"w": "watch"})
    add_driver(ob, "hide_render", None, "w < 0.5", rig, {"w": "watch"})

# ---------------------------------------------------------------- turntable
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, FPS * ORBIT_S
bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
rig.rotation_euler[2] = math.radians(ORBIT_START_DEG)
rig.keyframe_insert("rotation_euler", index=2, frame=1)
rig.rotation_euler[2] = math.radians(ORBIT_START_DEG + 360)
rig.keyframe_insert("rotation_euler", index=2, frame=FPS * ORBIT_S + 1)
sc.frame_set(1)

# ---------------------------------------------------------------- studio
TARGET = Vector((0, 0, HOVER + HALF_H))
look = empty("look at", C_STUDIO, loc=TARGET, size=5, kind="SPHERE")
cam_rig = empty("camera rig", C_STUDIO, loc=TARGET, rot=(math.radians(90 - CAM_PITCH), 0, 0), size=5)
cam_data = bpy.data.cameras.new("Story camera 9:16")
cam_data.lens, cam_data.sensor_width, cam_data.sensor_fit = CAM_LENS, 36.0, "AUTO"
cam_data.clip_start, cam_data.clip_end = 10.0, 5000.0
cam_data.dof.use_dof, cam_data.dof.focus_object, cam_data.dof.aperture_fstop = True, look, 8.0
cam = mesh_object("Story camera", cam_data, C_STUDIO, cam_rig, loc=(0, 0, CAM_DIST))
# pull back as the layers spread so the whole stack stays in frame (frame width is 20.25/lens x distance)
span = (k_layer(order[-1]) - k_layer(order[0])) + TOTAL
pull = max(0.0, span * 1.25 / (20.25 / CAM_LENS) - CAM_DIST)
add_driver(cam, "location", 2, f"{CAM_DIST:.1f} + e*{pull:.1f}", rig, {"e": "explode"})
sc.camera = cam

# backdrop: one sweep of paper, floor curving up into a wall
bm = bmesh.new()
prof = [(y, 0.0) for y in (-900, -300, 0, 120)]
R = 160.0
prof += [(120 + R * math.sin(math.radians(a)), R - R * math.cos(math.radians(a))) for a in range(6, 91, 6)]
prof += [(120 + R, z) for z in (400, 1000)]
cols = []
for x in (-1000, 1000):
    cols.append([bm.verts.new((x, y, z)) for (y, z) in prof])
for i in range(len(prof) - 1):
    bm.faces.new((cols[0][i], cols[1][i], cols[1][i + 1], cols[0][i + 1]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
sw_me = bpy.data.meshes.new("backdrop")
bm.to_mesh(sw_me); bm.free()
sw_me.shade_smooth()
sweep = mesh_object("backdrop sweep", sw_me, C_STUDIO, mat=M_SWEEP)


def area_light(name, pos, size, energy_e, size_y=None, color="#ffffff"):
    """energy_e = irradiance wanted at the fob (W/unit^2); power scales with distance squared."""
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size, ld.size_y = size, size_y or size
    dist = (Vector(pos) - TARGET).length
    ld.energy = energy_e * math.pi * dist * dist
    ld.color = lin(color)[:3]
    ob = mesh_object(name, ld, C_STUDIO, loc=TARGET + Vector(pos))
    con = ob.constraints.new("TRACK_TO")
    con.target, con.track_axis, con.up_axis = look, "TRACK_NEGATIVE_Z", "UP_Y"
    return ob


area_light("key · softbox upper left", (-230, -250, 230), 240, 2.2, color="#fff8f0")
area_light("fill · right", (300, -170, 30), 280, 0.55, color="#f0f4ff")
area_light("rim · back right strip", (170, 260, 110), 50, 3.2, size_y=280)
area_light("kicker · back left strip", (-210, 230, 60), 40, 1.4, size_y=220)

world = bpy.data.worlds.new("Studio")
sc.world = world
if world.node_tree is None: world.use_nodes = True
wn = world.node_tree.nodes
bg = wn.get("Background")
hdri = os.path.join(bpy.utils.system_resource("DATAFILES", path="studiolights/world"), "studio.exr")
if os.path.exists(hdri):
    env = wn.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(hdri)
    env.image.pack()
    world.node_tree.links.new(env.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 0.25

# ---------------------------------------------------------------- render + colour
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, 100
ee = sc.eevee
ee.taa_render_samples, ee.taa_samples = 64, 16
ee.use_raytracing = True
ee.use_shadows = True
sc.cycles.samples, sc.cycles.use_denoising = 256, True
sc.view_settings.view_transform = "Khronos PBR Neutral"   # keeps the sRGB paper colours true
sc.view_settings.look = "None"
sc.render.filepath = "//renders/orbit_"
try:
    sc.render.image_settings.media_type = "VIDEO"
except (AttributeError, TypeError):
    pass
try:
    sc.render.image_settings.file_format = "FFMPEG"
    sc.render.ffmpeg.format, sc.render.ffmpeg.codec = "MPEG4", "H264"
    sc.render.ffmpeg.constant_rate_factor = "HIGH"
except (AttributeError, TypeError) as exc:
    print("video output not set:", exc)

# ---------------------------------------------------------------- 3D print: two halves, split at the colour line
SPLIT = order.index("L5") + 1                                    # back = L1-L5 + skin (charcoal), front = L6-L11 (off-white)
groups = {"back-half": [n for n in names if n.startswith("SKIN") or order.index(n) < SPLIT],
          "front-half": [n for n in names if not n.startswith("SKIN") and order.index(n) >= SPLIT]}
tmp_coll = bpy.data.collections.new("_union")
sc.collection.children.link(tmp_coll)
print_report = []


def write_stl(path, me, flip_face_down=False):
    me.calc_loop_triangles()
    tris = []
    for t in me.loop_triangles:
        vs = [me.vertices[i].co.copy() for i in t.vertices]
        if flip_face_down:                                        # rotate 180 deg about x, front face onto the bed
            vs = [Vector((v.x, -v.y, TOTAL - v.z)) for v in vs]
        tris.append(vs)
    with open(path, "wb") as f:
        f.write(b"FOB-01 rev F, mm, generated by blender/build_fob.py".ljust(80, b" "))
        f.write(struct.pack("<I", len(tris)))
        for a, b, c in tris:
            nrm = (b - a).cross(c - a).normalized()
            f.write(struct.pack("<12fH", *nrm, *a, *b, *c, 0))


os.makedirs(PRINT_DIR, exist_ok=True)
for gname, members in groups.items():
    objs = []
    for nme in members:
        src = layer_obj[nme]
        cp = bpy.data.objects.new("_" + nme, src.data.copy())
        cp.matrix_world = Matrix.Translation((0, 0, src["z_mm"]))
        tmp_coll.objects.link(cp)
        objs.append(cp)
    base = objs[0]
    tmp_coll.objects.unlink(base)
    sc.collection.objects.link(base)
    mod = base.modifiers.new("union", "BOOLEAN")
    mod.operation, mod.operand_type, mod.collection, mod.solver = "UNION", "COLLECTION", tmp_coll, "EXACT"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(base.evaluated_get(dg))
    me.transform(base.matrix_world)
    me.name = f"print {gname}"
    for ob in list(tmp_coll.objects) + [base]:
        bpy.data.objects.remove(ob)
    vol, bad = solid_stats(me)
    me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(30))
    ob = mesh_object(f"print · {gname} ({'L1-L5 + skin, charcoal' if gname == 'back-half' else 'L6-L11, off-white'})", me, C_FDM,
                     mat=MAT["char_board"] if gname == "back-half" else MAT["white_board"])
    stl = os.path.join(PRINT_DIR, f"fob-01-revF-{gname}.stl")
    write_stl(stl, me, flip_face_down=(gname == "front-half"))
    print_report.append((gname, members, vol, bad, len(me.polygons), os.path.relpath(stl, ROOT)))
bpy.data.collections.remove(tmp_coll)
lc = bpy.context.view_layer.layer_collection.children[C_FDM.name]
lc.exclude = True                                                # kept in the file, out of the scene until you need it

# ---------------------------------------------------------------- the live controls + viewports
ctl_path = os.path.join(HERE, "fob_controls.py")
txt = bpy.data.texts.new("fob_controls.py")
txt.from_string(open(ctl_path).read())
txt.use_module = True

readme = bpy.data.texts.new("READ ME")
readme.from_string(f"""FOB-01 rev F, built by blender/build_fob.py from tools/revF_model.json. 1 unit = 1 mm.

Keys in the 3D viewport (or the FOB-01 tab in the N sidebar):
  1  Case            2  Case + watch            3  Layers (exploded)            4  Back
  Space plays the 12 s orbit; the eyes blink and drift while it plays.
If Blender says scripts are disabled, press "Allow Execution" once; without it, drag the
explode / watch / back sliders on the FOB-01 empty (Object properties > Custom Properties).

Watch + cover {W['w']:g} x {W['h']:g} x {W['t']:g} mm and the button height are ESTIMATES.
Change them at the top of tools/make_revF.py and run blender/build.sh.

The collection "3D print · two halves (FDM)" is excluded from the scene: tick it in the
outliner to see the two print bodies (also exported to blender/print/*.stl).
""")

for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type != "VIEW_3D":
            continue
        sp = area.spaces.active
        sp.clip_start, sp.clip_end = 1.0, 10000.0
        sp.lens = 50
        if screen.name == "Layout":
            sp.shading.type = "RENDERED"
            sp.region_3d.view_perspective = "CAMERA"
            sp.show_region_ui = True
            sp.overlay.show_relationship_lines = False
            sp.overlay.show_extras = True

# ---------------------------------------------------------------- report
print("\nlayer       t     area*t (generator)   volume (Blender)   diff     non-manifold edges")
for name, t, want, got, bad in report:
    print(f"{name:10s} {t:5.2f}   {want:12.4f}        {got:12.4f}     {got - want:+.4f}   {bad}")
print("\n3D print halves")
for gname, members, vol, bad, polys, stl in print_report:
    print(f"{gname:10s} {'+'.join(members):38s} volume {vol:9.1f} mm3  non-manifold {bad}  faces {polys}  -> {stl}")
print(f"\nexplode: step {EXPLODE_STEP} mm, watch gap {GAP:.1f} mm, camera pull-back {pull:.0f} mm")
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("saved", OUT)
