"""
DIAGNOSTIC #2: identify which axis bends the elbow correctly.

All 4 avatars get UpperArm X=65 (confirmed forward rotation).
Each avatar gets a DIFFERENT LowerArm rotation to test the elbow bend axis.

Look at the viewport and identify which avatar has their FOREARM HORIZONTAL
toward the camera (= correct elbow bend).
"""

import bpy
import math


# Same UpperArm rotation for all: 65° forward
UPPER_ARM_X = 65

# Different LowerArm tests per avatar (X, Y, Z degrees)
LOWER_ARM_TESTS = {
    "CLAUDIO": (0, 0, 0),         # control - no bend (straight zombie arms)
    "CHATTY":  (0, -90, 0),       # Y axis -90
    "GEMI":    (0, 0, -90),       # Z axis -90
    "GRON":    (0, 0, 90),        # Z axis +90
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
    print("DIAGNOSE ELBOW BEND — testing LowerArm axes")
    print("=" * 60)

    for avatar_name, (lx, ly, lz) in LOWER_ARM_TESTS.items():
        armature = bpy.data.objects.get(avatar_name)
        if not armature or armature.type != "ARMATURE":
            print(f"⚠️ {avatar_name}: not found")
            continue

        bpy.context.view_layer.objects.active = armature
        try:
            bpy.ops.object.mode_set(mode="POSE")
        except RuntimeError:
            pass

        # All UpperArms: X=65 forward
        for cand in [UPPER_ARM_L, UPPER_ARM_R]:
            b = find_bone(armature, cand)
            if b:
                set_rot(b, UPPER_ARM_X, 0, 0)

        # LowerArms: different per avatar
        for cand in [LOWER_ARM_L, LOWER_ARM_R]:
            b = find_bone(armature, cand)
            if b:
                set_rot(b, lx, ly, lz)

        print(f"🦴 {avatar_name}: UpperArm X=65, LowerArm=({lx},{ly},{lz})")

        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except RuntimeError:
            pass

    print("\n" + "=" * 60)
    print("✅ Done. Look at frame 1, vue de côté (Numpad 3) is best")
    print("=" * 60)
    print("""
For each avatar, what does the FOREARM do (the part between elbow and wrist)?

  - Forearm extends FORWARD (like the upper arm, straight zombie reach)
    → no bend, the bone is just continuing UpperArm direction

  - Forearm bent so it's HORIZONTAL toward camera (90° bend like resting on table)
    → ✅ THIS IS THE CORRECT ELBOW BEND

  - Forearm bent UP toward shoulder (bicep curl)
    → axis bends elbow but in opposite direction from what we want

  - Forearm bent DOWN (forearm vertical pointing to floor)
    → axis bends elbow downward

  - Whole arm back to T-pose (weird)
    → the axis somehow cancels the UpperArm forward rotation
""")


if __name__ == "__main__":
    main()
