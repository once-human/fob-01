"""FOB-01 rev F in Blender, built from the generator's own geometry.

    blender -b --factory-startup -noaudio -P blender/build_fob.py -- tools/revF_model.json blender/fob-01-revF.blend

tools/make_revF.py is the source of truth. It writes tools/revF_model.json (every outline at
0.1 micron precision, the printed details, the watch numbers); this script only extrudes and dresses
that data, so change the numbers at the top of make_revF.py and run blender/build.sh to rebuild.

The model is the 3D-printed FOB-01: two parts (charcoal back shell, off-white front shell), with the
ring face painted orange. The eleven paper/board layers it came from sit in an excluded collection
for reference.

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
CAM_LENS, CAM_DIST, CAM_PITCH = 100.0, 330.0, 7.0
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


def silicone(name, hexcol):
    """Soft-touch silicone: matte, a velvet sheen at grazing angles, a fine moulded grain."""
    m, nt, bsdf = node_mat(name)
    N, Lk = nt.nodes, nt.links
    bsdf.inputs["Base Color"].default_value = lin(hexcol)
    bsdf.inputs["Roughness"].default_value = 0.62
    bsdf.inputs["Sheen Weight"].default_value = 0.35
    bsdf.inputs["Sheen Roughness"].default_value = 0.4
    bsdf.inputs["Sheen Tint"].default_value = lin("#8a8d96")
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 9.0; nz.inputs["Detail"].default_value = 8
    Lk.new(tc.outputs["Object"], nz.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.06; bp.inputs["Distance"].default_value = 0.01
    Lk.new(nz.outputs["Fac"], bp.inputs["Height"]); Lk.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


M_SILICONE = silicone("Watch cover silicone", "#1c1d21")
M_CROWN = plain("Watch crown", "#34353b", rough=0.28, metal=0.85)
M_SWEEP = plain("Backdrop paper", "#cbc6bd", rough=0.95)

def pla(name, hexcol, rough):
    """Matte PLA with 0.2 mm layer lines running around the walls (print direction = part z)."""
    m, nt, bsdf = node_mat(name)
    N, Lk = nt.nodes, nt.links
    bsdf.inputs["Base Color"].default_value = lin(hexcol)
    bsdf.inputs["Roughness"].default_value = rough
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ"); Lk.new(tc.outputs["Object"], sep.inputs["Vector"])
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 2 * math.pi / 0.2
    Lk.new(sep.outputs["Z"], mul.inputs[0])
    sn = N.new("ShaderNodeMath"); sn.operation = "SINE"; Lk.new(mul.outputs["Value"], sn.inputs[0])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.12; bp.inputs["Distance"].default_value = 0.008
    Lk.new(sn.outputs["Value"], bp.inputs["Height"]); Lk.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


M_PLA = {"charcoal": pla("PLA charcoal", "#2b2c30", 0.55), "offwhite": pla("PLA off-white", "#ece9e1", 0.5)}
M_PAINT = plain("Orange paint (ring face)", "#ff5a1f", rough=0.38)

# ---------------------------------------------------------------- collections + rig
C_FOB = collection("FOB-01 rev F · printed")
C_PARTS = collection("2 printed parts", C_FOB)
C_PRINT = collection("Printed details (pad print / decal)", C_FOB)
C_WATCH = collection("Watch (Fire-Boltt BSW051 + cover)", C_FOB)
C_STUDIO = collection("Studio")
C_PAPER = collection("Paper prototype · 11 cut layers (reference)")
C_TMP = collection("_cutters")

# ---- printed-version numbers. The outlines are the generator's; only the z stack changes for FDM.
I, SO = D["inputs"], D["solids"]
CARD2 = 2 * I["CARD"]                          # paper back (L1 + L2) = 0.8
FLOOR, NFC_RECESS, LIP = 1.2, 0.4, 0.8         # FDM: >= 0.8 under the tag, 0.8 front lip (4 layers at 0.2)
SHIFT = FLOOR - CARD2                          # every paper height above the back moves up by this
LAYER = {l["name"]: l for l in D["layers"]}
POCKET_TOP = LAYER["L11"]["z"] + SHIFT         # same 12.8 mm pocket as the paper build (0.2 squeeze into the cover)
TOTAL = POCKET_TOP + LIP
RING_TOP = LAYER["L5"]["z"] + SHIFT            # ring = full outline up to here (paper L1-L4)
SPLIT = LAYER["L6"]["z"] + SHIFT               # colour line = the joint between the two shells
RISE_TOP = LAYER["L7"]["z"] + SHIFT            # front shell's first 2 mm: 0.6 reveal + rises into the ring
KEY_Z = (LAYER["L5"]["z"] + SHIFT, LAYER["L8"]["z"] + SHIFT)
GROOVES = [(LAYER[n]["z"] + SHIFT, LAYER[n]["z"] + LAYER[n]["t"] + SHIFT) for n in ("L4", "L6", "L8")]
PAINT_T = 0.06                                 # orange paint on the ring face, masked with tape
fb = D["fb"]
CX, CY, CZ = (fb[0] + fb[2]) / 2, (fb[1] + fb[3]) / 2, TOTAL / 2
HALF_H = (fb[3] - fb[1]) / 2
X1 = D["body"]["x1"]

rig = empty("FOB-01", C_FOB, size=30, kind="CIRCLE", rot=(0, 0, math.radians(ORBIT_START_DEG)))
for key, val, desc in (("explode", 0.0, "Pull the two shells, the NFC tag and the watch apart (0..1)"),
                       ("watch", 1.0, "Show the watch (1) or the empty case (0)"),
                       ("back", 0.0, "Turn to the back (0..1)")):
    rig[key] = val
    rig.id_properties_ui(key).update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0, description=desc)
upright = empty("upright", C_FOB, rig, loc=(0, 0, HOVER + HALF_H), rot=(math.radians(90), 0, 0), size=4)
flip = empty("flip", C_FOB, upright, size=4)
add_driver(flip, "rotation_euler", 1, "b*pi", rig, {"b": "back"})
stack = empty("stack (generator coordinates)", C_FOB, flip, loc=(-CX, -CY, -CZ), size=4)


# ---------------------------------------------------------------- solids
def rings_of(polys):
    return [r for p in polys for r in [p["o"], *p["h"]]]


def prism(name, polys, z0, z1):
    me = curve_mesh(name, rings_of(polys), z1 - z0)
    me.transform(Matrix.Translation((0, 0, z0)))
    ob = bpy.data.objects.new(name, me)
    C_TMP.objects.link(ob)
    return ob


def box_prism(name, x0, y0, x1, y1, z0, z1):
    return prism(name, [{"o": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "h": []}], z0, z1)


def catmull(pts, z):
    """Smooth curve through (z, v) knots, flat outside them."""
    if z <= pts[0][0]:
        return pts[0][1]
    if z >= pts[-1][0]:
        return pts[-1][1]
    for i in range(len(pts) - 1):
        if pts[i][0] <= z <= pts[i + 1][0]:
            p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
            t = (z - p1[0]) / (p2[0] - p1[0])
            m1 = (p2[1] - p0[1]) / (p2[0] - p0[0]) * (p2[0] - p1[0])
            m2 = (p3[1] - p1[1]) / (p3[0] - p1[0]) * (p2[0] - p1[0])
            h00, h10, h01, h11 = 2*t**3 - 3*t**2 + 1, t**3 - 2*t**2 + t, -2*t**3 + 3*t**2, t**3 - t**2
            return h00 * p1[1] + h10 * m1 + h01 * p2[1] + h11 * m2


# the thumb dish, one smooth surface through the paper slices: depth and peak height per layer mid-height
DS = SO["dish"]
mid = lambda n: DS[n]["z"] + DS[n]["t"] / 2 + SHIFT
DEPTH = [(FLOOR, 0.0)] + [(mid(n), DS[n]["D"] + (0.6 if n == "L6" else 0.0)) for n in ("L3", "L4", "L5", "L6", "L7", "L8")] \
        + [(TOTAL, DS["L11"]["D"])]
PEAK = [(mid(n), DS[n]["yp"]) for n in ("L5", "L6", "L7", "L8", "L9", "L10")] + [(TOTAL, DS["L11"]["yp"])]


def dish_cutter():
    """Solid that removes the dish: x(y, z) = X1 + 0.3 - (depth(z) + 0.3) * cos^2 lens, H 14 above / 22 below the peak."""
    nz, ny, far = 80, 90, X1 + 8
    zs = [-1 + (TOTAL + 2) * i / nz for i in range(nz + 1)]
    bm = bmesh.new()
    S, O = [], []
    for z in zs:
        dep, yp = max(0.0, catmull(DEPTH, z)), catmull(PEAK, z)
        rs, ro = [], []
        for j in range(ny + 1):
            y = yp - 23 + 38 * j / ny
            H = 14.0 if y >= yp else 22.0
            f = math.cos(math.pi / 2 * min(1.0, abs(y - yp) / H)) ** 2
            rs.append(bm.verts.new((X1 + 0.3 - (dep + 0.3) * f, y, z)))
            ro.append(bm.verts.new((far, y, z)))
        S.append(rs); O.append(ro)
    for i in range(nz):
        for j in range(ny):
            bm.faces.new((S[i][j], S[i][j + 1], S[i + 1][j + 1], S[i + 1][j]))
            bm.faces.new((O[i][j], O[i + 1][j], O[i + 1][j + 1], O[i][j + 1]))
    for i in range(nz):                                         # close the y ends
        bm.faces.new((S[i][0], S[i + 1][0], O[i + 1][0], O[i][0]))
        bm.faces.new((S[i][ny], O[i][ny], O[i + 1][ny], S[i + 1][ny]))
    for j in range(ny):                                         # close the z ends
        bm.faces.new((S[0][j], O[0][j], O[0][j + 1], S[0][j + 1]))
        bm.faces.new((S[nz][j], S[nz][j + 1], O[nz][j + 1], O[nz][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("dish cutter")
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("dish cutter", me)
    C_TMP.objects.link(ob)
    return ob


def boolean(base, others, op):
    """Exact boolean of base with a set of objects; returns a new mesh, removes the inputs."""
    tmp = bpy.data.collections.new("_op")
    sc.collection.children.link(tmp)
    for o in others:
        for c_ in list(o.users_collection):
            c_.objects.unlink(o)
        tmp.objects.link(o)
    mod = base.modifiers.new("op", "BOOLEAN")
    mod.operation, mod.operand_type, mod.collection, mod.solver = op, "COLLECTION", tmp, "EXACT"
    me = bpy.data.meshes.new_from_object(base.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    base.modifiers.remove(mod)
    for o in others:
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)
    old = base.data
    base.data = me
    bpy.data.meshes.remove(old)
    return base


def cutters():
    """Everything both shells lose: pocket, button window, grip grooves, the dish."""
    out = [prism("pocket", SO["pocket"], FLOOR, POCKET_TOP), box_prism("button window", *D["key_win"][:2], *D["key_win"][2:], *KEY_Z),
           dish_cutter()]
    out += [prism(f"groove {i}", SO["ridge"], z0, z1) for i, (z0, z1) in enumerate(GROOVES)]
    return out


ring = D["ring"]
hole_c, gate_ang = Vector(ring["hole_c"]), math.radians(ring["gate_ang"])
gate_e = hole_c + Vector((math.cos(gate_ang), math.sin(gate_ang))) * (ring["ri"] - 1.0)
gate_dir = Vector((math.cos(math.radians(30)), math.sin(math.radians(30))))


def near_ring_opening(x, y):
    p = Vector((x, y))
    if (p - hole_c).length < ring["ri"] + 0.6:
        return True
    t = (p - gate_e).dot(gate_dir)
    return -1 < t < 15 and abs((p - gate_e - gate_dir * t).length) < ring["gate_w"] / 2 + 0.7


def round_edges(ob, z_face, width, inner_weight=None, inner_test=None):
    """Bevel the silhouette of one flat face: weight 1 outside, inner_weight on edges where inner_test is true."""
    me = ob.data
    bm = bmesh.new(); bm.from_mesh(me)
    lay = bm.edges.layers.float.get("bevel_weight_edge") or bm.edges.layers.float.new("bevel_weight_edge")
    n = 0
    for e in bm.edges:
        if all(abs(v.co.z - z_face) < 1e-4 for v in e.verts) and len(e.link_faces) == 2:
            nz = sorted(abs(f.normal.z) for f in e.link_faces)
            if nz[1] > 0.99 and nz[0] < 0.9:
                mx, my = (e.verts[0].co.x + e.verts[1].co.x) / 2, (e.verts[0].co.y + e.verts[1].co.y) / 2
                if near_ring_opening(mx, my):
                    continue
                if inner_test and inner_test(mx, my):
                    if inner_weight:
                        e[lay] = inner_weight; n += 1
                    continue
                e[lay] = 1.0; n += 1
    bm.to_mesh(me); bm.free()
    bev = ob.modifiers.new(f"round {z_face:g}", "BEVEL")
    bev.width, bev.segments, bev.limit_method, bev.harden_normals, bev.use_clamp_overlap = width, 6, "WEIGHT", True, True
    bev.profile = 0.5
    return n


win = SO["window"][0]["o"]
wx0, wx1 = min(p[0] for p in win), max(p[0] for p in win)
wy0, wy1 = min(p[1] for p in win), max(p[1] for p in win)
in_window = lambda x, y: wx0 - 0.3 < x < wx1 + 0.3 and wy0 - 0.3 < y < wy1 + 0.3

# back shell: ring through 0..RING_TOP, shoulders up to the split, NFC well
back = prism("back shell", SO["full"], 0, SPLIT)
cuts = cutters() + [prism("above the ring", SO["above_ring"], RING_TOP, SPLIT + 1),
                    prism("nfc well", SO["nfc"], FLOOR - NFC_RECESS, FLOOR + 1)]
back = boolean(back, cuts, "DIFFERENCE")
# front shell: 0.6 reveal + ring rise for 2 mm, then the full body to the face, window through the lip
front = prism("front shell", SO["rise"], SPLIT, RISE_TOP)
front = boolean(front, [prism("front body", SO["body"], RISE_TOP - 0.01, TOTAL)], "UNION")
front = boolean(front, cutters() + [prism("window", SO["window"], POCKET_TOP - 0.5, TOTAL + 1)], "DIFFERENCE")

PARTS = []
for ob, title, mat, k, job in (
        (back, "back shell · charcoal", "charcoal", -28.0, "floor, walls, the ring and its shoulders, NFC well, grip grooves, half the dish"),
        (front, "front shell · off-white", "offwhite", 28.0, "window lip, the rest of the walls and the dish, the 0.6 colour reveal")):
    for c_ in list(ob.users_collection):
        c_.objects.unlink(ob)
    C_PARTS.objects.link(ob)
    ob.name = title
    ob.parent = stack
    ob.data.materials.clear(); ob.data.materials.append(M_PLA[mat])
    ob.data.shade_smooth(); ob.data.set_sharp_from_angle(angle=math.radians(30))
    ob["job"] = job
    add_driver(ob, "location", 2, f"e*{k:.2f}", rig, {"e": "explode"})
    PARTS.append(ob)
n_back = round_edges(back, 0.0, 1.0)
n_front = round_edges(front, TOTAL, 1.5, inner_weight=0.3, inner_test=in_window)
bpy.data.collections.remove(C_TMP)
paint = mesh_object("paint · orange ring face", curve_mesh("ring paint", rings_of(SO["skin"]), PAINT_T), C_PRINT, back,
                    loc=(0, 0, RING_TOP), mat=M_PAINT)
paint["job"] = "Orange paint where your finger hooks the ring. Mask the shoulders with tape, two thin coats. Not in the STL."

# ---------------------------------------------------------------- the NFC tag: a 25 mm sticker in the 26 mm well on the floor
# 0.8 mm of plastic behind it, the watch sitting on it in front: trapped, no extra part needed
NFC = D["nfc"]
TAG_D, TAG_T = 25.0, 0.3
C_NFC = collection("NFC tag (NTAG215 sticker, 25 mm)", C_FOB)
tag = empty("NFC tag", C_NFC, stack, loc=(NFC["c"][0], NFC["c"][1], FLOOR - NFC_RECESS), size=4)
add_driver(tag, "location", 2, f"{FLOOR - NFC_RECESS:.2f} - e*14", rig, {"e": "explode"})
M_TAG = plain("NFC sticker", "#f3f2ee", rough=0.45)
M_COIL = plain("NFC antenna (copper)", "#b87333", rough=0.3, metal=1.0)
mesh_object("nfc · sticker", curve_mesh("nfc sticker", [circle(0, 0, TAG_D / 2, 96)], TAG_T), C_NFC, tag, mat=M_TAG)
mesh_object("nfc · chip", curve_mesh("nfc chip", [rrect(2.2, 2.2, 0.3, n=4)], 0.05), C_NFC, tag, loc=(0, -8.2, TAG_T), mat=M_COIL)
for i in range(5):
    r_ = 11.2 - 0.55 * i
    mesh_object(f"nfc · coil {i + 1}", curve_mesh(f"coil{i}", [circle(0, 0, r_ + 0.15, 96), circle(0, 0, r_ - 0.15, 96)], 0.02),
                C_NFC, tag, loc=(0, 0, TAG_T), mat=M_COIL)

# ---------------------------------------------------------------- paper prototype, for reference only
names = [l["name"] for l in D["layers"]]
LABEL = {"char_card": "charcoal card", "char_board": "charcoal board", "white_board": "off-white board",
         "white_card": "off-white card", "front": "off-white card (front)", "orange": "orange chart skin"}
paper_root = empty("paper prototype", C_PAPER, size=6)
paper_root.location = (90, 0, 0)
report = []
for l in D["layers"]:
    me = curve_mesh(l["name"], rings_of(l["geom"]), l["t"])
    vol, bad = solid_stats(me)
    area = sum(shoelace(p["o"]) - sum(shoelace(h) for h in p["h"]) for p in l["geom"])
    report.append((l["name"], l["t"], area * l["t"], vol, bad))
    skin = l["name"].startswith("SKIN")
    title = f"paper L{int(l['name'][1:]):02d} {LABEL[l['mat']]}" if not skin else "paper L04+ orange chart skin"
    ob = mesh_object(title, me, C_PAPER, paper_root, loc=(0, 0, l["z"]), mat=MAT[l["mat"]])
    ob["job"] = l["note"]
bpy.context.view_layer.layer_collection.children[C_PAPER.name].exclude = True

# ---------------------------------------------------------------- printed details (pad print or a decal on the plastic)
P = D["print"]
FONT_DIRS = ["/usr/share/fonts/liberation", "/usr/share/fonts/truetype/liberation", "/usr/share/fonts/TTF",
             "/Library/Fonts", "C:/Windows/Fonts"]


def font(filename):
    for d in FONT_DIRS:
        p = os.path.join(d, filename)
        if os.path.exists(p):
            return bpy.data.fonts.load(p, check_existing=True)
    return None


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
PRINT_LIFT = (0.02, 0.035, 0.05)


def decal(name, me, mat, xy, front_face=True, lift=0):
    if front_face:
        return mesh_object(name, me, C_PRINT, front, loc=(xy[0], xy[1], TOTAL + PRINT_LIFT[lift]), mat=mat)
    return mesh_object(name, me, C_PRINT, back, loc=(-xy[0], xy[1], -PRINT_LIFT[lift]), rot=(0, math.pi, 0), mat=mat)


fr = P["front"]
r = fr["screw_d"] / 2
for i, (sx, sy) in enumerate(fr["screws"]):
    decal(f"print · screw {i + 1}", curve_mesh(f"screw{i}", [circle(0, 0, r, 48)]), INK["screw"], (sx, sy))
    rw = 0.25 * MM_PER_PT
    decal(f"print · screw {i + 1} rim", curve_mesh(f"screwrim{i}", [circle(0, 0, r + rw / 2, 48), circle(0, 0, r - rw / 2, 48)]),
          INK["screw_line"], (sx, sy), lift=1)
    for ang in (40, 130):
        l_ = 0.62 * r
        cc, ss = math.cos(math.radians(ang)) * l_, math.sin(math.radians(ang)) * l_
        decal(f"print · screw {i + 1} slot {ang}", curve_mesh(f"slot{i}{ang}", [stroke([(-cc, -ss), (cc, ss)], 0.35 * MM_PER_PT)]),
              INK["screw_line"], (sx, sy), lift=2)
decal("print · FOB-01", text_mesh("FOB-01", "FOB-01", fr["fob_pt"] * MM_PER_PT, F_MONO_B), INK["fob"], fr["fob"])
# the paper build prints a hairline where the dish is; the printed part has the real dish, so no line here
bk = P["back_seen_from_behind"]
a0, ext = bk["tap_arc"]
for rr_ in bk["tap_r"]:
    arc = circle(0, 0, rr_, 32, a0, a0 + ext, closed=False)
    decal(f"print · tap wave r{rr_}", curve_mesh(f"tap{rr_}", [stroke(arc, bk["tap_arc_pt"] * MM_PER_PT)]),
          INK["tap"], bk["tap_c"], front_face=False)
decal("print · TAP", text_mesh("TAP", "TAP", bk["tap_pt"] * MM_PER_PT, F_SANS_B), INK["tap_txt"], bk["tap_txt"], front_face=False)
decal("print · serial", text_mesh("SN", bk["sn"], bk["small_pt"] * MM_PER_PT, F_MONO), INK["small"], bk["sn_txt"], front_face=False)
decal("print · revision", text_mesh("REV", bk["rev"], bk["small_pt"] * MM_PER_PT, F_MONO), INK["small"], bk["rev_txt"], front_face=False)

# ---------------------------------------------------------------- the watch (estimates until measured)
W, PK = D["watch"], D["pocket"]
watch = empty("watch", C_WATCH, stack, loc=(0, 0, FLOOR), size=6)
watch["note"] = "Fire-Boltt BSW051 in its silicone cover. 42 x 50 x 13 mm and the button height are ESTIMATES."
w_r = PK["r"] - (PK["w"] - W["w"]) / 2
body_ob = mesh_object("watch · silicone cover", curve_mesh("watch cover", [rrect(W["w"], W["h"], w_r, n=24)], W["t"]), C_WATCH, watch,
                      mat=M_SILICONE)
bev = body_ob.modifiers.new("soft silicone edge", "BEVEL")
bev.width, bev.segments, bev.limit_method, bev.harden_normals, bev.profile = 1.8, 8, "ANGLE", True, 0.6
GL_T = 0.8
GLASS_Z = W["t"] - GL_T + 0.05
glass = mesh_object("watch · glass + AMOLED", curve_mesh("watch glass", [rrect(W["w"] - 5, W["h"] - 5, 7, n=32)], GL_T), C_WATCH,
                    watch, loc=(0, 0, GLASS_Z))
gb = glass.modifiers.new("2.5D glass edge", "BEVEL")
gb.width, gb.segments, gb.limit_method, gb.harden_normals, gb.profile = 0.55, 10, "ANGLE", True, 0.5
CR_R, CR_L, CR_X = 1.7, 2.4, W["w"] / 2 + 0.7
bm = bmesh.new()
n = 96
crings = []
for x in (CR_X - CR_L / 2, CR_X + CR_L / 2):
    crings.append([bm.verts.new((x, W["btn_y"] + (CR_R if k % 2 == 0 else CR_R - 0.08) * math.cos(2 * math.pi * k / n),
                                 W["t"] / 2 + (CR_R if k % 2 == 0 else CR_R - 0.08) * math.sin(2 * math.pi * k / n))) for k in range(n)])
for k in range(n):
    bm.faces.new((crings[0][k], crings[0][(k + 1) % n], crings[1][(k + 1) % n], crings[1][k]))
bm.faces.new(crings[0][::-1]); bm.faces.new(crings[1])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
crown_me = bpy.data.meshes.new("watch crown")
bm.to_mesh(crown_me); bm.free()
crown_me.shade_smooth(); crown_me.set_sharp_from_angle(angle=math.radians(50))
crown = mesh_object("watch · crown (its button)", crown_me, C_WATCH, watch, mat=M_CROWN)
PX = W["sw"] / 368.0
eyes = empty("eyes", C_WATCH, watch, loc=(0, 0, W["t"] + 0.07), size=3)
add_driver(eyes, "location", 0, f"{14 * PX:.4f}*sin(frame*2*pi/{FPS * 6})", rig, {})
add_driver(eyes, "location", 1, f"{-6 * PX:.4f}*cos(frame*2*pi/{FPS * ORBIT_S})", rig, {})
blink = f"(max(8/150, abs(cos(fmod(frame, {FPS * 4})/{FPS * 0.17:.3f}*pi))) if fmod(frame, {FPS * 4}) < {FPS * 0.17:.3f} else 1)"
add_driver(eyes, "scale", 1, blink, rig, {})


def screen_material():
    """The watch face as one surface: black ink border, the AMOLED panel under it, the two eyes lit in the panel,
    all under a glossy glass coat with a faint smudge in its roughness. The eyes follow the "eyes" empty, so its
    drift and blink drivers move the pixels, not geometry."""
    m, nt, bsdf = node_mat("Watch face · glass over AMOLED")
    N, Lk = nt.nodes, nt.links

    def math_(op, a, b=None):
        n_ = N.new("ShaderNodeMath"); n_.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            Lk.new(v, n_.inputs[i]) if not isinstance(v, (int, float)) else setattr(n_.inputs[i], "default_value", v)
        return n_.outputs[0]

    def vmath(op, a, b=None):
        n_ = N.new("ShaderNodeVectorMath"); n_.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            Lk.new(v, n_.inputs[i]) if not isinstance(v, (tuple, list)) else setattr(n_.inputs[i], "default_value", v)
        return n_.outputs["Value" if op == "LENGTH" else "Vector"]

    def rounded_box(vec, hx, hy, r):
        """Signed distance to a rounded rectangle centred on 0 (negative inside)."""
        q = vmath("SUBTRACT", vmath("ABSOLUTE", vec), (hx - r, hy - r, 0.0))
        return math_("SUBTRACT", vmath("LENGTH", vmath("MAXIMUM", q, (0.0, 0.0, 0.0))), r)

    def inside(d, soft):
        mr = N.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"
        Lk.new(d, mr.inputs["Value"])
        mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = soft, -soft
        return mr.outputs["Result"]

    tc_screen = N.new("ShaderNodeTexCoord")                       # glass object space = watch mm
    flat = vmath("MULTIPLY", tc_screen.outputs["Object"], (1.0, 1.0, 0.0))
    panel = inside(rounded_box(flat, W["sw"] / 2, W["sh"] / 2, 3.5), 0.05)
    tc_eyes = N.new("ShaderNodeTexCoord"); tc_eyes.object = eyes      # moves and blinks with the eyes empty
    sep = N.new("ShaderNodeSeparateXYZ"); Lk.new(tc_eyes.outputs["Object"], sep.inputs["Vector"])
    ex = math_("SUBTRACT", math_("ABSOLUTE", sep.outputs["X"]), 66 * PX)     # both eyes at once, mirrored
    comb = N.new("ShaderNodeCombineXYZ"); Lk.new(ex, comb.inputs["X"]); Lk.new(sep.outputs["Y"], comb.inputs["Y"])
    d_eye = rounded_box(comb.outputs["Vector"], 40 * PX, 75 * PX, 40 * PX - 1e-3)
    core = math_("MULTIPLY", inside(d_eye, 0.045), panel)
    light = core

    # colour: ink border, then the panel's off-pixels (a hair lighter, cooler), then lit pixels
    c_border = N.new("ShaderNodeMix"); c_border.data_type = "RGBA"
    c_border.inputs["A"].default_value, c_border.inputs["B"].default_value = lin("#030304"), lin("#08090c")
    Lk.new(panel, c_border.inputs["Factor"])
    c_lit = N.new("ShaderNodeMix"); c_lit.data_type = "RGBA"
    Lk.new(c_border.outputs["Result"], c_lit.inputs["A"]); c_lit.inputs["B"].default_value = lin("#f2f5ff")
    Lk.new(core, c_lit.inputs["Factor"])
    Lk.new(c_lit.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Emission Color"].default_value = lin("#eef2ff")
    Lk.new(math_("MULTIPLY", light, 7.0), bsdf.inputs["Emission Strength"])
    bsdf.inputs["Roughness"].default_value = 0.4
    bsdf.inputs["Specular IOR Level"].default_value = 0.0              # the glass coat does all the reflecting
    # glass coat: mirror-smooth, with smudges that only show in a reflection
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat IOR"].default_value = 1.52
    smudge = N.new("ShaderNodeTexNoise"); smudge.inputs["Scale"].default_value = 0.09; smudge.inputs["Detail"].default_value = 3
    Lk.new(tc_screen.outputs["Object"], smudge.inputs["Vector"])
    sm = N.new("ShaderNodeMapRange")
    sm.inputs["From Min"].default_value, sm.inputs["From Max"].default_value = 0.5, 0.75
    sm.inputs["To Min"].default_value, sm.inputs["To Max"].default_value = 0.015, 0.09
    Lk.new(smudge.outputs["Fac"], sm.inputs["Value"])
    Lk.new(sm.outputs["Result"], bsdf.inputs["Coat Roughness"])
    return m


glass.data.materials.append(screen_material())
watch_parts = [body_ob, glass, crown]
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
span = 28.0 + 28.0 + TOTAL
pull = max(0.0, span * 1.35 / (20.25 / CAM_LENS) - CAM_DIST)
add_driver(cam, "location", 2, f"{CAM_DIST:.1f} + e*{pull:.1f}", rig, {"e": "explode"})
sc.camera = cam

bm = bmesh.new()
prof = [(y, 0.0) for y in (-900, -300, 0, 120)]
R = 160.0
prof += [(120 + R * math.sin(math.radians(a)), R - R * math.cos(math.radians(a))) for a in range(6, 91, 6)]
prof += [(120 + R, z) for z in (400, 1000)]
cols = [[bm.verts.new((x, y, z)) for (y, z) in prof] for x in (-1000, 1000)]
for i in range(len(prof) - 1):
    bm.faces.new((cols[0][i], cols[1][i], cols[1][i + 1], cols[0][i + 1]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
sw_me = bpy.data.meshes.new("backdrop")
bm.to_mesh(sw_me); bm.free()
sw_me.shade_smooth()
mesh_object("backdrop sweep", sw_me, C_STUDIO, mat=M_SWEEP)


def area_light(name, pos, size, energy_e, size_y=None, color="#ffffff"):
    """energy_e = irradiance wanted at the fob; power scales with distance squared."""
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
area_light("glint · card above the camera", (40, -420, 150), 140, 0.25, size_y=40)
# a tall strip at camera height, left of the lens: the bright bar that slides across the screen glass as it turns
area_light("glass strip · left of camera", (-330, -170, 0), 45, 0.5, size_y=320, color="#f6f8ff")

world = bpy.data.worlds.new("Studio")
sc.world = world
if world.node_tree is None:
    world.use_nodes = True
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
sc.view_settings.view_transform = "Khronos PBR Neutral"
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


# ---------------------------------------------------------------- STL for the printer (bevels applied, laid flat for the bed)
def write_stl(path, ob, flip_face_down=False, drop_to_bed=True):
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.calc_loop_triangles()
    verts = [v.co.copy() for v in me.vertices]
    if flip_face_down:
        verts = [Vector((v.x, -v.y, -v.z)) for v in verts]
    zmin = min(v.z for v in verts) if drop_to_bed else 0.0
    verts = [Vector((v.x, v.y, v.z - zmin)) for v in verts]
    with open(path, "wb") as f:
        f.write(b"FOB-01 rev F printed part, mm, blender/build_fob.py".ljust(80, b" "))
        f.write(struct.pack("<I", len(me.loop_triangles)))
        for t in me.loop_triangles:
            a, b, c_ = (verts[i] for i in t.vertices)
            nrm = (b - a).cross(c_ - a).normalized()
            f.write(struct.pack("<12fH", *nrm, *a, *b, *c_, 0))
    vol, bad = solid_stats(me)
    bpy.data.meshes.remove(me)
    return vol, bad


os.makedirs(PRINT_DIR, exist_ok=True)
for old in os.listdir(PRINT_DIR):
    if old.endswith(".stl"):
        os.remove(os.path.join(PRINT_DIR, old))
print_report = []
for ob, fname, flipit in ((back, "fob-01-revF-back-shell-charcoal.stl", False),
                          (front, "fob-01-revF-front-shell-offwhite.stl", True)):
    path_ = os.path.join(PRINT_DIR, fname)
    vol, bad = write_stl(path_, ob, flip_face_down=flipit)
    print_report.append((ob.name, vol, bad, os.path.relpath(path_, ROOT)))


# ---------------------------------------------------------------- the live controls + viewports
ctl_path = os.path.join(HERE, "fob_controls.py")
txt = bpy.data.texts.new("fob_controls.py")
txt.from_string(open(ctl_path).read())
txt.use_module = True

readme = bpy.data.texts.new("READ ME")
readme.from_string(f"""FOB-01 rev F, built by blender/build_fob.py from tools/revF_model.json. 1 unit = 1 mm.

Keys in the 3D viewport (or the FOB-01 tab in the N sidebar):
  1  Case            2  Case + watch            3  Parts (exploded)            4  Back
  Space plays the 12 s orbit; the eyes blink and drift while it plays.
If Blender says scripts are disabled, press "Allow Execution" once; without it, drag the
explode / watch / back sliders on the FOB-01 empty (Object properties > Custom Properties).

Watch + cover {W['w']:g} x {W['h']:g} x {W['t']:g} mm and the button height are ESTIMATES.
Change them at the top of tools/make_revF.py and run blender/build.sh.

Two printed parts, {TOTAL:g} mm thick (FDM, 0.2 mm layers):
  back shell · charcoal     floor, ring, shoulders, NFC well     prints flat on its back
  front shell · off-white   window lip, upper walls, the dish    prints face down
The ring face is painted orange (masked with tape), not printed. The 25 mm NFC sticker lies in the
0.4 mm well on the floor: 0.8 mm of plastic behind it, the watch holding it down in front.
STLs: blender/print/*.stl. The 11 cut layers of the paper prototype are in the excluded
collection "Paper prototype"; tick it in the outliner to compare.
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
print("\npaper layer t     area*t (generator)   volume (Blender)   diff     non-manifold edges")
for name, t, want, got, bad in report:
    print(f"{name:10s} {t:5.2f}   {want:12.4f}        {got:12.4f}     {got - want:+.4f}   {bad}")
print(f"\nprinted parts, {TOTAL:g} mm thick (floor {FLOOR:g}, pocket {POCKET_TOP - FLOOR:g}, lip {LIP:g})")
for name, vol, bad, stl in print_report:
    print(f"{name:26s} volume {vol:9.1f} mm3  non-manifold edges {bad}  -> {stl}")
print(f"rounded edges: back {n_back}, front {n_front}; camera pull-back {pull:.0f} mm")
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("saved", OUT)
