"""
Build the master audio file for the episode.

Run AFTER ffmpeg is installed and BEFORE Ctrl+F12 (so that
combine_jpeg_to_mp4.py can pick up render/audio.mp3 tomorrow).

Strategy:
  1. First, look for an existing assembled master (audio/segments/master.mp3,
     audio/master.mp3, etc.). If found, copy it to render/audio.mp3.
  2. Otherwise, concatenate per_line/*.mp3 in numerical order using ffmpeg.

USAGE (from project root):
  python lipsync_pipeline/build_master_audio.py
"""

import shutil
import subprocess
import sys
from pathlib import Path


# ============================================================
# CONFIG
# ============================================================

EPISODE_DIR = Path(
    r"C:\Users\Admin\PycharmProjects\Podcast\episodes\big-three-worst-arcs"
)
PER_LINE_DIR = EPISODE_DIR / "audio" / "per_line"
SEGMENTS_DIR = EPISODE_DIR / "audio" / "segments"
AUDIO_ROOT = EPISODE_DIR / "audio"
RENDER_DIR = EPISODE_DIR / "render"
OUTPUT_PATH = RENDER_DIR / "audio.mp3"


# ============================================================
# CHECKS
# ============================================================

def check_ffmpeg():
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True, text=True, check=True,
        )
        return result.stdout.split("\n", 1)[0]
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None


# ============================================================
# SOURCE 1: existing master file
# ============================================================

def find_existing_master():
    """Look for already-assembled audio file in common locations."""
    candidates = [
        SEGMENTS_DIR / "master.mp3",
        SEGMENTS_DIR / "assembled.mp3",
        SEGMENTS_DIR / "full_episode.mp3",
        SEGMENTS_DIR / "episode.mp3",
        AUDIO_ROOT / "master.mp3",
        AUDIO_ROOT / "assembled.mp3",
        AUDIO_ROOT / "full_episode.mp3",
        AUDIO_ROOT / "episode.mp3",
    ]
    for p in candidates:
        if p.exists():
            return p
    # Also: if segments/ has only ONE mp3, use it
    if SEGMENTS_DIR.exists():
        segs = list(SEGMENTS_DIR.glob("*.mp3"))
        if len(segs) == 1:
            return segs[0]
    return None


# ============================================================
# SOURCE 2: per_line concat
# ============================================================

def find_per_line_files():
    """Find all numbered per-line MP3s, sorted by leading number."""
    if not PER_LINE_DIR.exists():
        return []
    files_with_order = []
    for f in PER_LINE_DIR.glob("*.mp3"):
        # Extract leading numeric prefix: "00_CLAUDIO_xxx.mp3" → 0
        stem = f.stem
        prefix = stem.split("_", 1)[0]
        if prefix.isdigit():
            files_with_order.append((int(prefix), f))
        else:
            # No number prefix — sort to end alphabetically
            files_with_order.append((999999, f))
    files_with_order.sort(key=lambda x: (x[0], x[1].name))
    return [f for _, f in files_with_order]


def concat_with_ffmpeg(files, output):
    """Concatenate MP3 files using ffmpeg's concat demuxer."""
    # Build the filelist; ffmpeg concat needs forward slashes on Windows
    filelist = RENDER_DIR / "_concat_list.txt"
    lines = []
    for f in files:
        normalized = str(f).replace("\\", "/")
        lines.append(f"file '{normalized}'")
    filelist.write_text("\n".join(lines), encoding="utf-8")

    cmd = [
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(filelist),
        "-c:a", "libmp3lame",
        "-b:a", "192k",
        str(output),
    ]
    print(f"\n📋 Running ffmpeg concat...")
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        filelist.unlink(missing_ok=True)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ ffmpeg returned code {e.returncode}")
        print(f"   stderr: {e.stderr[-500:] if e.stderr else '(empty)'}")
        return False


# ============================================================
# MAIN
# ============================================================

def main():
    print("\n" + "=" * 60)
    print("BUILD MASTER AUDIO")
    print("=" * 60)

    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    print(f"📁 Render dir: {RENDER_DIR}")
    print(f"🎯 Target:     {OUTPUT_PATH}\n")

    # Source 1: existing master
    existing = find_existing_master()
    if existing:
        print(f"🎵 Found existing master: {existing.relative_to(EPISODE_DIR)}")
        shutil.copy(existing, OUTPUT_PATH)
        size_mb = OUTPUT_PATH.stat().st_size / (1024 * 1024)
        print(f"✅ Copied to {OUTPUT_PATH.name} ({size_mb:.1f} MB)")
        return 0

    print("ℹ️  No existing master found — will rebuild from per_line/")

    # Source 2: per_line concat (requires ffmpeg)
    version = check_ffmpeg()
    if not version:
        print("\n❌ ffmpeg not found on system PATH.")
        print("\n   Install on Windows:")
        print("   winget install Gyan.FFmpeg")
        print("\n   Then close and reopen this terminal so PATH refreshes.")
        return 1
    print(f"✅ {version}\n")

    files = find_per_line_files()
    if not files:
        print(f"❌ No per_line MP3s found in {PER_LINE_DIR}")
        return 1

    print(f"📁 Found {len(files)} per_line MP3 files (in order):")
    for f in files[:5]:
        print(f"     {f.name}")
    if len(files) > 5:
        print(f"     ... and {len(files) - 5} more")
    print()

    if not concat_with_ffmpeg(files, OUTPUT_PATH):
        return 1

    size_mb = OUTPUT_PATH.stat().st_size / (1024 * 1024)
    print(f"\n✅ Master audio ready: {OUTPUT_PATH}")
    print(f"   Size: {size_mb:.1f} MB")
    print(f"\n   Tomorrow morning, combine_jpeg_to_mp4.py will pick this up")
    print(f"   automatically when assembling the final MP4.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
