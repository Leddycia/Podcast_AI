"""
Add elbow bend (LowerArm X=+25 by default) to all 4 avatars.

Lower value than v1 (+40 → +25) for a more subtle pli, forearm more
on the table.

ITERATION:
  - Forearm too curled up   → reduce (25 → 15)
  - Forearm still too high  → increase a bit (25 → 35)
"""

import bpy
import math


LOWER_ARM_BEND_DEG = 25   # X axis - lower than +40, forearm more posed

AVATARS = ["CLAUDIO", "CHATTY", "GEMI", "GRON"]

LOWER_ARM_L = ["J_Bip_L_LowerArm", "LeftLowerArm", "LeftForeArm", "LowerArm.L"]
LOWER_ARM_R = ["J_Bip_R_LowerArm", "RightLowerArm", "RightForeArm", "LowerArm.R"]


def find_bone(arm, candidates):
    for n in candidates:
        b = arm.pose.bones.get(n)
        if b:
            return b
    return None


def set_rot(bone, x_deg, y_deg, z_deg):
    bone.rotation_mode = "XYZ"
    bone.rotation_euler = (
        math.radians(x_deg),
        math.radians(y_deg),
        math.radians(z_deg),
    )


def main():
    print(f"\n🦴 BEND ELBOWS — LowerArm X = +{LOWER_ARM_BEND_DEG}°\n")
    for name in AVATARS:
        armature = bpy.data.objects.get(name)
        if not armature or armature.type != "ARMATURE":
            continue
        bpy.context.view_layer.objects.active = armature
        try:
            bpy.ops.object.mode_set(mode="POSE")
        except RuntimeError:
            pass
        for cand in [LOWER_ARM_L, LOWER_ARM_R]:
            b = find_bone(armature, cand)
            if b:
                set_rot(b, LOWER_ARM_BEND_DEG, 0, 0)
        print(f"  ✅ {name}")
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except RuntimeError:
            pass
    print(f"\n✅ Done. Now re-run apply_body_animation.py v5.\n")


if __name__ == "__main__":
    main()
