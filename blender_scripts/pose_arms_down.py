"""
JOUR 2b — Lower the avatars' arms from T-pose to a natural rest pose.

VRoid avatars import in T-pose (arms straight out). This brings them down
to a relaxed A-pose / arms-at-side for a podcast look.

HOW TO RUN:
  - Run AFTER setup_scene.py (avatars must already be in the scene)
  - Scripting workspace > Text > Open this file > Run Script

⚠️ EXPERIMENTAL: the rotation axis/sign for VRoid bones can vary.
If arms go the WRONG way (up, forward, crossed), tell me what happened
and I'll flip the axis. The script PRINTS the bones it finds so we can debug.

TUNING:
  - ARM_LOWER_DEG: how far to bring arms down (try 60-75)
  - If arms rotate on the wrong axis, change ROTATION_AXIS (0=X, 1=Y, 2=Z)
"""

import bpy
import math


# === CONFIG ===
AVATARS = ["CLAUDIO", "CHATTY", "GEMI", "GRON"]
ARM_LOWER_DEG = 68          # degrees to bring the upper arms down
ROTATION_AXIS = 2           # 0=X, 1=Y, 2=Z  (try changing if wrong direction)

# VRoid (J_Bip) naming convention. The script will try these first,
# then fall back to common alternates and finally fuzzy-match.
UPPER_ARM_NAMES = {
    "L": ["J_Bip_L_UpperArm", "LeftUpperArm", "UpperArm.L", "shoulder.L"],
    "R": ["J_Bip_R_UpperArm", "RightUpperArm", "UpperArm.R", "shoulder.R"],
}


def find_arm_bone(pose, side):
    """Find the upper-arm bone for a side (L/R) using known names, then fuzzy."""
    # Try exact known names first
    for candidate in UPPER_ARM_NAMES[side]:
        bone = pose.bones.get(candidate)
        if bone:
            return bone
    # Fuzzy fallback: any bone containing 'upperarm' + side hint
    side_hints = (["_l_", ".l", "left", "_l"] if side == "L"
                  else ["_r_", ".r", "right", "_r"])
    for bone in pose.bones:
        lname = bone.name.lower()
        if "upperarm" in lname and any(h in lname for h in side_hints):
            return bone
    return None


def lower_arms_for(armature_name):
    arm_obj = bpy.data.objects.get(armature_name)
    if not arm_obj:
        print(f"  ⚠️ {armature_name}: object not found")
        return
    if arm_obj.type != "ARMATURE":
        print(f"  ⚠️ {armature_name}: not an armature (type={arm_obj.type})")
        return

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pose = arm_obj.pose

    found_any = False
    for side, sign in [("L", -1), ("R", 1)]:   # FLIPPED: arms now go DOWN
        bone = find_arm_bone(pose, side)
        if bone:
            bone.rotation_mode = "XYZ"
            angle = math.radians(ARM_LOWER_DEG * sign)
            bone.rotation_euler[ROTATION_AXIS] = angle
            print(f"  ✅ {armature_name}: rotated '{bone.name}' "
                  f"({ARM_LOWER_DEG * sign}° on axis {ROTATION_AXIS})")
            found_any = True
        else:
            print(f"  ⚠️ {armature_name}: no {side} upper-arm bone found")

    if not found_any:
        # Diagnostic: print all bones so we can pick the right names
        print(f"  --- {armature_name} available bones ---")
        for bone in pose.bones:
            print(f"      {bone.name}")
        print("  --- end bones list ---")

    bpy.ops.object.mode_set(mode="OBJECT")


def main():
    print("\n=== Lowering arms (J2b) ===")
    for name in AVATARS:
        lower_arms_for(name)
    print("=== Done. Check the result in the viewport. ===")
    print("If arms went the WRONG way, change ROTATION_AXIS (0/1/2) or flip")
    print("the sign, then re-run setup_scene.py first (to reset pose), then this.\n")


if __name__ == "__main__":
    main()
