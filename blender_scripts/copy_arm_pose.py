"""
Copy arm pose from CHATTY → CLAUDIO and from GRON → GEMI.

Whatever CHATTY's and GRON's current arm rotations are, those values get
copied to CLAUDIO and GEMI. This unifies the base pose for all 4 avatars.

After running this, the body animation will produce identical-style
gestures for all 4 (currently CLAUDIO/GEMI look static while CHATTY/GRON
look animated).
"""

import bpy


# Bones to copy
ARM_BONES = [
    "J_Bip_L_UpperArm", "J_Bip_R_UpperArm",
    "J_Bip_L_LowerArm", "J_Bip_R_LowerArm",
    "J_Bip_L_Hand", "J_Bip_R_Hand",
]

# (source avatar, target avatar)
COPY_PAIRS = [
    ("CHATTY", "CLAUDIO"),
    ("GRON",   "GEMI"),
]


def copy_pose(src_name, tgt_name, bone_names):
    src = bpy.data.objects.get(src_name)
    tgt = bpy.data.objects.get(tgt_name)
    if not src or not tgt:
        print(f"⚠️  Missing armature: {src_name} or {tgt_name}")
        return

    # Activate target in pose mode
    bpy.context.view_layer.objects.active = tgt
    try:
        bpy.ops.object.mode_set(mode="POSE")
    except RuntimeError:
        pass

    for bone_name in bone_names:
        src_bone = src.pose.bones.get(bone_name)
        tgt_bone = tgt.pose.bones.get(bone_name)
        if not src_bone or not tgt_bone:
            continue

        # Match rotation mode (XYZ, ZYX, etc.) and values
        tgt_bone.rotation_mode = src_bone.rotation_mode
        tgt_bone.rotation_euler = list(src_bone.rotation_euler)
        rot_deg = [f"{r * 180 / 3.14159:.1f}" for r in src_bone.rotation_euler]
        print(f"   {bone_name}: ({', '.join(rot_deg)}°)")

    try:
        bpy.ops.object.mode_set(mode="OBJECT")
    except RuntimeError:
        pass


def main():
    print("\n" + "=" * 60)
    print("COPY ARM POSE")
    print("=" * 60)
    for src, tgt in COPY_PAIRS:
        print(f"\n🦴 Copying {src} → {tgt}:")
        copy_pose(src, tgt, ARM_BONES)
    print("\n✅ Done. All 4 avatars now have matching arm poses.")
    print("   Next: re-run apply_body_animation.py v3\n")


if __name__ == "__main__":
    main()
