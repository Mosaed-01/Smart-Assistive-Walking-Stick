"""
Smart Assistive Walking Stick - Blender prototype model
=======================================================

Builds a complete 3D prototype of the smart walking stick, with every
component placed and wired exactly as in the project's pin-by-pin wiring:

  Upper HC-SR04 (head level)  Trig D7  Echo D8     - front, under the handle, tilted UP 15 deg
  Lower HC-SR04 (ground)      Trig D10 Echo D11    - front, low on the shaft, tilted DOWN 25 deg
  IR obstacle (HW-201)        OUT  D12             - front, near the tip, tilted DOWN 30 deg
  Water sensor                S A0, + A3, - GND    - at the tip, traces ~6 mm above ground
  Touch TTP223                OUT D4               - top of the handle (thumb)
  Tilt module                 DO  D3               - inside the control box, mounted at an angle
  Push button (cancel)        D2 / GND             - top of the handle, behind the touch pad
  LDR + 10k                   A1                   - top of the control box, facing the sky
  1 W LED module              S D9                 - front, below the control box, tilted DOWN
  Buzzer                      + D13                - top of the control box
  Vibration motor 1 (M1)      D5 -> 1k -> Q1 2N2222 - underside of the grip (index finger), red in c8
  Vibration motor 2 (M2)      shares Q1 (D5)        - underside of the grip (little finger), red in d8
  Supply capacitors C1, C2    470 uF / 100 uF       - bottom rails, columns 11 and 20 (+ long leg, - stripe)
  Battery 1S2P (2x18650 ||)   B+/B- of power bank  - pod on the back (-X) side of the shaft
  Power bank board JX-887Y    USB-A 5V (cut cable) -> switch -> 5V rail, micro-USB = charging
  Voltage sensor (0-25 V)     S -> A2              - inside the control box, rear wall

Axes: +Z up, +Y = walking direction (front), +X = user's right side.

Run (headless):
  blender -b --python smart_stick_blender.py -- <output_dir> [--render] [--cycles] [--only=view1,view2]
Produces <output_dir>/SmartStick_Prototype.blend and, with --render, PNGs in <output_dir>/renders.
"""
import bpy
import bmesh
import os
import sys
from math import radians, sin, cos, pi
from mathutils import Vector, Matrix, Quaternion

# ----------------------------------------------------------------- args
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
pos_args = [a for a in argv if not a.startswith("--")]
OUT_DIR = os.path.abspath(pos_args[0]) if pos_args else os.getcwd()
DO_RENDER = "--render" in argv
USE_CYCLES = "--cycles" in argv
ONLY = []
for a in argv:
    if a.startswith("--only="):
        ONLY = a.split("=", 1)[1].split(",")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.length_unit = 'MILLIMETERS'
MM = 0.001
X = Vector((1, 0, 0))


# ----------------------------------------------------------------- collections
def new_coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(c)
    return c


C_STICK = new_coll("01_Stick_Structure")
C_ELEC = new_coll("02_Electronics")
C_WIRE = new_coll("03_Wiring")
C_LABEL = new_coll("04_Labels")
C_ENV = new_coll("05_Environment")
CUR = [C_STICK]


def use(coll):
    CUR[0] = coll


# ----------------------------------------------------------------- materials
def mat(name, color, metal=0.0, rough=0.5, alpha=1.0, emit=None, emit_strength=0.0,
        transmission=0.0, ior=1.45, coat=0.0):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
        out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None) \
            or nt.nodes.new('ShaderNodeOutputMaterial')
        nt.links.new(bsdf.outputs[0], out.inputs[0])

    def s(key, val):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = val

    s("Base Color", (*color, 1.0))
    s("Metallic", metal)
    s("Roughness", rough)
    s("Alpha", alpha)
    if coat:
        s("Coat Weight", coat)
    if emit:
        s("Emission Color", (*emit, 1.0))
        s("Emission Strength", emit_strength)
    if transmission:
        s("Transmission Weight", transmission)
        s("IOR", ior)
    m.diffuse_color = (*color, alpha)
    m.metallic = metal
    m.roughness = rough
    if alpha < 1.0:
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
        try:
            m.use_backface_culling = False
        except Exception:
            pass
    return m


M = {
    "cane": mat("Cane_White", (0.92, 0.92, 0.9), rough=0.25, coat=0.3),
    "cane_red": mat("Cane_Red_Reflective", (0.75, 0.02, 0.02), rough=0.3, coat=0.4),
    "rubber": mat("Rubber_Black", (0.02, 0.02, 0.022), rough=0.85),
    "grip": mat("Grip_Rubber", (0.04, 0.04, 0.045), rough=0.7),
    "plastic_dark": mat("Plastic_DarkGray", (0.07, 0.075, 0.08), rough=0.45),
    "plastic_gray": mat("Plastic_Gray", (0.28, 0.29, 0.3), rough=0.5),
    "acrylic": mat("Acrylic_Clear", (0.85, 0.92, 1.0), rough=0.03, alpha=0.12),
    "pcb_blue": mat("PCB_Blue", (0.0, 0.16, 0.42), rough=0.35),
    "pcb_uno": mat("PCB_Uno_Teal", (0.0, 0.33, 0.45), rough=0.35),
    "pcb_red": mat("PCB_Red", (0.55, 0.03, 0.03), rough=0.35),
    "pcb_dark": mat("PCB_DarkGreen", (0.02, 0.18, 0.12), rough=0.35),
    "silver": mat("Metal_Silver", (0.8, 0.8, 0.82), metal=1.0, rough=0.22),
    "chrome": mat("Metal_Chrome", (0.95, 0.95, 0.95), metal=1.0, rough=0.05),
    "gold": mat("Metal_Gold", (0.95, 0.7, 0.3), metal=1.0, rough=0.25),
    "brass": mat("Metal_Brass", (0.8, 0.6, 0.3), metal=1.0, rough=0.35),
    "mesh": mat("Transducer_Mesh", (0.12, 0.12, 0.12), metal=0.6, rough=0.6),
    "chip": mat("IC_Black", (0.015, 0.015, 0.015), rough=0.4),
    "header": mat("Header_Black", (0.01, 0.01, 0.01), rough=0.6),
    "bb_white": mat("Breadboard_White", (0.88, 0.88, 0.85), rough=0.6),
    "bb_hole": mat("Breadboard_Hole", (0.05, 0.05, 0.05), rough=0.9),
    "rail_red": mat("Rail_Red", (0.8, 0.05, 0.05), rough=0.5),
    "rail_blue": mat("Rail_Blue", (0.05, 0.15, 0.8), rough=0.5),
    "pot_blue": mat("Potentiometer_Blue", (0.05, 0.3, 0.85), rough=0.4),
    "white": mat("White_Plastic", (0.95, 0.95, 0.95), rough=0.4),
    "resistor": mat("Resistor_Body", (0.82, 0.72, 0.52), rough=0.5),
    "led_clear": mat("LED_Clear", (0.8, 0.85, 1.0), rough=0.05, alpha=0.45),
    "led_emit": mat("LED_Emitter", (1.0, 0.95, 0.75), emit=(1.0, 0.95, 0.8), emit_strength=25.0),
    "ldr": mat("LDR_Face", (0.85, 0.45, 0.15), rough=0.4),
    "copper": mat("Copper_Pad", (0.85, 0.5, 0.3), metal=1.0, rough=0.3),
    "cell_blue": mat("Cell_Wrap_Blue", (0.05, 0.25, 0.75), rough=0.3, coat=0.5),
    "cell_green": mat("Cell_Wrap_Green", (0.05, 0.5, 0.25), rough=0.3, coat=0.5),
    "floor": mat("Floor", (0.42, 0.42, 0.4), rough=0.8),
    "water": mat("Puddle_Water", (0.25, 0.45, 0.65), rough=0.03, alpha=0.5),
    "label": mat("Label_Text", (0.03, 0.03, 0.04), rough=0.6),
    "leader": mat("Label_Leader", (0.15, 0.15, 0.18), rough=0.6),
    "silk": mat("Silkscreen_White", (0.95, 0.95, 0.95), rough=0.5),
}
BAND = {
    "black": (0.02, 0.02, 0.02), "brown": (0.35, 0.16, 0.05), "red": (0.8, 0.05, 0.04),
    "orange": (0.95, 0.4, 0.02), "gold": (0.85, 0.65, 0.2),
}
BAND_M = {k: mat("Band_" + k, v, rough=0.4, metal=(1.0 if k == "gold" else 0.0)) for k, v in BAND.items()}
BAND_M["silver_stripe"] = M["silver"]
WIRE_RGB = {
    "red": (0.8, 0.04, 0.03), "black": (0.015, 0.015, 0.015), "yellow": (0.95, 0.75, 0.05),
    "green": (0.05, 0.55, 0.12), "blue": (0.04, 0.2, 0.85), "orange": (0.95, 0.38, 0.02),
    "white": (0.9, 0.9, 0.9), "purple": (0.45, 0.1, 0.7), "brown": (0.35, 0.18, 0.06),
    "gray": (0.45, 0.45, 0.45), "leg": (0.75, 0.75, 0.78),
}
WIRE_M = {k: mat("Wire_" + k, v, rough=0.4, metal=(1.0 if k == "leg" else 0.0)) for k, v in WIRE_RGB.items()}


# ----------------------------------------------------------------- geometry helpers
def _finish(name, bm, m, parent, loc, rot, smooth_all=False):
    me = bpy.data.meshes.new(name)
    if smooth_all:
        for f in bm.faces:
            f.smooth = True
    bm.to_mesh(me)
    bm.free()
    if m is not None:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    CUR[0].objects.link(ob)
    if parent is not None:
        ob.parent = parent
    ob.location = loc
    if isinstance(rot, Quaternion):
        ob.rotation_mode = 'QUATERNION'
        ob.rotation_quaternion = rot
    else:
        ob.rotation_euler = rot
    return ob


def box(name, size, loc, m, parent=None, rot=(0, 0, 0), bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    ob = _finish(name, bm, m, parent, loc, rot)
    if bevel > 0:
        md = ob.modifiers.new("Bevel", 'BEVEL')
        md.width = bevel
        md.segments = 2
    return ob


def cyl(name, r, depth, loc, m, parent=None, axis='Z', rot=(0, 0, 0), seg=32, r2=None, caps=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=seg,
                          radius1=r, radius2=(r if r2 is None else r2), depth=depth)
    if axis == 'Y':
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(radians(-90), 3, 'X'))
    elif axis == 'X':
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(radians(90), 3, 'Y'))
    bm.normal_update()
    av = {'X': X, 'Y': Vector((0, 1, 0)), 'Z': Vector((0, 0, 1))}[axis]
    for f in bm.faces:
        f.smooth = abs(f.normal.dot(av)) < 0.7
    return _finish(name, bm, m, parent, loc, rot)


def cyl_between(name, r, p1, p2, m, parent=None, seg=24, caps=True):
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    ob = cyl(name, r, d.length, (p1 + p2) / 2, m, parent, 'Z', seg=seg, caps=caps)
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return ob


def sphere(name, r, loc, m, parent=None, scale=(1, 1, 1), rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=r)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    return _finish(name, bm, m, parent, loc, rot, smooth_all=True)


def torus(name, R, r, loc, m, parent=None, rot=(0, 0, 0), seg=40, sseg=12):
    bm = bmesh.new()
    rings = []
    for i in range(seg):
        a = 2 * pi * i / seg
        ring = []
        for j in range(sseg):
            b = 2 * pi * j / sseg
            ring.append(bm.verts.new(((R + r * cos(b)) * cos(a), (R + r * cos(b)) * sin(a), r * sin(b))))
        rings.append(ring)
    for i in range(seg):
        for j in range(sseg):
            bm.faces.new((rings[i][j], rings[(i + 1) % seg][j],
                          rings[(i + 1) % seg][(j + 1) % sseg], rings[i][(j + 1) % sseg]))
    return _finish(name, bm, m, parent, loc, rot, smooth_all=True)


def text(name, body, loc, size, m, parent=None, rot=(0, 0, 0), align='LEFT', extrude=0.0):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    cu.size = size
    cu.align_x = align
    cu.align_y = 'CENTER'
    cu.extrude = extrude
    cu.materials.append(m)
    ob = bpy.data.objects.new(name, cu)
    CUR[0].objects.link(ob)
    if parent is not None:
        ob.parent = parent
    ob.location = loc
    ob.rotation_euler = rot
    return ob


def fillet(pts, rmax):
    """Round every corner of a polyline with a small quadratic arc (cable-like, no overshoot)."""
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        A, P, B = pts[i - 1], pts[i], pts[i + 1]
        da, db = A - P, B - P
        if da.length < 1e-6 or db.length < 1e-6:
            continue
        rr = min(rmax, da.length * 0.45, db.length * 0.45)
        P1 = P + da.normalized() * rr
        P2 = P + db.normalized() * rr
        for k in range(7):
            t = k / 6
            out.append((1 - t) ** 2 * P1 + 2 * (1 - t) * t * P + t * t * P2)
    out.append(pts[-1])
    return out


def curve(name, pts, m, r, coll=None, rmax=0.004):
    clean = []
    for p in pts:
        p = Vector(p)
        if not clean or (p - clean[-1]).length > 1e-5:
            clean.append(p)
    clean = fillet(clean, rmax)
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = r
    cu.bevel_resolution = 3
    cu.resolution_u = 12
    try:
        cu.use_fill_caps = True
    except Exception:
        pass
    sp = cu.splines.new('POLY')
    sp.points.add(len(clean) - 1)
    for pt, p in zip(sp.points, clean):
        pt.co = (p.x, p.y, p.z, 1.0)
    cu.materials.append(m)
    ob = bpy.data.objects.new(name, cu)
    (coll or C_WIRE).objects.link(ob)
    return ob


class Frame:
    """A local coordinate frame (an Empty) in millimetres; children are built in mm."""

    def __init__(self, name, origin, xaxis, yaxis, scale=MM):
        x = Vector(xaxis).normalized()
        y = Vector(yaxis)
        y = (y - x * y.dot(x)).normalized()
        z = x.cross(y)
        self.R = Matrix((x, y, z)).transposed()
        self.M = Matrix.Translation(Vector(origin)) @ self.R.to_4x4() @ Matrix.Scale(scale, 4)
        e = bpy.data.objects.new(name, None)
        CUR[0].objects.link(e)
        e.empty_display_size = 6
        e.matrix_world = self.M
        self.obj = e

    def w(self, p):
        return self.M @ Vector(p)

    def d(self, v):
        return (self.R @ Vector(v)).normalized()


def front_frame(name, z, tilt_deg, dist):
    t = radians(tilt_deg)
    return Frame(name, (0, dist, z), (1, 0, 0), (0, cos(t), sin(t)))


# ================================================================= STICK STRUCTURE
use(C_STICK)
R_STICK = 0.0125
Z_TOP = 0.92
GRIP_Z, GRIP_R = 0.935, 0.017

cyl("Cane_Shaft", R_STICK, Z_TOP - 0.035, (0, 0, (Z_TOP + 0.035) / 2), M["cane"], seg=48)
cyl("Cane_Red_Band", R_STICK + 0.0003, 0.10, (0, 0, 0.45), M["cane_red"], seg=48)
cyl("Rubber_Tip", 0.0138, 0.030, (0, 0, 0.020), M["rubber"], seg=48)
sphere("Rubber_Tip_Round", 0.0138, (0, 0, 0.0065), M["rubber"], scale=(1, 1, 0.45))
cyl("Tip_Ferrule", 0.0132, 0.006, (0, 0, 0.038), M["silver"], seg=48)

# Handle (offset grip running front-to-back, user holds it with the index finger forward)
cyl("Handle_Ferrule", 0.0136, 0.014, (0, 0, 0.911), M["silver"], seg=48)
cyl("Handle_Grip", GRIP_R, 0.140, (0, -0.035, GRIP_Z), M["grip"], axis='Y', seg=48)
sphere("Handle_Grip_FrontCap", GRIP_R, (0, 0.035, GRIP_Z), M["grip"], scale=(1, 0.6, 1))
sphere("Handle_Grip_RearCap", GRIP_R, (0, -0.105, GRIP_Z), M["grip"], scale=(1, 0.8, 1))
for i, yy in enumerate((-0.046, -0.055, -0.092, -0.099)):
    torus(f"Grip_Rib_{i}", GRIP_R, 0.0011, (0, yy, GRIP_Z), M["grip"], rot=(radians(90), 0, 0))

# Sensor collars (clamps) on the shaft
for nm, zc in (("Collar_UpperUS", 0.86), ("Collar_Box_Top", 0.77), ("Collar_Battery_Top", 0.67),
               ("Collar_Box_Bottom", 0.63), ("Collar_LED", 0.56), ("Collar_LowerUS", 0.30),
               ("Collar_IR", 0.17), ("Collar_Water", 0.057)):
    cyl(nm, 0.0158, 0.012, (0, 0, zc), M["plastic_gray"], seg=48)


# ================================================================= MODULE BUILDERS
def bracket(f, length=12.0, h=12.0):
    box(f.obj.name + "_Bracket", (12, length, h), (0, -length / 2, 0), M["plastic_gray"], f.obj, bevel=0.8)


def hcsr04(name, z, tilt, pcb_mat, variant_text):
    f = front_frame(name, z, tilt, 0.0245)
    o = f.obj
    box(name + "_PCB", (45, 1.6, 20), (0, 0.8, 0), pcb_mat, o, bevel=0.3)
    for side, xx in (("T", -13), ("R", 13)):
        cyl(f"{name}_Transducer_{side}", 8, 12, (xx, 1.6 + 6, 0), M["silver"], o, axis='Y')
        cyl(f"{name}_Mesh_{side}", 7.0, 0.4, (xx, 13.7, 0), M["mesh"], o, axis='Y')
    box(name + "_Crystal", (10, 3.5, 4), (0, 3.4, 6.5), M["silver"], o, bevel=1.2)
    box(name + "_IC1", (5, 1.5, 6), (0, 2.35, -2), M["chip"], o)
    box(name + "_HeaderBase", (10.2, 2.5, 2.5), (0, 0.8, -11.25), M["header"], o)
    text(name + "_Silk", variant_text, (0, 1.65, 8.2), 2.2, M["silk"], o, rot=(radians(90), 0, 0), align='CENTER')
    bracket(f)
    pins = {}
    for nm, xx in zip(("VCC", "Trig", "Echo", "GND"), (-3.81, -1.27, 1.27, 3.81)):
        box(f"{name}_Pin_{nm}", (0.64, 0.64, 7), (xx, 0.8, -13.5), M["gold"], o)
        pins[nm] = xx
    return f, pins


def pin_exit_down(f, xx, a, rc, z_drop=0.006):
    """Points from a down-pointing pin back to the cable bundle on the shaft."""
    p0 = f.w((xx, 0.8, -16.5))
    p1 = f.w((xx, 0.8, -20))
    p2 = f.w((xx, -8, -23))
    pj = Vector((rc * cos(radians(a)), rc * sin(radians(a)), p2.z - z_drop))
    return [p0, p1, p2, pj]


use(C_ELEC)
RC = 0.018  # radius of the cable bundle around the shaft
CONNS = []


def conn(name, pts, dest, color, kind, angle=None, g=None):
    CONNS.append(dict(name=name, pts=[Vector(p) for p in pts], dest=dest, color=color,
                      kind=kind, angle=angle, g=g))


# ---------------- Upper ultrasonic (head level): D7 / D8, tilted up
UUS, uus_pins = hcsr04("Ultrasonic_Upper_HeadLevel", 0.86, 15, M["pcb_blue"], "HC-SR04")
up_g = 0
for nm, dest, col, a in (("VCC", "R:tp", "red", 14), ("Trig", "U:D7", "yellow", 18),
                         ("Echo", "U:D8", "green", 22), ("GND", "R:tm", "black", 26)):
    conn(f"W_UpperUS_{nm}", pin_exit_down(UUS, uus_pins[nm], a, RC), dest, col, "upper", a, up_g)
    up_g += 1

# ---------------- Lower ultrasonic (ground level): D10 / D11, tilted down
LUS, lus_pins = hcsr04("Ultrasonic_Lower_GroundLevel", 0.30, -25, M["pcb_dark"], "Trig/Rx/SCL")

# ---------------- IR obstacle module HW-201: OUT D12
IR = front_frame("IR_Obstacle_HW201", 0.17, -30, 0.0215)
o = IR.obj
box("IR_PCB", (31, 1.6, 14), (0, 0.8, 0), M["pcb_blue"], o, bevel=0.3)
cyl("IR_Emitter_LED", 2.5, 6, (-4, 4.6, 2.5), M["led_clear"], o, axis='Y')
sphere("IR_Emitter_Dome", 2.5, (-4, 7.6, 2.5), M["led_clear"], o)
cyl("IR_Receiver_Photodiode", 2.5, 6, (4, 4.6, 2.5), M["chip"], o, axis='Y')
sphere("IR_Receiver_Dome", 2.5, (4, 7.6, 2.5), M["chip"], o)
box("IR_Potentiometer", (6.5, 4.5, 6.5), (-10.5, 3.85, -2), M["pot_blue"], o)
box("IR_Pot_Screw", (0.8, 0.3, 4), (-10.5, 6.2, -2), M["white"], o)
box("IR_LM393", (5, 1.5, 4), (10, 2.35, -2.5), M["chip"], o)
box("IR_HeaderBase", (7.6, 2.5, 2.5), (0, 0.8, -8.25), M["header"], o)
bracket(IR, length=9, h=10)
ir_pins = {}
for nm, xx in zip(("OUT", "GND", "VCC"), (-2.54, 0, 2.54)):
    box(f"IR_Pin_{nm}", (0.64, 0.64, 6), (xx, 0.8, -10.5), M["gold"], o)
    ir_pins[nm] = xx

# ---------------- Water sensor at the tip: S A0, + A3, - GND
WAT = Frame("Water_Sensor", (0, 0.0175, 0.037), (1, 0, 0), (0, 1, 0))
o = WAT.obj
box("Water_PCB", (20, 1.6, 62), (0, 0.8, 0), M["pcb_red"], o, bevel=0.3)
for i in range(10):
    xx = -8.1 + i * 1.8
    box(f"Water_Trace_{i}", (0.9, 0.1, 40), (xx, 1.65, -10 + (1.5 if i % 2 else -1.5)), M["silver"], o)
box("Water_Bus_A", (18, 0.1, 0.9), (0, 1.65, 11.5), M["silver"], o)
box("Water_Bus_B", (18, 0.1, 0.9), (0, 1.65, -30.0), M["silver"], o)
box("Water_LED", (1.6, 0.8, 0.8), (6, 2.0, 20), M["rail_red"], o)
box("Water_Resistor", (2, 0.6, 1.2), (-6, 1.9, 20), M["chip"], o)
box("Water_HeaderBase", (7.6, 2.5, 2.5), (0, 0.8, 32.25), M["header"], o)
box("Water_Spacer", (8, 3.5, 10), (0, -1.75, 20), M["plastic_gray"], o)
text("Water_Silk", "S  +  -", (0, 1.7, 27), 2.2, M["silk"], o, rot=(radians(90), 0, 0), align='CENTER')
wat_pins = {}
for nm, xx in zip(("S", "+", "-"), (-2.54, 0, 2.54)):
    box(f"Water_Pin_{nm}", (0.64, 0.64, 6), (xx, 0.8, 34.5), M["gold"], o)
    wat_pins[nm] = xx

# ---------------- 1 W LED torch module: S D9, tilted down
LED = front_frame("LED_Torch_Module", 0.56, -20, 0.0245)
o = LED.obj
box("LED_PCB", (22, 1.6, 16), (0, 0.8, 0), M["pcb_red"], o, bevel=0.3)
box("LED_Base", (5.5, 1.5, 5.5), (0, 2.35, 2), M["white"], o)
sphere("LED_Emitter_Dome", 2.3, (0, 3.2, 2), M["led_emit"], o, scale=(1, 0.8, 1))
cyl("LED_Reflector", 3.2, 9, (0, 6.6, 2), M["chrome"], o, axis='Y', r2=9, caps=False, seg=40)
cyl("LED_Housing", 9.8, 9.5, (0, 6.6, 2), M["plastic_dark"], o, axis='Y', caps=False, seg=40)
torus("LED_Bezel", 9.4, 0.8, (0, 11.2, 2), M["plastic_dark"], o, rot=(radians(90), 0, 0))
cyl("LED_Lens", 9.2, 0.5, (0, 11.1, 2), M["led_clear"], o, axis='Y', seg=40)
box("LED_HeaderBase", (7.6, 2.5, 2.5), (0, 0.8, -9.25), M["header"], o)
text("LED_Silk", "G VCC S", (0, 1.65, -5.5), 1.8, M["silk"], o, rot=(radians(90), 0, 0), align='CENTER')
bracket(LED)
led_pins = {}
for nm, xx in zip(("G", "VCC", "S"), (-2.54, 0, 2.54)):
    box(f"LED_Pin_{nm}", (0.64, 0.64, 6), (xx, 0.8, -11.5), M["gold"], o)
    led_pins[nm] = xx
spot_data = bpy.data.lights.new("Torch_Beam", 'SPOT')
spot_data.energy = 6.0
spot_data.spot_size = radians(38)
spot_data.spot_blend = 0.5
spot_data.color = (1.0, 0.96, 0.85)
spot_data.shadow_soft_size = 0.004
spot = bpy.data.objects.new("Torch_Beam", spot_data)
C_ELEC.objects.link(spot)
spot.location = LED.w((0, 12, 2))
spot.rotation_mode = 'QUATERNION'
spot.rotation_quaternion = Vector((0, 0, -1)).rotation_difference(LED.d((0, 1, 0)))

# Lower bundle wiring (enters control box through the bottom grommet)
lo_g = 0
lower_specs = [
    (WAT, wat_pins, [("S", "U:A0", "blue"), ("+", "U:A3", "orange"), ("-", "R:bm", "black")], "up"),
    (IR, ir_pins, [("OUT", "U:D12", "orange"), ("GND", "R:bm", "black"), ("VCC", "R:bp", "red")], "down8"),
    # lower ultrasonic powered from the TOP rails: on the bottom rails the LED module's PWM current gave it fake echoes
    (LUS, lus_pins, [("VCC", "R:tp", "red"), ("Trig", "U:D10", "yellow"), ("Echo", "U:D11", "green"),
                     ("GND", "R:tm", "black")], "down"),
    (LED, led_pins, [("G", "R:bm", "black"), ("VCC", "R:bp", "red"), ("S", "U:D9", "white")], "down12"),
]
for f, pins, wires, style in lower_specs:
    for nm, dest, col in wires:
        a = 12 + lo_g * 3.8
        xx = pins[nm]
        if style == "up":
            p0, p1, p2 = f.w((xx, 0.8, 37.3)), f.w((xx, 0.8, 41)), f.w((xx, -1.0, 45))
            pts = [p0, p1, p2, Vector((RC * cos(radians(a)), RC * sin(radians(a)), p2.z + 0.004))]
        elif style == "down8":
            p0, p1, p2 = f.w((xx, 0.8, -13.3)), f.w((xx, 0.8, -17)), f.w((xx, -7, -20))
            pts = [p0, p1, p2, Vector((RC * cos(radians(a)), RC * sin(radians(a)), p2.z + 0.006))]
        elif style == "down12":
            p0, p1, p2 = f.w((xx, 0.8, -14.3)), f.w((xx, 0.8, -18)), f.w((xx, -8, -21))
            pts = [p0, p1, p2, Vector((RC * cos(radians(a)), RC * sin(radians(a)), p2.z + 0.008))]
        else:
            pts = pin_exit_down(f, xx, a, RC, z_drop=-0.008)
        conn(f"W_{f.obj.name}_{nm}", pts, dest, col, "lower", a, lo_g)
        lo_g += 1

# ================================================================= CONTROL BOX (+X side of the shaft)
use(C_STICK)
BX0, BX1, BY, BZ0, BZ1, WT = 0.016, 0.066, 0.045, 0.60, 0.80, 0.0025
box("Box_BackPlate", (WT, 2 * BY, BZ1 - BZ0), (BX0 + WT / 2, 0, (BZ0 + BZ1) / 2), M["plastic_dark"])
box("Box_Wall_Front", (BX1 - BX0, WT, BZ1 - BZ0), ((BX0 + BX1) / 2, BY - WT / 2, (BZ0 + BZ1) / 2), M["plastic_dark"])
box("Box_Wall_Rear", (BX1 - BX0, WT, BZ1 - BZ0), ((BX0 + BX1) / 2, -BY + WT / 2, (BZ0 + BZ1) / 2), M["plastic_dark"])
box("Box_Wall_Bottom", (BX1 - BX0, 2 * BY, WT), ((BX0 + BX1) / 2, 0, BZ0 + WT / 2), M["plastic_dark"])
box("Box_Wall_Top", (BX1 - BX0, 2 * BY, WT), ((BX0 + BX1) / 2, 0, BZ1 - WT / 2), M["plastic_dark"])
box("Box_Cover_Acrylic", (WT, 2 * BY, BZ1 - BZ0), (BX1 - WT / 2, 0, (BZ0 + BZ1) / 2), M["acrylic"])
for i, (yy, zz) in enumerate(((0.04, 0.605), (-0.04, 0.605), (0.04, 0.795), (-0.04, 0.795))):
    cyl(f"Box_Screw_{i}", 0.0018, 0.0012, (BX1 + 0.0006, yy, zz), M["silver"], axis='X', seg=16)
for nm, zc in (("Box_Arm_Top", 0.77), ("Box_Arm_Bottom", 0.63)):
    box(nm, (0.010, 0.016, 0.012), (0.0115, 0, zc), M["plastic_gray"], bevel=0.001)
GROM_B = Vector((0.035, 0.0, BZ0))
GROM_T = Vector((0.035, 0.0, BZ1))
torus("Grommet_Bottom", 0.0055, 0.0015, GROM_B, M["rubber"])
torus("Grommet_Top", 0.0055, 0.0015, GROM_T, M["rubber"])

# ---------------- Arduino Uno (inside the box, mounted on the back plate)
use(C_ELEC)
UNO = Frame("Arduino_Uno", (0.0235, 0.0267, 0.615), (0, 0, 1), (0, -1, 0))
o = UNO.obj
box("Uno_PCB", (68.6, 53.4, 1.6), (34.3, 26.7, 0.8), M["pcb_uno"], o, bevel=0.4)
box("Uno_USB_B", (16, 12, 11), (8 - 6.2, 38, 1.6 + 5.5), M["silver"], o, bevel=0.5)
box("Uno_DC_Jack", (13.8, 9, 11), (6.9 - 1.8, 7.8, 1.6 + 5.5), M["header"], o, bevel=0.5)
box("Uno_IC_Socket", (36.5, 10.2, 1.4), (48, 22, 2.3), M["plastic_dark"], o)
box("Uno_ATmega328P", (35.6, 7.6, 3.4), (48, 22, 4.7), M["chip"], o, bevel=0.3)
box("Uno_16U2", (5, 5, 1), (21, 40, 2.1), M["chip"], o)
box("Uno_Crystal", (11, 4.5, 3.5), (21, 27, 3.35), M["silver"], o, bevel=1.5)
box("Uno_Reset_Btn", (6, 6, 3.5), (6, 48.5, 3.35), M["silver"], o)
cyl("Uno_Reset_Cap", 1.6, 1.2, (6, 48.5, 5.6), M["rail_red"], o, seg=16)
box("Uno_Regulator", (6.5, 6, 2.3), (17, 6, 2.75), M["chip"], o)
for i, xx in enumerate((8, 14)):
    cyl(f"Uno_Cap_{i}", 3, 7, (xx + 18, 6.5 + 7 * 0, 5.1), M["plastic_dark"], o, seg=20)
    cyl(f"Uno_Cap_Top_{i}", 3.02, 0.4, (xx + 18, 6.5, 8.6), M["silver"], o, seg=20)
box("Uno_ICSP", (5.1, 7.6, 2.5), (64, 27, 2.85), M["header"], o)
for gx in range(2):
    for gy in range(3):
        box(f"Uno_ICSP_pin_{gx}{gy}", (0.64, 0.64, 6), (62.7 + gx * 2.54, 24.46 + gy * 2.54, 5), M["gold"], o)
box("Uno_Header_Digital_0_7", (20.32, 2.54, 8.5), (55.88, 50.8, 1.6 + 4.25), M["header"], o)
box("Uno_Header_Digital_8_13", (25.4, 2.54, 8.5), (31.5, 50.8, 1.6 + 4.25), M["header"], o)
box("Uno_Header_Power", (20.32, 2.54, 8.5), (35.56, 2.54, 1.6 + 4.25), M["header"], o)
box("Uno_Header_Analog", (15.24, 2.54, 8.5), (57.15, 2.54, 1.6 + 4.25), M["header"], o)
for i, (xx, yy) in enumerate(((14, 2.5), (15.3, 50.7), (66, 7.6), (66, 35.5))):
    cyl(f"Uno_Standoff_{i}", 2, 5, (xx, yy, -2.5), M["brass"], o, seg=12)
text("Uno_Logo", "UNO", (40, 33, 1.62), 6, M["silk"], o, align='CENTER')
text("Uno_Logo2", "ARDUINO", (40, 40, 1.62), 3, M["silk"], o, align='CENTER')
text("Uno_Silk_Digital", "DIGITAL (PWM~)", (42, 46.2, 1.62), 2.2, M["silk"], o, align='CENTER')
text("Uno_Silk_Analog", "ANALOG IN", (57, 7.2, 1.62), 2.2, M["silk"], o, align='CENTER')
text("Uno_Silk_Power", "POWER", (36, 7.2, 1.62), 2.2, M["silk"], o, align='CENTER')

UNO_PINS = {}
for n in range(8):
    UNO_PINS[f"D{n}"] = (64.77 - n * 2.54, 50.8)
for n in range(8, 14):
    UNO_PINS[f"D{n}"] = (42.93 - (n - 8) * 2.54, 50.8)
UNO_PINS["GND_D"] = (27.69, 50.8)
for i, nm in enumerate(["NC", "IOREF", "RESET", "3V3", "5V", "GND", "GND2", "VIN"]):
    UNO_PINS[nm] = (26.67 + i * 2.54, 2.54)
for i in range(6):
    UNO_PINS[f"A{i}"] = (50.8 + i * 2.54, 2.54)

# ---------------- Breadboard (above the Uno)
BB = Frame("Breadboard_Half", (0.0185, 0.0275, 0.695), (0, 0, 1), (0, -1, 0))
o = BB.obj
box("BB_Body", (82, 55, 8.5), (41, 27.5, 4.25), M["bb_white"], o, bevel=0.5)
box("BB_Center_Channel", (82, 2.6, 0.6), (41, 27.4, 8.3), M["plastic_gray"], o)
ROWS = {"bm": 4.0, "bp": 6.54, "a": 10.5, "b": 13.04, "c": 15.58, "d": 18.12, "e": 20.66,
        "f": 34.34, "g": 36.88, "h": 39.42, "i": 41.96, "j": 44.5, "tm": 48.46, "tp": 51.0}
for nm, yy, mm_ in (("BB_Line_bm", 2.3, "rail_blue"), ("BB_Line_bp", 8.3, "rail_red"),
                    ("BB_Line_tm", 46.7, "rail_blue"), ("BB_Line_tp", 52.7, "rail_red")):
    box(nm, (78, 0.5, 0.06), (41, yy, 8.52), M[mm_], o)


def hole_grid(name, y0, nrows):
    h = box(name, (1.0, 1.0, 0.1), (4.5, y0, 8.48), M["bb_hole"], o)
    a1 = h.modifiers.new("ArrayCols", 'ARRAY')
    a1.use_relative_offset = False
    a1.use_constant_offset = True
    a1.constant_offset_displace = (2.54, 0, 0)
    a1.count = 30
    if nrows > 1:
        a2 = h.modifiers.new("ArrayRows", 'ARRAY')
        a2.use_relative_offset = False
        a2.use_constant_offset = True
        a2.constant_offset_displace = (0, 2.54, 0)
        a2.count = nrows


hole_grid("BB_Holes_Rail_Bottom", ROWS["bm"], 2)
hole_grid("BB_Holes_A_E", ROWS["a"], 5)
hole_grid("BB_Holes_F_J", ROWS["f"], 5)
hole_grid("BB_Holes_Rail_Top", ROWS["tm"], 2)


def bb_local(col, row, depth=-1.0):
    return Vector((4.5 + col * 2.54, ROWS[row], 8.5 + depth))


def bb_world(col, row, depth=-1.0):
    return BB.w(bb_local(col, row, depth))


RAIL_USED = {"bp": set(), "bm": set(), "tp": set(), "tm": set()}


def leg(name, pts_local):
    curve(name, [BB.w(p) for p in pts_local], WIRE_M["leg"], 0.00022, coll=C_ELEC)


def axial_part(name, h1, h2, body_r, body_len, body_m, bands, lift, stripe=False):
    p1 = bb_local(*h1, depth=-1.0)
    p2 = bb_local(*h2, depth=-1.0)
    t1, t2 = p1.copy(), p2.copy()
    t1.z = t2.z = 8.5 + lift
    d = (t2 - t1)
    L = min(body_len, d.length * 0.62)
    u = d.normalized()
    c = (t1 + t2) / 2
    e1, e2 = c - u * (L / 2), c + u * (L / 2)
    cyl_between(name + "_Body", body_r, e1, e2, body_m, o)
    for k, (bc, tt) in enumerate(bands):
        cyl_between(f"{name}_Band{k}", body_r * 1.06, c + u * (L * (tt - 0.04)), c + u * (L * (tt + 0.04)),
                    BAND_M[bc] if bc in BAND_M else bc, o, seg=24)
    leg(name + "_Leg1", [p1, t1 + Vector((0, 0, 0)), e1])
    leg(name + "_Leg2", [p2, t2, e2])
    for r in (h1, h2):
        if r[1] in RAIL_USED:
            RAIL_USED[r[1]].add(r[0])


RES_1K = [("brown", -0.32), ("black", -0.17), ("red", -0.02), ("gold", 0.3)]
RES_10K = [("brown", -0.32), ("black", -0.17), ("orange", -0.02), ("gold", 0.3)]


def transistor(name, c0, row, label, flat_toward_j=False):
    """TO-92 NPN in holes c0, c0+1, c0+2 of `row`, legs E B C in that order.
    flat_toward_j=False: flat (marked) side faces row a, the builder ("flat side facing you", 2N2222).
    flat_toward_j=True : flat side faces row j, away from the builder (BC337, pinout C B E)."""
    pts = [bb_local(c0 + k, row) for k in range(3)]
    mid = pts[1].copy()
    body_c = Vector((mid.x, mid.y, 8.5 + 6.2))
    s = 1 if flat_toward_j else -1          # +1: flat face on +y (row j side), -1: on -y (row a side)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=24, radius1=2.4, radius2=2.4, depth=4.6)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    # cut the round body to the TO-92 "D" shape; the side beyond the flat face is removed
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0.9 * s, 0), plane_no=(0, 1, 0),
                           clear_inner=(s < 0), clear_outer=(s > 0))
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bm.normal_update()
    for f_ in bm.faces:
        f_.smooth = abs(f_.normal.z) < 0.5 and abs(f_.normal.y) < 0.95
    _finish(name + "_Body", bm, M["chip"], o, body_c, (0, 0, 0))
    # marking on the flat face, facing outward so it reads the right way round
    text(name + "_Mark", label, (mid.x, mid.y + 0.95 * s, 8.5 + 6.2), 0.9, M["silk"], o,
         rot=(radians(90), 0, radians(180) if s > 0 else 0), align='CENTER')
    for k, p in enumerate(pts):
        top = Vector((mid.x + (k - 1) * 1.27, mid.y, 8.5 + 4.0))
        leg(f"{name}_Leg{k}", [p, Vector((p.x, p.y, 8.5 + 1.5)), top])


# Motor driver (D5) for BOTH vibration motors, wired in parallel (SmartStick.ino: MOTORS = MOTORS_ON_D5).
# 1k from col2 -> col6 (base), NPN E/B/C = cols 5/6/7, diode col7 -> + rail; both motor reds in col 7
# (M1 c8, M2 d8). Columns here count from 0, so col 7 = breadboard column 8. Q1 is a 2N2222
# (pinout E B C), flat side toward the builder.
axial_part("R1_1k_Motor", (2, "c"), (6, "c"), 1.25, 6.3, M["resistor"], RES_1K, 3.0)
transistor("Q1_2N2222_Motor", 5, "e", "2N2222")
axial_part("D1_1N4007_Motor", (7, "b"), (7, "bp"), 1.2, 4.2, M["chip"], [("silver_stripe", 0.36)], 2.2)


def e_cap(name, col, r, height, dx=1.5):
    """Radial electrolytic standing on the bottom rails: + leg in bp, striped - leg in bm, same column."""
    pp = bb_local(col, "bp", depth=-1.0)
    pm = bb_local(col, "bm", depth=-1.0)
    cx, cy, z0 = pp.x + dx, (pp.y + pm.y) / 2, 8.5 + 1.6
    cyl(name + "_Body", r, height, Vector((cx, cy, z0 + height / 2)), M["chip"], o, seg=32)
    cyl(name + "_Top", r * 0.9, 0.2, Vector((cx, cy, z0 + height + 0.1)), M["silver"], o, seg=32)
    box(name + "_Stripe", (r * 0.9, 0.3, height * 0.9), (cx, cy - r + 0.05, z0 + height / 2), M["silk"], o)
    for nm, p in (("_LegP", pp), ("_LegM", pm)):
        leg(name + nm, [p, Vector((p.x, p.y, z0 - 0.6)), Vector((cx - 0.6, p.y * 0.5 + cy * 0.5, z0))])
    RAIL_USED["bp"].add(col)
    RAIL_USED["bm"].add(col)


# Supply capacitors across the bottom rails (breadboard columns 11 and 20)
e_cap("C1_470uF", 10, 3.5, 12.0)
e_cap("C2_100uF", 19, 2.5, 11.0)
# LDR pull-down 10k: A1 node col22 -> GND rail
axial_part("R3_10k_LDR", (22, "c"), (22, "bm"), 1.25, 6.3, M["resistor"], RES_10K, 3.5)
# Battery voltage is measured by the 0-25 V voltage sensor module (it has its own divider),
# so there are no divider resistors on the breadboard.

# ---------------- Tilt module (inside the box, mounted at 30 deg on the front inner wall)
TILT = Frame("Tilt_Module", (0.030, 0.040, 0.705), (sin(radians(30)), 0, cos(radians(30))),
             (-cos(radians(30)), 0, sin(radians(30))))
o = TILT.obj
box("Tilt_PCB", (32, 14, 1.6), (16, 0, 0.8), M["pcb_blue"], o, bevel=0.3)
cyl("Tilt_Switch_GoldCylinder", 3, 11, (25, 0, 1.6 + 3), M["gold"], o, axis='X')
box("Tilt_Potentiometer", (6.5, 6.5, 4.5), (12, -3, 3.85), M["pot_blue"], o)
box("Tilt_LM393", (5, 4, 1.5), (12, 4, 2.35), M["chip"], o)
box("Tilt_HeaderBase", (2.5, 7.6, 2.5), (-1.25, 0, 0.8), M["header"], o)
for i, yy in enumerate((-5, 5)):
    box(f"Tilt_Standoff_{i}", (3, 3, 2.5), (16, yy, -1.25), M["brass"], o)
tilt_pins = {}
for nm, yy in zip(("VCC", "GND", "DO"), (-2.54, 0, 2.54)):
    box(f"Tilt_Pin_{nm}", (6, 0.64, 0.64), (-3, yy, 0.8), M["gold"], o)
    tilt_pins[nm] = yy
for nm, dest, col in (("VCC", "R:tp", "red"), ("GND", "R:tm", "black"), ("DO", "U:D3", "purple")):
    yy = tilt_pins[nm]
    conn(f"W_Tilt_{nm}", [TILT.w((-6, yy, 0.8)), TILT.w((-10, yy, 0.8)), TILT.w((-14, yy, 6))], dest, col, "internal")

# ---------------- Voltage sensor module (0-25 V, 30k / 7.5k divider = /5), rear inner wall
# PCB parallel to the rear wall, parts facing into the box, screw terminal at the top end.
VS = Frame("Voltage_Sensor_Module", (0.040, -0.0400, 0.705), (0, 0, 1), (1, 0, 0))
o = VS.obj
M_TERM = mat("Screw_Terminal_Blue", (0.08, 0.42, 0.72), rough=0.4)
box("VSense_PCB", (27, 14, 1.6), (13.5, 0, 0.8), M["pcb_blue"], o, bevel=0.3)
box("VSense_Terminal", (7.5, 10, 9), (23, 0, 1.6 + 4.5), M_TERM, o, bevel=0.4)
for i, yy in enumerate((-2.5, 2.5)):
    cyl(f"VSense_Screw_{i}", 1.6, 0.6, (23, yy, 1.6 + 9 + 0.3), M["silver"], o, seg=20)
    box(f"VSense_Screw_Slot_{i}", (0.5, 2.6, 0.2), (23, yy, 1.6 + 9 + 0.62), M["bb_hole"], o)
    box(f"VSense_Wire_Entry_{i}", (0.2, 3.2, 3.2), (26.8, yy, 4.6), M["bb_hole"], o)
box("VSense_R_30k", (3.2, 1.6, 0.6), (11, -3.2, 1.9), M["chip"], o)
box("VSense_R_7k5", (3.2, 1.6, 0.6), (11, 3.2, 1.9), M["chip"], o)
box("VSense_HeaderBase", (2.5, 7.6, 2.5), (-1.25, 0, 0.8), M["header"], o)
text("VSense_Silk", "Voltage Sensor", (8.5, 0, 1.62), 1.6, M["silk"], o, rot=(0, 0, radians(-90)), align='CENTER')
text("VSense_Silk_VCC", "GND  VCC<25V", (17.6, 0, 1.62), 1.2, M["silk"], o, rot=(0, 0, radians(-90)), align='CENTER')
text("VSense_Silk_Pins", "-  +  S", (2.4, 0, 1.62), 1.3, M["silk"], o, rot=(0, 0, radians(-90)), align='CENTER')
for i, yy in enumerate((-5, 5)):
    box(f"VSense_Standoff_{i}", (3, 3, 2.4), (14, yy, -1.2), M["brass"], o)
vs_pins = {}
for nm, yy in zip(("S", "+", "-"), (-2.54, 0, 2.54)):
    box(f"VSense_Pin_{nm}", (6, 0.64, 0.64), (-3, yy, 0.8), M["gold"], o)
    vs_pins[nm] = yy
PTS = {"VS_VCC": (VS.w((26.2, 2.5, 4.6)), VS.d((1, 0, 0)))}   # battery + into the VCC screw terminal
for nm, dest, col in (("S", "U:A2", "purple"), ("-", "R:tm", "black")):
    yy = vs_pins[nm]
    conn("W_VSense_" + ("S_to_A2" if nm == "S" else "GND"),
         [VS.w((-6, yy, 0.8)), VS.w((-10, yy, 0.8)), VS.w((-14, yy, 5))], dest, col, "internal")

# ---------------- LDR and buzzer on the box top
LDR = Frame("LDR_Sensor", (0.055, 0.030, BZ1), (1, 0, 0), (0, 1, 0))
o = LDR.obj
# 5 mm photoresistor (GL5528 type): epoxy disc, face up, two legs through the lid in sleeves.
M_LDR_RIM = mat("LDR_Epoxy_Rim", (0.72, 0.22, 0.1), rough=0.35, coat=0.4)
M_LDR_FACE = mat("LDR_Ceramic_Face", (0.9, 0.82, 0.64), rough=0.45)
M_LDR_TRACK = mat("LDR_CdS_Track", (0.55, 0.1, 0.06), rough=0.4)
for i, xx in enumerate((-1.7, 1.7)):
    cyl(f"LDR_Leg_{i}", 0.25, 4.2, (xx, 0, 2.1), M["silver"], o, seg=12)
    cyl(f"LDR_Leg_Sleeve_{i}", 0.5, 2.4, (xx, 0, 1.2), M["chip"], o, seg=16)
cyl("LDR_Body", 2.6, 2.0, (0, 0, 5.2), M_LDR_RIM, o, seg=40)
cyl("LDR_Face", 2.25, 0.08, (0, 0, 6.22), M_LDR_FACE, o, seg=40)
for i in range(5):
    yy = -1.4 + i * 0.7
    half = (2.25 ** 2 - yy ** 2) ** 0.5 - 0.35
    box(f"LDR_Track_{i}", (2 * half - 0.6, 0.28, 0.06), (0.3 if i % 2 else -0.3, yy, 6.28), M_LDR_TRACK, o)
for i in range(4):
    yy = -1.05 + i * 0.7
    xx = ((2.25 ** 2 - yy ** 2) ** 0.5 - 0.7) * (1 if i % 2 else -1)
    box(f"LDR_Track_Bend_{i}", (0.28, 0.98, 0.06), (xx, yy, 6.28), M_LDR_TRACK, o)
for i, xx in enumerate((-1.8, 1.8)):
    box(f"LDR_Electrode_{i}", (0.4, 2.2, 0.07), (xx, 0, 6.28), M["silver"], o)
BUZ = Frame("Buzzer", (0.055, -0.030, BZ1), (1, 0, 0), (0, 1, 0))
o = BUZ.obj
cyl("Buzzer_Body", 6, 9, (0, 0, 4.5), M["chip"], o, seg=32)
cyl("Buzzer_Hole", 1.2, 0.3, (0, 0, 9.05), M["bb_hole"], o, seg=16)
text("Buzzer_Plus", "+", (-3.5, 2.5, 9.02), 2.5, M["silk"], o, align='CENTER')
for nm, dest, col, dx in (("Leg1", "R:tp", "red", -1.7), ("Leg2", "B:22:b", "green", 1.7)):
    s0 = Vector((0.055 + dx * MM, 0.030, BZ1 - 0.003))
    conn(f"W_LDR_{nm}", [s0, s0 + Vector((0, 0, -0.008))], dest, col, "internal")
for nm, dest, col, dy in (("Plus", "U:D13", "yellow", -1.3), ("Minus", "R:tm", "black", 1.3)):
    s0 = Vector((0.055, -0.030 + dy * MM, BZ1 - 0.003))
    conn(f"W_Buzzer_{nm}", [s0, s0 + Vector((0, 0, -0.008))], dest, col, "internal")

# ================================================================= HANDLE ELECTRONICS
# Touch sensor TTP223 on top of the grip, front (thumb)
TOUCH = Frame("Touch_TTP223", (0, 0.018, GRIP_Z + GRIP_R + 0.0003), (1, 0, 0), (0, 1, 0))
o = TOUCH.obj
box("Touch_PCB", (11, 15, 1.6), (0, 0, 0.8), M["pcb_red"], o, bevel=0.3)
cyl("Touch_Pad", 4.6, 0.12, (0, 2, 1.66), M["copper"], o, seg=32)
torus("Touch_Pad_Ring", 4.6, 0.25, (0, 2, 1.7), M["silk"], o)
box("Touch_IC", (2.9, 1.6, 1.0), (0, -4.2, 2.1), M["chip"], o)
box("Touch_HeaderBase", (7.6, 2.5, 1.6), (0, -6.5, 0.8), M["header"], o)
# Push button (cancel) on the top of the grip, rear
BTN = Frame("Cancel_PushButton", (0, -0.065, GRIP_Z + GRIP_R - 0.0005), (1, 0, 0), (0, 1, 0))
o = BTN.obj
# 7x7 mm 6-pin DPDT self-locking (latching) push switch: press = latched, press again = released.
# Pins: two rows of three (one row per pole); middle pin = common, outer pins = NC / NO.
M_CAP_BLUE = mat("Switch_Cap_Blue", (0.12, 0.55, 0.95), rough=0.35)
box("Button_Mount_Pad", (9.5, 9.5, 1.2), (0, 0, 0.3), M["plastic_dark"], o, bevel=0.3)
box("Button_Body_Black", (7, 7, 3.0), (0, 0, 2.4), M["chip"], o, bevel=0.2)
box("Button_Body_White", (7, 7, 4.2), (0, 0, 6.0), M["white"], o, bevel=0.3)
for i, sx in enumerate((-1, 1)):
    box(f"Button_Side_Window_{i}", (0.12, 2.2, 1.8), (sx * 3.52, 0, 5.6), M["chip"], o)
box("Button_Plunger_Stem", (3.2, 3.2, 2.6), (0, 0, 9.4), M_CAP_BLUE, o, bevel=0.2)
box("Button_Plunger_Ears", (4.6, 2.0, 1.4), (0, 0, 9.9), M_CAP_BLUE, o, bevel=0.2)
box("Button_Plunger_Top", (2.2, 2.2, 1.8), (0, 0, 11.6), M_CAP_BLUE, o, bevel=0.2)
for i, (xx, yy) in enumerate(((x, y) for x in (-2.25, 2.25) for y in (-2.5, 0.0, 2.5))):
    box(f"Button_Pin_{i}", (0.5, 0.8, 3.0), (xx, yy, -0.9), M["silver"], o)
# Vibration motors (coin type) on the grip underside: M1 front (head), M2 rear (ground)
MOT1 = Frame("Vibration_Motor_1_Head", (0, -0.030, GRIP_Z - GRIP_R), (1, 0, 0), (0, -1, 0))
MOT2 = Frame("Vibration_Motor_2_Ground", (0, -0.080, GRIP_Z - GRIP_R), (1, 0, 0), (0, -1, 0))
for mf, tag in ((MOT1, "M1"), (MOT2, "M2")):
    cyl(f"Motor_{tag}_Can", 5, 3, (0, 0, 0.6), M["silver"], mf.obj, seg=40)
    cyl(f"Motor_{tag}_Pad", 5.05, 0.5, (0, 0, -0.6), M["chip"], mf.obj, seg=40)
    text(f"Motor_{tag}_Label", tag, (0, 0, 2.12), 3.0, M["chip"], mf.obj, align='CENTER')

# handle wires -> grip right side -> down the neck -> top grommet
hg = 0
handle_wires = []
for nm, xx, dest, col in (("VCC", -2.54, "R:tp", "red"), ("OUT", 0.0, "U:D4", "blue"), ("GND", 2.54, "R:tm", "black")):
    p0 = TOUCH.w((xx, -8.0, 0.8))
    handle_wires.append((f"W_Touch_{nm}", [p0, TOUCH.w((xx, -9.5, 0.2)),
                                             Vector((0.009 + xx * 0.0003, 0.0075, GRIP_Z + 0.0145))], dest, col))
# one pole only: middle pin (common) -> D2, outer pin of the same row -> GND
btn_a = [BTN.w((5.0, 0.0, 0.9)), BTN.w((6.6, 0.0, -0.4))]
btn_b = [BTN.w((5.0, -2.5, 0.9)), BTN.w((6.6, -2.5, -0.4))]
handle_wires.append(("W_Button_COM_to_D2", btn_a, "U:D2", "brown"))
handle_wires.append(("W_Button_Outer_to_GND", btn_b, "R:tm", "black"))
# Both motors on Q1: reds in breadboard column 8 (M1 c8, M2 d8), blues on rail + col 9 / col 10
# (wires 7 / 8 and 11 / 12 in wiring_plan.html; columns here count from 0).
for mf, tag, dest_red, dest_blue in ((MOT1, "M1", "B:7:c", "RB:bp:8"), (MOT2, "M2", "B:7:d", "RB:bp:9")):
    for nm, yy, dest, col in (("Red", -1.2, dest_red, "red"), ("Blue", 1.2, dest_blue, "blue")):
        p0 = mf.w((4.9, yy, 0.6))
        pa = mf.w((7.0, yy, 0.2))
        handle_wires.append((f"W_Motor_{tag}_{nm}", [p0, pa, Vector((0.0145, pa.y, GRIP_Z - 0.0155)),
                                                    Vector((0.016, pa.y, GRIP_Z - 0.0135))], dest, col))
for k, (nm, pts, dest, col) in enumerate(handle_wires):
    zi = GRIP_Z - 0.0065 + k * 0.0015
    a = -8 - k * 4
    side = [Vector((0.0188, pts[-1].y, zi))]
    if abs(pts[-1].y) > 0.004:
        side.append(Vector((0.0188, 0.0 if pts[-1].y > 0 else -0.004, zi)))
    conn(nm, pts + side, dest, col, "handle", a, up_g)
    up_g += 1

# ================================================================= BATTERY POD (-X side)
use(C_STICK)
PX_BACK, PX_OUT, PY, PZ0, PZ1 = -0.0195, -0.0415, 0.0205, 0.603, 0.692
box("BattPod_BackPlate", (0.0025, 2 * PY, PZ1 - PZ0), (PX_BACK - 0.00125, 0, (PZ0 + PZ1) / 2), M["chip"])
for nm, yy in (("BattPod_Side_Front", PY - 0.00075), ("BattPod_Side_Rear", -PY + 0.00075)):
    box(nm, (PX_BACK - PX_OUT, 0.0015, PZ1 - PZ0), ((PX_BACK + PX_OUT) / 2, yy, (PZ0 + PZ1) / 2), M["chip"])
for nm, zz in (("BattPod_End_Bottom", PZ0 + 0.003), ("BattPod_End_Top", PZ1 - 0.003)):
    box(nm, (PX_BACK - PX_OUT, 2 * PY, 0.006), ((PX_BACK + PX_OUT) / 2, 0, zz), M["chip"])
for nm, zc in (("BattPod_Arm_Top", 0.67), ("BattPod_Arm_Bottom", 0.63)):
    box(nm, (0.0060, 0.012, 0.010), (-0.0178, 0, zc), M["plastic_gray"])
use(C_ELEC)
CELL_X = -0.0305
for i, (yy, cm) in enumerate(((0.0095, "cell_blue"), (-0.0095, "cell_green"))):
    cyl(f"Battery_18650_Cell_{i + 1}", 0.0091, 0.065, (CELL_X, yy, 0.6475), M[cm], seg=40)
    cyl(f"Battery_Cell_{i + 1}_PosCap", 0.0045, 0.0015, (CELL_X, yy, 0.6808), M["silver"], seg=24)
    cyl(f"Battery_Cell_{i + 1}_Spring", 0.004, 0.0045, (CELL_X, yy, 0.6125), M["silver"], seg=24)
CUR[0] = C_ELEC
text("Battery_Label", "18650", (CELL_X - 0.0092, 0.0095, 0.6475), 0.006, M["silk"],
     rot=(radians(90), 0, radians(-90)), align='CENTER')
SW_POS = Vector((CELL_X, 0.006, PZ1))
cyl("Power_Switch_Bushing", 0.0032, 0.004, SW_POS + Vector((0, 0, 0.002)), M["silver"], seg=24)
cyl("Power_Switch_Nut", 0.0045, 0.0012, SW_POS + Vector((0, 0, 0.0008)), M["silver"], seg=6)
cyl_between("Power_Switch_Lever", 0.0011, SW_POS + Vector((0, 0, 0.004)),
            SW_POS + Vector((0, 0.0035, 0.0135)), M["chrome"])
sphere("Power_Switch_Tip", 0.0014, SW_POS + Vector((0, 0.0035, 0.0135)), M["chrome"])
# Both cells in PARALLEL (1S2P, 3.7 V): nickel strips join the + ends and the - ends.
box("Battery_Parallel_Strip_Top", (0.006, 0.026, 0.0006), (CELL_X, 0, 0.6823), M["silver"])
box("Battery_Parallel_Strip_Bottom", (0.006, 0.026, 0.0006), (CELL_X, 0, 0.6100), M["silver"])

# ---------------- Power bank board JX-887Y (1S Li-ion charger + 5 V boost) on the open face of the pod
# Components face outward (-X); micro-USB and USB-A ports on the rear (-Y) edge, so the
# charging socket is reachable from behind the stick.
PBB = Frame("Power_Bank_Board", (-0.0425, 0.0, 0.6475), (0, 0, 1), (0, 1, 0))
o = PBB.obj
box("PowerBank_PCB", (62, 34, 1.6), (0, 0, 0.8), M["pcb_blue"], o, bevel=0.4)
for i, xx in enumerate((-18, 18)):
    box(f"PowerBank_USB_A_{i}", (13.2, 14, 6.6), (xx, -11.5, 1.6 + 3.3), M["silver"], o, bevel=0.3)
    box(f"PowerBank_USB_A_{i}_Opening", (11, 0.3, 4.6), (xx, -18.6, 4.9), M["bb_hole"], o)
    box(f"PowerBank_USB_A_{i}_Tongue", (9, 0.4, 1.4), (xx, -18.4, 4.2), M["white"], o)
box("PowerBank_MicroUSB", (7.6, 5.6, 2.8), (0, -14.6, 1.6 + 1.4), M["silver"], o, bevel=0.3)
box("PowerBank_MicroUSB_Opening", (6.6, 0.2, 1.6), (0, -17.45, 3.0), M["bb_hole"], o)
box("PowerBank_Inductor_1R0", (6.5, 6.5, 3.4), (9, 3, 1.6 + 1.7), M["chip"], o, bevel=0.6)
cyl("PowerBank_LED", 2.5, 5.0, (-1, 4, 1.6 + 2.5), M["led_clear"], o, seg=24)
sphere("PowerBank_LED_Dome", 2.5, (-1, 4, 1.6 + 5.0), M["led_clear"], o)
for i, xx in enumerate((-17, -12, -7)):
    box(f"PowerBank_SOT_{i}", (3.0, 2.8, 1.0), (xx, 4, 2.1), M["chip"], o)
box("PowerBank_U1", (5, 4, 1.5), (-11, 10, 2.35), M["chip"], o)
PB_PADS = {"B+": (26, 12), "B-": (-26, 12), "OUT": (3, -7), "VIN": (-4, -7), "GND": (-2, 9), "KEY": (-27, 5)}
for nm, (xx, yy) in PB_PADS.items():
    big = nm in ("B+", "B-")
    if big:
        box(f"PowerBank_Pad_{nm}", (4.5, 4.5, 0.12), (xx, yy, 1.66), M["silver"], o)
    else:
        cyl(f"PowerBank_Pad_{nm}", 1.4, 0.12, (xx, yy, 1.66), M["silver"], o, seg=20)
    text(f"PowerBank_Silk_{nm}", nm, (xx + (0 if big else 3.6), yy - 4.0, 1.62), 2.4 if big else 1.6,
         M["silk"], o, align='CENTER')
text("PowerBank_Silk_Name", "JX-887Y", (15, 9, 1.62), 3.2, M["silk"], o, align='CENTER')
for i, (xx, yy) in enumerate(((-29, -14), (29, -14), (-29, 14), (29, 14))):
    box(f"PowerBank_Standoff_{i}", (3, 3, 1.0), (xx * 0.95, yy * 0.95, -0.5), M["brass"], o)
pad_w = {nm: PBB.w((xx, yy, 1.75)) for nm, (xx, yy) in PB_PADS.items()}
# 5 V out: an old USB cable plugged into the 2.1 A USB-A socket (J3); its red (+5 V) and
# black (GND) wires are used, the white / green data wires are taped off.
box("PowerBank_USB_Plug", (12.0, 9.0, 4.4), (18, -23.0, 4.9), M["plastic_gray"], o, bevel=0.6)
box("PowerBank_USB_Plug_Metal", (11.6, 2.4, 4.2), (18, -19.4, 4.9), M["silver"], o)
cyl("PowerBank_USB_Cable_Boot", 2.2, 3.0, (18, -29.0, 4.9), M["plastic_gray"], o, axis='Y', seg=20)
usb_red = PBB.w((16.8, -30.5, 4.9))
usb_blk = PBB.w((19.2, -30.5, 4.9))

use(C_WIRE)
# cells + -> B+ pad, cells - -> B- pad (inside the pod, around the board edge)
curve("W_Batt_Cells_to_Bplus", [Vector((CELL_X, 0.0095, 0.6830)), Vector((-0.0360, 0.0186, 0.6830)),
                                 Vector((-0.0462, 0.0186, 0.6790)), pad_w["B+"]], WIRE_M["red"], 0.0006)
curve("W_Batt_Cells_to_Bminus", [Vector((CELL_X, 0.0095, 0.6100)), Vector((-0.0360, 0.0186, 0.6100)),
                                  Vector((-0.0462, 0.0186, 0.6160)), pad_w["B-"]], WIRE_M["black"], 0.0006)
# OUT pad -> power switch on the pod top
SW_IN = SW_POS + Vector((-0.0030, -0.0045, 0.0004))
curve("W_Boost_USB_Red_to_Switch", [usb_red, usb_red + Vector((0.0, -0.0040, 0.0040)),
                                    Vector((-0.0470, -0.0300, 0.6960)), SW_IN], WIRE_M["red"], 0.0006)
use(C_ELEC)
SW_OUT = SW_POS + Vector((0.0030, -0.0045, 0.0004))
for k, (nm, pre, dest, col) in enumerate((
        ("W_Boost_OUT_to_rail", [SW_OUT], "RB:bp:26", "red"),
        ("W_Boost_USB_Black_to_rail", [usb_blk, usb_blk + Vector((0.0, -0.0040, 0.0040)),
                                       Vector((-0.0470, -0.0300, 0.6970)),
                                       Vector((CELL_X - 0.002, -0.0110, PZ1 + 0.0005))], "RB:bm:25", "black"),
        ("W_Batt_Sense_to_VSense", [Vector((CELL_X, -0.0095, 0.6830)), Vector((CELL_X + 0.002, -0.0060, PZ1 + 0.0005))],
         "P:VS_VCC", "orange"))):
    a = 176 + k * 4
    last = pre[-1]
    pts = pre + [Vector((last.x, last.y, PZ1 + 0.008)),
                 Vector((RC * cos(radians(a)), RC * sin(radians(a)), PZ1 + 0.018))]
    conn(nm, pts, dest, col, "battery", a, up_g)
    up_g += 1

# ================================================================= INTERNAL JUMPERS
JUMPERS = [
    ("J_5V_to_rail", "U:5V", "RB:bp:0", "red"),
    ("J_GND_to_rail", "U:GND", "RB:bm:1", "black"),
    ("J_rail_bp_tp", "RB:bp:29", "RB:tp:29", "red"),
    ("J_rail_bm_tm", "RB:bm:28", "RB:tm:28", "black"),
    ("J_D5_to_R1", "U:D5", "B:2:a", "orange"),
    ("J_A1_to_LDR_node", "U:A1", "B:22:a", "green"),
    ("J_Q1_E_to_GND", "B:5:b", "RB:bm:5", "black"),
]
RAIL_PREF = {"bp": [3, 9, 10, 11, 13, 19, 20, 21, 23, 24, 25, 26, 27, 4, 8, 14, 18],
             "bm": [3, 9, 10, 11, 13, 19, 20, 21, 23, 24, 25, 26, 27, 4, 8, 14, 18],
             "tp": [2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 3, 5, 7, 9],
             "tm": [3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27, 4, 6, 8, 10]}
for _, a_, b_, _c in JUMPERS:
    for k in (a_, b_):
        if k.startswith("RB:"):
            _, row, col = k.split(":")
            RAIL_USED[row].add(int(col))
for c in CONNS:                      # fixed rail holes used by cables (power bank OUT / GND)
    if c["dest"].startswith("RB:"):
        _, row, col = c["dest"].split(":")
        RAIL_USED[row].add(int(col))


def resolve(key):
    """Return the world point (inside the hole / header socket) for a destination key."""
    kind = key.split(":")[0]
    if kind == "U":
        x, y = UNO_PINS[key[2:]]
        return UNO.w((x, y, 1.6 + 8.5 - 1.5))
    if kind == "B":
        _, col, row = key.split(":")
        return bb_world(int(col), row)
    if kind == "RB":
        _, row, col = key.split(":")
        return bb_world(int(col), row)
    if kind == "P":
        return PTS[key[2:]][0]
    if kind == "R":
        row = key[2:]
        for col in RAIL_PREF[row]:
            if col not in RAIL_USED[row]:
                RAIL_USED[row].add(col)
                return bb_world(col, row)
        raise RuntimeError("rail full: " + row)
    raise KeyError(key)


def approach(dest, n=X):
    return [dest + n * 0.0075, dest]


ROUTE_K = [0]


def inside_to(start, dest, n=X):
    ROUTE_K[0] += 1
    m_ = Vector((0.044 + (ROUTE_K[0] % 6) * 0.0025, (start.y + dest.y) / 2, (start.z + dest.z) / 2))
    return [m_] + approach(dest, n)


def grommet_offset(g):
    return ((g % 4) - 1.5) * 0.0016, ((g // 4) - 1.5) * 0.0016


def stick_pt(a, z):
    return Vector((RC * cos(radians(a)), RC * sin(radians(a)), z))


def run(a, z0, z1, step=0.05):
    pts = []
    n = max(1, int(abs(z1 - z0) / step))
    for i in range(1, n + 1):
        pts.append(stick_pt(a, z0 + (z1 - z0) * i / n))
    return pts


use(C_WIRE)
for c in CONNS:
    dest = resolve(c["dest"])
    dn = PTS[c["dest"][2:]][1] if c["dest"].startswith("P:") else X
    pts = list(c["pts"])
    k = c["kind"]
    if k == "lower":
        a = c["angle"]
        pts += run(a, pts[-1].z, 0.575)
        gx, gy = grommet_offset(c["g"])
        e = [Vector((0.026 + gx, gy * 0.6 + 0.004, 0.589)), Vector((GROM_B.x + gx, gy, BZ0)),
             Vector((GROM_B.x + gx, gy, BZ0 + 0.010))]
        pts += e + inside_to(e[-1], dest)
    elif k in ("upper", "handle", "battery"):
        a = c["angle"]
        if k == "handle":
            pts += [stick_pt(a, 0.902)] + run(a, 0.902, 0.818)
        elif k == "upper":
            pts += run(a, pts[-1].z, 0.818)
        else:
            pts += run(a, pts[-1].z, 0.796)
            zarc = 0.806 + (c["g"] - 13) * 0.0016
            for aa in (205, 235, 265, 290, 305):
                pts.append(Vector((0.0195 * cos(radians(aa)), 0.0195 * sin(radians(aa)), zarc)))
        gx, gy = grommet_offset(c["g"])
        e = [Vector((GROM_T.x - 0.006 + gx, gy, BZ1 + 0.009)), Vector((GROM_T.x + gx, gy, BZ1)),
             Vector((GROM_T.x + gx, gy, BZ1 - 0.010))]
        pts += e + inside_to(e[-1], dest, dn)
    elif k == "internal":
        pts += inside_to(pts[-1], dest, dn)
    curve(c["name"], pts, WIRE_M[c["color"]], 0.00065)

for nm, ka, kb, col in JUMPERS:
    p0, p1 = resolve(ka), resolve(kb)
    mid = (p0 + p1) / 2
    mid.x = max(p0.x, p1.x) + 0.009
    curve(nm, [p0, p0 + X * 0.005, mid, p1 + X * 0.005, p1], WIRE_M[col], 0.0006)

# ================================================================= ENVIRONMENT
use(C_ENV)
bm_ = bmesh.new()
bmesh.ops.create_grid(bm_, x_segments=1, y_segments=1, size=2.0)
_finish("Floor", bm_, M["floor"], None, (0, 0, 0), (0, 0, 0))
cyl("Puddle", 0.11, 0.008, (0.0, 0.045, 0.004), M["water"], seg=64)

world = bpy.data.worlds.new("World")
scene.world = world
try:
    world.use_nodes = True
except Exception:
    pass
bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
if bg is None:
    bg = world.node_tree.nodes.new('ShaderNodeBackground')
    wout = next((n for n in world.node_tree.nodes if n.type == 'OUTPUT_WORLD'), None) \
        or world.node_tree.nodes.new('ShaderNodeOutputWorld')
    world.node_tree.links.new(bg.outputs[0], wout.inputs[0])
bg.inputs[0].default_value = (0.78, 0.8, 0.84, 1.0)
bg.inputs[1].default_value = 0.35


def add_light(name, kind, loc, target, energy, size=1.0):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    if kind == 'AREA':
        ld.size = size
    ob = bpy.data.objects.new(name, ld)
    C_ENV.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob


add_light("Sun", 'SUN', (1, 1.5, 3), (0, 0, 0), 1.3)
add_light("Key_Area", 'AREA', (0.9, 1.0, 1.4), (0, 0, 0.6), 35, size=1.0)
add_light("Fill_Area", 'AREA', (-1.0, -0.6, 1.0), (0, 0, 0.6), 14, size=1.2)

CAMS = {}


def add_cam(name, loc, target, lens=50, res=(1600, 1200)):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.005
    ob = bpy.data.objects.new(name, cd)
    C_ENV.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    CAMS[name] = (ob, res)
    return ob


add_cam("CAM_Overview_Labeled", (0.62, 1.75, 0.80), (0.0, 0.0, 0.53), 50, (1400, 1800))
add_cam("CAM_Overview_Rear", (-0.85, -1.25, 0.95), (0.0, 0.0, 0.50), 55, (1400, 1800))
add_cam("CAM_ControlBox", (0.44, 0.13, 0.74), (0.04, 0.0, 0.70), 50, (1600, 1300))
add_cam("CAM_Handle", (0.24, 0.20, 1.05), (0.0, -0.035, 0.915), 50, (1600, 1200))
add_cam("CAM_Tip_Sensors", (0.24, 0.40, 0.22), (0.0, 0.03, 0.15), 45, (1400, 1500))
scene.camera = CAMS["CAM_Overview_Labeled"][0]

# ================================================================= LABELS (overview)
use(C_LABEL)
LABELS = [
    ("Touch sensor TTP223  -> D4 (mode / battery)", TOUCH.w((0, 0, 1.6)), 1.035, 1),
    ("Cancel push button  -> D2", BTN.w((0, 0, 8)), 1.005, 1),
    ("Vibration motors M1 + M2  -> both on D5 (Q1)", MOT1.w((0, 0, 3)), 0.975, 1),
    ("Upper ultrasonic HC-SR04  Trig D7 / Echo D8", UUS.w((22, 8, 0)), 0.885, 1),
    ("LDR light sensor  -> A1", LDR.w((0, 0, 5)), 0.86, -1),
    ("Buzzer  -> D13", BUZ.w((0, 0, 9)), 0.83, -1),
    ("Control box:\nArduino Uno + breadboard", Vector((BX1, 0.02, 0.665)), 0.75, -1),
    ("Tilt switch -> D3\n(inside box, 30 deg)", TILT.w((25, 0, 4)), 0.69, -1),
    ("1 W LED torch  -> D9 (PWM)", LED.w((9, 11, 2)), 0.565, 1),
    ("Lower ultrasonic  Trig D10 / Echo D11", LUS.w((22, 8, 0)), 0.31, 1),
    ("IR obstacle sensor HW-201  -> D12", IR.w((10, 4, 0)), 0.185, 1),
    ("Water sensor  S A0, + A3", WAT.w((8, 1.6, -15)), 0.075, 1),
    ("Battery: 2 x 18650 in parallel (1S, 3.7 V)\n-> power bank B+/B-, sense -> A2", Vector((-0.030, 0.0, 0.695)), 0.675, 1),
    ("Power bank board JX-887Y: charges the cells,\nUSB 5 V -> switch -> 5V rail", PBB.w((0, 0, 8)), 0.62, 1),
]
cam_ov = CAMS["CAM_Overview_Labeled"][0]
LABEL_OBJS = []
cam_fwd = (Vector((0.0, 0.0, 0.53)) - cam_ov.location).normalized()
cam_right = cam_fwd.cross(Vector((0, 0, 1))).normalized()
for i, (body, target, zl, side) in enumerate(LABELS):
    anchor = Vector((0, 0, zl)) + cam_right * ((0.075 if side > 0 else 0.092) * side)
    t = text(f"Label_{i:02d}", body, anchor, 0.0135, M["label"], align=('LEFT' if side > 0 else 'RIGHT'),
             extrude=0.0003)
    con = t.constraints.new('TRACK_TO')
    con.target = cam_ov
    con.track_axis = 'TRACK_Z'
    con.up_axis = 'UP_Y'
    LABEL_OBJS.append(t)
    lead_start = anchor - cam_right * (0.005 * side)
    curve(f"Leader_{i:02d}", [lead_start, Vector(target)], M["leader"], 0.0004, coll=C_LABEL)
    sphere(f"Leader_Dot_{i:02d}", 0.0017, Vector(target), M["leader"])

for ob in C_LABEL.all_objects:
    try:
        ob.visible_shadow = False
    except Exception:
        pass

# ================================================================= RENDER SETTINGS
r = scene.render
if USE_CYCLES:
    r.engine = 'CYCLES'
    scene.cycles.samples = 96
    try:
        scene.cycles.use_denoising = True
    except Exception:
        pass
else:
    for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            r.engine = eng
            break
        except Exception:
            continue
    try:
        scene.eevee.taa_render_samples = 64
    except Exception:
        pass
r.film_transparent = False
r.image_settings.file_format = 'PNG'
try:
    scene.view_settings.view_transform = 'Standard'
except Exception:
    pass

os.makedirs(OUT_DIR, exist_ok=True)
blend_path = os.path.join(OUT_DIR, "SmartStick_Prototype.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
print("SAVED", blend_path)
print("OBJECTS", len(bpy.data.objects), "WIRES", len(CONNS) + len(JUMPERS))

if DO_RENDER:
    rdir = os.path.join(OUT_DIR, "renders")
    os.makedirs(rdir, exist_ok=True)
    for name, (cam, res) in CAMS.items():
        short = name.replace("CAM_", "")
        if ONLY and short not in ONLY:
            continue
        scene.camera = cam
        r.resolution_x, r.resolution_y = res
        r.resolution_percentage = 100
        labeled = name == "CAM_Overview_Labeled"
        C_LABEL.hide_render = not labeled
        bpy.data.objects["Box_Cover_Acrylic"].hide_render = (name == "CAM_ControlBox")
        r.filepath = os.path.join(rdir, short + ".png")
        bpy.ops.render.render(write_still=True)
        print("RENDERED", r.filepath)
    C_LABEL.hide_render = False
    bpy.data.objects["Box_Cover_Acrylic"].hide_render = False
    scene.camera = CAMS["CAM_Overview_Labeled"][0]
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
