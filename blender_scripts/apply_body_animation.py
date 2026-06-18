"""
J7 v13 — Explicit arm rest pose embedded (no longer relies on prior scripts).

v13 changes:
  - SET EXPLICIT arm rest pose for L/R UpperArm, LowerArm, Hand before
    capture_base. Replaces dependency on bend_elbows.py + copy_arm_pose.py.
  - All v12 features kept (chest reset, ramp-up).
  - Configurable rest pose values at top of script.

Default rest pose (configurable):
  - UpperArm: X=70° forward, Z=±80° (mirrored, brings arm forward+down)
  - LowerArm: X=+25° (forearm bent up, matches bend_elbows.py)
  - Hand: neutral (0,0,0)
"""

import bpy
import json
import math
import random
import re
from math import sin, pi
from pathlib import Path


# ============================================================
# CONFIG
# ============================================================

EPISODE_DIR = r"C:\Users\Admin\PycharmProjects\Podcast\episodes"
EPISODE_ID = None
FPS = 30
RAMP_UP_FRAMES = 30        # First second: amplitudes ramp from 0 to full

# ----- Arm rest pose (degrees) -----
# Tune these values to bring hands to the table top.
# - Increase UPPER_ARM_X to angle the arm more forward (toward camera)
# - Increase UPPER_ARM_Z to angle arm more down (mirrored: L=-, R=+)
# - Adjust LOWER_ARM_X for elbow bend (matches bend_elbows.py original)
REST_UPPER_ARM_X = 70.0
REST_UPPER_ARM_Z = 80.0   # 80=close to table; try 85, 90 if too high
# Flag to SKIP set_arm_rest_pose call. If True (default), arms get reset
# to REST_* values above. If False, the script PRESERVES whatever rotations
# you have on the arm bones (use this if you've manually posed arms in
# Blender's pose mode and want to keep that pose).
OVERRIDE_ARM_REST_POSE = True
REST_LOWER_ARM_X = 25.0

AVATARS = ["CLAUDIO", "CHATTY", "GEMI", "GRON"]
AVATAR_X_POSITIONS = {"CLAUDIO": -1.80, "CHATTY": -0.60,
                      "GEMI": 0.60, "GRON": 1.80}

# Sway
SWAY_AMPLITUDE_DEG = 3.0
SWAY_PERIOD_SEC = 4.0
SWAY_KEYFRAME_EVERY_FRAMES = 8
SWAY_DURING_VOX_FACTOR = 0.15

# Head
HEAD_IDLE_AMPLITUDE_DEG = 2.5
HEAD_IDLE_KEYFRAME_EVERY_FRAMES = 12
LOOK_AT_MAX_DEG = 14.0

# Arms (bigger speaker gestures from v4)
UPPER_ARM_AMPLITUDE_DEG = 10.0
LOWER_ARM_AMPLITUDE_DEG = 14.0
HAND_AMPLITUDE_DEG = 8.0
ARM_GESTURE_KEYFRAME_EVERY_FRAMES = 10
ARM_IDLE_SCALE = 0.25
ARM_VOX_SCALE = 0.10

# Fingers (v9 - simple segment 1 only, bigger rest curl)
FINGER_AMPLITUDE_DEG = 20.0          # Oscillation amplitude
FINGER_REST_CURL_DEG = 20.0          # Bumped from 8 → 20 for visible rest curl
FINGER_KEYFRAME_EVERY_FRAMES = 15
FINGER_IDLE_SCALE = 0.30
FINGER_VOX_SCALE = 0.10
FINGER_CURL_AXIS = 0                 # X+ = curl toward palm (BOTH hands)

# Nodding
NOD_AMPLITUDE_DEG = 6.0
NOD_DURATION_FRAMES = 12
NOD_PROBABILITY = 0.30

# Body bones
BONE_CANDIDATES = {
    "head":     ["J_Bip_C_Head", "Head", "head"],
    "neck":     ["J_Bip_C_Neck", "Neck", "neck"],
    "chest":    ["J_Bip_C_UpperChest", "J_Bip_C_Chest", "UpperChest", "Chest"],
    "spine":    ["J_Bip_C_Spine", "Spine", "spine"],
    "l_upper":  ["J_Bip_L_UpperArm", "LeftUpperArm", "UpperArm.L"],
    "r_upper":  ["J_Bip_R_UpperArm", "RightUpperArm", "UpperArm.R"],
    "l_lower":  ["J_Bip_L_LowerArm", "LeftLowerArm", "LeftForeArm", "LowerArm.L"],
    "r_lower":  ["J_Bip_R_LowerArm", "RightLowerArm", "RightForeArm", "LowerArm.R"],
    "l_hand":   ["J_Bip_L_Hand", "LeftHand", "Hand.L"],
    "r_hand":   ["J_Bip_R_Hand", "RightHand", "Hand.R"],
}

FINGER_BONES_PROXIMAL = [
    "J_Bip_L_Thumb1",  "J_Bip_L_Index1",  "J_Bip_L_Middle1",
    "J_Bip_L_Ring1",   "J_Bip_L_Little1",
    "J_Bip_R_Thumb1",  "J_Bip_R_Index1",  "J_Bip_R_Middle1",
    "J_Bip_R_Ring1",   "J_Bip_R_Little1",
]

HEAD_PITCH_AXIS = 0
HEAD_YAW_AXIS = 1
HEAD_ROLL_AXIS = 2
CHEST_TILT_AXIS = 1
CHEST_SWAY_AXIS = 2
LOOK_AT_YAW_SIGN = 1.0
NOD_PITCH_SIGN = 1.0


# ============================================================
# UTILS
# ============================================================

def find_episode_dir():
    root = Path(EPISODE_DIR)
    if not root.exists():
        return None
    if EPISODE_ID:
        p = root / EPISODE_ID
        return p if p.exists() else None
    eps = [p for p in root.iterdir() if p.is_dir()]
    return max(eps, key=lambda p: p.stat().st_mtime) if eps else None


def time_to_frame(t):
    return int(round(t * FPS))


def parse_srt(srt_path):
    content = srt_path.read_text(encoding="utf-8")
    entries = []
    pattern = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*"
                         r"(\d+):(\d+):(\d+)[,.](\d+)")
    for block in re.split(r"\n\s*\n", content.strip()):
        m = pattern.search(block)
        if not m:
            continue
        h1, mn1, s1, ms1, h2, mn2, s2, ms2 = (int(x) for x in m.groups())
        start = h1 * 3600 + mn1 * 60 + s1 + ms1 / 1000.0
        end = h2 * 3600 + mn2 * 60 + s2 + ms2 / 1000.0
        # Capture text lines (everything after the timing line)
        lines_ = [ln for ln in block.strip().split("\n") if ln.strip()]
        timing_idx = None
        for idx, ln in enumerate(lines_):
            if pattern.search(ln):
                timing_idx = idx
                break
        text = "\n".join(lines_[timing_idx + 1:]) if timing_idx is not None else ""
        entries.append((start, end, text))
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


def get_speaker_schedule(lines, srt, n):
    return [(time_to_frame(srt[i][0]),
             time_to_frame(srt[i][1]),
             get_speaker(lines[i])) for i in range(n)]


def speaker_at_frame(schedule, f):
    for f_start, f_end, s in schedule:
        if f_start <= f <= f_end:
            return s
    return None


def find_bone(armature, candidates):
    for name in candidates:
        b = armature.pose.bones.get(name)
        if b:
            return b, name
    return None, None


def discover_bones(armature):
    return {key: find_bone(armature, names)
            for key, names in BONE_CANDIDATES.items()}


def capture_base(bones_dict):
    base = {}
    for key, (bone, _) in bones_dict.items():
        if bone:
            bone.rotation_mode = "XYZ"
            base[key] = list(bone.rotation_euler)
    return base


def capture_finger_base(armature):
    base = {}
    for bone_name in FINGER_BONES_PROXIMAL:
        bone = armature.pose.bones.get(bone_name)
        if bone:
            bone.rotation_mode = "XYZ"
            base[bone_name] = list(bone.rotation_euler)
    return base


def keyframe_delta(bone, base_rot, deltas, frame):
    bone.rotation_euler = (
        base_rot[0] + deltas[0],
        base_rot[1] + deltas[1],
        base_rot[2] + deltas[2],
    )
    bone.keyframe_insert("rotation_euler", frame=frame)


# ============================================================
# 0. RAMP-UP HELPER
# ============================================================

def ramp_factor(frame):
    """Return [0.0, 1.0] ramp from frame 1 to RAMP_UP_FRAMES.

    At frame 1: 0.0 (rest pose, no animation effect)
    At frame RAMP_UP_FRAMES: 1.0 (full amplitude)
    Linear interpolation in between.
    """
    if frame <= 1:
        return 0.0
    if frame >= RAMP_UP_FRAMES:
        return 1.0
    return (frame - 1) / (RAMP_UP_FRAMES - 1)


# ============================================================
# 1. BODY SWAY
# ============================================================

def apply_body_sway(bones, base, end_frame, phase_offset, schedule):
    bone, _ = bones["chest"]
    base_key = "chest"
    if not bone:
        bone, _ = bones["spine"]
        base_key = "spine"
    if not bone or base_key not in base:
        return 0

    amp_full = math.radians(SWAY_AMPLITUDE_DEG)
    n = 0
    for f in range(1, end_frame + 1, SWAY_KEYFRAME_EVERY_FRAMES):
        t = f / FPS
        cur = speaker_at_frame(schedule, f)
        amp = amp_full * (SWAY_DURING_VOX_FACTOR if cur == "VOX" else 1.0)
        # NEW v11: ramp factor (0 at frame 1, 1 after RAMP_UP_FRAMES)
        ramp = ramp_factor(f)

        deltas = [0.0, 0.0, 0.0]
        deltas[CHEST_SWAY_AXIS] = ramp * amp * sin(
            2 * pi * t / SWAY_PERIOD_SEC + phase_offset
        )
        deltas[CHEST_TILT_AXIS] = ramp * amp * 0.4 * sin(
            2 * pi * t / (SWAY_PERIOD_SEC * 1.3) + phase_offset + 1.2
        )
        keyframe_delta(bone, base[base_key], deltas, f)
        n += 1
    return n


# ============================================================
# 2 + 3 + 5. HEAD ANIMATIONS
# ============================================================

def apply_head_animations(bones, base, avatar_name, schedule, end_frame, rng):
    bone, _ = bones["head"]
    if not bone or "head" not in base:
        return 0
    base_rot = base["head"]

    listener_x = AVATAR_X_POSITIONS.get(avatar_name, 0.0)
    x_range = max(abs(v) for v in AVATAR_X_POSITIONS.values())

    idle_amp = math.radians(HEAD_IDLE_AMPLITUDE_DEG)
    look_max = math.radians(LOOK_AT_MAX_DEG)
    nod_amp = math.radians(NOD_AMPLITUDE_DEG) * NOD_PITCH_SIGN

    nod_frames = set()
    for f_start, f_end, speaker in schedule:
        if speaker == avatar_name or speaker == "VOX":
            continue
        if rng.random() < NOD_PROBABILITY:
            dur = f_end - f_start
            if dur > NOD_DURATION_FRAMES * 2:
                nod_frames.add(f_start + int(dur * rng.uniform(0.2, 0.7)))

    n = 0
    for f in range(1, end_frame + 1, HEAD_IDLE_KEYFRAME_EVERY_FRAMES):
        t = f / FPS

        cur = speaker_at_frame(schedule, f)
        if (cur == avatar_name or cur is None or cur == "VOX"
                or cur not in AVATAR_X_POSITIONS):
            look_yaw = 0.0
        else:
            dx = AVATAR_X_POSITIONS[cur] - listener_x
            # Use ramp for look_at too (only ramped from frame 1)
            r = ramp_factor(f)
            look_yaw = r * look_max * (dx / (2 * x_range)) * LOOK_AT_YAW_SIGN

        ramp = ramp_factor(f)
        idle_pitch = ramp * idle_amp * 0.4 * sin(t * 0.6)
        idle_yaw_drift = ramp * idle_amp * 0.3 * sin(t * 0.45 + 1.7)
        idle_roll = ramp * idle_amp * 0.25 * sin(t * 0.7 + 0.5)

        nod_pitch = 0.0
        for nf in nod_frames:
            df = f - nf
            if 0 <= df <= NOD_DURATION_FRAMES * 2:
                if df <= NOD_DURATION_FRAMES:
                    nod_pitch = nod_amp * sin(pi * df / NOD_DURATION_FRAMES)
                else:
                    nod_pitch = nod_amp * (1 - (df - NOD_DURATION_FRAMES)
                                            / NOD_DURATION_FRAMES)
                break

        deltas = [0.0, 0.0, 0.0]
        deltas[HEAD_PITCH_AXIS] = idle_pitch + nod_pitch
        deltas[HEAD_YAW_AXIS] = look_yaw + idle_yaw_drift
        deltas[HEAD_ROLL_AXIS] = idle_roll

        keyframe_delta(bone, base_rot, deltas, f)
        n += 1
    return n


# ============================================================
# 4. ARM ANIMATIONS
# ============================================================

def apply_arm_animations(bones, base, avatar_name, schedule, end_frame,
                         sway_phase, rng):
    arm_bones = []
    for key, amp_deg in [
        ("l_upper", UPPER_ARM_AMPLITUDE_DEG),
        ("r_upper", UPPER_ARM_AMPLITUDE_DEG),
        ("l_lower", LOWER_ARM_AMPLITUDE_DEG),
        ("r_lower", LOWER_ARM_AMPLITUDE_DEG),
        ("l_hand",  HAND_AMPLITUDE_DEG),
        ("r_hand",  HAND_AMPLITUDE_DEG),
    ]:
        bone, _ = bones[key]
        if bone and key in base:
            arm_bones.append((key, math.radians(amp_deg), bone))
    if not arm_bones:
        return 0

    n = 0
    avatar_phase_offset = rng.uniform(0, 2 * pi)

    for f in range(1, end_frame + 1, ARM_GESTURE_KEYFRAME_EVERY_FRAMES):
        t = f / FPS
        cur = speaker_at_frame(schedule, f)
        is_speaker = (cur == avatar_name)
        is_vox = (cur == "VOX")
        # NEW v11: apply ramp factor to arm scale
        ramp = ramp_factor(f)

        if is_speaker:
            scale = ramp * 1.0
            period = 3.0
        elif is_vox:
            scale = ramp * ARM_VOX_SCALE
            period = 6.0
        else:
            scale = ramp * ARM_IDLE_SCALE
            period = SWAY_PERIOD_SEC

        if is_speaker:
            wave = sin(2 * pi * t / period + avatar_phase_offset) * scale
            wave2 = sin(2 * pi * t / (period * 0.7)
                        + avatar_phase_offset + 1.1) * scale * 0.5
        else:
            wave = sin(2 * pi * t / period + sway_phase) * scale
            wave2 = sin(2 * pi * t / (period * 1.3)
                        + sway_phase + 1.2) * scale * 0.4

        for key, amp, bone in arm_bones:
            is_left = key.startswith("l_")
            z_sign = -1.0 if is_left else 1.0

            x_delta = wave2 * amp * 0.4
            z_delta = wave * amp * z_sign

            keyframe_delta(bone, base[key], [x_delta, 0, z_delta], f)
            n += 1

    return n


# ============================================================
# 6. FINGER ANIMATIONS (v6 - visible with rest curl)
# ============================================================

def reset_body_bones_to_rest(bones):
    """Reset chest/head/neck/spine to (0,0,0) so body rest pose is clean."""
    for key in ['head', 'neck', 'chest', 'spine']:
        bone_tuple = bones.get(key)
        if bone_tuple and bone_tuple[0]:
            bone_tuple[0].rotation_mode = "XYZ"
            bone_tuple[0].rotation_euler = (0.0, 0.0, 0.0)


def set_arm_rest_pose(bones):
    """Explicitly set arm bones (UpperArm, LowerArm, Hand) to rest pose.

    NEW v13: replaces dependency on bend_elbows.py + copy_arm_pose.py.
    The values are configured at the top of this script (REST_*).
    """
    rest_values = {
        # key: (X_deg, Y_deg, Z_deg)
        'l_upper': (REST_UPPER_ARM_X, 0.0, -REST_UPPER_ARM_Z),  # L: -Z
        'r_upper': (REST_UPPER_ARM_X, 0.0,  REST_UPPER_ARM_Z),  # R: +Z
        'l_lower': (REST_LOWER_ARM_X, 0.0, 0.0),
        'r_lower': (REST_LOWER_ARM_X, 0.0, 0.0),
        'l_hand':  (0.0, 0.0, 0.0),
        'r_hand':  (0.0, 0.0, 0.0),
    }
    for key, (x, y, z) in rest_values.items():
        bone_tuple = bones.get(key)
        if bone_tuple and bone_tuple[0]:
            bone_tuple[0].rotation_mode = "XYZ"
            bone_tuple[0].rotation_euler = (
                math.radians(x), math.radians(y), math.radians(z)
            )


def reset_finger_rotations(armature):
    """Reset all 30 finger bones to (0,0,0)."""
    for side in ["L", "R"]:
        for finger in ["Thumb", "Index", "Middle", "Ring", "Little"]:
            for seg in [1, 2, 3]:
                bone = armature.pose.bones.get(f"J_Bip_{side}_{finger}{seg}")
                if bone:
                    bone.rotation_mode = "XYZ"
                    bone.rotation_euler = (0.0, 0.0, 0.0)


def apply_finger_animations(armature, base_finger, avatar_name, schedule,
                            end_frame, rng):
    """Finger curl on segment 1 only, sign-flipped for L/R mirror.

    Each keyframe = rest_curl + oscillation, scaled by speaker state.
    Segments 2 and 3 stay at default (0,0,0).
    """
    finger_bones = []
    for bone_name in FINGER_BONES_PROXIMAL:
        bone = armature.pose.bones.get(bone_name)
        if bone and bone_name in base_finger:
            finger_bones.append((bone_name, bone))

    if not finger_bones:
        return 0

    n = 0
    amp_full = math.radians(FINGER_AMPLITUDE_DEG)
    rest_curl = math.radians(FINGER_REST_CURL_DEG)
    avatar_phase = rng.uniform(0, 2 * pi)

    for f in range(1, end_frame + 1, FINGER_KEYFRAME_EVERY_FRAMES):
        t = f / FPS
        cur = speaker_at_frame(schedule, f)
        is_speaker = (cur == avatar_name)
        is_vox = (cur == "VOX")
        # NEW v11: ramp the OSCILLATION (rest curl stays for hand pose)
        ramp = ramp_factor(f)

        if is_speaker:
            scale = ramp * 1.0
            period = 2.5
        elif is_vox:
            scale = ramp * FINGER_VOX_SCALE
            period = 5.5
        else:
            scale = ramp * FINGER_IDLE_SCALE
            period = 4.0

        for i, (bone_name, bone) in enumerate(finger_bones):
            # No sign-flip: BOTH L and R use X+ for curl
            phase_finger = i * 0.5
            wave = sin(2 * pi * t / period + avatar_phase
                       + phase_finger) * scale
            curl = rest_curl + wave * amp_full * 0.5

            deltas = [0.0, 0.0, 0.0]
            deltas[FINGER_CURL_AXIS] = curl

            keyframe_delta(bone, base_finger[bone_name], deltas, f)
            n += 1

    return n


# ============================================================
# MAIN
# ============================================================

def main():
    print("\n" + "=" * 60)
    print("J7 v13c — Z=80 (close), OVERRIDE_ARM_REST_POSE flag added")
    print("=" * 60)

    ep_dir = find_episode_dir()
    if not ep_dir:
        print(f"❌ No episode in {EPISODE_DIR}")
        return
    print(f"📁 Episode: {ep_dir.name}")

    srt_path = ep_dir / "subtitles.srt"
    if not srt_path.exists():
        print(f"❌ Missing {srt_path}")
        return
    srt = regroup_srt_by_speaker(parse_srt(srt_path))
    lines = load_transcript_lines(ep_dir)
    if not lines:
        print(f"⚠️ No transcript lines")
        return
    n_lines = min(len(lines), len(srt))
    schedule = get_speaker_schedule(lines, srt, n_lines)
    n_vox = sum(1 for _, _, s in schedule if s == "VOX")
    print(f"📝 {n_lines} lines scheduled ({n_vox} VOX segments)\n")

    end_frame = bpy.context.scene.frame_end
    print(f"🎞️  Frame range: 1 → {end_frame}\n")

    total = 0
    for i, avatar_name in enumerate(AVATARS):
        armature = bpy.data.objects.get(avatar_name)
        if not armature or armature.type != "ARMATURE":
            print(f"⚠️ {avatar_name}: armature not found")
            continue

        if armature.animation_data:
            armature.animation_data_clear()
        bpy.context.view_layer.objects.active = armature
        try:
            bpy.ops.object.mode_set(mode="POSE")
        except RuntimeError:
            pass

        # Reset to clean rest pose before capturing base (CRITICAL v12/v13):
        #   v12: reset chest/head/neck/spine (no leftover lean from prior runs)
        #   v13: SET arms explicitly (no leftover gesture poses)
        #   then reset fingers + capture
        bpy.context.view_layer.objects.active = armature
        bones = discover_bones(armature)
        reset_body_bones_to_rest(bones)     # chest/head/neck/spine → 0
        if OVERRIDE_ARM_REST_POSE:
            set_arm_rest_pose(bones)        # UpperArm/LowerArm/Hand → REST_*
        base = capture_base(bones)
        reset_finger_rotations(armature)
        base_finger = capture_finger_base(armature)

        rng = random.Random(hash(avatar_name) & 0xFFFFFFFF)
        sway_phase = i * 1.7

        print(f"🦴 {avatar_name}:")
        n1 = apply_body_sway(bones, base, end_frame, sway_phase, schedule)
        print(f"     🧍 {n1:5d} sway keyframes")
        n2 = apply_head_animations(bones, base, avatar_name, schedule,
                                   end_frame, rng)
        print(f"     👀 {n2:5d} head keyframes")
        n3 = apply_arm_animations(bones, base, avatar_name, schedule,
                                  end_frame, sway_phase, rng)
        print(f"     ✋ {n3:5d} arm keyframes")
        n4 = apply_finger_animations(armature, base_finger, avatar_name,
                                     schedule, end_frame, rng)
        n_fingers = len(base_finger)
        print(f"     ✌️  {n4:5d} finger keyframes ({n_fingers} proximals)")

        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except RuntimeError:
            pass

        total += n1 + n2 + n3 + n4

    print(f"\n✅ {total} keyframes total across 4 avatars.")
    print("\n🎬 v13 CHANGES:")
    print("   - Arm rest pose SET EXPLICITLY (no longer depends on prior scripts)")
    print(f"   - UpperArm: X={REST_UPPER_ARM_X}°, Z=±{REST_UPPER_ARM_Z}° (L=-Z, R=+Z)")
    print(f"   - LowerArm: X={REST_LOWER_ARM_X}° (elbow bend)")
    print("   - All v12 features (chest reset, ramp-up) preserved")
    print("\n💡 If arms still don't reach table:")
    print("   - Hands TOO HIGH → increase REST_UPPER_ARM_Z (try 85, 90)")
    print("   - Hands TOO LOW  → decrease REST_UPPER_ARM_Z (try 70, 65)")
    print("   - Hands TOO FAR FORWARD → decrease REST_UPPER_ARM_X (try 60, 55)")
    print("   - Hands TOO BACK → increase REST_UPPER_ARM_X (try 80)")
    print("   - Elbow weird → adjust REST_LOWER_ARM_X")
    print(f"\n💡 Ramp-up: {RAMP_UP_FRAMES} frames ({RAMP_UP_FRAMES/FPS:.1f}s)\n")


if __name__ == "__main__":
    main()
