"""
Configure all settings for the FINAL render.
- 720p (1280x720) Eevee 64 samples
- JPEG sequence output with placeholders (resumable)
- Frame range 1 → 9116 (full episode)

After running this, run apply_body_animation.py one more time
(to extend body animation to 9116 frames), then Ctrl+F12 to render.
"""

import bpy
import os


EPISODE_DIR = r"C:\Users\Admin\PycharmProjects\Podcast\episodes\big-three-worst-arcs"
OUTPUT_SUBFOLDER = "render_frames_720p"


def safe_set(scene, paths, value):
    for p in (paths if isinstance(paths, (list, tuple)) else [paths]):
        try:
            parts = p.split('.')
            cur = scene
            for part in parts[:-1]:
                cur = getattr(cur, part)
            setattr(cur, parts[-1], value)
            return True
        except (AttributeError, TypeError):
            continue
    return False


def main():
    scene = bpy.context.scene

    # === FRAME RANGE ===
    scene.frame_start = 1
    scene.frame_end = 9116
    fps = scene.render.fps / scene.render.fps_base

    # === RESOLUTION 720p ===
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100

    # === EEVEE 64 SAMPLES ===
    # Try both old (eevee) and new (eevee_next) paths
    set_ok = safe_set(scene, ['eevee.taa_render_samples',
                              'eevee_next.taa_render_samples'], 64)

    # === OUTPUT: JPEG SEQUENCE ===
    output_dir = os.path.join(EPISODE_DIR, OUTPUT_SUBFOLDER)
    os.makedirs(output_dir, exist_ok=True)
    scene.render.filepath = os.path.join(output_dir, "frame_")
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 90

    # === RESUMABLE RENDER ===
    # use_overwrite = False → skip existing frames (resume after interrupt)
    # use_placeholder = True → create empty placeholder file when starting
    #   a frame (so concurrent processes don't collide, and to mark progress)
    scene.render.use_overwrite = False
    scene.render.use_placeholder = True

    # === SUMMARY ===
    n_frames = scene.frame_end - scene.frame_start + 1
    duration = n_frames / fps

    print("\n" + "=" * 70)
    print("🎬 FINAL RENDER SETUP")
    print("=" * 70)
    print(f"\n📅 Frames:      {scene.frame_start} → {scene.frame_end}  "
          f"({n_frames} frames, {duration:.1f}s @ {fps:.0f}fps)")
    print(f"🖼️  Resolution: {scene.render.resolution_x}x"
          f"{scene.render.resolution_y} @ "
          f"{scene.render.resolution_percentage}%")
    print(f"🎨 Engine:     {scene.render.engine}")
    print(f"📐 Samples:    64  (set={set_ok})")
    print(f"💾 Format:     JPEG quality 90")
    print(f"📁 Output:     {scene.render.filepath}####.jpg")
    print(f"\n🔁 Resumable:")
    print(f"   use_overwrite    = {scene.render.use_overwrite}  "
          f"(False = skip existing frames)")
    print(f"   use_placeholder  = {scene.render.use_placeholder}  "
          f"(True = mark frame in progress)")

    # Estimated render time
    est_per_frame_low = 4   # seconds
    est_per_frame_high = 12
    total_low = n_frames * est_per_frame_low / 3600
    total_high = n_frames * est_per_frame_high / 3600
    print(f"\n⏱️  Estimated render time: "
          f"{total_low:.1f}h - {total_high:.1f}h "
          f"(depending on scene complexity)")

    print(f"\n📋 NEXT STEPS:")
    print(f"   1. ▶ Run apply_body_animation.py "
          f"(generates anim for full 9116 frames)")
    print(f"   2. Save .blend file (Ctrl+S) — important if Blender crashes")
    print(f"   3. Disable laptop sleep mode in Windows settings")
    print(f"   4. Ctrl+F12 → starts render")
    print(f"   5. If interrupted: just Ctrl+F12 again, Blender skips done frames")
    print(f"\n💡 To combine JPEGs to MP4 with audio (after render):")
    print(f"   ffmpeg -framerate 30 -i frame_%04d.jpg \\")
    print(f"     -i full_episode.mp3 -c:v libx264 -pix_fmt yuv420p \\")
    print(f"     -c:a aac -shortest final_episode.mp4\n")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
