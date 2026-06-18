"""
Test render v2: handles missing FFmpeg in Blender build.
- If FFMPEG enum available → MP4 with embedded audio
- Else fallback → JPEG sequence + separate WAV audio mixdown

Restores all settings after.
"""

import bpy
import os
import time


# === CONFIG ===
START_FRAME = 1
END_FRAME = 300                         # 10s at 30fps
RESOLUTION_PERCENT = 50
EEVEE_SAMPLES = 16
OUTPUT_DIR = r"C:\Users\Admin\PycharmProjects\Podcast\test_renders"


def safe_get(obj, *paths, default=None):
    for p in paths:
        try:
            cur = obj
            for part in p.split('.'):
                cur = getattr(cur, part)
            return cur
        except AttributeError:
            continue
    return default


def safe_set(obj, paths, value):
    for p in (paths if isinstance(paths, (list, tuple)) else [paths]):
        try:
            parts = p.split('.')
            cur = obj
            for part in parts[:-1]:
                cur = getattr(cur, part)
            setattr(cur, parts[-1], value)
            return True
        except (AttributeError, TypeError):
            continue
    return False


def ffmpeg_available(scene):
    """Test if Blender build supports FFmpeg by actually trying to set it."""
    saved = scene.render.image_settings.file_format
    try:
        scene.render.image_settings.file_format = 'FFMPEG'
        scene.render.image_settings.file_format = saved
        return True
    except TypeError:
        return False


def main():
    scene = bpy.context.scene
    has_ffmpeg = ffmpeg_available(scene)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    ts = time.strftime("%H%M%S")

    # ---- Save originals ----
    orig = {
        'frame_start': scene.frame_start,
        'frame_end': scene.frame_end,
        'resolution_percentage': scene.render.resolution_percentage,
        'filepath': scene.render.filepath,
        'file_format': scene.render.image_settings.file_format,
        'quality': getattr(scene.render.image_settings, 'quality', 90),
    }
    orig['eevee_samples'] = safe_get(scene, 'eevee.taa_render_samples',
                                      'eevee_next.taa_render_samples')

    # ---- Configure common ----
    scene.frame_start = START_FRAME
    scene.frame_end = END_FRAME
    scene.render.resolution_percentage = RESOLUTION_PERCENT
    safe_set(scene, ['eevee.taa_render_samples',
                      'eevee_next.taa_render_samples'], EEVEE_SAMPLES)

    print(f"\n🎬 TEST RENDER (Blender "
          f"{'.'.join(str(v) for v in bpy.app.version)})")
    print(f"   FFmpeg in this build: {has_ffmpeg}")
    print(f"   Engine: {scene.render.engine}")
    print(f"   Frames: {START_FRAME}-{END_FRAME}  "
          f"({END_FRAME - START_FRAME + 1} frames)")
    print(f"   Resolution: {RESOLUTION_PERCENT}%")

    if has_ffmpeg:
        # Direct MP4 with audio
        out_file = os.path.join(OUTPUT_DIR,
                                 f"test_{START_FRAME}-{END_FRAME}_{ts}.mp4")
        scene.render.filepath = out_file
        scene.render.image_settings.file_format = 'FFMPEG'
        scene.render.ffmpeg.format = 'MPEG4'
        scene.render.ffmpeg.codec = 'H264'
        scene.render.ffmpeg.audio_codec = 'AAC'
        print(f"   Output: {out_file}")
    else:
        # JPEG sequence + separate audio
        jpeg_dir = os.path.join(OUTPUT_DIR,
                                 f"test_{START_FRAME}-{END_FRAME}_{ts}")
        os.makedirs(jpeg_dir, exist_ok=True)
        scene.render.filepath = os.path.join(jpeg_dir, "frame_")
        scene.render.image_settings.file_format = 'JPEG'
        scene.render.image_settings.quality = 85
        print(f"   Output: {jpeg_dir}\\frame_####.jpg")

    print(f"\n⏳ Rendering...\n")
    t0 = time.time()

    try:
        bpy.ops.render.render(animation=True)
        render_t = time.time() - t0
        n = END_FRAME - START_FRAME + 1
        print(f"\n✅ Render done in {render_t:.1f}s "
              f"({render_t/n:.2f}s/frame)")

        # If JPEG path, mixdown audio separately
        if not has_ffmpeg:
            audio_file = os.path.join(OUTPUT_DIR,
                                       f"test_audio_{ts}.wav")
            print(f"\n🔊 Mixing down audio frames {START_FRAME}-{END_FRAME}...")
            try:
                bpy.ops.sound.mixdown(filepath=audio_file, codec='PCM', format='S16',
                                       container='WAV', format='WAV',
                                       frame_start=START_FRAME,
                                       frame_end=END_FRAME)
                if os.path.isfile(audio_file):
                    sz = os.path.getsize(audio_file) / 1024
                    print(f"   ✓ Audio: {audio_file} ({sz:.1f} KB)")
                else:
                    print(f"   ⚠️ Audio file not found at expected path")
            except Exception as e:
                print(f"   ❌ Mixdown failed: {e}")
                print(f"      You can mixdown manually:")
                print(f"      File > Export > Audio... > WAV")
    except Exception as e:
        print(f"\n❌ Render failed: {e}")
    finally:
        # ---- Restore ----
        scene.frame_start = orig['frame_start']
        scene.frame_end = orig['frame_end']
        scene.render.resolution_percentage = orig['resolution_percentage']
        scene.render.filepath = orig['filepath']
        scene.render.image_settings.file_format = orig['file_format']
        try:
            scene.render.image_settings.quality = orig['quality']
        except Exception:
            pass
        if orig['eevee_samples'] is not None:
            safe_set(scene, ['eevee.taa_render_samples',
                              'eevee_next.taa_render_samples'],
                      orig['eevee_samples'])
        print(f"\n💡 Settings restored.\n")


if __name__ == "__main__":
    main()
