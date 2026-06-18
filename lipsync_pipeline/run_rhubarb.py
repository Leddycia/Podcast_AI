"""
J3 — Step 2/3: Run Rhubarb on each WAV to extract viseme timing.

For each WAV in episodes/<id>/audio/rhubarb_input/, this calls Rhubarb
to detect mouth shapes over time and writes a JSON to audio/visemes/.

Rhubarb output JSON looks like:
{
  "mouthCues": [
    {"start": 0.00, "end": 0.07, "value": "X"},
    {"start": 0.07, "end": 0.15, "value": "B"},
    ...
  ]
}

We also pass --dialogFile (the line's transcript) for higher accuracy:
when Rhubarb knows the words being spoken, it produces tighter viseme
boundaries.

USAGE:
    python run_rhubarb.py
    python run_rhubarb.py <episode_id>
"""

import json
import subprocess
import sys
from pathlib import Path


# ⚠️  CHANGE THIS PATH if Rhubarb is installed elsewhere
RHUBARB_EXE = r"C:\Tools\Rhubarb-Lip-Sync\rhubarb.exe"

EPISODES_DIR = Path("episodes")
RECOGNIZER = "phonetic"   # 'phonetic' = language-agnostic, fast.
                          # Use 'pocketSphinx' if you want English-only accuracy boost.


def find_latest_episode():
    if not EPISODES_DIR.exists():
        return None
    eps = [p for p in EPISODES_DIR.iterdir() if p.is_dir()]
    return max(eps, key=lambda p: p.stat().st_mtime) if eps else None


def load_transcript_texts(ep_dir):
    """Return dict {line_index: text} from transcript.json, or {} if missing."""
    tpath = ep_dir / "transcript.json"
    if not tpath.exists():
        return {}
    try:
        data = json.loads(tpath.read_text(encoding="utf-8"))
        lines = data.get("lines", [])
        return {i: ln.get("text", "") for i, ln in enumerate(lines)}
    except Exception as e:
        print(f"⚠️  Could not load transcript.json: {e}")
        return {}


def parse_line_index_from_filename(stem):
    """Filenames look like '012_CLAUDIO' or '015_GRON_INT'. Return 12 or None."""
    parts = stem.split("_", 1)
    if not parts:
        return None
    try:
        return int(parts[0])
    except ValueError:
        return None


def run_rhubarb_on_file(wav_path, out_json, dialog_text=None, timeout=120):
    """Call Rhubarb subprocess. Returns (ok, error_message)."""
    cmd = [
        RHUBARB_EXE,
        "-f", "json",
        "-r", RECOGNIZER,
        "-o", str(out_json),
        str(wav_path),
    ]

    tmp_dialog = None
    if dialog_text and dialog_text.strip():
        tmp_dialog = out_json.parent / f"_dialog_{wav_path.stem}.txt"
        tmp_dialog.write_text(dialog_text, encoding="utf-8")
        cmd.extend(["--dialogFile", str(tmp_dialog)])

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout
        )
        if result.returncode == 0:
            return True, None
        else:
            err = (result.stderr or "").strip().splitlines()
            return False, (err[-1] if err else "unknown error")
    except subprocess.TimeoutExpired:
        return False, f"timeout after {timeout}s"
    except FileNotFoundError:
        return False, f"Rhubarb executable not found: {RHUBARB_EXE}"
    finally:
        if tmp_dialog and tmp_dialog.exists():
            tmp_dialog.unlink()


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
    print(f"🐰 Rhubarb: {RHUBARB_EXE}")

    in_dir = ep_dir / "audio" / "rhubarb_input"
    out_dir = ep_dir / "audio" / "visemes"

    if not in_dir.exists():
        print(f"❌ Missing input directory: {in_dir}")
        print("   Run prepare_audio_for_rhubarb.py first.")
        return 1

    out_dir.mkdir(parents=True, exist_ok=True)

    wavs = sorted(in_dir.glob("*.wav"))
    if not wavs:
        print(f"❌ No WAV files in {in_dir}")
        return 1

    texts = load_transcript_texts(ep_dir)
    print(f"📝 Loaded transcript ({len(texts)} lines) for dialog-aware visemes.\n")

    ok = 0
    failed = 0
    skipped = 0

    for wav in wavs:
        out_json = out_dir / (wav.stem + ".json")
        if out_json.exists():
            skipped += 1
            continue

        line_idx = parse_line_index_from_filename(wav.stem)
        dialog = texts.get(line_idx, "") if line_idx is not None else ""

        print(f"  🎙️  {wav.name}...", end=" ", flush=True)
        success, err = run_rhubarb_on_file(wav, out_json, dialog_text=dialog)

        if success:
            print("✅")
            ok += 1
        else:
            print(f"❌ {err}")
            failed += 1
            if "not found" in (err or "").lower():
                print(f"\n🛑 Edit RHUBARB_EXE at the top of this script and retry.")
                return 1

    print(f"\n=== Done. OK: {ok}, Failed: {failed}, Skipped: {skipped}")
    print(f"Visemes saved to: {out_dir.resolve()}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    ep = sys.argv[1] if len(sys.argv) > 1 else None
    sys.exit(main(ep))
