"""
Pose arms on table (FINAL v3).

Based on diagnose_xz_combo testing: GEMI's config produced hands on the table.
  UpperArm L: X=70, Y=0, Z=-70
  UpperArm R: X=70, Y=0, Z=+70

Applied uniformly to all 4 avatars.

After running this, re-run apply_body_animation.py so body animations layer
on top of this new rest pose.
"""

import bpy
import math


# ============================================================
# THE WINNING POSE (from diagnose_xz_combo, GEMI config)
# ============================================================

UPPER_ARM_L_X = 70
UPPER_ARM_L_Y = 0
UPPER_ARM_L_Z = -70

UPPER_ARM_R_X = 70
UPPER_ARM_R_Y = 0
UPPER_ARM_R_Z = 70

# LowerArm + Hand: keep at zero (GEMI's pose didn't need elbow bend)
LOWER_ARM_L_X = 0
LOWER_ARM_L_Y = 0
LOWER_ARM_L_Z = 0

LOWER_ARM_R_X = 0
LOWER_ARM_R_Y = 0
LOWER_ARM_R_Z = 0

HAND_L_X = 0
HAND_L_Y = 0
HAND_L_Z = 0

HAND_R_X = 0
HAND_R_Y = 0
HAND_R_Z = 0


# ============================================================
# IMPLEMENTATION
# ============================================================

AVATARS = ["CLAUDIO", "CHATTY", "GEMI", "GRON"]

BONE_CANDIDATES = {
    "upper_l": ["J_Bip_L_UpperArm", "LeftUpperArm", "UpperArm.L"],
    "upper_r": ["J_Bip_R_UpperArm", "RightUpperArm", "UpperArm.R"],
    "lower_l": ["J_Bip_L_LowerArm", "LeftLowerArm", "LeftForeArm",
                "LowerArm.L"],
    "lower_r": ["J_Bip_R_LowerArm", "RightLowerArm", "RightForeArm",
                "LowerArm.R"],
    "hand_l":  ["J_Bip_L_Hand", "LeftHand", "Hand.L"],
    "hand_r":  ["J_Bip_R_Hand", "RightHand", "Hand.R"],
}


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


def pose_avatar(armature):
    bpy.context.view_layer.objects.active = armature
    try:
        bpy.ops.object.mode_set(mode="POSE")
    except RuntimeError:
        pass

    poses = {
        "upper_l": (UPPER_ARM_L_X, UPPER_ARM_L_Y, UPPER_ARM_L_Z),
        "upper_r": (UPPER_ARM_R_X, UPPER_ARM_R_Y, UPPER_ARM_R_Z),
        "lower_l": (LOWER_ARM_L_X, LOWER_ARM_L_Y, LOWER_ARM_L_Z),
        "lower_r": (LOWER_ARM_R_X, LOWER_ARM_R_Y, LOWER_ARM_R_Z),
        "hand_l":  (HAND_L_X, HAND_L_Y, HAND_L_Z),
        "hand_r":  (HAND_R_X, HAND_R_Y, HAND_R_Z),
    }

    for key, (x, y, z) in poses.items():
        bone = find_bone(armature, BONE_CANDIDATES[key])
        if bone:
            set_rot(bone, x, y, z)

    try:
        bpy.ops.object.mode_set(mode="OBJECT")
    except RuntimeError:
        pass


def main():
    print("\n" + "=" * 60)
    print("POSE ARMS ON TABLE — v3 FINAL (GEMI config)")
    print("=" * 60)

    for name in AVATARS:
        armature = bpy.data.objects.get(name)
        if not armature or armature.type != "ARMATURE":
            print(f"⚠️  {name}: armature not found")
            continue
        print(f"🦴 Posing {name} (UpperArm X=70, Z=±70)...")
        pose_avatar(armature)

    print(f"\n✅ All 4 avatars now have GEMI's pose: hands on table.")
    print("\n🎬 NEXT STEPS:")
    print("   1. Verify at frame 1: all 4 avatars look like GEMI did")
    print("   2. Run apply_body_animation.py v2 (gestures on top)")
    print("   3. Render!\n")


if __name__ == "__main__":
    main()
