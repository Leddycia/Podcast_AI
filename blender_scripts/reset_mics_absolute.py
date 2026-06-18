"""
Reset microphones to an ABSOLUTE Z position based on detected table top.

Unlike lower_mics.py (cumulative), this script SETS the mic Z to a known
value. Safe to run multiple times — same result each time.
"""

import bpy
import mathutils


# Mic Z = table_top + this offset (in meters)
# 0.0 = mic origin at table top (typical if origin is at the mic stand bottom)
# Negative = mic moves below (origin sinks into table)
# Positive = mic moves above
MIC_Z_OFFSET = 0.0

MIC_PATTERNS = ['mic', 'microphone']
EXCLUDE_PATTERNS = ['mickey', 'comic', 'chemic']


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


def is_mic(name):
    nlow = name.lower()
    if any(p in nlow for p in EXCLUDE_PATTERNS):
        return False
    return any(p in nlow for p in MIC_PATTERNS)


def main():
    table_z, table_name = find_table_top()
    if table_z is None:
        print("❌ No table found")
        return

    target_z = table_z + MIC_Z_OFFSET
    print(f"\n📏 Table '{table_name}' top z = {table_z:.3f}")
    print(f"🎯 Target mic z = {target_z:.3f} (offset {MIC_Z_OFFSET:+.3f})\n")

    n = 0
    for obj in bpy.data.objects:
        if not is_mic(obj.name):
            continue
        if obj.parent and is_mic(obj.parent.name):
            continue
        old_z = obj.location.z
        obj.location.z = target_z
        print(f"  🎤 {obj.name}: z {old_z:.3f} → {target_z:.3f}")
        n += 1

    print(f"\n✅ Reset {n} mic(s) to z={target_z:.3f}")
    print(f"\n💡 If mic position wrong, adjust MIC_Z_OFFSET:")
    print(f"   - Mic head TOO LOW → increase (try +0.05, +0.10)")
    print(f"   - Mic head TOO HIGH → decrease (try -0.05, -0.10)\n")


if __name__ == "__main__":
    main()
