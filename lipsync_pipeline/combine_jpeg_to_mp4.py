"""
Combine JPEG sequence + audio into final MP4 — ROBUST 2-PASS method.

Pass 1: encode ALL frames to a silent video (no audio interaction).
Pass 2: mux the audio onto the finished video.

This avoids -shortest / duration-estimation bugs that truncate the video
when the MP3 has an irregular bitrate or start offset.

Requires: system FFmpeg on PATH.
USAGE:  python lipsync_pipeline/combine_jpeg_to_mp4.py
"""

import subprocess
import sys
import re
from pathlib import Path


EPISODE_DIR = Path(
    r"C:\Users\Admin\PycharmProjects\Podcast\episodes\big-three-worst-arcs"
)
RENDER_DIR = EPISODE_DIR / "render_frames_720p"
FPS = 30
CRF = 20


def find_audio():
    for c in [RENDER_DIR / "audio.mp3", RENDER_DIR / "audio.wav",
              EPISODE_DIR / "audio" / "master.mp3",
              EPISODE_DIR / "audio" / "full_episode.mp3",
              EPISODE_DIR / "audio" / "assembled.mp3"]:
        if c.exists():
            return c
    return None


def check_ffmpeg():
    try:
        r = subprocess.run(["ffmpeg", "-version"],
                           capture_output=True, text=True, check=True)
        return r.stdout.split("\n", 1)[0]
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None


def detect_frame_pattern():
    samples = sorted(RENDER_DIR.glob("*.jpg"))
    # Exclude any previously generated mp4 or non-frame jpg
    samples = [s for s in samples if re.search(r'\d+\.jpg$', s.name)]
    if not samples:
        return None, 0, 0, 0
    first = samples[0].name
    m = re.search(r'(\d+)\.jpg$', first)
    digits = len(m.group(1)) if m else 4
    prefix = "frame_" if first.startswith("frame_") else ""
    pattern = f"{prefix}%0{digits}d.jpg"
    # Get actual numeric range
    nums = sorted(int(re.search(r'(\d+)\.jpg$', s.name).group(1))
                  for s in samples)
    return pattern, len(samples), nums[0], nums[-1]


def main():
    print("\n" + "=" * 60)
    print("COMBINE JPEG → MP4  (robust 2-pass)")
    print("=" * 60)

    if not RENDER_DIR.exists():
        print(f"❌ Render dir not found: {RENDER_DIR}")
        return 1

    version = check_ffmpeg()
    if version is None:
        print("❌ ffmpeg not found on PATH. Install: winget install Gyan.FFmpeg")
        return 1
    print(f"✅ {version}")

    pattern, n_frames, first_num, last_num = detect_frame_pattern()
    if not pattern:
        print(f"❌ No JPEG frames in {RENDER_DIR}")
        return 1
    print(f"🖼️  Frames: {n_frames}  pattern={pattern}  "
          f"range={first_num}–{last_num}")
    expected = last_num - first_num + 1
    if n_frames != expected:
        print(f"⚠️  Gap detected: {expected - n_frames} frames missing "
              f"in range {first_num}–{last_num}")
        print(f"    (the concat demuxer below will still include all present "
              f"frames in order)")

    audio = find_audio()
    print(f"🔊 Audio: {audio.name if audio else 'NONE (silent)'}")

    silent_video = RENDER_DIR / "_video_only.mp4"
    final_output = RENDER_DIR / "episode.mp4"

    # ---- PASS 1: frames → silent video ----
    # Build a concat list file to guarantee every frame is read in order,
    # independent of numbering gaps.
    print(f"\n🎬 PASS 1: encoding {n_frames} frames → silent video...")
    list_file = RENDER_DIR / "_frames_list.txt"
    frame_paths = sorted(
        [p for p in RENDER_DIR.glob("*.jpg")
         if re.search(r'\d+\.jpg$', p.name)],
        key=lambda p: int(re.search(r'(\d+)\.jpg$', p.name).group(1))
    )
    with open(list_file, "w", encoding="utf-8") as f:
        for p in frame_paths:
            f.write(f"file '{p.as_posix()}'\n")
            f.write(f"duration {1/FPS}\n")
        # repeat last frame (concat demuxer quirk)
        if frame_paths:
            f.write(f"file '{frame_paths[-1].as_posix()}'\n")

    cmd1 = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(list_file),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", str(CRF),
        "-preset", "medium",
        "-r", str(FPS),
        "-vsync", "cfr",
        str(silent_video),
    ]
    print(f"   {' '.join(cmd1)}\n")
    try:
        subprocess.run(cmd1, check=True)
    except subprocess.CalledProcessError as e:
        print(f"❌ Pass 1 failed: {e.returncode}")
        return 1

    if not audio:
        # No audio: silent video IS the result
        silent_video.replace(final_output)
        size_mb = final_output.stat().st_size / (1024 * 1024)
        print(f"\n✅ Done (silent)! {final_output}  ({size_mb:.1f} MB)")
        return 0

    # ---- PASS 2: mux audio onto finished video ----
    print(f"\n🔊 PASS 2: muxing audio...")
    cmd2 = [
        "ffmpeg", "-y",
        "-i", str(silent_video),
        "-i", str(audio),
        "-c:v", "copy",            # don't re-encode video
        "-c:a", "aac", "-b:a", "192k",
        "-map", "0:v:0", "-map", "1:a:0",
        str(final_output),
    ]
    print(f"   {' '.join(cmd2)}\n")
    try:
        subprocess.run(cmd2, check=True)
    except subprocess.CalledProcessError as e:
        print(f"❌ Pass 2 failed: {e.returncode}")
        return 1

    # cleanup intermediate
    try:
        silent_video.unlink()
        list_file.unlink()
    except OSError:
        pass

    size_mb = final_output.stat().st_size / (1024 * 1024)
    print(f"\n✅ Done!  {final_output}")
    print(f"   Size: {size_mb:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
