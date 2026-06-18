"""
Fix lipsync timing by re-aligning transcript lines with their CORRECT
positions in the SRT (using speaker-prefix grouping).

ROOT CAUSE: apply_lipsync.py mapped transcript[i] → srt[i] (1:1 line index).
But long lines get split into multiple SRT entries → mapping breaks →
all lines shifted earlier than reality.

FIX: group consecutive SRT entries by speaker prefix (e.g. "VOX:", "CHATTY:")
→ get N speaker segments matching N transcript lines. Use each segment's
true start time.

USAGE:
  - DRY_RUN = True (default): prints proposed alignment, modifies nothing.
  - DRY_RUN = False: clears existing shape-key animation and re-applies
    visemes with corrected timings.
"""

import bpy
import json
import re
from pathlib import Path


# === CONFIG ===
EPISODE_DIR = r"C:\Users\Admin\PycharmProjects\Podcast\episodes"
EPISODE_ID = None
FPS = 30
DRY_RUN = True   # set False to actually apply the fix

SPEAKER_TO_MESH = {
    "CLAUDIO": "Face",
    "CHATTY":  "Face.001",
    "GEMI":    "Face.002",
    "GRON":    "Face.003",
    "VOX":     None,
}

VISEME_MAP = {
    "X": ("Fcl_MTH_Close", 0.10),
    "A": ("Fcl_MTH_Close", 0.25),
    "B": ("Fcl_MTH_I",     0.50),
    "C": ("Fcl_MTH_E",     0.65),
    "D": ("Fcl_MTH_A",     0.95),
    "E": ("Fcl_MTH_O",     0.75),
    "F": ("Fcl_MTH_U",     0.65),
    "G": ("Fcl_MTH_U",     0.40),
    "H": ("Fcl_MTH_E",     0.45),
}

ALL_MOUTH_KEYS = {
    "Fcl_MTH_A", "Fcl_MTH_I", "Fcl_MTH_U",
    "Fcl_MTH_E", "Fcl_MTH_O", "Fcl_MTH_Close",
}


# ==================== HELPERS ====================

def find_episode_dir():
    root = Path(EPISODE_DIR)
    if not root.exists():
        return None
    if EPISODE_ID:
        p = root / EPISODE_ID
        return p if p.exists() else None
    eps = [p for p in root.iterdir() if p.is_dir()]
    return max(eps, key=lambda p: p.stat().st_mtime) if eps else None


def parse_srt(srt_path):
    """Return list of (start_sec, end_sec, text)."""
    content = srt_path.read_text(encoding="utf-8")
    out = []
    pat = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*"
                     r"(\d+):(\d+):(\d+)[,.](\d+)")
    for block in re.split(r"\n\s*\n", content.strip()):
        lines_ = [ln for ln in block.strip().split("\n") if ln.strip()]
        timing_line, text_lines = None, []
        for ln in lines_:
            if pat.search(ln):
                timing_line = ln
            elif timing_line is not None:
                text_lines.append(ln)
        if not timing_line:
            continue
        m = pat.search(timing_line)
        h1, m1, s1, ms1, h2, m2, s2, ms2 = (int(x) for x in m.groups())
        start = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000.0
        end = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000.0
        out.append((start, end, "\n".join(text_lines)))
    return out


def group_srt_by_speaker(srt_entries):
    """Group consecutive SRT entries by their leading SPEAKER: prefix.
    Returns list of [speaker, start_sec, end_sec, srt_entry_count]."""
    speaker_re = re.compile(r'^([A-Z][A-Z0-9_]*)\s*:\s*')
    segments = []
    current = None
    for s_start, s_end, s_text in srt_entries:
        first_line = s_text.split("\n")[0]
        m = speaker_re.match(first_line)
        if m:
            new_sp = m.group(1)
            if current is not None:
                segments.append(current)
            current = [new_sp, s_start, s_end, 1]
        else:
            if current is not None:
                current[2] = s_end
                current[3] += 1
    if current is not None:
        segments.append(current)
    return segments


def time_to_frame(sec):
    return int(round(sec * FPS))


def get_shape_key(mesh_obj, name):
    sk = mesh_obj.data.shape_keys
    return sk.key_blocks.get(name) if sk else None


def set_keyframe(mesh_obj, key_name, value, frame):
    kb = get_shape_key(mesh_obj, key_name)
    if not kb:
        return False
    kb.value = value
    kb.keyframe_insert("value", frame=frame)
    return True


def clear_existing_animation(mesh_obj):
    sk = mesh_obj.data.shape_keys
    if sk and sk.animation_data:
        sk.animation_data_clear()


def apply_visemes_for_line(mesh_obj, viseme_data, offset_sec):
    cues = viseme_data.get("mouthCues", [])
    if not cues:
        return 0
    n = 0
    prev_key = None
    for cue in cues:
        v = cue.get("value", "X")
        cs = cue.get("start", 0.0) + offset_sec
        ce = cue.get("end", cs + 0.05) + offset_sec
        mp = VISEME_MAP.get(v)
        if not mp:
            continue
        key_name, intensity = mp
        f_s = time_to_frame(cs)
        f_e = time_to_frame(ce)
        if f_e <= f_s:
            f_e = f_s + 1
        if prev_key and prev_key != key_name:
            if set_keyframe(mesh_obj, prev_key, 0.0, f_s):
                n += 1
        if set_keyframe(mesh_obj, key_name, intensity, f_s):
            n += 1
        if set_keyframe(mesh_obj, key_name, 0.0, f_e):
            n += 1
        prev_key = key_name
    return n


# ==================== MAIN ====================

def main():
    print("\n" + "=" * 70)
    print(f"LIPSYNC TIMING FIX  (DRY_RUN={DRY_RUN})")
    print("=" * 70 + "\n")

    ep_dir = find_episode_dir()
    if ep_dir is None:
        print("❌ Episode dir not found")
        return

    transcript_path = ep_dir / "transcript.json"
    srt_path = ep_dir / "subtitles.srt"
    visemes_dir = ep_dir / "audio" / "visemes"

    if not transcript_path.exists() or not srt_path.exists():
        print(f"❌ Missing transcript.json or subtitles.srt in {ep_dir}")
        return
    if not visemes_dir.exists():
        print(f"❌ Missing visemes dir: {visemes_dir}")
        return

    transcript = json.loads(transcript_path.read_text(encoding="utf-8"))
    lines = (transcript.get("lines") or transcript.get("exchanges") or
             transcript.get("items") or transcript.get("dialog") or
             transcript.get("dialogue") or [])

    srt = parse_srt(srt_path)
    srt_segments = group_srt_by_speaker(srt)

    print(f"📜 transcript.json: {len(lines)} lines")
    print(f"📜 subtitles.srt:   {len(srt)} entries → "
          f"{len(srt_segments)} speaker segments\n")

    # Show comparison
    n = min(len(lines), len(srt_segments))
    print(f"🔗 Alignment (showing first {min(n, 25)}):\n")
    print(f"   {'IDX':4} {'TRANSCRIPT':12} {'SRT GROUPED':12} "
          f"{'OLD start':>10} {'NEW start':>10} {'DELTA':>8}")

    matches = 0
    deltas = []
    for i in range(min(n, 25)):
        line = lines[i]
        t_speaker = (line.get("speaker") or line.get("character") or
                     line.get("role") or "").upper()
        s_speaker, s_start, s_end, s_cnt = srt_segments[i]
        old_start = srt[i][0] if i < len(srt) else -1
        new_start = s_start
        delta = new_start - old_start
        ok = "✓" if t_speaker == s_speaker else "✗"
        if t_speaker == s_speaker:
            matches += 1
        deltas.append(delta)
        print(f"   [{i:2}] {ok} {t_speaker:10} {s_speaker:10} "
              f"{old_start:8.2f}s {new_start:8.2f}s "
              f"{delta:+7.2f}s")

    if n > 25:
        print(f"   ... and {n - 25} more")

    print(f"\n   Matches: {matches}/{min(n, 25)} | "
          f"Avg shift: {sum(deltas)/len(deltas):+.2f}s")

    if matches < min(n, 25) * 0.5:
        print(f"\n⚠️  Many speaker mismatches between transcript and SRT.")
        print(f"   Cannot trust positional mapping. Aborting.")
        return

    # ===== DRY RUN: stop here =====
    if DRY_RUN:
        print("\n🛑 DRY_RUN=True → no changes made.")
        print("   Verify alignment above, then set DRY_RUN=False and re-run.\n")
        return

    # ===== APPLY: re-apply lipsync with corrected timings =====
    print("\n🎙️  Re-applying lipsync with corrected start times...")

    face_meshes = {}
    for speaker, mesh_name in SPEAKER_TO_MESH.items():
        if mesh_name is None:
            continue
        mesh = bpy.data.objects.get(mesh_name)
        if mesh:
            face_meshes[speaker] = mesh
            clear_existing_animation(mesh)
            print(f"   cleared {mesh_name}")
        else:
            print(f"   ⚠️ mesh '{mesh_name}' not found")

    # Initialize all mouths closed at frame 1
    for mesh in face_meshes.values():
        for key_name in ALL_MOUTH_KEYS:
            set_keyframe(mesh, key_name, 0.0, 1)

    total = 0
    no_viseme = 0
    for i in range(n):
        line = lines[i]
        t_speaker = (line.get("speaker") or line.get("character") or
                     line.get("role") or "").upper()
        if t_speaker == "VOX" or t_speaker not in face_meshes:
            continue
        candidates = list(visemes_dir.glob(f"{i:03d}_{t_speaker}*.json"))
        if not candidates:
            no_viseme += 1
            continue
        viseme_data = json.loads(candidates[0].read_text(encoding="utf-8"))
        # CORRECTED START TIME
        correct_start = srt_segments[i][1]
        n_added = apply_visemes_for_line(face_meshes[t_speaker],
                                           viseme_data, correct_start)
        total += n_added

    print(f"\n✅ Done. {total} keyframes applied. "
          f"{no_viseme} lines without viseme files.\n")


if __name__ == "__main__":
    main()
