"""
Diagnose mic objects + arm bone rotations at frame 1.
Run this and paste the output back to Claude.
"""

import bpy
import math
import mathutils


def find_table_top():
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        nlow = obj.name.lower()
        if 'table' in nlow or 'walnut' in nlow:
            corners = [obj.matrix_world @ mathutils.Vector(c)
                       for c in obj.bound_box]
            return max(c.z for c in corners), obj.name
    return None, None


def main():
    print("\n" + "=" * 80)
    print("SCENE DIAGNOSIS")
    print("=" * 80)

    # === TABLE ===
    table_z, table_name = find_table_top()
    if table_z is not None:
        print(f"\n📏 Table '{table_name}' top z = {table_z:.3f}")

    # === MIC OBJECTS (broader search) ===
    print("\n🔍 ALL mic/microphone/capsule/grill/foam-related objects:")
    mic_keywords = ['mic', 'microphone', 'capsule', 'grill', 'foam',
                    'pop', 'shock', 'mount', 'boom']
    found = []
    for obj in bpy.data.objects:
        nlow = obj.name.lower()
        if any(kw in nlow for kw in mic_keywords):
            found.append(obj)

    if not found:
        print("  (none found)")
    else:
        for obj in found:
            local_z = obj.location.z
            world_z = obj.matrix_world.translation.z
            parent = obj.parent.name if obj.parent else "—"
            visible = obj.visible_get()
            t = obj.type
            print(f"  {obj.name:35} type={t:8} local_z={local_z:7.3f}"
                  f" world_z={world_z:7.3f}  parent={parent}"
                  f"  visible={visible}")

    # === ARM BONES AT FRAME 1 ===
    bpy.context.scene.frame_set(1)
    print(f"\n🦴 Arm bone rotations at frame "
          f"{bpy.context.scene.frame_current}:")

    avatars = ['claudio', 'chatty', 'gemi', 'gron']
    for armature in bpy.data.objects:
        if armature.type != 'ARMATURE':
            continue
        nlow = armature.name.lower()
        if not any(a in nlow for a in avatars):
            continue

        print(f"\n  📌 {armature.name}")
        bone_count = 0
        for bone in armature.pose.bones:
            bn = bone.name.lower()
            if any(p in bn for p in ['upperarm', 'lowerarm',
                                      'upper_arm', 'lower_arm',
                                      'forearm', 'hand']):
                if 'shoulder' in bn or 'finger' in bn or 'thumb' in bn:
                    continue
                bone_count += 1
                mode = bone.rotation_mode
                if mode == 'QUATERNION':
                    q = bone.rotation_quaternion
                    print(f"    {bone.name:30} mode={mode:11}"
                          f" quat=({q.w:5.2f},{q.x:5.2f},"
                          f"{q.y:5.2f},{q.z:5.2f})")
                else:
                    r = bone.rotation_euler
                    print(f"    {bone.name:30} mode={mode:11}"
                          f" euler=({math.degrees(r.x):+6.1f}°,"
                          f"{math.degrees(r.y):+6.1f}°,"
                          f"{math.degrees(r.z):+6.1f}°)")
        if bone_count == 0:
            # Broader fallback
            print("    ⚠️ No standard arm bones found. All bones:")
            for bone in list(armature.pose.bones)[:30]:
                print(f"      {bone.name}")

    print("\n" + "=" * 80 + "\n")


if __name__ == "__main__":
    main()
