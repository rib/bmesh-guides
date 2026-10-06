"""Convert the scene-only export into a standalone file in an isolated Blender."""

from pathlib import Path
import sys

import bpy


OWNER = "radial-mesh-illustrations-v1"
scenes = sorted((scene for scene in bpy.data.scenes if scene.get("rm_owner") == OWNER), key=lambda scene: scene.name)
if not scenes:
    raise ValueError("Export contains no managed scenes")
for window in bpy.context.window_manager.windows:
    window.scene = scenes[0]
for scene in list(bpy.data.scenes):
    if scene.get("rm_owner") != OWNER:
        if scene.objects:
            raise ValueError(f"Unexpected unrelated scene in export: {scene.name}")
        bpy.data.scenes.remove(scene)
for collection in list(bpy.data.collections):
    if collection.get("rm_owner") != OWNER and collection.users == 0:
        bpy.data.collections.remove(collection)
for scene in scenes:
    filename = scene.get("rm_render_filename", f"{scene['rm_fixture']}-{scene['rm_style']}.png")
    scene.render.filepath = f"//renders/{filename}"
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"
            area.spaces.active.overlay.show_overlays = False
            area.spaces.active.shading.type = "MATERIAL"
            area.spaces.active.shading.use_scene_world = True
target = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
print(f"Packed {len(scenes)} scenes; active scene: {bpy.context.scene.name}")
