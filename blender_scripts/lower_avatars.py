"""
Lower (or raise) all 4 avatars by a configurable delta.
Idempotent? NO — cumulative. Run once, screenshot, adjust delta if needed.
To raise back up: use a negative delta.
"""

import bpy


# Negative = lower, positive = raise
LOWER_BY = 0.15   # 15cm down — try 0.10, 0.20, 0.25 if not enough


AVATAR_NAMES = ['CLAUDIO', 'CHATTY', 'GEMI', 'GRON']


def is_avatar_root(obj):
    """An avatar root is a top-level object (no parent) whose name contains the avatar tag."""
    if obj.parent is not None:
        return False
    for name in AVATAR_NAMES:
        if name in obj.name:
            return True
    return False


def main():
    direction = "↓" if LOWER_BY > 0 else "↑"
    print(f"\n{direction} Moving avatars by {-LOWER_BY:+.3f}m on Z\n")

    moved = 0
    for obj in bpy.data.objects:
        if not is_avatar_root(obj):
            continue
        old_z = obj.location.z
        obj.location.z = old_z - LOWER_BY
        print(f"  {direction} {obj.name:15} z {old_z:+.3f} → {obj.location.z:+.3f}")
        moved += 1

    print(f"\n✅ Moved {moved} avatar(s)")
    if moved == 0:
        print("\n⚠️  No avatar roots found. Listing top-level objects:")
        for obj in bpy.data.objects:
            if obj.parent is None and obj.type in ['ARMATURE', 'EMPTY', 'MESH']:
                print(f"    {obj.name} (type={obj.type})")


if __name__ == "__main__":
    main()
