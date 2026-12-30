# Run this INSIDE Blender (Blender MCP execute code) after the animation is done and the FBX is exported.
# It writes <name>.anim.json next to the FBX. The village app turns that into a Roblox animation and uploads it.
# Change the 4 settings, keep the rest.
import json

import bpy

ARMATURE = "Armature"   # the armature object's name
OUT = r"C:\path\to\workspace\models\anims\MyAnim.anim.json"   # same folder + name as the FBX, ending .anim.json
LOOP = False            # True for idles / walk cycles
PRIORITY = "action"     # idle | movement | action | action2 | action3 | action4

arm = bpy.data.objects[ARMATURE]
scn = bpy.context.scene
fps = scn.render.fps / scn.render.fps_base


def flat(m):
    return [v for row in m for v in row]


bones = {b.name: {"parent": b.parent.name if b.parent else None, "rest": flat(arm.matrix_world @ b.matrix_local)}
         for b in arm.data.bones}
frames = []
now = scn.frame_current
for f in range(scn.frame_start, scn.frame_end + 1):
    scn.frame_set(f)
    frames.append({"frame": f, "bones": {pb.name: {"pose": flat(arm.matrix_world @ pb.matrix), "basis": flat(pb.matrix_basis)}
                                         for pb in arm.pose.bones}})
scn.frame_set(now)
markers = [{"name": m.name, "frame": m.frame} for m in scn.timeline_markers]
act = arm.animation_data.action if arm.animation_data else None
if act:
    markers += [{"name": m.name, "frame": m.frame} for m in act.pose_markers]
with open(OUT, "w") as fh:
    json.dump({"fps": fps, "start": scn.frame_start, "end": scn.frame_end, "loop": LOOP, "priority": PRIORITY,
               "bones": bones, "frames": frames, "markers": markers}, fh)
print("wrote", OUT, len(frames), "frames,", len(bones), "bones")
