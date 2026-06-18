"""
Diagnose audio/animation sync. Blender 4.x and 5.x compatible.
"""

import bpy
import os


def get_sequencer_strips(scene):
    se = scene.sequence_editor
    if se is None:
        return []
    for attr in ('strips_all', 'strips', 'sequences_all', 'sequences'):
        if hasattr(se, attr):
            try:
                return list(getattr(se, attr))
            except (AttributeError, TypeError):
                continue
    return []


def get_action_frame_range(action):
    """Get (min_frame, max_frame) across action keyframes.
    Compatible with Blender 4.x (action.fcurves) and 5.x (layers/strips)."""
    # Easy: built-in property
    if hasattr(action, 'frame_range'):
        try:
            r = action.frame_range
            return int(r[0]), int(r[1])
        except (TypeError, AttributeError, RuntimeError):
            pass

    max_f, min_f = 0, float('inf')

    # Old API: action.fcurves
    if hasattr(action, 'fcurves'):
        for fc in action.fcurves:
            for kf in fc.keyframe_points:
                f = int(kf.co[0])
                max_f = max(max_f, f)
                min_f = min(min_f, f)
        return (int(min_f) if min_f != float('inf') else 0), max_f

    # New API (Blender 5.0): layers → strips → channelbag(slot) → fcurves
    if hasattr(action, 'layers'):
        slots = list(action.slots) if hasattr(action, 'slots') else []
        for layer in action.layers:
            if not hasattr(layer, 'strips'):
                continue
            for strip in layer.strips:
                fcurves_found = []
                if hasattr(strip, 'channelbag'):
                    for slot in slots:
                        try:
                            cb = strip.channelbag(slot)
                            if cb and hasattr(cb, 'fcurves'):
                                fcurves_found.extend(cb.fcurves)
                        except (TypeError, RuntimeError):
                            continue
                elif hasattr(strip, 'channelbags'):
                    for cb in strip.channelbags:
                        if hasattr(cb, 'fcurves'):
                            fcurves_found.extend(cb.fcurves)
                elif hasattr(strip, 'fcurves'):
                    fcurves_found.extend(strip.fcurves)
                for fc in fcurves_found:
                    for kf in fc.keyframe_points:
                        f = int(kf.co[0])
                        max_f = max(max_f, f)
                        min_f = min(min_f, f)

    return (int(min_f) if min_f != float('inf') else 0), max_f


def main():
    print("\n" + "=" * 70)
    print("SYNC DIAGNOSIS (Blender " +
          ".".join(str(v) for v in bpy.app.version) + ")")
    print("=" * 70)

    scene = bpy.context.scene
    fps = scene.render.fps / scene.render.fps_base
    f_start, f_end = scene.frame_start, scene.frame_end
    n_frames = f_end - f_start + 1
    dur_anim = n_frames / fps

    print(f"\n🎬 FPS: {fps:.2f}  |  Frames: {f_start}–{f_end} ({n_frames} = {dur_anim:.2f}s)")

    # Audio
    strips = get_sequencer_strips(scene)
    audio_strips = [s for s in strips if s.type == 'SOUND']
    audio_max_end = 0
    print(f"\n🔊 Audio strips: {len(audio_strips)}")
    for s in audio_strips:
        f_s, f_e = s.frame_final_start, s.frame_final_end
        audio_max_end = max(audio_max_end, f_e)
        dur = (f_e - f_s) / fps
        print(f"  🎵 {s.name}: frames {f_s}–{f_e} ({dur:.2f}s)")

    # Max keyframes — per object type
    print("\n🦴 Animation data per object:")
    armature_max = {}
    shapekey_max = {}

    for obj in bpy.data.objects:
        if obj.animation_data and obj.animation_data.action:
            mn, mx = get_action_frame_range(obj.animation_data.action)
            armature_max[obj.name] = (mn, mx)

    for mesh in bpy.data.meshes:
        sk = mesh.shape_keys
        if sk and sk.animation_data and sk.animation_data.action:
            mn, mx = get_action_frame_range(sk.animation_data.action)
            shapekey_max[mesh.name] = (mn, mx)

    if armature_max:
        print("  ARMATURE actions:")
        for name, (mn, mx) in sorted(armature_max.items()):
            print(f"    {name:30} {mn}–{mx}  ({mx/fps:.2f}s)")
    if shapekey_max:
        print("  SHAPE KEY actions (lipsync):")
        for name, (mn, mx) in sorted(shapekey_max.items()):
            print(f"    {name:30} {mn}–{mx}  ({mx/fps:.2f}s)")

    # Verdict
    print("\n📊 VERDICT:")
    audio_dur = (audio_max_end - f_start) / fps if audio_max_end else 0
    lipsync_max = max((mx for _, mx in shapekey_max.values()), default=0)
    lipsync_dur = lipsync_max / fps
    armature_max_frame = max((mx for _, mx in armature_max.values()), default=0)

    print(f"  Scene timeline:  {dur_anim:.2f}s ({n_frames} frames)")
    print(f"  Audio file:      {audio_dur:.2f}s")
    print(f"  Lipsync end:     {lipsync_dur:.2f}s (frame {lipsync_max})")
    print(f"  Body anim end:   {armature_max_frame/fps:.2f}s (frame {armature_max_frame})")

    if lipsync_max and audio_dur:
        diff = audio_dur - lipsync_dur
        ratio = lipsync_dur / audio_dur if audio_dur else 0
        if abs(diff) > 1.0:
            print(f"\n  ⚠️  LIPSYNC vs AUDIO: lipsync ends {diff:+.2f}s "
                  f"{'BEFORE' if diff > 0 else 'AFTER'} audio")
            print(f"     Ratio lipsync/audio = {ratio:.4f}")
            if ratio < 1:
                # Lipsync shorter → generated at higher fps assumption
                hint_fps = fps / ratio
                print(f"     → Lipsync likely generated assuming {hint_fps:.1f} fps")
                print(f"     → Fix: change Blender to {hint_fps:.1f} fps "
                      f"OR stretch lipsync by ×{1/ratio:.4f}")

    print("\n" + "=" * 70 + "\n")


if __name__ == "__main__":
    main()
