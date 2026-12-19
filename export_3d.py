"""
Export SmartStick_Prototype.blend to portable 3D files (GLB + OBJ) that open in
Windows 3D Viewer, PowerPoint, online viewers (e.g. gltf-viewer), phones, etc.

  blender -b SmartStick_Prototype.blend --python export_3d.py -- <output_dir>

It also refreshes model/SmartStick_Prototype.glb and model/stick_model.js next to
the .blend, which the 3D viewer in wiring_plan.html loads.
"""
import base64
import bpy
import os
import shutil
import sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.dirname(bpy.data.filepath)

# Drop things that do not belong in a standalone model
for name in ("04_Labels",):
    coll = bpy.data.collections.get(name)
    if coll:
        for ob in list(coll.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
for name in ("Floor",):
    ob = bpy.data.objects.get(name)
    if ob:
        bpy.data.objects.remove(ob, do_unlink=True)

# Convert wires (curves) and PCB text to real meshes so every exporter keeps them
view_layer = bpy.context.view_layer
for ob in view_layer.objects:
    ob.select_set(False)
conv = [ob for ob in view_layer.objects if ob.type in {'CURVE', 'FONT'}]
for ob in conv:
    ob.select_set(True)
if conv:
    view_layer.objects.active = conv[0]
    bpy.ops.object.convert(target='MESH')

os.makedirs(OUT, exist_ok=True)
glb = os.path.join(OUT, "SmartStick_Prototype.glb")
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', export_apply=True,
                          export_cameras=False, export_lights=False, export_yup=True)
print("EXPORTED", glb)

# The 3D viewer in wiring_plan.html loads model/stick_model.js with a <script> tag: the same
# GLB as base64, so the page also works when opened straight from disk (file://).
model_dir = os.path.join(os.path.dirname(bpy.data.filepath) or OUT, "model")
os.makedirs(model_dir, exist_ok=True)
model_glb = os.path.join(model_dir, "SmartStick_Prototype.glb")
if os.path.abspath(model_glb) != os.path.abspath(glb):
    shutil.copyfile(glb, model_glb)
with open(glb, "rb") as fh:
    b64 = base64.b64encode(fh.read()).decode("ascii")
model_js = os.path.join(model_dir, "stick_model.js")
with open(model_js, "w", encoding="ascii", newline="\r\n") as fh:
    fh.write("/* Smart stick 3D model (GLB, base64). Generated from SmartStick_Prototype.blend. */\n")
    fh.write('window.STICK_MODEL_GLB="' + b64 + '";\n')
print("EXPORTED", model_glb)
print("EXPORTED", model_js)

obj = os.path.join(OUT, "SmartStick_Prototype.obj")
try:
    bpy.ops.wm.obj_export(filepath=obj, apply_modifiers=True, export_materials=True)
    print("EXPORTED", obj)
except Exception as e:
    print("OBJ export skipped:", e)
