"""
J5 — Configure final episode render.

Sets resolution, fps, EEVEE quality, output format. Tries FFMPEG MP4 first
(audio included), falls back to JPEG sequence if FFMPEG is missing from
the Blender build (combine later with combine_jpeg_to_mp4.py).

Also mixes down VSE audio to a backup MP3/WAV in case the JPEG fallback
runs — that way you have the audio file ready to merge.

USAGE:
  1. Run this script in Blender's Scripting tab.
  2. Read the output to see if MP4 or JPEG mode was selected.
  3. Press CTRL + F12 to start rendering.
"""

import bpy
from pathlib import Path


# ============================================================
# CONFIG
# ============================================================

EPISODE_DIR = Path(
    r"C:\Users\Admin\PycharmProjects\Podcast\episodes\big-three-worst-arcs"
)
RENDER_DIR = EPISODE_DIR / "render"

RESOLUTION_X = 1920
RESOLUTION_Y = 1080
FPS = 30

EEVEE_SAMPLES = 64


# ============================================================
# RENDER SETUP
# ============================================================

def setup_render_settings():
    scene = bpy.context.scene
    render = scene.render

    render.resolution_x = RESOLUTION_X
    render.resolution_y = RESOLUTION_Y
    render.resolution_percentage = 100
    render.fps = FPS
    print(f"📐 Resolution: {RESOLUTION_X}x{RESOLUTION_Y} @ {FPS}fps")

    engine_items = [it.identifier
                    for it in render.bl_rna.properties["engine"].enum_items]
    if "BLENDER_EEVEE_NEXT" in engine_items:
        render.engine = "BLENDER_EEVEE_NEXT"
        print(f"🎨 Engine: EEVEE Next")
    elif "BLENDER_EEVEE" in engine_items:
        render.engine = "BLENDER_EEVEE"
        print(f"🎨 Engine: EEVEE (classic)")
    else:
        print(f"⚠️  No EEVEE engine found. Available: {engine_items}")

    eevee = scene.eevee
    if hasattr(eevee, "taa_render_samples"):
        eevee.taa_render_samples = EEVEE_SAMPLES
        print(f"🎯 TAA samples: {EEVEE_SAMPLES}")
    if hasattr(eevee, "use_taa_reprojection"):
        eevee.use_taa_reprojection = True
    if hasattr(eevee, "use_bloom"):
        eevee.use_bloom = True

    img_settings = render.image_settings

    # Try FFMPEG. enum_items may list it even when the build can't actually
    # use it, so the only reliable check is to attempt the assignment.
    use_ffmpeg = False
    try:
        img_settings.file_format = "FFMPEG"
        use_ffmpeg = True
    except TypeError:
        use_ffmpeg = False

    if use_ffmpeg:
        render.ffmpeg.format = "MPEG4"
        render.ffmpeg.codec = "H264"
        render.ffmpeg.constant_rate_factor = "MEDIUM"
        render.ffmpeg.audio_codec = "AAC"
        render.ffmpeg.audio_bitrate = 192
        render.filepath = str(RENDER_DIR / "episode")
        print(f"🎬 Output: MP4 (FFMPEG built into Blender)")
    else:
        img_settings.file_format = "JPEG"
        img_settings.quality = 95
        render.filepath = str(RENDER_DIR / "frame_")
        print(f"🎬 Output: JPEG sequence")
        print(f"   ⚠️  Blender build has no FFMPEG")
        print(f"   ⚠️  After render finishes, run combine_jpeg_to_mp4.py")

    return use_ffmpeg


def mixdown_audio_backup():
    audio_mp3 = RENDER_DIR / "audio.mp3"
    audio_wav = RENDER_DIR / "audio.wav"

    try:
        bpy.ops.sound.mixdown(
            filepath=str(audio_mp3),
            container="MP3",
            codec="MP3",
            bitrate=192,
        )
        print(f"🔊 Audio backup: {audio_mp3.name} (MP3)")
        return audio_mp3
    except Exception as e:
        print(f"   (MP3 mixdown failed: {e})")

    try:
        bpy.ops.sound.mixdown(
            filepath=str(audio_wav),
            container="WAV",
            codec="PCM",
        )
        print(f"🔊 Audio backup: {audio_wav.name} (WAV)")
        return audio_wav
    except Exception as e:
        print(f"⚠️  Could not mix down audio: {e}")
        return None


# ============================================================
# MAIN
# ============================================================

def main():
    print("\n" + "=" * 60)
    print("J5 RENDER SETUP")
    print("=" * 60)

    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    print(f"📁 Output dir: {RENDER_DIR}\n")

    use_ffmpeg = setup_render_settings()
    mixdown_audio_backup()

    scene = bpy.context.scene
    duration_sec = (scene.frame_end - scene.frame_start + 1) / FPS

    print("\n" + "=" * 60)
    print("🎬 READY TO RENDER")
    print("=" * 60)
    print(f"   Frames:    {scene.frame_start} → {scene.frame_end}")
    print(f"   Duration:  {duration_sec:.1f} seconds ({duration_sec/60:.1f} min)")
    print(f"   Output:    {scene.render.filepath}*")

    print("\n🚀 START RENDER NOW:")
    print("   Press CTRL + F12")
    print("   (or top menu: Render > Render Animation)")

    print("\n💡 BEFORE STARTING:")
    print("   1. Plug in your laptop (don't run on battery)")
    print("   2. Disable Windows sleep:")
    print("      Settings > System > Power > Screen and sleep > Never")
    print("   3. Close browser, Discord, Spotify, etc.")
    print("   4. Have ~10 GB free disk space")

    print("\n⏱️  ESTIMATED RENDER TIME:")
    print("   AMD Ryzen 7 @1.8 GHz, no GPU, 1080p EEVEE → 3-7 sec/frame")
    print(f"   {scene.frame_end} frames × 5s avg = ~{scene.frame_end*5/3600:.1f} hours")

    if not use_ffmpeg:
        print("\n⚠️  JPEG FALLBACK MODE:")
        print("   Output will be ~9100 JPEG files (no video yet).")
        print("   After render finishes, run:")
        print("   python lipsync_pipeline/combine_jpeg_to_mp4.py")

    print("\n🎯 IF SOMETHING GOES WRONG:")
    print("   - Cancel with ESC during render")
    print("   - Lower RESOLUTION to 1280x720 in this script & re-run")
    print("   - Or lower EEVEE_SAMPLES to 32 for 2x speed\n")


if __name__ == "__main__":
    main()
