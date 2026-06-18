"""
DIAGNOSTIC #4: test X axis on LowerArm for elbow bend.

All 4 avatars get same UpperArm (X=70, Z=±70 = baseline working pose).
LowerArm X varies per avatar to find what produces "forearm horizontal,
elbow bent" effect.
"""

import bpy
import math


# Same UpperArm for all: baseline working pose
UPPER_ARM_X = 70
UPPER_ARM_Z_L = -70
UPPER_ARM_Z_R = 70

# Different LowerArm X per avatar (Y, Z stay 0)
LOWER_ARM_X_TESTS = {
    "CLAUDIO": 0,    # control: no rotation
    "CHATTY":  60,   # moderate positive
    "GEMI":   -60,   # moderate negative
    "GRON":    90,   # strong positive (full elbow bend if X is right axis)
}

UPPER_ARM_L = ["J_Bip_L_UpperArm", "LeftUpperArm", "UpperArm.L"]
UPPER_ARM_R = ["J_Bip_R_UpperArm", "RightUpperArm", "UpperArm.R"]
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
    print("\n" + "=" * 60)
    print("DIAGNOSE LOWERARM X — find elbow bend axis")
    print("=" * 60)

    for avatar_name, lower_x in LOWER_ARM_X_TESTS.items():
        armature = bpy.data.objects.get(avatar_name)
        if not armature or armature.type != "ARMATURE":
            print(f"⚠️ {avatar_name}: not found")
            continue

        bpy.context.view_layer.objects.active = armature
        try:
            bpy.ops.object.mode_set(mode="POSE")
        except RuntimeError:
            pass

        # UpperArms: baseline working pose
        bl = find_bone(armature, UPPER_ARM_L)
        br = find_bone(armature, UPPER_ARM_R)
        if bl:
            set_rot(bl, UPPER_ARM_X, 0, UPPER_ARM_Z_L)
        if br:
            set_rot(br, UPPER_ARM_X, 0, UPPER_ARM_Z_R)

        # LowerArms: different X test per avatar
        ll = find_bone(armature, LOWER_ARM_L)
        rl = find_bone(armature, LOWER_ARM_R)
        if ll:
            set_rot(ll, lower_x, 0, 0)
        if rl:
            set_rot(rl, lower_x, 0, 0)

        print(f"🦴 {avatar_name}: UpperArm X=70, Z=±70  |  LowerArm X={lower_x}")

        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except RuntimeError:
            pass

    print("\n" + "=" * 60)
    print("✅ Done. Evaluate at frame 1, vue côté (Numpad 3)")
    print("=" * 60)
    print("""
For each avatar, what does the FOREARM do?

  CLAUDIO (LowerArm X=0)   - control, no bend
  CHATTY  (LowerArm X=+60) - moderate positive
  GEMI    (LowerArm X=-60) - moderate negative
  GRON    (LowerArm X=+90) - strong positive

Look for the one with:
  - Forearm HORIZONTAL (parallel to table top)
  - Elbow visibly BENT
  - Hand still on or near table
""")


if __name__ == "__main__":
    main()
