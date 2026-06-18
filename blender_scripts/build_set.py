"""
J6 — Build the classic-talk-show set with anime backdrop.

Adds to the existing scene:
  - Wood floor + back wall + side walls (warm dark wood look)
  - Bookshelves with colorful book spines
  - Large central anime/manga backdrop (placeholder — see SWAP IMAGE below)
  - Long podcast table in front of avatars (chest height, hides legs)
  - 4 leather chair backs visible behind each avatar
  - 4 podcast microphones in front of each avatar
  - Warm tungsten ambient lighting
  - Camera repositioned for chest-up framing

The avatars technically still stand — the chest-height table occludes their
legs, giving the "seated at podcast desk" look. This is the standard talk-show
trick (Fallon, Conan, etc.) and avoids breaking the lip-sync by bending bones.

USAGE:
  - Run AFTER setup_scene, apply_lipsync, apply_orchestration
  - Re-runnable: clears previously-built set objects (prefixed "SET_") first

SWAP THE ANIME IMAGE:
  After running this once, you can replace the anime backdrop:
   1. Find "SET_AnimeBackdrop" in the Outliner.
   2. Material Properties > scroll to Base Color > click the yellow dot >
      Image Texture > Open > pick your anime PNG/JPG.
"""

import bpy
import math
import random
from mathutils import Vector


# ============================================================
# CONFIG
# ============================================================

# Avatar positions assumed from setup_scene.py (SPACING=1.2)
AVATAR_XS = [-1.80, -0.60, 0.60, 1.80]
AVATAR_Y = 0.0           # avatars at Y=0
AVATAR_FACING_Y = -1.0   # negative Y is in front of avatars (camera side)

# Table
TABLE_HEIGHT = 1.10
TABLE_WIDTH = 4.8        # spans all 4 avatars + margin
TABLE_DEPTH = 0.85
TABLE_FRONT_Y = -0.55    # in front of avatars

# Chair backs (behind avatars)
CHAIR_BACK_HEIGHT = 1.85
CHAIR_BACK_WIDTH = 0.75
CHAIR_BACK_DEPTH = 0.12
CHAIR_BACK_Y = 0.30      # slightly behind avatars

# Floor + walls
FLOOR_SIZE = 12.0
WALL_HEIGHT = 4.5
BACK_WALL_Y = 1.6        # behind chair backs

# Microphones
MIC_HEIGHT = 0.25         # shorter stand so mics don't cover faces
MIC_STAND_RADIUS = 0.018
MIC_HEAD_RADIUS = 0.045   # smaller head

# Anime backdrop dimensions (mounted on back wall)
ANIME_BACKDROP_W = 4.0
ANIME_BACKDROP_H = 2.5
ANIME_BACKDROP_Z = 2.5

# Camera adjustment for chest-up framing
CAMERA_POSITION = (0.0, -3.8, 1.55)
CAMERA_TARGET_Z = 1.45   # head level

# All our set objects get this prefix for easy cleanup
SET_PREFIX = "SET_"


# ============================================================
# CLEANUP
# ============================================================

def clear_existing_set():
    """Remove objects from a previous run."""
    n = 0
    for obj in list(bpy.data.objects):
        if obj.name.startswith(SET_PREFIX):
            bpy.data.objects.remove(obj, do_unlink=True)
            n += 1
    # Also clean orphan materials we made
    for mat in list(bpy.data.materials):
        if mat.name.startswith(SET_PREFIX):
            bpy.data.materials.remove(mat)
    if n > 0:
        print(f"   🧹 Cleared {n} previous set objects")


# ============================================================
# MATERIALS — procedural Principled BSDF setups
# ============================================================

def make_material(name, base_color, roughness=0.5, metallic=0.0,
                  emission=None, specular=0.5):
    """Create or reuse a Principled BSDF material."""
    mat_name = SET_PREFIX + name
    mat = bpy.data.materials.get(mat_name)
    if mat is None:
        mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    # Remove existing nodes
    nt.nodes.clear()
    # Output + principled
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])

    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    # "Specular" got renamed across Blender versions; handle gracefully
    for spec_name in ("Specular IOR Level", "Specular"):
        if spec_name in bsdf.inputs:
            bsdf.inputs[spec_name].default_value = specular
            break
    if emission is not None:
        for em_name in ("Emission Color", "Emission"):
            if em_name in bsdf.inputs:
                bsdf.inputs[em_name].default_value = (*emission, 1.0)
                break
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 1.0
    return mat


def make_gradient_material(name, color_top, color_bottom):
    """Anime-backdrop placeholder: vertical gradient via ColorRamp."""
    mat_name = SET_PREFIX + name
    mat = bpy.data.materials.get(mat_name)
    if mat is None:
        mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")

    # Vertical gradient (Z axis on a Y-facing plane uses Y of generated coord)
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs[0], out.inputs[0])

    # Set the two ramp stops
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*color_bottom, 1.0)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (*color_top, 1.0)

    bsdf.inputs["Roughness"].default_value = 0.85
    # Slight self-emission so the backdrop reads even in dim lighting
    for em_name in ("Emission Color", "Emission"):
        if em_name in bsdf.inputs:
            mid = ((color_top[0] + color_bottom[0]) / 2,
                   (color_top[1] + color_bottom[1]) / 2,
                   (color_top[2] + color_bottom[2]) / 2)
            bsdf.inputs[em_name].default_value = (*mid, 1.0)
            break
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 0.3

    return mat


# ============================================================
# OBJECT BUILDERS
# ============================================================

def add_floor():
    bpy.ops.mesh.primitive_plane_add(size=FLOOR_SIZE, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = SET_PREFIX + "Floor"
    mat = make_material("WoodFloor", (0.18, 0.10, 0.06), roughness=0.55)
    obj.data.materials.append(mat)
    return obj


def add_back_wall():
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, BACK_WALL_Y, WALL_HEIGHT / 2))
    obj = bpy.context.active_object
    obj.name = SET_PREFIX + "BackWall"
    obj.scale = (FLOOR_SIZE, WALL_HEIGHT, 1)
    obj.rotation_euler = (math.radians(90), 0, 0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    mat = make_material("DarkWood", (0.10, 0.06, 0.04), roughness=0.65)
    obj.data.materials.append(mat)
    return obj


def add_side_walls():
    walls = []
    for side_x in (-FLOOR_SIZE / 2, FLOOR_SIZE / 2):
        bpy.ops.mesh.primitive_plane_add(
            size=1,
            location=(side_x, BACK_WALL_Y / 2, WALL_HEIGHT / 2),
        )
        obj = bpy.context.active_object
        obj.name = SET_PREFIX + ("SideWallL" if side_x < 0 else "SideWallR")
        obj.scale = (abs(BACK_WALL_Y) + FLOOR_SIZE / 2, WALL_HEIGHT, 1)
        obj.rotation_euler = (math.radians(90), 0, math.radians(90))
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        mat = make_material("DarkWood", (0.10, 0.06, 0.04), roughness=0.65)
        obj.data.materials.append(mat)
        walls.append(obj)
    return walls


def add_bookshelf_books():
    """Add colorful book spines along the back wall (left and right of backdrop)."""
    palette = [
        (0.55, 0.10, 0.10),  # burgundy
        (0.15, 0.25, 0.45),  # navy
        (0.45, 0.35, 0.15),  # mustard
        (0.30, 0.20, 0.40),  # plum
        (0.10, 0.30, 0.20),  # forest
        (0.50, 0.40, 0.30),  # tan
        (0.20, 0.10, 0.05),  # dark brown
        (0.55, 0.45, 0.20),  # gold
    ]
    rng = random.Random(42)  # deterministic for re-runs
    book_objs = []

    # Two shelves on each side of the backdrop, at two heights
    shelf_ys = [BACK_WALL_Y - 0.05]   # just in front of back wall
    shelf_zs = [1.2, 2.8]
    # X ranges to avoid the central anime backdrop area
    backdrop_half = ANIME_BACKDROP_W / 2
    side_segments = [
        (-FLOOR_SIZE / 2 + 0.3, -backdrop_half - 0.4),  # left
        (backdrop_half + 0.4, FLOOR_SIZE / 2 - 0.3),    # right
    ]

    book_w_range = (0.10, 0.18)
    book_h_range = (0.25, 0.45)
    book_depth = 0.18

    for shelf_y in shelf_ys:
        for shelf_z in shelf_zs:
            for (x_start, x_end) in side_segments:
                x = x_start
                while x < x_end - 0.05:
                    w = rng.uniform(*book_w_range)
                    h = rng.uniform(*book_h_range)
                    if x + w > x_end:
                        break
                    bpy.ops.mesh.primitive_cube_add(
                        size=1,
                        location=(x + w / 2, shelf_y, shelf_z + h / 2),
                    )
                    obj = bpy.context.active_object
                    obj.name = SET_PREFIX + f"Book_{len(book_objs):03d}"
                    obj.scale = (w, book_depth, h)
                    bpy.ops.object.transform_apply(scale=True)
                    color = rng.choice(palette)
                    mat = make_material(
                        f"Book_{len(book_objs):03d}",
                        color, roughness=0.7
                    )
                    obj.data.materials.append(mat)
                    book_objs.append(obj)
                    x += w + 0.005   # tiny gap

    return book_objs


def add_anime_backdrop():
    """Big plane on back wall with placeholder anime-style gradient."""
    bpy.ops.mesh.primitive_plane_add(
        size=1,
        location=(0, BACK_WALL_Y - 0.02, ANIME_BACKDROP_Z),
    )
    obj = bpy.context.active_object
    obj.name = SET_PREFIX + "AnimeBackdrop"
    obj.scale = (ANIME_BACKDROP_W, 1, ANIME_BACKDROP_H)
    obj.rotation_euler = (math.radians(90), 0, 0)
    bpy.ops.object.transform_apply(rotation=True, scale=True)
    # Anime-y pink/sky-blue gradient as placeholder
    mat = make_gradient_material(
        "AnimeBackdrop",
        color_top=(0.55, 0.75, 0.95),     # sky blue
        color_bottom=(0.95, 0.65, 0.75),  # cherry-blossom pink
    )
    obj.data.materials.append(mat)
    return obj


def add_table():
    bpy.ops.mesh.primitive_cube_add(
        size=1,
        location=(0, TABLE_FRONT_Y, TABLE_HEIGHT / 2),
    )
    obj = bpy.context.active_object
    obj.name = SET_PREFIX + "Table"
    obj.scale = (TABLE_WIDTH, TABLE_DEPTH, TABLE_HEIGHT)
    bpy.ops.object.transform_apply(scale=True)
    mat = make_material("Walnut", (0.14, 0.08, 0.05), roughness=0.35)
    obj.data.materials.append(mat)

    # Tabletop (slightly lighter strip on top)
    bpy.ops.mesh.primitive_cube_add(
        size=1,
        location=(0, TABLE_FRONT_Y, TABLE_HEIGHT + 0.012),
    )
    top = bpy.context.active_object
    top.name = SET_PREFIX + "TableTop"
    top.scale = (TABLE_WIDTH + 0.05, TABLE_DEPTH + 0.05, 0.025)
    bpy.ops.object.transform_apply(scale=True)
    top_mat = make_material("WalnutTop", (0.22, 0.13, 0.08), roughness=0.25)
    top.data.materials.append(top_mat)

    return obj


def add_chair_backs():
    objs = []
    leather_mat = make_material("Leather", (0.30, 0.10, 0.08),
                                roughness=0.45, specular=0.6)
    for x in AVATAR_XS:
        bpy.ops.mesh.primitive_cube_add(
            size=1,
            location=(x, CHAIR_BACK_Y, CHAIR_BACK_HEIGHT / 2),
        )
        obj = bpy.context.active_object
        obj.name = SET_PREFIX + f"ChairBack_{x:+.2f}"
        obj.scale = (CHAIR_BACK_WIDTH, CHAIR_BACK_DEPTH, CHAIR_BACK_HEIGHT)
        bpy.ops.object.transform_apply(scale=True)
        obj.data.materials.append(leather_mat)
        objs.append(obj)
    return objs


def add_microphones():
    objs = []
    metal_mat = make_material("MicMetal", (0.12, 0.12, 0.14),
                              roughness=0.25, metallic=0.85)
    foam_mat = make_material("MicFoam", (0.05, 0.05, 0.05), roughness=0.95)

    mic_y = TABLE_FRONT_Y + 0.15   # slightly into the table from the front
    mic_base_z = TABLE_HEIGHT + 0.025  # sit on table

    for x in AVATAR_XS:
        # Stand (thin cylinder)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=MIC_STAND_RADIUS,
            depth=MIC_HEIGHT,
            location=(x, mic_y, mic_base_z + MIC_HEIGHT / 2),
        )
        stand = bpy.context.active_object
        stand.name = SET_PREFIX + f"MicStand_{x:+.2f}"
        stand.data.materials.append(metal_mat)
        objs.append(stand)

        # Mic head (sphere)
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=MIC_HEAD_RADIUS,
            location=(x, mic_y, mic_base_z + MIC_HEIGHT + MIC_HEAD_RADIUS * 0.6),
            segments=16, ring_count=8,
        )
        head = bpy.context.active_object
        head.name = SET_PREFIX + f"MicHead_{x:+.2f}"
        head.data.materials.append(foam_mat)
        objs.append(head)

        # Mic base (short cylinder)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.08, depth=0.025,
            location=(x, mic_y, mic_base_z + 0.012),
        )
        base = bpy.context.active_object
        base.name = SET_PREFIX + f"MicBase_{x:+.2f}"
        base.data.materials.append(metal_mat)
        objs.append(base)

    return objs


# ============================================================
# LIGHTING — warm talk-show feel
# ============================================================

def adjust_lighting():
    """Warm tungsten ambient + softer key. Re-tinted, not replaced."""
    warm = (1.00, 0.88, 0.72)
    cool = (0.85, 0.92, 1.00)
    settings = {
        "KeyLight":   (warm,  600),
        "FillLight":  (warm,  300),
        "BackLight":  (cool,  250),
    }
    for name, (color, energy) in settings.items():
        obj = bpy.data.objects.get(name)
        if obj is None or obj.type != "LIGHT":
            continue
        obj.data.color = color
        obj.data.energy = energy

    # World ambient — slight warm tint
    world = bpy.context.scene.world
    if world is not None:
        if not world.use_nodes:
            world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg is None:
            bg = world.node_tree.nodes.new("ShaderNodeBackground")
        bg.inputs["Color"].default_value = (0.05, 0.04, 0.03, 1)
        bg.inputs["Strength"].default_value = 0.4


# ============================================================
# CAMERA — chest-up framing
# ============================================================

def adjust_camera():
    cam = bpy.data.objects.get("PodcastCam")
    if cam is None:
        print("   ⚠️  PodcastCam not found — skipping camera adjust")
        return
    cam.location = Vector(CAMERA_POSITION)
    target = bpy.data.objects.get("CamTarget")
    if target is not None:
        # Reset target Z (J4 will re-keyframe but this is the "rest" pose)
        target.location.z = CAMERA_TARGET_Z


# ============================================================
# MAIN
# ============================================================

def main():
    print("\n" + "=" * 60)
    print("J6 BUILD SET — classic talk show + anime backdrop")
    print("=" * 60)

    clear_existing_set()

    print("🪵 Floor + walls...")
    add_floor()
    add_back_wall()
    add_side_walls()

    print("📚 Bookshelves...")
    n_books = len(add_bookshelf_books())
    print(f"   {n_books} books placed")

    print("🌸 Anime backdrop (placeholder gradient)...")
    add_anime_backdrop()

    print("🪑 Chair backs...")
    add_chair_backs()

    print("🛋️  Podcast table...")
    add_table()

    print("🎙️  Microphones...")
    add_microphones()

    print("💡 Adjusting lighting (warm tungsten)...")
    adjust_lighting()

    print("🎥 Adjusting camera (chest-up framing)...")
    adjust_camera()

    print("\n" + "=" * 60)
    print("✅ Set built.")
    print("=" * 60)
    print("\n🌸 To swap the anime backdrop placeholder with your own image:")
    print("   1. Select 'SET_AnimeBackdrop' in the Outliner")
    print("   2. Material Properties > Base Color > yellow dot > Image Texture")
    print("   3. Open > pick your anime PNG/JPG")
    print("\n🎬 Press Numpad 0 to see the new framing.")
    print("   If the camera framing needs tweaking, edit CAMERA_POSITION")
    print("   at the top of this script and re-run.\n")


if __name__ == "__main__":
    main()
