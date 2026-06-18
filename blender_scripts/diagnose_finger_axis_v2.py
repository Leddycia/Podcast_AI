"""
Diagnose finger curl axis on CLAUDIO - v2 verbose.

Differences from v1:
  - Clears CLAUDIO's animation_data first (removes v5 keyframes that
    might be overriding the static rotation we apply)
  - Increases test rotation 60° → 90° (more dramatic)
  - Verbose: prints actual rotation values after assignment
  - Forces viewport update

After this test:
  - You'll need to re-run apply_body_animation.py to restore CLAUDIO's
    body/head animations (other 3 avatars unaffected)
"""

import bpy
import math


TEST_AVATAR = "CLAUDIO"

# (bone_name, X_deg, Y_deg, Z_deg, label)
TEST_BONES = [
    ("J_Bip_L_Thumb1",   90.0,  0.0,  0.0,  "X +90°"),
    ("J_Bip_L_Index1",    0.0, 90.0,  0.0,  "Y +90°"),
    ("J_Bip_L_Middle1",   0.0,  0.0, 90.0,  "Z +90°"),
    ("J_Bip_L_Ring1",   -90.0,  0.0,  0.0,  "X -90°"),
    ("J_Bip_L_Little1",   0.0,  0.0,-90.0,  "Z -90°"),
]


def main():
    print("\n" + "=" * 60)
    print("FINGER AXIS DIAGNOSTIC v2")
    print("=" * 60)

    armature = bpy.data.objects.get(TEST_AVATAR)
    if not armature:
        print(f"❌ {TEST_AVATAR} not found")
        return
    print(f"\n✅ Found {TEST_AVATAR} armature")

    # CRITICAL: Clear v5 keyframes that override static rotation
    if armature.animation_data:
        armature.animation_data_clear()
        print("✅ Cleared animation_data (v5 finger keyframes removed)")
        print("⚠️  Re-run apply_body_animation.py after this test")

    bpy.context.view_layer.objects.active = armature
    try:
        bpy.ops.object.mode_set(mode="POSE")
    except RuntimeError:
        pass

    print(f"\n🦴 Applying test rotations to {TEST_AVATAR}'s LEFT HAND:\n")

    success_count = 0
    for bone_name, x, y, z, label in TEST_BONES:
        bone = armature.pose.bones.get(bone_name)
        if not bone:
            print(f"  ❌ {bone_name}: NOT FOUND")
            continue
        bone.rotation_mode = "XYZ"
        bone.rotation_euler = (
            math.radians(x), math.radians(y), math.radians(z)
        )
        actual = bone.rotation_euler
        actual_deg = (
            math.degrees(actual[0]),
            math.degrees(actual[1]),
            math.degrees(actual[2]),
        )
        print(f"  ✅ {bone_name}: {label}")
        print(f"     Target:  ({x:+6.1f}°, {y:+6.1f}°, {z:+6.1f}°)")
        print(f"     Actual:  ({actual_deg[0]:+6.1f}°, "
              f"{actual_deg[1]:+6.1f}°, {actual_deg[2]:+6.1f}°)")
        success_count += 1

    try:
        bpy.ops.object.mode_set(mode="OBJECT")
    except RuntimeError:
        pass

    # Force viewport refresh
    bpy.context.view_layer.update()
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            area.tag_redraw()

    print(f"\n✅ {success_count}/{len(TEST_BONES)} test rotations applied")
    print("\n" + "=" * 60)
    print("👀 NEXT STEPS:")
    print("=" * 60)
    print("1. Go to FRAME 1 in timeline")
    print("2. Zoom in on CLAUDIO's LEFT HAND")
    print("3. Compare with RIGHT HAND (no rotation = reference)")
    print("4. WHICH finger is clearly curled toward palm?")
    print()
    print("   - Thumb curled    → curl axis = X positive")
    print("   - Index curled    → curl axis = Y positive")
    print("   - Middle curled   → curl axis = Z positive")
    print("   - Ring curled     → curl axis = X negative")
    print("   - Little curled   → curl axis = Z negative")
    print()
    print("If STILL nothing visible at 90°, the issue is deeper")
    print("(weight painting, bone constraints, or mesh detached).")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
