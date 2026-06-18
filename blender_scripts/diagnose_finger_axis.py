"""
Diagnose finger curl axis on CLAUDIO's LEFT HAND.

Applies LARGE (60°) rotations to different finger bones on different axes
so we can visually identify which axis = curl (= bending toward palm).

Test layout on LEFT hand of CLAUDIO:
  - Thumb1:  X = +60°       (test X positive)
  - Index1:  Y = +60°       (test Y positive)
  - Middle1: Z = +60°       (test Z positive)
  - Ring1:   X = -60°       (test X negative)
  - Little1: Z = -60°       (test Z negative)

Look at CLAUDIO's left hand: which finger looks naturally CURLED?

Then on RIGHT hand: control (no rotation, comparison reference).

To RESET after testing: set RESET = True and re-run.
"""

import bpy
import math


TEST_AVATAR = "CLAUDIO"
RESET = False  # Set True to zero all fingers on CLAUDIO and re-run

# (bone_name, X_deg, Y_deg, Z_deg, label)
TEST_BONES = [
    ("J_Bip_L_Thumb1",   60.0,  0.0,  0.0,  "X +60°"),
    ("J_Bip_L_Index1",    0.0, 60.0,  0.0,  "Y +60°"),
    ("J_Bip_L_Middle1",   0.0,  0.0, 60.0,  "Z +60°"),
    ("J_Bip_L_Ring1",   -60.0,  0.0,  0.0,  "X -60°"),
    ("J_Bip_L_Little1",   0.0,  0.0,-60.0,  "Z -60°"),
]

# All right-hand fingers for reset reference
ALL_FINGERS = []
for side in ["L", "R"]:
    for finger in ["Thumb", "Index", "Middle", "Ring", "Little"]:
        for seg in [1, 2, 3]:
            ALL_FINGERS.append(f"J_Bip_{side}_{finger}{seg}")


def main():
    armature = bpy.data.objects.get(TEST_AVATAR)
    if not armature:
        print(f"❌ {TEST_AVATAR} not found")
        return

    bpy.context.view_layer.objects.active = armature
    try:
        bpy.ops.object.mode_set(mode="POSE")
    except RuntimeError:
        pass

    if RESET:
        print(f"\n🔄 RESET — zeroing all 30 fingers on {TEST_AVATAR}\n")
        for bone_name in ALL_FINGERS:
            bone = armature.pose.bones.get(bone_name)
            if bone:
                bone.rotation_mode = "XYZ"
                bone.rotation_euler = (0.0, 0.0, 0.0)
        print("✅ All fingers reset to (0, 0, 0)\n")
    else:
        print(f"\n🦴 Testing finger axes on {TEST_AVATAR}'s LEFT HAND\n")
        for bone_name, x, y, z, label in TEST_BONES:
            bone = armature.pose.bones.get(bone_name)
            if not bone:
                print(f"  ⚠️  {bone_name}: not found")
                continue
            bone.rotation_mode = "XYZ"
            bone.rotation_euler = (
                math.radians(x), math.radians(y), math.radians(z)
            )
            print(f"  ✅ {bone_name}: {label}")
        print()
        print("👀 LOOK AT CLAUDIO's LEFT HAND now (frame 1)")
        print("   Identify WHICH finger looks CURLED toward palm:")
        print("     - Thumb curled    → curl axis = X positive")
        print("     - Index curled    → curl axis = Y positive")
        print("     - Middle curled   → curl axis = Z positive")
        print("     - Ring curled     → curl axis = X negative")
        print("     - Little curled   → curl axis = Z negative")
        print()
        print("📋 Compare to RIGHT hand (no rotation = reference)")

    try:
        bpy.ops.object.mode_set(mode="OBJECT")
    except RuntimeError:
        pass


if __name__ == "__main__":
    main()
