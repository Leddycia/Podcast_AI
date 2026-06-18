"""
DIAGNOSTIC: identify which rotation axis brings VRoid UpperArm FORWARD.

Each of the 4 avatars gets a different rotation applied to their UpperArms.
By looking at the result in the viewport, we identify which axis = "forward".

After this diagnostic, we'll know exactly which axis to use in
pose_arms_on_table.py for the final pose.

This script applies ABSOLUTE rotation (overrides any previous pose).
After identifying the axis, we'll use it properly.
"""

import bpy
import math


AVATARS_TEST = {
    # avatar : ((L_X, L_Y, L_Z), (R_X, R_Y, R_Z))   degrees
    "CLAUDIO": ((70, 0, 0),     (70, 0, 0)),     # X axis, both same sign
    "CHATTY":  ((0, 70, 0),     (0, 70, 0)),     # Y axis, both same sign
    "GEMI":    ((0, 0, -70),    (0, 0, 70)),     # Z axis, mirrored (like J2b)
    "GRON":    ((0, 0, 70),     (0, 0, -70)),    # Z axis, mirrored opposite
}

UPPER_ARM_L_CANDIDATES = ["J_Bip_L_UpperArm", "LeftUpperArm", "UpperArm.L"]
UPPER_ARM_R_CANDIDATES = ["J_Bip_R_UpperArm", "RightUpperArm", "UpperArm.R"]
LOWER_ARM_L_CANDIDATES = ["J_Bip_L_LowerArm", "LeftLowerArm", "LeftForeArm"]
LOWER_ARM_R_CANDIDATES = ["J_Bip_R_LowerArm", "RightLowerArm", "RightForeArm"]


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
    print("DIAGNOSE ARM AXIS — each avatar gets a different test")
    print("=" * 60)

    for avatar_name, ((lx, ly, lz), (rx, ry, rz)) in AVATARS_TEST.items():
        armature = bpy.data.objects.get(avatar_name)
        if not armature or armature.type != "ARMATURE":
            print(f"⚠️ {avatar_name}: armature not found")
            continue

        bpy.context.view_layer.objects.active = armature
        try:
            bpy.ops.object.mode_set(mode="POSE")
        except RuntimeError:
            pass

        # Set LowerArms to zero so we see ONLY the UpperArm rotation effect
        for cand in [LOWER_ARM_L_CANDIDATES, LOWER_ARM_R_CANDIDATES]:
            b = find_bone(armature, cand)
            if b:
                set_rot(b, 0, 0, 0)

        # Apply test rotations to UpperArms
        left = find_bone(armature, UPPER_ARM_L_CANDIDATES)
        right = find_bone(armature, UPPER_ARM_R_CANDIDATES)
        if left:
            set_rot(left, lx, ly, lz)
        if right:
            set_rot(right, rx, ry, rz)

        print(f"🦴 {avatar_name}: L=({lx},{ly},{lz})  R=({rx},{ry},{rz})")

        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except RuntimeError:
            pass

    print("\n" + "=" * 60)
    print("✅ Diagnostic applied. Look at the 4 avatars at frame 1.")
    print("=" * 60)
    print("""
Each avatar has a DIFFERENT rotation applied:
  CLAUDIO → X axis 70°  (both arms same)
  CHATTY  → Y axis 70°  (both arms same)
  GEMI    → Z axis, mirrored (L:-70, R:+70) - like J2b but more
  GRON    → Z axis, mirrored opposite (L:+70, R:-70)

REPORT BACK what each avatar's LEFT arm is doing:
  - Stays in T-pose (arm horizontal pointing out)   → that axis is TWIST
  - Goes UP                                          → axis = lift up
  - Goes DOWN                                        → axis = lift down
  - Points FORWARD (toward camera)                   → ✅ THIS IS THE FORWARD AXIS
  - Points BACKWARD (toward back wall)               → axis = backward
""")


if __name__ == "__main__":
    main()
