"""
Revert to last working state: XYZ mode, hands on table.

This is the pose that produced visible hands on the table earlier.
Arms are extended (not bent at elbow) but visible and natural-looking.
"""

import bpy
import math


ARM_POSES = {
    "GEMI":    ((70, 0, -70),   (70, 0,  70)),
    "GRON":    ((70, 0, -70),   (70, 0,  70)),
    "CLAUDIO": ((70, 0, -85),   (70, 0,  85)),
    "CHATTY":  ((70, 0, -85),   (70, 0,  85)),
}

UPPER_ARM_L = ["J_Bip_L_UpperArm", "LeftUpperArm", "UpperArm.L"]
UPPER_ARM_R = ["J_Bip_R_UpperArm", "RightUpperArm", "UpperArm.R"]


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
    print("\n" + "=" * 60)
    print("REVERT TO LAST WORKING POSE (XYZ, hands on table)")
    print("=" * 60)

    for name, (left_rot, right_rot) in ARM_POSES.items():
        armature = bpy.data.objects.get(name)
        if not armature or armature.type != "ARMATURE":
            print(f"⚠️  {name}: not found")
            continue

        bpy.context.view_layer.objects.active = armature
        try:
            bpy.ops.object.mode_set(mode="POSE")
        except RuntimeError:
            pass

        bl = find_bone(armature, UPPER_ARM_L)
        br = find_bone(armature, UPPER_ARM_R)
        if bl:
            set_rot(bl, *left_rot)
        if br:
            set_rot(br, *right_rot)

        print(f"🦴 {name}: L={left_rot}  R={right_rot}")

        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except RuntimeError:
            pass

    print("\n✅ Reverted to working pose: hands on table (no bent elbows).")


if __name__ == "__main__":
    main()
