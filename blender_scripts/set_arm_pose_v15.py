"""
v15 — Try different arm rest pose presets.

CHANGE 'PRESET' below, run, look at frame 1.
"""

import bpy
import math


# === CHANGE THIS ===
PRESET = "TABLE_FORWARD"


PRESETS = {
    # ux=UpperArm X, uz=UpperArm Z (mirrored), lx=LowerArm X
    # X = forward/down rotation, Z = inward rotation, LowerArm X = elbow bend

    # Arms pointing forward and down moderately, elbows folded → hands forward
    "TABLE_FORWARD":  dict(ux=85, uz=15, lx=60),

    # Arms folded at elbow → forearms horizontal
    "TABLE_FOLDED":   dict(ux=75, uz=25, lx=80),

    # Less inward, more elbow bend
    "TABLE_OPEN":     dict(ux=80, uz=10, lx=70),

    # Arms hanging more naturally down
    "ARMS_RELAXED":   dict(ux=90, uz=20, lx=40),

    # Current broken value (for reference)
    "OLD_V13C":       dict(ux=70, uz=80, lx=25),
}


def main():
    if PRESET not in PRESETS:
        print(f"❌ Preset '{PRESET}' unknown. Options: {list(PRESETS)}")
        return

    cfg = PRESETS[PRESET]
    bpy.context.scene.frame_set(1)

    print(f"\n🦴 Preset '{PRESET}': UpperArm X={cfg['ux']} Z=±{cfg['uz']}  "
          f"LowerArm X={cfg['lx']}\n")

    avatars = ['CLAUDIO', 'CHATTY', 'GEMI', 'GRON']

    for armature in bpy.data.objects:
        if armature.type != 'ARMATURE':
            continue
        if not any(a in armature.name for a in avatars):
            continue

        print(f"📌 {armature.name}")
        setups = {
            'J_Bip_L_UpperArm': (cfg['ux'], 0, -cfg['uz']),
            'J_Bip_R_UpperArm': (cfg['ux'], 0, +cfg['uz']),
            'J_Bip_L_LowerArm': (cfg['lx'], 0, 0),
            'J_Bip_R_LowerArm': (cfg['lx'], 0, 0),
        }

        for bone_name, (x, y, z) in setups.items():
            if bone_name not in armature.pose.bones:
                print(f"  ⚠️  {bone_name} not found")
                continue
            bone = armature.pose.bones[bone_name]
            bone.rotation_mode = 'XYZ'
            bone.rotation_euler = (math.radians(x),
                                    math.radians(y),
                                    math.radians(z))
            bone.keyframe_insert('rotation_euler', frame=1)
            print(f"  ✓ {bone_name}: X={x:+5.1f}° Z={z:+5.1f}°")

    print(f"\n✅ Preset '{PRESET}' applied. Check frame 1.\n")
    print(f"💡 Try other presets: {list(PRESETS)}\n")


if __name__ == "__main__":
    main()
