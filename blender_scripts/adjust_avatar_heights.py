"""
Adjust each avatar's vertical position (Z) so their hands land on the table.

GEMI is the reference (hands already on table). The others need to be lowered.

ITERATION GUIDE:
  Run the script. Look at the avatars at frame 1.
  - Hands still too high   → increase the negative value (e.g. -0.10 → -0.15)
  - Hands now too low      → decrease the negative value (e.g. -0.10 → -0.05)
  - Hands now on table     → ✅ that value is correct
  Tune each avatar separately, re-run after each change.
"""

import bpy


# ============================================================
# TUNE THESE — Z offset in METERS (negative = lower)
# ============================================================

# Starting estimates. GEMI is the reference (works at Z=0).
# Adjust the others based on visual feedback.

AVATAR_Z_OFFSETS = {
    "CLAUDIO":  -0.10,   # lower by 10cm
    "CHATTY":   -0.08,   # lower by 8cm
    "GEMI":      0.00,   # reference - keep current
    "GRON":     -0.10,   # lower by 10cm
}


# ============================================================
# IMPLEMENTATION
# ============================================================

def main():
    print("\n" + "=" * 60)
    print("ADJUST AVATAR HEIGHTS")
    print("=" * 60)

    for name, dz in AVATAR_Z_OFFSETS.items():
        obj = bpy.data.objects.get(name)
        if not obj:
            print(f"⚠️  {name}: not found")
            continue
        # Set ABSOLUTE Z position (re-runnable: re-running with same values
        # produces same result, not accumulating)
        obj.location.z = dz
        print(f"🧍 {name}: Z = {dz:+.3f}m  ({dz*100:+.0f}cm)")

    print("\n✅ Done.")
    print("\n🎬 NEXT STEPS:")
    print("   1. Frame 1, vue caméra (Numpad 0)")
    print("   2. Verify hands are exactly on the table for each avatar")
    print("   3. If wrong, tune AVATAR_Z_OFFSETS at top of script")
    print("   4. Once all hands on table → render!\n")


if __name__ == "__main__":
    main()
