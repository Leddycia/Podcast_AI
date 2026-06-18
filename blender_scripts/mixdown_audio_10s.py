"""
Mixdown audio frames 1-300 to a WAV file (Blender 5.0+ API compatible).
Run AFTER test_render_10s.py if audio mixdown failed.
"""

import bpy
import os
import time


START_FRAME = 1
END_FRAME = 300
OUTPUT_DIR = r"C:\Users\Admin\PycharmProjects\Podcast\test_renders"


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    ts = time.strftime("%H%M%S")
    out_file = os.path.join(OUTPUT_DIR, f"test_audio_{ts}.wav")

    print(f"\n🔊 Mixing down audio frames {START_FRAME}-{END_FRAME}")
    print(f"   Output: {out_file}\n")

    # Save and override scene frame range for the mixdown
    scene = bpy.context.scene
    saved_start = scene.frame_start
    saved_end = scene.frame_end
    scene.frame_start = START_FRAME
    scene.frame_end = END_FRAME

    # Blender 5.0 API: container = file format, format = sample format
    attempts = [
        # Blender 5.0+: container + codec + format (sample)
        dict(filepath=out_file, container='WAV',
             codec='PCM', format='S16'),
        # Older fallback: just container + format (sample)
        dict(filepath=out_file, container='WAV', format='S16'),
        # Even older: format = container name
        dict(filepath=out_file, format='WAV'),
    ]

    success = False
    last_error = None
    for i, params in enumerate(attempts, 1):
        try:
            print(f"   Attempt {i} with params: {params}")
            bpy.ops.sound.mixdown(**params)
            success = True
            print(f"   ✓ Succeeded\n")
            break
        except Exception as e:
            last_error = e
            print(f"   ✗ Failed: {e}\n")

    # Restore frame range
    scene.frame_start = saved_start
    scene.frame_end = saved_end

    if success and os.path.isfile(out_file):
        sz = os.path.getsize(out_file) / 1024
        print(f"✅ WAV saved: {out_file}  ({sz:.1f} KB)")
    else:
        print(f"❌ All attempts failed. Last error: {last_error}")
        print(f"\n💡 Manual fallback in Blender UI:")
        print(f"   1. Set frame range to {START_FRAME}-{END_FRAME}")
        print(f"   2. File > Export > Audio (.wav)")
        print(f"   3. Save to: {out_file}")
        print(f"   4. Container: WAV, Format: S16, Codec: PCM")


if __name__ == "__main__":
    main()
