"""
J4 — Orchestration: camera tracking + zooms + blinks + emotions + spotlight.

Run AFTER apply_lipsync.py. This adds the "show" layer on top of the
already-applied lip-sync animation:

  1. CamTarget follows the active speaker (snap cuts like TV)
  2. Camera lens animates between wide (35mm) and close (65mm)
  3. Each avatar gets natural random eye blinks
  4. Each character gets a subtle personality-specific emotion overlay
     during their lines (GRON angry, GEMI joy, etc.)
  5. A spotlight tracks the active speaker for dramatic emphasis

The script is re-runnable: animations on camera/lights are cleared and
re-applied each run. Blink/emotion keyframes use a seeded random so re-runs
produce identical blinks (no accumulation).

USAGE:
  - Ensure setup_scene.py + apply_lipsync.py have already been run.
  - Open this script in Blender Scripting workspace > Text > Open.
  - Verify EPISODE_DIR matches your project.
  - Run Script (▶).
"""

import json
import random
import re
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector


# ====================================================================
# CONFIG — edit if needed
# ====================================================================

EPISODE_DIR = r"C:\Users\Admin\PycharmProjects\Podcast\episodes"
EPISODE_ID = None   # None = most recent
FPS = 30

# Speaker -> face mesh name (from discovery)
SPEAKER_TO_MESH = {
    "CLAUDIO": "Face",
    "CHATTY":  "Face.001",
    "GEMI":    "Face.002",
    "GRON":    "Face.003",
    "VOX":     None,
}

# Speaker -> armature object name (used for head position)
SPEAKER_TO_ARMATURE = {
    "CLAUDIO": "CLAUDIO",
    "CHATTY":  "CHATTY",
    "GEMI":    "GEMI",
    "GRON":    "GRON",
    "VOX":     None,
}

# Approximate head height above each avatar's feet (VRoid default)
HEAD_HEIGHT_Z = 1.45

# Camera framing (in mm focal length on a 36mm full-frame sensor equiv.)
LENS_WIDE = 35.0     # all 4 avatars visible
LENS_CLOSE = 65.0    # tight on one avatar
ZOOM_TRANSITION_FRAMES = 12   # smooth zoom over ~0.4s
SNAP_CUT_LEAD = 1             # 1 frame snap for target retargeting

# Emotion overlays — (shape_key, intensity) applied during the character's lines
# Subtle on purpose; if too much, lower intensities.
SPEAKER_EMOTION = {
    "CLAUDIO": ("Fcl_BRW_Angry",  0.20),   # subtle thinking/concentration
    "CHATTY":  ("Fcl_ALL_Fun",    0.15),   # mild positive
    "GEMI":    ("Fcl_ALL_Joy",    0.30),   # data-excited
    "GRON":    ("Fcl_ALL_Angry",  0.40),   # savage mode
}
EMOTION_RAMP_FRAMES = 15      # 0.5s ramp in/out

# Blinks
EYE_CLOSE_KEY = "Fcl_EYE_Close"
BLINK_MIN_INTERVAL = 2.0      # seconds
BLINK_MAX_INTERVAL = 5.0
BLINK_DURATION_FRAMES = 3     # 0.1s blink at 30fps (fully closed peak)

# Spotlight
SPOTLIGHT_NAME = "SpeakerSpot"
SPOTLIGHT_ENERGY_WIDE = 300    # softer when wide
SPOTLIGHT_ENERGY_CLOSE = 800   # brighter on close-up
SPOTLIGHT_HEIGHT = 3.0
SPOTLIGHT_FORWARD = 1.5        # in front of avatars
SPOTLIGHT_ANGLE = radians(45)
SPOTLIGHT_BLEND = 0.35

# Output (16:9 YouTube)
OUTPUT_RESOLUTION = (1920, 1080)


# ====================================================================
# UTILITIES — episode loading, time conversion, SRT parsing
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




def regroup_srt_by_speaker(srt_entries):
    """Group consecutive SRT entries by their leading SPEAKER: prefix.
    Returns list of (start_sec, end_sec, text) with one entry per speaker
    turn, matching the transcript line count. Fixes the broken 1:1 mapping
    that caused all lines to be shifted earlier than reality.
    """
    speaker_re = re.compile(r"^([A-Z][A-Z0-9_]*)\s*:\s*")
    segments = []
    current = None
    for s_start, s_end, s_text in srt_entries:
        first_line = s_text.split("\n")[0]
        if speaker_re.match(first_line):
            if current is not None:
                segments.append(tuple(current))
            current = [s_start, s_end, s_text]
        else:
            if current is not None:
                current[1] = s_end
    if current is not None:
        segments.append(tuple(current))
    return segments

def load_transcript_lines(ep_dir):
    tpath = ep_dir / "transcript.json"
    if not tpath.exists():
        return []
    data = json.loads(tpath.read_text(encoding="utf-8"))
    return (data.get("lines") or data.get("exchanges")
            or data.get("dialog") or data.get("items") or [])


def get_speaker(line):
    return ((line.get("speaker") or line.get("character") or line.get("voice")
             or "").upper().strip())


# ====================================================================
# AVATAR POSITION LOOKUPS
# ====================================================================

def get_avatar_head_position(armature_name):
    """Return (x, y, head_z) for the named armature."""
    arm = bpy.data.objects.get(armature_name)
    if not arm:
        return Vector((0, 0, HEAD_HEIGHT_Z))
    return Vector((arm.location.x, arm.location.y, HEAD_HEIGHT_Z))


# ====================================================================
# 1. CAMERA TRACKING + ZOOM
# ====================================================================

def apply_camera_orchestration(lines, srt, n):
    cam = bpy.data.objects.get("PodcastCam")
    target = bpy.data.objects.get("CamTarget")
    if not cam:
        print("⚠️  PodcastCam not found — skipping camera orchestration")
        return 0
    if not target:
        print("⚠️  CamTarget not found — skipping camera orchestration")
        return 0

    # Clear existing animation
    if target.animation_data:
        target.animation_data_clear()
    if cam.data.animation_data:
        cam.data.animation_data_clear()

    n_keys = 0

    # Frame 1: wide shot at center
    target.location = Vector((0, 0, HEAD_HEIGHT_Z))
    target.keyframe_insert("location", frame=1)
    cam.data.lens = LENS_WIDE
    cam.data.keyframe_insert("lens", frame=1)
    n_keys += 2

    prev_lens = LENS_WIDE
    prev_target_pos = Vector((0, 0, HEAD_HEIGHT_Z))

    for i in range(n):
        line = lines[i]
        speaker = get_speaker(line)
        start_t = srt[i][0]
        f_start = max(1, time_to_frame(start_t))

        if speaker == "VOX" or speaker not in SPEAKER_TO_ARMATURE \
                or SPEAKER_TO_ARMATURE[speaker] is None:
            target_pos = Vector((0, 0, HEAD_HEIGHT_Z))
            lens = LENS_WIDE
        else:
            target_pos = get_avatar_head_position(SPEAKER_TO_ARMATURE[speaker])
            lens = LENS_CLOSE

        # Skip identical keyframes (don't churn)
        target_changed = (target_pos - prev_target_pos).length > 0.01
        lens_changed = abs(lens - prev_lens) > 0.5

        if target_changed:
            # Hold previous position until 1 frame before, then snap
            snap_frame = max(1, f_start - SNAP_CUT_LEAD)
            target.location = prev_target_pos
            target.keyframe_insert("location", frame=snap_frame)
            target.location = target_pos
            target.keyframe_insert("location", frame=f_start)
            n_keys += 2
            prev_target_pos = target_pos

        if lens_changed:
            zoom_start = max(1, f_start - ZOOM_TRANSITION_FRAMES)
            cam.data.lens = prev_lens
            cam.data.keyframe_insert("lens", frame=zoom_start)
            cam.data.lens = lens
            cam.data.keyframe_insert("lens", frame=f_start)
            n_keys += 2
            prev_lens = lens

    return n_keys


# ====================================================================
# 2. EYE BLINKS
# ====================================================================

def apply_eye_blinks(face_meshes, end_frame):
    n_keys = 0
    for speaker, mesh in face_meshes.items():
        if not mesh.data.shape_keys:
            continue
        kb = mesh.data.shape_keys.key_blocks.get(EYE_CLOSE_KEY)
        if not kb:
            print(f"   ⚠️ {speaker}: {EYE_CLOSE_KEY} not found")
            continue

        # Seeded random per speaker → reproducible re-runs
        rng = random.Random(hash(speaker) & 0xFFFFFFFF)
        current_t = rng.uniform(0.5, 2.0)
        blinks = 0

        while time_to_frame(current_t) < end_frame - 30:
            f0 = max(1, time_to_frame(current_t))
            # Open before blink
            kb.value = 0.0
            kb.keyframe_insert("value", frame=max(1, f0 - 1))
            # Closed at peak
            kb.value = 1.0
            kb.keyframe_insert("value", frame=f0 + BLINK_DURATION_FRAMES)
            # Open after
            kb.value = 0.0
            kb.keyframe_insert("value", frame=f0 + BLINK_DURATION_FRAMES * 2 + 1)
            n_keys += 3
            blinks += 1

            current_t += rng.uniform(BLINK_MIN_INTERVAL, BLINK_MAX_INTERVAL)

        print(f"   👁️  {speaker:<8} {blinks} blinks")
    return n_keys


# ====================================================================
# 3. EMOTIONS (per-character overlay during their lines)
# ====================================================================

def apply_emotions(lines, srt, n, face_meshes):
    n_keys = 0
    for i in range(n):
        line = lines[i]
        speaker = get_speaker(line)
        if speaker == "VOX" or speaker not in face_meshes:
            continue
        emotion = SPEAKER_EMOTION.get(speaker)
        if not emotion:
            continue
        key_name, intensity = emotion

        mesh = face_meshes[speaker]
        if not mesh.data.shape_keys:
            continue
        kb = mesh.data.shape_keys.key_blocks.get(key_name)
        if not kb:
            continue

        f_start = time_to_frame(srt[i][0])
        f_end = time_to_frame(srt[i][1])

        # Ramp up before line, hold during, ramp down after
        kb.value = 0.0
        kb.keyframe_insert("value", frame=max(1, f_start - EMOTION_RAMP_FRAMES))
        kb.value = intensity
        kb.keyframe_insert("value", frame=f_start)
        kb.value = intensity
        kb.keyframe_insert("value", frame=f_end)
        kb.value = 0.0
        kb.keyframe_insert("value", frame=f_end + EMOTION_RAMP_FRAMES)
        n_keys += 4

    return n_keys


# ====================================================================
# 4. SPOTLIGHT — moving spot that tracks speaker
# ====================================================================

def ensure_spotlight():
    """Create the SpeakerSpot light if it doesn't exist. Track it to CamTarget."""
    spot = bpy.data.objects.get(SPOTLIGHT_NAME)
    target = bpy.data.objects.get("CamTarget")

    if spot is None:
        light_data = bpy.data.lights.new(name=SPOTLIGHT_NAME, type="SPOT")
        spot = bpy.data.objects.new(SPOTLIGHT_NAME, light_data)
        bpy.context.collection.objects.link(spot)
        # Place: above and in front of the avatar row
        spot.location = (0, -SPOTLIGHT_FORWARD, SPOTLIGHT_HEIGHT)

    spot.data.spot_size = SPOTLIGHT_ANGLE
    spot.data.spot_blend = SPOTLIGHT_BLEND
    spot.data.energy = SPOTLIGHT_ENERGY_WIDE
    # Soft shadow (Eevee)
    if hasattr(spot.data, "use_shadow"):
        spot.data.use_shadow = True

    # Track to CamTarget — same target as the camera, so the spot follows speaker
    if target:
        # Remove any existing Track To constraints to avoid duplicates
        for c in list(spot.constraints):
            if c.type in ("TRACK_TO", "DAMPED_TRACK"):
                spot.constraints.remove(c)
        track = spot.constraints.new(type="TRACK_TO")
        track.target = target
        track.track_axis = "TRACK_NEGATIVE_Z"
        track.up_axis = "UP_Y"

    return spot


def apply_spotlight_animation(lines, srt, n):
    spot = ensure_spotlight()
    if spot is None:
        return 0

    if spot.data.animation_data:
        spot.data.animation_data_clear()

    n_keys = 0
    # Frame 1: dim baseline
    spot.data.energy = SPOTLIGHT_ENERGY_WIDE
    spot.data.keyframe_insert("energy", frame=1)
    n_keys += 1

    prev_energy = SPOTLIGHT_ENERGY_WIDE

    for i in range(n):
        line = lines[i]
        speaker = get_speaker(line)
        f_start = time_to_frame(srt[i][0])

        target_e = (SPOTLIGHT_ENERGY_WIDE if speaker == "VOX"
                    else SPOTLIGHT_ENERGY_CLOSE)
        if abs(target_e - prev_energy) > 1:
            ramp_start = max(1, f_start - ZOOM_TRANSITION_FRAMES)
            spot.data.energy = prev_energy
            spot.data.keyframe_insert("energy", frame=ramp_start)
            spot.data.energy = target_e
            spot.data.keyframe_insert("energy", frame=f_start)
            n_keys += 2
            prev_energy = target_e

    return n_keys


# ====================================================================
# OUTPUT SETTINGS — 1920x1080 (16:9 YouTube)
# ====================================================================

def set_output_format():
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = OUTPUT_RESOLUTION
    scene.render.fps = FPS
    print(f"   🎞️  Output: {OUTPUT_RESOLUTION[0]}x{OUTPUT_RESOLUTION[1]} @ {FPS}fps")


# ====================================================================
# MAIN
# ====================================================================

def main():
    print("\n" + "=" * 60)
    print("J4 ORCHESTRATION — camera + blinks + emotions + spotlight")
    print("=" * 60)

    ep_dir = find_episode_dir()
    if not ep_dir:
        print(f"❌ No episode found in {EPISODE_DIR}")
        return
    print(f"📁 Episode: {ep_dir.name}")

    srt_path = ep_dir / "subtitles.srt"
    if not srt_path.exists():
        print(f"❌ Missing: {srt_path}")
        return

    srt = regroup_srt_by_speaker(parse_srt(srt_path))
    lines = load_transcript_lines(ep_dir)
    if not lines:
        print(f"⚠️ No transcript lines loaded")
        return
    n = min(len(lines), len(srt))
    print(f"📝 Processing {n} lines (transcript={len(lines)}, srt={len(srt)})\n")

    # Resolve face meshes
    print("🎭 Face meshes:")
    face_meshes = {}
    for speaker, mesh_name in SPEAKER_TO_MESH.items():
        if mesh_name is None:
            continue
        mesh = bpy.data.objects.get(mesh_name)
        if mesh:
            face_meshes[speaker] = mesh
            print(f"   ✓ {speaker:<8} → {mesh_name}")
        else:
            print(f"   ⚠️ {speaker:<8} mesh '{mesh_name}' not found")
    print()

    # 1. Camera + zoom
    print("🎥 Camera orchestration...")
    cam_keys = apply_camera_orchestration(lines, srt, n)
    print(f"   ✅ {cam_keys} camera keyframes\n")

    # 2. Spotlight (create + animate). Do this BEFORE blinks so the spot
    # is tracked alongside the camera.
    print("💡 Spotlight...")
    spot_keys = apply_spotlight_animation(lines, srt, n)
    print(f"   ✅ {spot_keys} spotlight keyframes\n")

    # 3. Emotions
    print("😠 Emotions...")
    emo_keys = apply_emotions(lines, srt, n, face_meshes)
    print(f"   ✅ {emo_keys} emotion keyframes\n")

    # 4. Eye blinks
    print("👁️  Eye blinks...")
    end_frame = bpy.context.scene.frame_end
    blink_keys = apply_eye_blinks(face_meshes, end_frame)
    print(f"   ✅ {blink_keys} blink keyframes\n")

    # 5. Output format
    print("🎞️  Setting output format...")
    set_output_format()
    print()

    total = cam_keys + spot_keys + emo_keys + blink_keys
    print("=" * 60)
    print(f"✅ J4 complete. {total} new keyframes added.")
    print("=" * 60)
    print("\n🎬 Press SPACEBAR to preview the full animation!")


if __name__ == "__main__":
    main()
