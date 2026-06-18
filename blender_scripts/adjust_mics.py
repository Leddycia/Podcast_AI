"""
Adjust mic Z position (positive = raise, negative = lower).

Run after lower_mics.py if mics ended up too low/high.
"""

import bpy

# Positive: raise mics back up. Negative: lower further.
MIC_Z_ADJUST = +0.10

MIC_PATTERNS = ['mic', 'microphone']
EXCLUDE_PATTERNS = ['mickey', 'comic', 'chemic']


def is_mic(name):
    nlow = name.lower()
    if any(p in nlow for p in EXCLUDE_PATTERNS):
        return False
    return any(p in nlow for p in MIC_PATTERNS)


def main():
    direction = "↑" if MIC_Z_ADJUST > 0 else "↓"
    print(f"\n🎤 Adjusting mics by {MIC_Z_ADJUST:+.3f}m {direction}\n")
    n = 0
    for obj in bpy.data.objects:
        if not is_mic(obj.name):
            continue
        if obj.parent and is_mic(obj.parent.name):
            continue
        old_z = obj.location.z
        obj.location.z = old_z + MIC_Z_ADJUST
        print(f"  {direction} {obj.name}: z {old_z:.3f} → {obj.location.z:.3f}")
        n += 1
    print(f"\n✅ Adjusted {n} mic(s)\n")


if __name__ == "__main__":
    main()
