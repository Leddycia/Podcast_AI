"""
v14 — Robust arm rest pose setter.

Handles QUATERNION + EULER rotation modes.
Broader bone matching (any common VRoid/VRM/Mixamo naming).
Inserts keyframe at TARGET_FRAME so pose is locked.
"""

import bpy
import math
from mathutils import Euler


# === REST POSE (degrees) ===
# Tuned for "hands on table". Iterate if not right.
UPPER_ARM_X = 45.0    # forward (toward camera)
UPPER_ARM_Z = 45.0    # down/inward (mirrored: L→neg, R→pos)
LOWER_ARM_X = 75.0    # forearm curl (forearm rotates down toward table)
HAND_X = 0.0          # hand flat

TARGET_FRAME = 1

# Set False to skip inserting keyframes (just sets pose)
INSERT_KEYFRAME = True


def euler_to_mode(bone, x_deg, y_deg, z_deg):
    """Set bone rotation regardless of rotation_mode."""
    e = Euler(
        (math.radians(x_deg), math.radians(y_deg), math.radians(z_deg)),
        'XYZ',
    )
    if bone.rotation_mode == 'QUATERNION':
        bone.rotation_quaternion = e.to_quaternion()
    elif bone.rotation_mode == 'AXIS_ANGLE':
        q = e.to_quaternion()
        bone.rotation_axis_angle = (q.angle, *q.axis)
    else:
        bone.rotation_euler = e


def insert_keyframe(bone, frame):
    mode = bone.rotation_mode
    if mode == 'QUATERNION':
        bone.keyframe_insert('rotation_quaternion', frame=frame)
    elif mode == 'AXIS_ANGLE':
        bone.keyframe_insert('rotation_axis_angle', frame=frame)
    else:
        bone.keyframe_insert('rotation_euler', frame=frame)


def find_arm_bone(armature, side, segment):
    """side='L' or 'R', segment='upper', 'lower', 'hand'."""
    side_lo = side.lower()
    keys = {
        'upper': ['upperarm', 'upper_arm', 'upperarm_'],
        'lower': ['lowerarm', 'lower_arm', 'forearm'],
        'hand':  ['hand'],
    }[segment]

    for bone in armature.pose.bones:
        bn = bone.name.lower()
        # Skip shoulder, fingers, thumb
        if 'shoulder' in bn or 'finger' in bn or 'thumb' in bn:
            continue
        # Match segment keyword
        if not any(k in bn for k in keys):
            continue
        # Match side
        if bn.endswith(f'.{side_lo}') or bn.endswith(f'_{side_lo}') \
                or f'.{side_lo}_' in bn or f'_{side_lo}_' in bn \
                or bn.startswith(f'{side_lo}_') \
                or f'left' in bn and side_lo == 'l' \
                or f'right' in bn and side_lo == 'r':
            return bone
    return None


def set_avatar_arm_pose(armature):
    name = armature.name
    print(f"\n📌 {name}")

    setups = [
        ('upper', 'L', UPPER_ARM_X, 0, -UPPER_ARM_Z),
        ('upper', 'R', UPPER_ARM_X, 0, +UPPER_ARM_Z),
        ('lower', 'L', LOWER_ARM_X, 0, 0),
        ('lower', 'R', LOWER_ARM_X, 0, 0),
        ('hand',  'L', HAND_X,      0, 0),
        ('hand',  'R', HAND_X,      0, 0),
    ]

    for seg, side, x, y, z in setups:
        bone = find_arm_bone(armature, side, seg)
        if bone is None:
            print(f"  ⚠️  {seg}.{side}: bone NOT FOUND")
            continue
        euler_to_mode(bone, x, y, z)
        if INSERT_KEYFRAME:
            insert_keyframe(bone, TARGET_FRAME)
        print(f"  ✓ {seg}.{side:1} → {bone.name:30} "
              f"X={x:+5.1f} Z={z:+5.1f}  [mode={bone.rotation_mode}]")


def main():
    bpy.context.scene.frame_set(TARGET_FRAME)
    print(f"\n🦴 Setting arm rest pose at frame {TARGET_FRAME}")
    print(f"   UpperArm: X={UPPER_ARM_X}° Z=±{UPPER_ARM_Z}°  "
          f"LowerArm X={LOWER_ARM_X}°  Hand X={HAND_X}°\n")

    avatars = ['claudio', 'chatty', 'gemi', 'gron']
    n = 0
    for armature in bpy.data.objects:
        if armature.type != 'ARMATURE':
            continue
        nlow = armature.name.lower()
        if not any(a in nlow for a in avatars):
            continue
        set_avatar_arm_pose(armature)
        n += 1

    print(f"\n✅ Set arm pose on {n} avatar(s) at frame {TARGET_FRAME}\n")
    print("💡 Bras toujours pas posés ? Ajuste en haut du fichier :")
    print("   - Mains trop hautes → augmente UPPER_ARM_Z (50, 60)")
    print("   - Mains trop loin → diminue UPPER_ARM_X (35, 25)")
    print("   - Coudes pas assez pliés → augmente LOWER_ARM_X (85, 95)\n")


if __name__ == "__main__":
    main()
