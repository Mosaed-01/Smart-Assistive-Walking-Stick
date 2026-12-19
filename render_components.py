"""
Render one picture per component from SmartStick_Prototype.blend.

  blender -b SmartStick_Prototype.blend --python render_components.py -- <output_dir>
"""
import bpy
import os
import sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.join(os.path.dirname(bpy.data.filepath), "component_pics")
os.makedirs(OUT, exist_ok=True)
scene = bpy.context.scene


def children_of(name, skip=("_Bracket",)):
    root = bpy.data.objects[name]
    return [o for o in root.children_recursive if not any(s in o.name for s in skip)]


def by_prefix(*prefixes):
    return [o for o in bpy.data.objects if o.name.startswith(prefixes) and o.type in {'MESH', 'FONT', 'CURVE'}]


# (file name, objects, view direction from the part toward the camera)
JOBS = [
    ("upper_ultrasonic", children_of("Ultrasonic_Upper_HeadLevel"), (0.45, 1.0, 0.2)),
    ("lower_ultrasonic", children_of("Ultrasonic_Lower_GroundLevel"), (0.45, 1.0, 0.55)),
    ("ir_sensor", children_of("IR_Obstacle_HW201"), (0.45, 1.0, 0.55)),
    ("water_sensor", children_of("Water_Sensor"), (0.35, 1.0, 0.15)),
    ("led_module", children_of("LED_Torch_Module"), (0.5, 1.0, 0.45)),
    ("touch_sensor", children_of("Touch_TTP223"), (0.35, 0.55, 1.0)),
    ("push_button", children_of("Cancel_PushButton"), (0.45, 0.7, 0.75)),
    ("vibration_motor", children_of("Vibration_Motor_1_Head"), (0.4, -0.5, -1.0)),
    ("vibration_motor_2", children_of("Vibration_Motor_2_Ground"), (0.4, -0.5, -1.0)),
    ("tilt_module", children_of("Tilt_Module"), (0.45, -1.0, 0.35)),
    ("buzzer", children_of("Buzzer"), (0.5, 0.7, 0.8)),
    ("ldr", children_of("LDR_Sensor"), (0.5, 0.7, 0.9)),
    ("battery_pack", by_prefix("Battery_", "Power_Switch", "BattPod_"), (-1.0, 0.55, 0.4)),
    ("arduino_uno", children_of("Arduino_Uno"), (1.0, 0.25, 0.35)),
    ("voltage_sensor", children_of("Voltage_Sensor_Module"), (0.5, 1.0, 0.45)),
    ("power_bank", children_of("Power_Bank_Board"), (-1.0, -0.35, 0.35)),
]

# Render setup: transparent background, no floor, no torch beam
for o in bpy.data.objects:
    if o.name in ("Floor", "Puddle", "Torch_Beam"):
        o.hide_render = True
lab = bpy.data.collections.get("04_Labels")
if lab:
    lab.hide_render = True
scene.render.film_transparent = True
scene.render.resolution_x, scene.render.resolution_y = 480, 360
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
try:
    scene.eevee.taa_render_samples = 48
except Exception:
    pass

cam_data = bpy.data.cameras.new("PartCam")
cam_data.type = 'ORTHO'
cam = bpy.data.objects.new("PartCam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

key_data = bpy.data.lights.new("PartKey", 'AREA')
key_data.size = 0.3
key = bpy.data.objects.new("PartKey", key_data)
scene.collection.objects.link(key)

renderables = [o for o in bpy.data.objects if o.type in {'MESH', 'FONT', 'CURVE'}]
original = {o.name: o.hide_render for o in renderables}
deps = bpy.context.evaluated_depsgraph_get()

for fname, objs, vdir in JOBS:
    keep = {o.name for o in objs}
    for o in renderables:
        o.hide_render = o.name not in keep
    pts = []
    for o in objs:
        if o.type in {'MESH', 'FONT', 'CURVE'}:
            ev = o.evaluated_get(deps)
            pts += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    center = sum(pts, Vector()) / len(pts)
    d = Vector(vdir).normalized()
    up_ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, 1, 0))
    right = up_ref.cross(d).normalized()
    if right.length == 0:
        right = Vector((1, 0, 0))
    up = d.cross(right).normalized()
    xs = [(p - center).dot(right) for p in pts]
    ys = [(p - center).dot(up) for p in pts]
    span = max(max(xs) - min(xs), (max(ys) - min(ys)) * 480 / 360)
    mid = center + right * (max(xs) + min(xs)) / 2 + up * (max(ys) + min(ys)) / 2
    cam_data.ortho_scale = span * 1.18
    cam.location = mid + d * 0.5
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    if abs(d.z) >= 0.9:
        cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    key.location = mid + (d + up * 0.6 + right * 0.4).normalized() * 0.25
    key.rotation_euler = (mid - key.location).to_track_quat('-Z', 'Y').to_euler()
    key_data.energy = 1.2
    scene.render.filepath = os.path.join(OUT, fname + ".png")
    bpy.ops.render.render(write_still=True)
    print("PART", fname)

for o in renderables:
    o.hide_render = original[o.name]
