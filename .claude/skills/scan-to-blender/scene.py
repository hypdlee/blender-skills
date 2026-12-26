"""Run in a fresh background Blender process only."""
import json
import sys
from pathlib import Path
import bpy

assert bpy.app.background
folder = Path(sys.argv[-1])
info = json.loads((folder / "report.json").read_text())
name = info["kind"]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.wm.obj_import(filepath=str(folder / (name + ".obj")), forward_axis="NEGATIVE_Y", up_axis="Z")
obj = bpy.context.selected_objects[0]
obj.name = name
assert len(obj.data.polygons) == info["triangles"]
if info["units"] == "mm RAS":
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = .001
    scene.unit_settings.length_unit = "MILLIMETERS"
else:
    scene.unit_settings.system = "NONE"
    obj.color = (1, .35, .04, 1)
overlay = folder / "ambiguity.json"
if overlay.exists():
    values = json.loads(overlay.read_text())
    assert len(values) == len(obj.data.vertices)
    attr = obj.data.color_attributes.new(name="Vote ambiguity", type='FLOAT_COLOR', domain='POINT')
    for item, val in zip(attr.data, values):
        item.color = (val, .23, 1-val, 1)
    # Keep the measured grid surface intact. Smoothing is optional and reversible.
    mod = obj.modifiers.new("Preview only - smooth", 'SMOOTH')
    mod.factor = .35
    mod.iterations = 3
    mod.show_viewport = mod.show_render = False
scene["design_turn"] = "Human"
scene["design_brief"] = "Inspect " + name
scene["design_keep"] = "Preserve original mesh, scale, axes and warning"
scene["design_log"] = name + " | " + info["warning"]
bpy.data.texts.new("READ BEFORE USE").write(json.dumps(info, indent=2))
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        space = area.spaces.active
        space.shading.color_type = "VERTEX" if overlay.exists() else "OBJECT"
        space.clip_end = 100000
        space.region_3d.view_location = sum((v.co for v in obj.data.vertices), obj.location.copy()) / len(obj.data.vertices)
        space.region_3d.view_distance = max(obj.dimensions) * 1.8
bpy.ops.wm.save_as_mainfile(filepath=str(folder / (name + ".blend")))
