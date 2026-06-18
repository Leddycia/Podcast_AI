"""
J3-prep — Discover shape keys and VRM expressions in the scene.

Run this in Blender's Scripting workspace. It inventories everything
relevant for lip-sync: which meshes have shape keys, their names, and
any VRM Expressions registered on the armatures.

Just run it and copy-paste the FULL OUTPUT back to Claude.
No edits required.
"""

import bpy


AVATAR_NAMES = ["CLAUDIO", "CHATTY", "GEMI", "GRON"]


def report_shape_keys():
    print("\n" + "=" * 60)
    print("SHAPE KEYS INVENTORY")
    print("=" * 60)
    
    meshes_with_keys = []
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        if not obj.data.shape_keys:
            continue
        kb = obj.data.shape_keys.key_blocks
        if len(kb) <= 1:
            continue  # only "Basis", no real shape keys
        meshes_with_keys.append(obj)
    
    if not meshes_with_keys:
        print("⚠️  No meshes with shape keys found in the scene.")
        return
    
    for obj in meshes_with_keys:
        # Try to figure out which avatar this mesh belongs to
        parent_name = "?"
        node = obj
        while node:
            if node.name in AVATAR_NAMES:
                parent_name = node.name
                break
            node = node.parent
        
        kb = obj.data.shape_keys.key_blocks
        print(f"\n📦 Mesh: '{obj.name}'  (avatar: {parent_name})")
        print(f"   Total shape keys: {len(kb)}")
        print(f"   Names:")
        for sk in kb:
            print(f"     - {sk.name}")
        
        # Highlight mouth-related ones
        mouth_keys = [
            sk.name for sk in kb
            if any(tag in sk.name.lower() for tag in
                   ["mth", "mouth", "aa", "ih", "ou", "ee", "oh",
                    "lip", "viseme"])
        ]
        if mouth_keys:
            print(f"   🎙️ Possible mouth/viseme keys: {mouth_keys}")


def report_vrm_expressions():
    print("\n" + "=" * 60)
    print("VRM EXPRESSIONS INVENTORY")
    print("=" * 60)
    
    found = False
    for obj in bpy.data.objects:
        if obj.type != "ARMATURE":
            continue
        ext = getattr(obj.data, "vrm_addon_extension", None)
        if ext is None:
            continue
        
        found = True
        print(f"\n🦴 Armature: '{obj.name}'")
        
        # VRM 1.0 path
        vrm1 = getattr(ext, "vrm1", None)
        if vrm1 and hasattr(vrm1, "expressions"):
            try:
                exps = vrm1.expressions
                preset_attrs = [
                    "happy", "angry", "sad", "relaxed", "surprised",
                    "aa", "ih", "ou", "ee", "oh", "blink",
                    "blink_left", "blink_right",
                    "look_up", "look_down", "look_left", "look_right",
                    "neutral",
                ]
                print(f"   VRM 1.0 preset expressions found:")
                for name in preset_attrs:
                    preset = getattr(exps.preset, name, None) if hasattr(exps, "preset") else None
                    if preset is not None:
                        print(f"     - {name}")
                if hasattr(exps, "custom") and len(exps.custom) > 0:
                    print(f"   Custom expressions ({len(exps.custom)}):")
                    for ce in exps.custom:
                        print(f"     - {ce.custom_name}")
            except Exception as e:
                print(f"   (VRM 1.0 path errored: {e})")
        
        # VRM 0.x path
        vrm0 = getattr(ext, "vrm0", None)
        if vrm0 and hasattr(vrm0, "blend_shape_master"):
            try:
                bsm = vrm0.blend_shape_master
                groups = bsm.blend_shape_groups
                if len(groups) > 0:
                    print(f"   VRM 0.x blend shape groups ({len(groups)}):")
                    for g in groups:
                        preset = getattr(g, "preset_name", "?")
                        name = getattr(g, "name", "?")
                        print(f"     - preset='{preset}'  name='{name}'")
            except Exception as e:
                print(f"   (VRM 0.x path errored: {e})")
    
    if not found:
        print("⚠️  No VRM-tagged armatures found.")


def report_scene_summary():
    print("\n" + "=" * 60)
    print("SCENE SUMMARY")
    print("=" * 60)
    
    by_type = {}
    for obj in bpy.data.objects:
        by_type.setdefault(obj.type, []).append(obj.name)
    
    for t, names in sorted(by_type.items()):
        print(f"\n{t} ({len(names)}):")
        for n in names:
            print(f"   - {n}")
    
    # Specifically flag duplicates
    print("\n⚠️  Potential duplicates check:")
    seen = {}
    for obj in bpy.data.objects:
        base = obj.name.split(".")[0]
        seen.setdefault(base, []).append(obj.name)
    dupes = {k: v for k, v in seen.items() if len(v) > 1}
    if dupes:
        for base, variants in dupes.items():
            print(f"   '{base}' appears {len(variants)}× : {variants}")
    else:
        print("   None detected.")


def main():
    print("\n" + "#" * 60)
    print("# AI DEBATES — DISCOVERY SCRIPT")
    print("# Copy ALL of this output and paste it back to Claude")
    print("#" * 60)
    
    report_scene_summary()
    report_shape_keys()
    report_vrm_expressions()
    
    print("\n" + "#" * 60)
    print("# END OF REPORT — copy everything above")
    print("#" * 60)


if __name__ == "__main__":
    main()
