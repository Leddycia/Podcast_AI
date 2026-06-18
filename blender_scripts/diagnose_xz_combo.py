"""
DIAGNOSTIC #3: test X+Z combinations on UpperArm.

Goal: find the combo that puts the hand closest to the table top.

All 4 avatars get the SAME LowerArm (0,0,0 = no elbow bend, neutral position).
Only UpperArm rotations vary.

After this test, we'll know which X+Z combo gives the best "arms forward + down".
Then we'll add LowerArm bend separately.
"""

import bpy
import math


# UpperArm tests: (L_X, L_Y, L_Z), (R_X, R_Y, R_Z)
TESTS = {
    "CLAUDIO": ((70,  0,   0),  (70,  0,    0)),    # control: X=70 only
    "CHATTY":  ((70,  0, -45),  (70,  0,   45)),    # X=70 + Z down moderate
    "GEMI":    ((70,  0, -70),  (70,  0,   70)),    # X=70 + Z down strong
    "GRON":    ((90,  0,   0),  (90,  0,    0)),    # aggressive X=90, no Z
}

UPPER_ARM_L = ["J_Bip_L_UpperArm", "LeftUpperArm", "UpperArm.L"]
UPPER_ARM_R = ["J_Bip_R_UpperArm", "RightUpperArm", "UpperArm.R"]
LOWER_ARM_L = ["J_Bip_L_LowerArm", "LeftLowerArm", "LeftForeArm", "LowerArm.L"]
LOWER_ARM_R = ["J_Bip_R_LowerArm", "RightLowerArm", "RightForeArm", "LowerArm.R"]
HAND_L = ["J_Bip_L_Hand", "LeftHand", "Hand.L"]
HAND_R = ["J_Bip_R_Hand", "RightHand", "Hand.R"]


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
    print("DIAGNOSE X+Z COMBO — find best 'arms on table' pose")
    print("=" * 60)

    for avatar_name, (left_rot, right_rot) in TESTS.items():
        armature = bpy.data.objects.get(avatar_name)
        if not armature or armature.type != "ARMATURE":
            print(f"⚠️ {avatar_name}: not found")
            continue

        bpy.context.view_layer.objects.active = armature
        try:
            bpy.ops.object.mode_set(mode="POSE")
        except RuntimeError:
            pass

        # UpperArms with test rotations
        bl = find_bone(armature, UPPER_ARM_L)
        br = find_bone(armature, UPPER_ARM_R)
        if bl:
            set_rot(bl, *left_rot)
        if br:
            set_rot(br, *right_rot)

        # LowerArms and Hands: reset to 0 (no extra rotation)
        for cand in [LOWER_ARM_L, LOWER_ARM_R, HAND_L, HAND_R]:
            b = find_bone(armature, cand)
            if b:
                set_rot(b, 0, 0, 0)

        print(f"🦴 {avatar_name}: L={left_rot}  R={right_rot}")

        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except RuntimeError:
            pass

    print("\n" + "=" * 60)
    print("✅ Done. EVALUATE each avatar:")
    print("=" * 60)
    print("""
For each avatar, judge:
  - Where are the HANDS relative to the table top?
  - Are the arms going FORWARD (toward camera) or just outward (to sides)?

Configs to evaluate:
  CLAUDIO (X=70 only)            - baseline you saw before (arms wide V)
  CHATTY  (X=70 + Z=±45)         - same X, with down rotation added
  GEMI    (X=70 + Z=±70)         - same X, with stronger down
  GRON    (X=90 only)            - more aggressive forward angle

The winning pose is the one with hands AT or just ABOVE the table top.
""")


if __name__ == "__main__":
    main()
