"""
Restore avatars to known-good Z heights.

Use this to undo align_avatars_to_table.py if it gave bad values.
Sets avatars back to the heights from the previous adjust_avatar_heights.py run.
"""

import bpy

KNOWN_GOOD_HEIGHTS = {
    "CLAUDIO": -0.10,
    "CHATTY":  -0.08,
    "GEMI":     0.00,
    "GRON":    -0.10,
}


def main():
    print("\n🔄 Restoring avatars to known-good Z heights:\n")
    for name, target_z in KNOWN_GOOD_HEIGHTS.items():
        armature = bpy.data.objects.get(name)
        if not armature or armature.type != 'ARMATURE':
            print(f"⚠️  {name}: not found")
            continue
        old_z = armature.location.z
        armature.location.z = target_z
        print(f"🦴 {name}: z {old_z:+.3f} → {target_z:+.3f}")
    print(f"\n✅ Avatars restored to original heights.\n")


if __name__ == "__main__":
    main()
