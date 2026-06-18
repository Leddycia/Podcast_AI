"""
Silence avatars during VOX (narrator) ranges.

Reads transcript.json + subtitles.srt to find exactly when VOX speaks,
then forces all 4 avatars to closed-mouth + rest-pose during those frames.

Blender 4.x and 5.x compatible.
"""

import bpy
import json
import re
import math
from pathlib import Path


# === CONFIG ===
EPISODE_DIR = r"C:\Users\Admin\PycharmProjects\Podcast\episodes"
EPISODE_ID = None    # None = most recent
FPS = 30
PADDING_FRAMES = 3   # extend VOX range slightly to be safe

SPEAKER_TO_MESH = {
    "CLAUDIO": "Face",
    "CHATTY":  "Face.001",
    "GEMI":    "Face.002",
    "GRON":    "Face.003",
}

ARM_BONES = [
    'J_Bip_L_UpperArm', 'J_Bip_R_UpperArm',
    'J_Bip_L_LowerArm', 'J_Bip_R_LowerArm',
]

# Rest pose during VOX (same as v13c body animation values)
REST_POSE = {
    'J_Bip_L_UpperArm': (70.0, 0.0, -80.0),
    'J_Bip_R_UpperArm': (70.0, 0.0, +80.0),
    'J_Bip_L_LowerArm': (25.0, 0.0, 0.0),
    'J_Bip_R_LowerArm': (25.0, 0.0, 0.0),
}


def find_episode_dir():
    root = Path(EPISODE_DIR)
    if EPISODE_ID:
        return root / EPISODE_ID
    candidates = [p for p in root.iterdir() if p.is_dir()]
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def parse_srt(srt_path):
    """Return list of (start_sec, end_sec, text)."""
    content = srt_path.read_text(encoding="utf-8")
    entries = []
    pattern = re.compile(
        r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*"
        r"(\d+):(\d+):(\d+)[,.](\d+)"
    )
    blocks = re.split(r"\n\s*\n", content.strip())
    for block in blocks:
        lines_ = [ln for ln in block.strip().split("\n") if ln.strip()]
        if len(lines_) < 2:
            continue
        timing_line = None
        text_lines = []
        for ln in lines_:
            if pattern.search(ln):
                timing_line = ln
            elif timing_line is not None:
                text_lines.append(ln)
        if not timing_line:
            continue
        m = pattern.search(timing_line)
        h1, m1, s1, ms1, h2, m2, s2, ms2 = (int(x) for x in m.groups())
        start = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000.0
        end = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000.0
        entries.append((start, end, "\n".join(text_lines)))
    return entries


def find_vox_ranges():
    ep_dir = find_episode_dir()
    if ep_dir is None:
        print("❌ Episode dir not found")
        return []
    transcript_path = ep_dir / "transcript.json"
    srt_path = ep_dir / "subtitles.srt"
    if not transcript_path.exists() or not srt_path.exists():
        print(f"❌ Missing transcript.json or subtitles.srt in {ep_dir}")
        return []

    srt = parse_srt(srt_path)
    transcript = json.loads(transcript_path.read_text(encoding="utf-8"))
    lines = (transcript.get("lines") or transcript.get("exchanges") or
             transcript.get("dialog") or transcript.get("dialogue") or
             transcript.get("items") or [])

    print(f"📜 Loaded {len(lines)} lines from transcript, {len(srt)} from SRT")
    n = min(len(lines), len(srt))

    vox_ranges = []
    for i in range(n):
        line = lines[i]
        speaker = (line.get("speaker") or line.get("character") or
                   line.get("role") or "").upper()
        if speaker == "VOX":
            s_sec, e_sec, _ = srt[i]
            s_f = max(1, int(s_sec * FPS) - PADDING_FRAMES)
            e_f = int(e_sec * FPS) + PADDING_FRAMES
            vox_ranges.append((s_f, e_f, _))

    return vox_ranges


def iter_action_fcurves(action):
    """Yield fcurves from action, compatible with Blender 4.x and 5.x."""
    if hasattr(action, 'fcurves'):
        for fc in action.fcurves:
            yield fc
        return
    if hasattr(action, 'layers'):
        slots = list(getattr(action, 'slots', []))
        for layer in action.layers:
            if not hasattr(layer, 'strips'):
                continue
            for strip in layer.strips:
                if hasattr(strip, 'channelbag'):
                    for slot in slots:
                        try:
                            cb = strip.channelbag(slot)
                            if cb and hasattr(cb, 'fcurves'):
                                for fc in cb.fcurves:
                                    yield fc
                        except (TypeError, RuntimeError):
                            pass
                elif hasattr(strip, 'channelbags'):
                    for cb in strip.channelbags:
                        if hasattr(cb, 'fcurves'):
                            for fc in cb.fcurves:
                                yield fc


def remove_keyframes_in_range(action, path_substrings, start, end):
    """Remove keyframes within [start, end] matching any path substring."""
    if not action:
        return 0
    count = 0
    for fc in iter_action_fcurves(action):
        if not any(s in fc.data_path for s in path_substrings):
            continue
        to_rm = []
        for i, kf in enumerate(fc.keyframe_points):
            f = int(kf.co[0])
            if start <= f <= end:
                to_rm.append(i)
        for i in reversed(to_rm):
            try:
                fc.keyframe_points.remove(fc.keyframe_points[i])
                count += 1
            except (IndexError, RuntimeError):
                pass
    return count


def find_armature(avatar_name):
    for obj in bpy.data.objects:
        if obj.type == 'ARMATURE' and avatar_name in obj.name:
            return obj
    return None


def find_face_mesh(mesh_name):
    """Find face mesh by Blender data name."""
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        if obj.data.name == mesh_name:
            return obj
    return None


def main():
    print("\n🔇 SILENCING AVATARS DURING VOX RANGES\n")

    vox_ranges = find_vox_ranges()
    if not vox_ranges:
        print("⚠️  No VOX ranges found. Aborting.")
        return

    print(f"\n📋 Found {len(vox_ranges)} VOX segment(s):")
    for i, (s, e, txt) in enumerate(vox_ranges[:10]):
        preview = txt.replace("\n", " ")[:60]
        print(f"   [{i+1}] frames {s}-{e}  ({(e-s)/FPS:.1f}s)  \"{preview}…\"")
    if len(vox_ranges) > 10:
        print(f"   ... and {len(vox_ranges) - 10} more\n")

    total_shape_removed = 0
    total_shape_inserted = 0
    total_arm_removed = 0
    total_arm_inserted = 0

    for avname, mesh_name in SPEAKER_TO_MESH.items():
        print(f"\n📌 {avname}:")

        face_mesh = find_face_mesh(mesh_name)
        armature = find_armature(avname)

        # === SHAPE KEYS: close mouth during VOX ===
        if face_mesh and face_mesh.data.shape_keys:
            sk = face_mesh.data.shape_keys
            sk_action = (sk.animation_data.action
                         if sk.animation_data else None)

            for s, e, _ in vox_ranges:
                if sk_action:
                    n_rm = remove_keyframes_in_range(
                        sk_action, ['key_blocks'], s, e)
                    total_shape_removed += n_rm

                # Insert 0 at boundaries to hold closed mouth
                for kb in sk.key_blocks:
                    if kb.name == 'Basis':
                        continue
                    kb.value = 0.0
                    try:
                        kb.keyframe_insert(data_path="value", frame=s)
                        kb.keyframe_insert(data_path="value", frame=e)
                        total_shape_inserted += 2
                    except Exception:
                        pass
            print(f"   ✓ shape keys silenced")
        else:
            print(f"   ⚠️  face mesh '{mesh_name}' or shape keys not found")

        # === ARMS: rest pose during VOX ===
        if armature and armature.animation_data and armature.animation_data.action:
            arm_action = armature.animation_data.action
            arm_match = [f'"{bn}"' for bn in ARM_BONES]

            for s, e, _ in vox_ranges:
                n_rm = remove_keyframes_in_range(
                    arm_action, arm_match, s, e)
                total_arm_removed += n_rm

                # Insert rest pose at boundaries
                for bone_name, (x, y, z) in REST_POSE.items():
                    if bone_name not in armature.pose.bones:
                        continue
                    bone = armature.pose.bones[bone_name]
                    bone.rotation_mode = 'XYZ'
                    bone.rotation_euler = (
                        math.radians(x), math.radians(y), math.radians(z))
                    bone.keyframe_insert('rotation_euler', frame=s)
                    bone.keyframe_insert('rotation_euler', frame=e)
                    total_arm_inserted += 2
            print(f"   ✓ arms held at rest pose")
        else:
            print(f"   ⚠️  armature for {avname} or its action not found")

    print(f"\n📊 SUMMARY:")
    print(f"   Shape keys: removed {total_shape_removed}, "
          f"inserted {total_shape_inserted}")
    print(f"   Arm bones : removed {total_arm_removed}, "
          f"inserted {total_arm_inserted}")
    print(f"\n✅ Done. Re-render to verify.\n")


if __name__ == "__main__":
    main()
