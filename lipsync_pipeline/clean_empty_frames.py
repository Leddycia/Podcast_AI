"""
Delete empty (0-byte) placeholder JPEGs so Blender re-renders them.

When use_placeholder=True, Blender creates 0-byte files when STARTING a frame.
If the render was interrupted, these placeholders remain and would be skipped
on resume (use_overwrite=False sees them as 'done'). Delete them first.
"""

from pathlib import Path
import re


EPISODE_DIR = Path(
    r"C:\Users\Admin\PycharmProjects\Podcast\episodes\big-three-worst-arcs"
)
RENDER_DIR = EPISODE_DIR / "render_frames_720p"
EXPECTED_LAST = 9116


def main():
    print("\n" + "=" * 60)
    print("CLEAN EMPTY PLACEHOLDER FRAMES")
    print("=" * 60)

    if not RENDER_DIR.exists():
        print(f"❌ Not found: {RENDER_DIR}")
        return

    jpgs = [p for p in RENDER_DIR.glob("*.jpg")
            if re.search(r'\d+\.jpg$', p.name)]

    empty = []
    valid = []
    for p in jpgs:
        try:
            if p.stat().st_size == 0:
                empty.append(p)
            else:
                valid.append(p)
        except OSError:
            pass

    valid_nums = sorted(int(re.search(r'(\d+)\.jpg$', p.name).group(1))
                        for p in valid)

    print(f"\n📊 Total .jpg: {len(jpgs)}")
    print(f"   Valid (non-empty): {len(valid)}")
    print(f"   Empty (0-byte):    {len(empty)}")
    if valid_nums:
        print(f"   Valid range: {valid_nums[0]}–{valid_nums[-1]}")
        # find first gap
        first_missing = None
        for n in range(valid_nums[0], EXPECTED_LAST + 1):
            if n not in set(valid_nums):
                first_missing = n
                break
        if first_missing:
            print(f"   First missing/incomplete frame: {first_missing}")
            print(f"   Need to render: {first_missing}–{EXPECTED_LAST} "
                  f"({EXPECTED_LAST - first_missing + 1} frames)")

    if empty:
        print(f"\n🗑️  Deleting {len(empty)} empty placeholders...")
        for p in empty:
            try:
                p.unlink()
            except OSError as e:
                print(f"   ⚠️ couldn't delete {p.name}: {e}")
        print(f"   ✓ Deleted")
    else:
        print(f"\n✅ No empty placeholders found.")

    print(f"\n📋 NEXT STEPS:")
    print(f"   1. In Blender, ensure frame_end = {EXPECTED_LAST}")
    print(f"   2. Ctrl+F12 → Blender renders only the missing frames")
    print(f"   3. After render completes, run combine_jpeg_to_mp4.py again\n")


if __name__ == "__main__":
    main()
