"""
Restore the 3-piece mic Z positions (Base + Stand + Head).
Idempotent — safe to re-run.
"""

import bpy
import mathutils


def find_table_top():
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        if 'table' in obj.name.lower():
            corners = [obj.matrix_world @ mathutils.Vector(c)
                       for c in obj.bound_box]
            return max(c.z for c in corners)
    return 1.100


# === ADJUST THESE IF MICS LOOK WRONG ===
STAND_BOTTOM_OFFSET = 0.00    # stand origin: 0 = on table
HEAD_OFFSET = 0.15            # head Z = table + this (15cm above table)


def main():
    table_z = find_table_top()
    base_z = table_z
    stand_z = table_z + STAND_BOTTOM_OFFSET
    head_z = table_z + HEAD_OFFSET

    print(f"\n📏 Table top z = {table_z:.3f}")
    print(f"   Base    → z = {base_z:.3f}")
    print(f"   Stand   → z = {stand_z:.3f}")
    print(f"   Head    → z = {head_z:.3f}\n")

    targets = [
        ('micbase', base_z),
        ('micstand', stand_z),
        ('michead', head_z),
    ]

    n = 0
    for obj in bpy.data.objects:
        nlow = obj.name.lower()
        for key, z in targets:
            if key in nlow:
                old = obj.location.z
                obj.location.z = z
                print(f"  🎤 {obj.name:35} z {old:6.3f} → {z:6.3f}")
                n += 1
                break

    print(f"\n✅ Repositioned {n} mic part(s)")
    print(f"\n💡 Tête trop haute/basse → ajuste HEAD_OFFSET en haut (0.10, 0.20)\n")


if __name__ == "__main__":
    main()
