"""
Lower microphone objects so mic head is closer to mouth level.

Default: lower by 0.20m. Adjust LOWER_BY at top.
"""

import bpy

LOWER_BY = 0.20   # Z offset in meters (negative = down)

# Names containing these patterns are considered mics
MIC_PATTERNS = ['mic', 'microphone']

# Names containing these are EXCLUDED (false positives)
EXCLUDE_PATTERNS = ['mickey', 'comic', 'chemic']


def is_mic(name):
    nlow = name.lower()
    if any(p in nlow for p in EXCLUDE_PATTERNS):
        return False
    return any(p in nlow for p in MIC_PATTERNS)


def main():
    print(f"\n🎤 Lowering mics by {LOWER_BY}m\n")
    lowered = 0
    for obj in bpy.data.objects:
        if not is_mic(obj.name):
            continue
        if obj.parent and is_mic(obj.parent.name):
            continue  # don't lower if parent is already being lowered
        old_z = obj.location.z
        obj.location.z = old_z - LOWER_BY
        print(f"  ↓ {obj.name}: z {old_z:.3f} → {obj.location.z:.3f}")
        lowered += 1

    print(f"\n✅ Lowered {lowered} mic object(s)")
    if lowered == 0:
        print("⚠️  No mics found. Common names: Mic_CLAUDIO, Microphone1, Mic.001")
        print("   Adjust MIC_PATTERNS or rename objects.")
    print()


if __name__ == "__main__":
    main()
