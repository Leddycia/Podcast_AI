"""
Align avatars to detected table top so their hands rest on the table.

The previous adjust_avatar_heights.py was tuned for an assumed table height
of ~1.20m. After enhance_decor.py detected the real table at a different
height, the avatars' hands now hang in the air below the table top.

This script:
  1. Auto-detects the table top Z (same logic as enhance_decor.py)
  2. Reads each avatar's current right-hand world Z (at frame 1)
  3. Computes the delta needed to bring hands to table top
  4. Adjusts avatar.location.z by that delta (per-avatar)

After running, hands should rest on the table top with HAND_CLEARANCE
above the surface.
"""

import bpy
import mathutils


AVATARS = ["CLAUDIO", "CHATTY", "GEMI", "GRON"]
HAND_BONES_R = ["J_Bip_R_Hand", "RightHand", "Hand.R"]
HAND_CLEARANCE = 0.02   # 2cm above table top (so hand sits ON the table)


def find_table_top():
    """Find the table object's top Z coordinate."""
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        nlow = obj.name.lower()
        if 'table' in nlow or 'walnut' in nlow:
            corners = [obj.matrix_world @ mathutils.Vector(c)
                       for c in obj.bound_box]
            top_z = max(c.z for c in corners)
            return top_z, obj.name
    return None, None


def get_hand_z(armature, frame=1):
    """Get the world-space Z of the right-hand bone HEAD at given frame."""
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()

    for bone_name in HAND_BONES_R:
        bone = armature.pose.bones.get(bone_name)
        if bone:
            world_pos = armature.matrix_world @ bone.head
            return world_pos.z, bone_name
    return None, None


def main():
    print("\n" + "=" * 60)
    print("ALIGN AVATARS TO TABLE")
    print("=" * 60 + "\n")

    table_z, table_name = find_table_top()
    if table_z is None:
        print("❌ No table found in scene")
        return
    print(f"📏 Detected table '{table_name}': top_z = {table_z:.3f}")

    target_z = table_z + HAND_CLEARANCE
    print(f"🎯 Target hand z = {target_z:.3f} (table + {HAND_CLEARANCE}m clearance)\n")

    deltas = []
    for name in AVATARS:
        armature = bpy.data.objects.get(name)
        if not armature or armature.type != 'ARMATURE':
            print(f"⚠️  {name}: armature not found")
            continue

        hand_z, hand_bone = get_hand_z(armature)
        if hand_z is None:
            print(f"⚠️  {name}: no hand bone found")
            continue

        delta = target_z - hand_z
        old_z = armature.location.z
        new_z = old_z + delta
        armature.location.z = new_z
        deltas.append(delta)

        sign = "↑" if delta > 0 else ("↓" if delta < 0 else "=")
        print(f"🦴 {name}: hand@{hand_z:.3f} → {target_z:.3f} | "
              f"avatar z: {old_z:+.3f} → {new_z:+.3f} ({sign} {abs(delta):.3f})")

    if deltas:
        avg_delta = sum(deltas) / len(deltas)
        print(f"\n📊 Average adjustment: {avg_delta:+.3f}m")
        if abs(avg_delta) > 0.20:
            print(f"\n⚠️  WARNING: Large adjustment (>0.20m).")
            print(f"     Avatars may now appear to FLOAT above their chairs.")
            print(f"     Options if this looks wrong:")
            print(f"       1. Raise chair objects to match new avatar Z")
            print(f"       2. Lower the table in build_set.py instead")
            print(f"       3. Hide chair seams behind the table front face")

    print(f"\n✅ Done. Refresh viewport to verify.")
    print(f"\n💡 If chairs need raising too: each chair's Z should match the")
    print(f"   delta its corresponding avatar got.\n")


if __name__ == "__main__":
    main()
