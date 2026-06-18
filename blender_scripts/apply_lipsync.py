"""
J3 — Step 3/3: Apply Rhubarb visemes as Blender keyframes.

This script runs INSIDE Blender (Scripting workspace > Text > Run Script).
It reads:
  - transcript.json  (who speaks when)
  - subtitles.srt    (line start times in the full episode timeline)
  - audio/visemes/*.json  (mouth cues per line, relative to that line)

…and writes shape-key keyframes on each avatar's face mesh so the mouths
animate in sync with the audio when played back in Blender.

It also loads full_episode.mp3 into the VSE so you can hear + see the sync
by pressing SPACEBAR in the timeline.

USAGE:
  1. Make sure setup_scene.py and cleanup_colliders.py have been run.
  2. Edit EPISODE_DIR below if your project lives elsewhere.
  3. Run this script.
"""

import json
import re
from pathlib import Path

import bpy


# ====================================================================
# CONFIG — edit these for your machine
# ====================================================================

# Root of your project's episodes directory
EPISODE_DIR = r"C:\Users\Admin\PycharmProjects\Podcast\episodes"

# If set to a string, use that episode subfolder name; if None, use most recent
EPISODE_ID = None

# Frame rate of the scene (must match setup_scene.py and the final render)
FPS = 30

# Speaker -> face mesh name (from your discovery output)
SPEAKER_TO_MESH = {
    "CLAUDIO": "Face",
    "CHATTY":  "Face.001",
    "GEMI":    "Face.002",
    "GRON":    "Face.003",
    # VOX is the narrator with no avatar — skipped
    "VOX":     None,
}

# Rhubarb viseme -> (VRoid shape key name, intensity 0..1)
# Tweak intensities later if mouths look too open / too closed.
VISEME_MAP = {
    "X": ("Fcl_MTH_Close", 0.10),   # silence -> almost closed
    "A": ("Fcl_MTH_Close", 0.25),   # P, B, M -> lips together
    "B": ("Fcl_MTH_I",     0.50),   # K, S, T -> teeth together
    "C": ("Fcl_MTH_E",     0.65),   # E (bed)
    "D": ("Fcl_MTH_A",     0.95),   # A (cat) -> mouth wide open
    "E": ("Fcl_MTH_O",     0.75),   # O (off)
    "F": ("Fcl_MTH_U",     0.65),   # U (you)
    "G": ("Fcl_MTH_U",     0.40),   # F, V
    "H": ("Fcl_MTH_E",     0.45),   # L
}

# All mouth shape keys we touch (so we can zero them out cleanly)
ALL_MOUTH_KEYS = {
    "Fcl_MTH_A", "Fcl_MTH_I", "Fcl_MTH_U", "Fcl_MTH_E", "Fcl_MTH_O",
    "Fcl_MTH_Close",
}

# Load the full episode audio into the VSE for playback?
LOAD_AUDIO_TO_VSE = True


# ====================================================================
# HELPERS
# ====================================================================

def find_episode_dir():
    root = Path(EPISODE_DIR)
    if not root.exists():
        return None
    if EPISODE_ID:
        p = root / EPISODE_ID
        return p if p.exists() else None
    eps = [p for p in root.iterdir() if p.is_dir()]
    return max(eps, key=lambda p: p.stat().st_mtime) if eps else None


def time_to_frame(t_seconds):
    return int(round(t_seconds * FPS))


def parse_srt(srt_path):
    """Return list of (start_sec, end_sec, text) in order."""
    content = srt_path.read_text(encoding="utf-8")
    entries = []
    pattern = re.compile(
        r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*"
        r"(\d+):(\d+):(\d+)[,.](\d+)"
    )
    blocks = re.split(r"\n\s*\n", content.strip())
    for block in blocks:
        lines = [ln for ln in block.strip().split("\n") if ln.strip()]
        if len(lines) < 2:
            continue
        # Find the timing line
        timing_line = None
        text_lines = []
        for ln in lines:
            if pattern.search(ln):
                timing_line = ln
            elif timing_line is not None:
                text_lines.append(ln)
        if not timing_line:
            continue
        m = pattern.search(timing_line)
        h1, m1, s1, ms1, h2, m2, s2, ms2 = (int(x) for x in m.groups())
        start = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000.0
        end   = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000.0
        entries.append((start, end, "\n".join(text_lines)))
    return entries


def get_shape_key(mesh_obj, name):
    if not mesh_obj.data.shape_keys:
        return None
    return mesh_obj.data.shape_keys.key_blocks.get(name)


def clear_existing_animation(mesh_obj):
    """Remove existing shape-key fcurves so re-runs don't compound."""
    sk = mesh_obj.data.shape_keys
    if not sk:
        return
    if sk.animation_data:
        sk.animation_data_clear()


def set_keyframe(mesh_obj, key_name, value, frame):
    kb = get_shape_key(mesh_obj, key_name)
    if not kb:
        return False
    kb.value = value
    kb.keyframe_insert("value", frame=frame)
    return True


def apply_visemes_for_line(mesh_obj, viseme_data, line_offset_seconds):
    """Write keyframes for one line's viseme cues, offset to global timeline."""
    cues = viseme_data.get("mouthCues", [])
    if not cues:
        return 0

    n_keys = 0
    prev_key_name = None
    for cue in cues:
        v = cue.get("value", "X")
        cs = cue.get("start", 0.0) + line_offset_seconds
        ce = cue.get("end", cs + 0.05) + line_offset_seconds

        mapping = VISEME_MAP.get(v)
        if not mapping:
            continue
        key_name, intensity = mapping

        f_start = time_to_frame(cs)
        f_end = time_to_frame(ce)
        if f_end <= f_start:
            f_end = f_start + 1

        # If the previous key was different, zero it out one frame before this
        # one ramps up, to keep mouths from blending two visemes at once.
        if prev_key_name and prev_key_name != key_name:
            if set_keyframe(mesh_obj, prev_key_name, 0.0, f_start):
                n_keys += 1

        # Ramp the active key up at cue start, down at cue end
        if set_keyframe(mesh_obj, key_name, intensity, f_start):
            n_keys += 1
        if set_keyframe(mesh_obj, key_name, 0.0, f_end):
            n_keys += 1

        prev_key_name = key_name

    return n_keys


def set_linear_interpolation(mesh_obj):
    """Use LINEAR interp for snappier viseme transitions (Bezier over-smooths).

    Compatible with both:
      - Blender <= 4.3 (action.fcurves direct)
      - Blender >= 4.4 (layered actions: action.layers[].strips[].channelbag())
    Falls back silently if neither API works — interpolation polish is
    non-critical, the lip-sync animation still works with default Bezier.
    """
    try:
        sk = mesh_obj.data.shape_keys
        if not sk or not sk.animation_data or not sk.animation_data.action:
            return
        action = sk.animation_data.action

        # --- Old API (Blender 4.3 and earlier) ---
        try:
            old_fcurves = getattr(action, "fcurves", None)
            if old_fcurves is not None:
                # Will raise AttributeError on 4.4+ when accessed; the try catches it
                count = len(old_fcurves)
                for fcurve in old_fcurves:
                    for kp in fcurve.keyframe_points:
                        kp.interpolation = "LINEAR"
                return
        except (AttributeError, TypeError):
            pass  # New API; fall through

        # --- New API (Blender 4.4+ layered actions) ---
        if not hasattr(action, "layers"):
            return

        slots = list(getattr(action, "slots", []))
        for layer in action.layers:
            for strip in getattr(layer, "strips", []):
                # Newer API: strip.channelbag(slot) returns a ChannelBag with .fcurves
                if hasattr(strip, "channelbag") and slots:
                    for slot in slots:
                        try:
                            cb = strip.channelbag(slot)
                            if cb and hasattr(cb, "fcurves"):
                                for fc in cb.fcurves:
                                    for kp in fc.keyframe_points:
                                        kp.interpolation = "LINEAR"
                        except Exception:
                            continue
                # Some alpha builds: strip.channelbags collection
                elif hasattr(strip, "channelbags"):
                    for cb in strip.channelbags:
                        if hasattr(cb, "fcurves"):
                            for fc in cb.fcurves:
                                for kp in fc.keyframe_points:
                                    kp.interpolation = "LINEAR"
    except Exception as e:
        # Non-critical polish step — never let it abort the lip-sync.
        print(f"   ⚠️ Could not set linear interpolation (non-critical): {e}")


def load_episode_audio_to_vse(audio_path):
    """Load the episode audio into the VSE so SPACEBAR plays sound + animation.

    Compatible with:
      - Blender <= 4.3 (sequence_editor.sequences, .sequences_all)
      - Blender >= 4.4 (sequence_editor.strips)
    Never crashes — falls back to a manual-load instruction message.
    """
    try:
        scene = bpy.context.scene
        if not scene.sequence_editor:
            scene.sequence_editor_create()
        se = scene.sequence_editor

        # Pick the right collection: new API 'strips', old API 'sequences'.
        strips_col = getattr(se, "strips", None)
        if strips_col is None:
            strips_col = getattr(se, "sequences", None)
        if strips_col is None:
            print(f"  ⚠️  Could not find strips/sequences collection in VSE")
            print(f"      Manual load: VSE > Add > Sound > {audio_path}")
            return

        # Remove existing sound strips so re-runs don't stack audio
        try:
            existing = list(strips_col)
            for strip in existing:
                if getattr(strip, "type", "") == "SOUND":
                    try:
                        strips_col.remove(strip)
                    except Exception:
                        pass
        except Exception:
            pass  # Non-critical cleanup

        # Add the new sound strip
        try:
            strips_col.new_sound(
                name="podcast_audio",
                filepath=str(audio_path),
                channel=1,
                frame_start=1,
            )
            print(f"  🔊 Loaded audio: {audio_path.name}")
        except Exception as e:
            print(f"  ⚠️ Could not load audio automatically: {e}")
            print(f"      Manual load: VSE > Add > Sound > {audio_path}")

    except Exception as e:
        # Catch-all so audio loading never aborts the script
        print(f"  ⚠️ VSE audio loading skipped (non-critical): {e}")
        print(f"      Manual load: VSE > Add > Sound > {audio_path}")


# ====================================================================
# MAIN
# ====================================================================

def main():
    print("\n" + "=" * 60)
    print("J3 LIP-SYNC — applying visemes")
    print("=" * 60)

    ep_dir = find_episode_dir()
    if not ep_dir:
        print(f"❌ No episode found in {EPISODE_DIR}")
        return
    print(f"📁 Episode: {ep_dir.name}")

    transcript_path = ep_dir / "transcript.json"
    srt_path = ep_dir / "subtitles.srt"
    visemes_dir = ep_dir / "audio" / "visemes"
    full_audio = ep_dir / "audio" / "full_episode.mp3"

    for p, label in [
        (transcript_path, "transcript.json"),
        (srt_path,        "subtitles.srt"),
        (visemes_dir,     "audio/visemes/"),
    ]:
        if not p.exists():
            print(f"❌ Missing: {label}  ({p})")
            return

    # Load timings + transcript
    srt_entries = parse_srt(srt_path)
    print(f"📜 SRT entries: {len(srt_entries)}")

    transcript = json.loads(transcript_path.read_text(encoding="utf-8"))
    # Field-name flexibility: try multiple common keys for the line list
    lines = (transcript.get("lines")
             or transcript.get("exchanges")
             or transcript.get("dialog")
             or transcript.get("dialogue")
             or transcript.get("items")
             or [])
    print(f"📝 Transcript entries: {len(lines)}")
    if not lines:
        print(f"   ⚠️  Could not find lines in transcript.json. Top-level keys: "
              f"{list(transcript.keys())}")
        return

    if len(lines) != len(srt_entries):
        print(f"⚠️  Line count mismatch ({len(lines)} vs {len(srt_entries)}). "
              f"Will proceed with min(len).")
    n = min(len(lines), len(srt_entries))

    # Resolve face meshes
    face_meshes = {}
    print("\n🎭 Resolving face meshes:")
    for speaker, mesh_name in SPEAKER_TO_MESH.items():
        if mesh_name is None:
            continue
        mesh = bpy.data.objects.get(mesh_name)
        if mesh:
            face_meshes[speaker] = mesh
            print(f"   ✓ {speaker:<8} → {mesh_name}")
        else:
            print(f"   ⚠️ {speaker:<8} mesh '{mesh_name}' not found")

    if not face_meshes:
        print("❌ No face meshes found. Did setup_scene.py run successfully?")
        return

    # Clear any existing shape-key animation from prior runs
    print("\n🧹 Clearing existing shape-key animation...")
    for mesh in face_meshes.values():
        clear_existing_animation(mesh)

    # Initialize all mouths fully closed at frame 1
    for mesh in face_meshes.values():
        for key_name in ALL_MOUTH_KEYS:
            set_keyframe(mesh, key_name, 0.0, 1)

    # Process each line
    print("\n🎙️  Processing lines...")
    total_keyframes = 0
    skipped_no_visemes = 0
    skipped_no_speaker = 0

    for i in range(n):
        line = lines[i]
        # Field-name flexibility: try multiple common keys for speaker
        speaker = (line.get("speaker")
                   or line.get("character")
                   or line.get("voice")
                   or "").upper().strip()
        if speaker == "VOX":
            continue
        if speaker not in face_meshes:
            skipped_no_speaker += 1
            continue

        # Find viseme file. Naming: NNN_SPEAKER.json or NNN_SPEAKER_INT.json
        candidates = list(visemes_dir.glob(f"{i:03d}_{speaker}*.json"))
        if not candidates:
            skipped_no_visemes += 1
            continue

        viseme_data = json.loads(candidates[0].read_text(encoding="utf-8"))
        line_start = srt_entries[i][0]
        n_added = apply_visemes_for_line(
            face_meshes[speaker], viseme_data, line_start
        )
        total_keyframes += n_added

        if i % 10 == 0 or i == n - 1:
            print(f"   [{i:03d}] {speaker:<8} @ {line_start:6.2f}s  "
                  f"+{n_added} keyframes")

    # Set interpolation to LINEAR for snappier mouth animation
    for mesh in face_meshes.values():
        set_linear_interpolation(mesh)

    # Update scene end frame to cover the whole episode
    if srt_entries:
        last_end = srt_entries[-1][1]
        bpy.context.scene.frame_end = time_to_frame(last_end) + FPS  # +1s tail
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_current = 1
    bpy.context.scene.render.fps = FPS

    print(f"\n✅ Done.")
    print(f"   Keyframes written: {total_keyframes}")
    print(f"   Lines skipped (no viseme file): {skipped_no_visemes}")
    print(f"   Lines skipped (no avatar): {skipped_no_speaker}")
    print(f"   Scene range: 1 → {bpy.context.scene.frame_end} "
          f"({bpy.context.scene.frame_end / FPS:.1f}s @ {FPS}fps)")

    # Load audio into VSE so playback has sound
    if LOAD_AUDIO_TO_VSE and full_audio.exists():
        print("\n🔊 Loading episode audio into VSE...")
        load_episode_audio_to_vse(full_audio)

    print("\n🎬 Press SPACEBAR in the timeline to preview the lip-sync!")
    print("   (Make sure 'Audio Scrubbing' is on if you don't hear sound.)\n")


if __name__ == "__main__":
    main()
