"""
Apply an anime backdrop image to SET_AnimeBackdrop.

Auto-detects any image (.jpg, .jpeg, .png, .webp) in
  C:\\Users\\Admin\\PycharmProjects\\Podcast\\blender_assets\\
and applies it to the backdrop plane's material — replacing the
placeholder gradient.

If multiple images exist, prefers ones with anime/backdrop/background
in the name; otherwise picks the most recently modified.

USAGE: Run from Blender's Scripting workspace (Text > Open > Run).
"""

import bpy
from pathlib import Path


# ============================================================
# CONFIG
# ============================================================

IMAGE_DIR = Path(r"C:\Users\Admin\PycharmProjects\Podcast\blender_assets")
BACKDROP_OBJECT_NAME = "SET_AnimeBackdrop"

# File types we accept, in priority order
ACCEPTED_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")

# Filename hints — files with these substrings get priority
PRIORITY_HINTS = ("anime", "backdrop", "background", "manga")


# ============================================================
# IMAGE DETECTION
# ============================================================

def find_image_in_folder():
    if not IMAGE_DIR.exists():
        print(f"❌ Folder not found: {IMAGE_DIR}")
        return None

    # Walk the folder and collect all candidate images (non-recursive)
    candidates = []
    for f in IMAGE_DIR.iterdir():
        if f.is_file() and f.suffix.lower() in ACCEPTED_EXTENSIONS:
            # Skip VRM files even if they appear as images
            if "vrm" in f.name.lower():
                continue
            # Skip files we know aren't backdrops (e.g. anything named avatar-ish)
            if any(skip in f.name.lower() for skip in ("avatar", "vroid", "thumb")):
                continue
            candidates.append(f)

    if not candidates:
        print(f"❌ No images found in {IMAGE_DIR}")
        print(f"   Place a .jpg/.png/.webp anime backdrop there and re-run.")
        return None

    if len(candidates) > 1:
        print(f"🔎 Found {len(candidates)} candidate images:")
        for c in candidates:
            print(f"     - {c.name}")

    # 1st priority: filename contains an anime/backdrop hint
    for c in candidates:
        if any(hint in c.name.lower() for hint in PRIORITY_HINTS):
            return c

    # 2nd priority: most recently modified
    return max(candidates, key=lambda p: p.stat().st_mtime)


# ============================================================
# APPLY TO BACKDROP MATERIAL
# ============================================================

def apply_image_to_backdrop(image_path):
    backdrop = bpy.data.objects.get(BACKDROP_OBJECT_NAME)
    if backdrop is None:
        print(f"❌ Object '{BACKDROP_OBJECT_NAME}' not found in the scene.")
        print(f"   Did you run build_set.py first?")
        return False

    # Get (or create) a material on the backdrop
    if not backdrop.data.materials:
        mat = bpy.data.materials.new("SET_AnimeBackdrop")
        backdrop.data.materials.append(mat)
    mat = backdrop.data.materials[0]

    # Ensure node-based shader
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    # Build a clean node setup: Image Texture -> Principled BSDF -> Output
    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    img_node = nt.nodes.new("ShaderNodeTexImage")

    # Layout for readability if user opens the shader editor
    out_node.location = (300, 0)
    bsdf.location = (0, 0)
    img_node.location = (-350, 0)

    # Load the image
    try:
        img = bpy.data.images.load(str(image_path), check_existing=True)
    except Exception as e:
        print(f"❌ Could not load image '{image_path}': {e}")
        return False
    img_node.image = img

    # Hook up nodes
    nt.links.new(img_node.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs[0], out_node.inputs[0])

    # Add slight self-emission so the backdrop reads even in dim talk-show lighting
    for em_name in ("Emission Color", "Emission"):
        if em_name in bsdf.inputs:
            nt.links.new(img_node.outputs["Color"], bsdf.inputs[em_name])
            break
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 0.25

    bsdf.inputs["Roughness"].default_value = 0.85

    print(f"✅ Applied '{image_path.name}' to {BACKDROP_OBJECT_NAME}")
    print(f"   ({img.size[0]}x{img.size[1]} pixels)")
    return True


# ============================================================
# MAIN
# ============================================================

def main():
    print("\n" + "=" * 60)
    print("APPLY ANIME BACKDROP")
    print("=" * 60)
    print(f"📁 Looking in: {IMAGE_DIR}")

    img = find_image_in_folder()
    if img is None:
        return
    print(f"🎯 Selected: {img.name}\n")

    if apply_image_to_backdrop(img):
        print("\n🌸 Done! Set viewport shading to 'Material Preview' (3rd")
        print("   icon top-right of viewport) to see your backdrop in 3D.\n")


if __name__ == "__main__":
    main()
