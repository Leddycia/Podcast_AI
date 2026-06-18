"""
J3 — Step 1/3: Convert per-line MP3 files to mono WAV for Rhubarb.

Rhubarb requires mono WAV input. Our TTS outputs stereo MP3.
This script reads every MP3 in episodes/<id>/audio/per_line/
and writes a matching mono WAV in episodes/<id>/audio/rhubarb_input/.

USAGE (from project root):
    python prepare_audio_for_rhubarb.py
    python prepare_audio_for_rhubarb.py <episode_id>

If no episode ID is given, the most recently modified episode is used.
"""

import sys
from pathlib import Path

try:
    from pydub import AudioSegment
except ImportError as e:
    print("❌ pydub is missing. Install with: pip install pydub audioop-lts")
    raise SystemExit(1)


EPISODES_DIR = Path("episodes")


def find_latest_episode():
    if not EPISODES_DIR.exists():
        return None
    candidates = [p for p in EPISODES_DIR.iterdir() if p.is_dir()]
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def main(episode_id=None):
    if episode_id:
        ep_dir = EPISODES_DIR / episode_id
        if not ep_dir.exists():
            print(f"❌ Episode not found: {ep_dir}")
            return 1
    else:
        ep_dir = find_latest_episode()
        if not ep_dir:
            print(f"❌ No episodes found in {EPISODES_DIR.resolve()}")
            return 1

    print(f"📁 Episode: {ep_dir.name}")

    in_dir = ep_dir / "audio" / "per_line"
    out_dir = ep_dir / "audio" / "rhubarb_input"

    if not in_dir.exists():
        print(f"❌ Missing input directory: {in_dir}")
        print("   Have you run generate_audio.py first?")
        return 1

    out_dir.mkdir(parents=True, exist_ok=True)

    mp3s = sorted(in_dir.glob("*.mp3"))
    if not mp3s:
        print(f"❌ No MP3 files found in {in_dir}")
        return 1

    print(f"🎵 Converting {len(mp3s)} MP3 files to mono WAV...")
    converted = 0
    skipped = 0

    for mp3 in mp3s:
        wav = out_dir / (mp3.stem + ".wav")
        if wav.exists():
            skipped += 1
            continue

        try:
            audio = AudioSegment.from_mp3(str(mp3))
            audio = audio.set_channels(1).set_frame_rate(44100)
            audio.export(str(wav), format="wav")
            print(f"  ✅ {mp3.name} → {wav.name}")
            converted += 1
        except Exception as e:
            print(f"  ❌ {mp3.name}: {e}")

    print(f"\n=== Done. Converted: {converted}, Skipped (already done): {skipped}")
    print(f"Output directory: {out_dir.resolve()}")
    return 0


if __name__ == "__main__":
    ep = sys.argv[1] if len(sys.argv) > 1 else None
    sys.exit(main(ep))
