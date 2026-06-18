"""
J6 v2.3 — Detect bookshelves too; banner above both backdrop AND books.

v2.3 changes (from v2.2):
  - DETECT BOOKSHELVES too — banner placed above the tallest of
    (backdrop, bookshelves) instead of just backdrop
  - Configurable BANNER_OFFSET_ABOVE for fine-tuning
  - All v2.2 features preserved

This script does NOT touch avatar positions. If arms appear floating below
the table after this script, the avatars need to be RAISED separately
(re-run adjust_avatar_heights.py with bigger Z values).
"""

import bpy
import math
import mathutils


# ============================================================
# CONFIG (manual defaults — used if auto-detect fails)
# ============================================================

AVATAR_X_POSITIONS = {"CLAUDIO": -1.80, "CHATTY": -0.60,
                      "GEMI": 0.60, "GRON": 1.80}

# Fallback values (only used if auto-detection fails)
FALLBACK_TABLE_TOP_Z = 1.20
FALLBACK_TABLE_FRONT_Y = -0.40
FALLBACK_TABLE_BACK_Y = 0.30
FALLBACK_BACK_WALL_Y = 2.50
FALLBACK_LEFT_WALL_X = -3.50
FALLBACK_RIGHT_WALL_X = 3.50
FALLBACK_BACKDROP_TOP_Z = 2.70

# Tune banner placement: extra clearance above backdrop/bookshelves
BANNER_OFFSET_ABOVE = 0.60    # Bumped 0.20 → 0.60 to clear bookshelves

SHOW_NAME = "Just AI Talks"
PREFIX = "Decor_"


# ============================================================
# MODERN STUDIO PALETTE (gris/blanc/bleu)
# ============================================================

COLOR_WALNUT = (0.15, 0.17, 0.20, 1)            # charcoal — wall panels, banner BG
COLOR_LEATHER_BROWN = (0.20, 0.22, 0.25, 1)     # graphite — accents
COLOR_LEATHER_BURGUNDY = (0.10, 0.18, 0.35, 1)  # navy blue — notebooks
COLOR_BRASS = (0.55, 0.60, 0.68, 1)             # brushed steel — banner, on-air frames
COLOR_NAMEPLATE_GOLD = (0.85, 0.65, 0.30, 1)    # warm brass — nameplates only (per user)
COLOR_BRASS_BRIGHT = (0.30, 0.55, 0.95, 1)      # electric blue — banner text (emissive)
COLOR_CREAM = (0.95, 0.96, 0.97, 1)             # white — mugs
COLOR_TERRACOTTA = (0.75, 0.78, 0.82, 1)        # light gray — plant pots
COLOR_PLANT_GREEN = (0.25, 0.40, 0.38, 1)       # sage — light leaves
COLOR_PLANT_GREEN_DARK = (0.15, 0.25, 0.25, 1)  # dark sage — dark leaves
COLOR_RED_GLOW = (0.90, 0.10, 0.05, 1)          # red — ON AIR sign (kept)


# ============================================================
# AUTO-DETECTION
# ============================================================

def get_world_bounds(obj):
    """Get world-space bounding box (min_xyz, max_xyz)."""
    corners = [obj.matrix_world @ mathutils.Vector(c) for c in obj.bound_box]
    return {
        'top_z': max(c.z for c in corners),
        'bottom_z': min(c.z for c in corners),
        'front_y': min(c.y for c in corners),
        'back_y': max(c.y for c in corners),
        'left_x': min(c.x for c in corners),
        'right_x': max(c.x for c in corners),
    }


def find_object_by_keywords(keywords, type_filter='MESH'):
    """Find first mesh object whose name contains any keyword."""
    for obj in bpy.data.objects:
        if type_filter and obj.type != type_filter:
            continue
        if any(kw.lower() in obj.name.lower() for kw in keywords):
            return obj
    return None


def detect_scene_positions():
    """Auto-detect table, backdrop, walls. Returns dict with key positions."""
    pos = {}

    # Table
    table = find_object_by_keywords(['table', 'walnut'])
    if table:
        b = get_world_bounds(table)
        pos['table_top_z'] = b['top_z']
        pos['table_front_y'] = b['front_y']
        pos['table_back_y'] = b['back_y']
        print(f"  📏 Table '{table.name}': top_z={b['top_z']:.2f}, "
              f"front_y={b['front_y']:.2f}, back_y={b['back_y']:.2f}")
    else:
        pos['table_top_z'] = FALLBACK_TABLE_TOP_Z
        pos['table_front_y'] = FALLBACK_TABLE_FRONT_Y
        pos['table_back_y'] = FALLBACK_TABLE_BACK_Y
        print(f"  ⚠️  No table found, using fallback (top_z={FALLBACK_TABLE_TOP_Z})")

    # Anime backdrop
    backdrop = find_object_by_keywords(['backdrop', 'anime', 'screen'])
    if backdrop:
        b = get_world_bounds(backdrop)
        pos['backdrop_top_z'] = b['top_z']
        pos['backdrop_bottom_z'] = b['bottom_z']
        pos['backdrop_y'] = (b['front_y'] + b['back_y']) / 2
        print(f"  📺 Backdrop '{backdrop.name}': top_z={b['top_z']:.2f}, "
              f"bottom_z={b['bottom_z']:.2f}")
    else:
        pos['backdrop_top_z'] = FALLBACK_BACKDROP_TOP_Z
        pos['backdrop_bottom_z'] = 1.70
        pos['backdrop_y'] = FALLBACK_BACK_WALL_Y - 0.10
        print(f"  ⚠️  No backdrop found, banner placed at fallback z")

    # Walls (try to find back wall)
    back_wall = find_object_by_keywords(['wall_back', 'back_wall', 'backwall'])
    if back_wall:
        b = get_world_bounds(back_wall)
        pos['back_wall_y'] = (b['front_y'] + b['back_y']) / 2
        print(f"  🧱 Back wall '{back_wall.name}': y={pos['back_wall_y']:.2f}")
    else:
        pos['back_wall_y'] = FALLBACK_BACK_WALL_Y

    pos['left_wall_x'] = FALLBACK_LEFT_WALL_X
    pos['right_wall_x'] = FALLBACK_RIGHT_WALL_X

    # Bookshelves — banner must clear them too
    bookshelf_top_z = 0
    bookshelf_count = 0
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        nlow = obj.name.lower()
        if any(kw in nlow for kw in ['bookshelf', 'shelf', 'bookcase']):
            b = get_world_bounds(obj)
            bookshelf_top_z = max(bookshelf_top_z, b['top_z'])
            bookshelf_count += 1
    if bookshelf_count > 0:
        pos['bookshelf_top_z'] = bookshelf_top_z
        print(f"  📚 Found {bookshelf_count} bookshelf(s), top_z={bookshelf_top_z:.2f}")
    else:
        pos['bookshelf_top_z'] = 0  # no shelves to clear
        print(f"  📚 No bookshelves detected")

    # Highest obstacle for banner = max of backdrop and bookshelves
    pos['banner_clearance_z'] = max(pos['backdrop_top_z'],
                                     pos['bookshelf_top_z'])

    return pos


# ============================================================
# CLEANUP
# ============================================================

def cleanup_decor():
    to_remove = [obj.name for obj in bpy.data.objects
                 if obj.name.startswith(PREFIX)]
    for name in to_remove:
        obj = bpy.data.objects.get(name)
        if obj:
            bpy.data.objects.remove(obj, do_unlink=True)
    for collection in [bpy.data.curves, bpy.data.materials,
                       bpy.data.meshes, bpy.data.lights]:
        orphans = [item for item in collection
                   if item.users == 0 and item.name.startswith(PREFIX)]
        for o in orphans:
            collection.remove(o)
    print(f"  🧹 Cleaned {len(to_remove)} previous decor objects")


# ============================================================
# TEXTURED MATERIAL FACTORY
# ============================================================

def make_material(name, base_color=(1, 1, 1, 1), texture_type='PLAIN',
                  metallic=0, roughness=0.5,
                  emission_color=None, emission_strength=0):
    name = PREFIX + name + "_mat"
    existing = bpy.data.materials.get(name)
    if existing:
        bpy.data.materials.remove(existing)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Base Color"].default_value = base_color

    if emission_color:
        for emi_key in ("Emission Color", "Emission"):
            if emi_key in bsdf.inputs:
                bsdf.inputs[emi_key].default_value = emission_color
                break
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength

    if texture_type == 'PLAIN':
        return mat

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1200, 0)
    mapping = nodes.new("ShaderNodeMapping")
    mapping.location = (-1000, 0)
    links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])

    if texture_type == 'WOOD':
        wave = nodes.new("ShaderNodeTexWave")
        wave.location = (-800, 100)
        wave.inputs["Scale"].default_value = 3.0
        wave.inputs["Distortion"].default_value = 2.0
        wave.inputs["Detail"].default_value = 8.0
        links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.location = (-500, 100)
        ramp.color_ramp.elements[0].color = (
            base_color[0]*0.6, base_color[1]*0.6, base_color[2]*0.6, 1)
        ramp.color_ramp.elements[1].color = (
            base_color[0]*1.3, base_color[1]*1.2, base_color[2]*1.0, 1)
        links.new(wave.outputs["Color"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        bump = nodes.new("ShaderNodeBump")
        bump.location = (-200, -200)
        bump.inputs["Strength"].default_value = 0.25
        links.new(wave.outputs["Color"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif texture_type == 'BRASS':
        noise = nodes.new("ShaderNodeTexNoise")
        noise.location = (-800, 100)
        noise.inputs["Scale"].default_value = 40.0
        noise.inputs["Detail"].default_value = 8.0
        links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.location = (-500, 100)
        ramp.color_ramp.elements[0].color = (
            base_color[0]*0.85, base_color[1]*0.80, base_color[2]*0.70, 1)
        ramp.color_ramp.elements[1].color = base_color
        links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        bump = nodes.new("ShaderNodeBump")
        bump.location = (-200, -200)
        bump.inputs["Strength"].default_value = 0.07
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif texture_type == 'CERAMIC':
        noise = nodes.new("ShaderNodeTexNoise")
        noise.location = (-800, 100)
        noise.inputs["Scale"].default_value = 80.0
        noise.inputs["Detail"].default_value = 2.0
        links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        bump = nodes.new("ShaderNodeBump")
        bump.location = (-200, -200)
        bump.inputs["Strength"].default_value = 0.02
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif texture_type == 'LEATHER':
        voronoi = nodes.new("ShaderNodeTexVoronoi")
        voronoi.location = (-800, 100)
        voronoi.inputs["Scale"].default_value = 70.0
        voronoi.feature = 'F1'
        links.new(mapping.outputs["Vector"], voronoi.inputs["Vector"])
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.location = (-500, 100)
        ramp.color_ramp.elements[0].color = (
            base_color[0]*0.6, base_color[1]*0.6, base_color[2]*0.6, 1)
        ramp.color_ramp.elements[1].color = base_color
        links.new(voronoi.outputs["Distance"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        bump = nodes.new("ShaderNodeBump")
        bump.location = (-200, -200)
        bump.inputs["Strength"].default_value = 0.4
        links.new(voronoi.outputs["Distance"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif texture_type == 'TERRACOTTA':
        noise = nodes.new("ShaderNodeTexNoise")
        noise.location = (-800, 100)
        noise.inputs["Scale"].default_value = 20.0
        noise.inputs["Detail"].default_value = 6.0
        links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.location = (-500, 100)
        ramp.color_ramp.elements[0].color = (
            base_color[0]*0.7, base_color[1]*0.7, base_color[2]*0.7, 1)
        ramp.color_ramp.elements[1].color = (
            base_color[0]*1.2, base_color[1]*1.1, base_color[2]*1.0, 1)
        links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        bump = nodes.new("ShaderNodeBump")
        bump.location = (-200, -200)
        bump.inputs["Strength"].default_value = 0.5
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


# ============================================================
# PRIMITIVE HELPERS
# ============================================================

def add_text(name, body, location, rotation=(0,0,0), size=0.2,
             material=None, extrude=0.02, bevel=0.003):
    curve = bpy.data.curves.new(name + "_curve", "FONT")
    curve.body = body
    curve.size = size
    curve.align_x = 'CENTER'
    curve.align_y = 'CENTER'
    curve.extrude = extrude
    if bevel > 0:
        curve.bevel_depth = bevel
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rotation
    if material:
        obj.data.materials.append(material)
    return obj


def add_cube(name, location, scale, rotation=(0,0,0), material=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    if material:
        obj.data.materials.clear()
        obj.data.materials.append(material)
    return obj


def add_cylinder(name, location, radius, depth, rotation=(0,0,0),
                 material=None, vertices=24):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices, radius=radius, depth=depth,
        location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    if material:
        obj.data.materials.clear()
        obj.data.materials.append(material)
    return obj


def add_torus(name, location, radius_major, radius_minor, rotation=(0,0,0),
              material=None):
    bpy.ops.mesh.primitive_torus_add(
        location=location, rotation=rotation,
        major_radius=radius_major, minor_radius=radius_minor,
        major_segments=20, minor_segments=8)
    obj = bpy.context.active_object
    obj.name = name
    if material:
        obj.data.materials.clear()
        obj.data.materials.append(material)
    return obj


def add_sphere(name, location, radius, material=None, subdivisions=2,
               scale=(1,1,1)):
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=subdivisions, radius=radius, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    if material:
        obj.data.materials.clear()
        obj.data.materials.append(material)
    return obj


def add_light(name, location, light_type='AREA', energy=100, color=(1,1,1),
              rotation=(0,0,0), size=1.0):
    light_data = bpy.data.lights.new(PREFIX + name + "_data", type=light_type)
    light_data.energy = energy
    light_data.color = color
    if hasattr(light_data, 'size'):
        light_data.size = size
    obj = bpy.data.objects.new(name, light_data)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rotation
    return obj


# ============================================================
# DECOR
# ============================================================

def add_studio_banner(pos):
    """Banner placed ABOVE the detected backdrop, so it's NOT hidden."""
    bg_mat = make_material("BannerBG", base_color=COLOR_WALNUT,
                           texture_type='WOOD', metallic=0.05, roughness=0.5)
    frame_mat = make_material("BannerFrame", base_color=COLOR_BRASS,
                              texture_type='BRASS', metallic=0.85, roughness=0.3)
    text_mat = make_material("BannerText", base_color=COLOR_BRASS_BRIGHT,
                             texture_type='BRASS', metallic=0.9, roughness=0.2,
                             emission_color=COLOR_BRASS_BRIGHT,
                             emission_strength=2.0)

    # Place ABOVE the tallest obstacle (backdrop OR bookshelves)
    banner_z = pos['banner_clearance_z'] + BANNER_OFFSET_ABOVE
    banner_y = pos['back_wall_y'] - 0.10
    print(f"  📜 Banner z={banner_z:.2f} (clearance={pos['banner_clearance_z']:.2f} + offset={BANNER_OFFSET_ABOVE})")

    add_cube(PREFIX + "Banner_BG",
             location=(0, banner_y, banner_z),
             scale=(5.0, 0.06, 0.45), material=bg_mat)
    add_cube(PREFIX + "Banner_FT", (0, banner_y - 0.01, banner_z + 0.24),
             (5.10, 0.04, 0.06), material=frame_mat)
    add_cube(PREFIX + "Banner_FB", (0, banner_y - 0.01, banner_z - 0.24),
             (5.10, 0.04, 0.06), material=frame_mat)
    add_cube(PREFIX + "Banner_FL", (-2.55, banner_y - 0.01, banner_z),
             (0.05, 0.04, 0.50), material=frame_mat)
    add_cube(PREFIX + "Banner_FR", (2.55, banner_y - 0.01, banner_z),
             (0.05, 0.04, 0.50), material=frame_mat)

    add_text(PREFIX + "Banner_Text", SHOW_NAME,
             location=(0, banner_y - 0.08, banner_z - 0.02),
             rotation=(math.pi/2, 0, 0),
             size=0.32, material=text_mat,
             extrude=0.03, bevel=0.006)
    print(f"     ✅ '{SHOW_NAME}' on textured wood + brass plaque")


def add_nameplates(pos):
    """Brass nameplates on detected table front edge."""
    base_mat = make_material("NameBase", base_color=COLOR_WALNUT,
                             texture_type='WOOD', metallic=0.1, roughness=0.4)
    plate_mat = make_material("NamePlate", base_color=COLOR_NAMEPLATE_GOLD,
                              texture_type='BRASS', metallic=0.9, roughness=0.2)
    text_mat = make_material("NameText", base_color=COLOR_WALNUT,
                             texture_type='PLAIN', roughness=0.4)

    table_top = pos['table_top_z']
    # Position: just inside the front edge, on table surface
    plate_y = pos['table_front_y'] + 0.08
    plate_z_base = table_top + 0.03   # sitting on table

    for name, x in AVATAR_X_POSITIONS.items():
        add_cube(PREFIX + f"NameBase_{name}",
                 location=(x, plate_y, plate_z_base),
                 scale=(0.55, 0.12, 0.06), material=base_mat)
        add_cube(PREFIX + f"NamePlate_{name}",
                 location=(x, plate_y - 0.05, plate_z_base + 0.05),
                 scale=(0.50, 0.006, 0.10),
                 rotation=(math.radians(-20), 0, 0),
                 material=plate_mat)
        add_text(PREFIX + f"NameText_{name}", name,
                 location=(x, plate_y - 0.065, plate_z_base + 0.05),
                 rotation=(math.radians(70), 0, 0),
                 size=0.07, material=text_mat,
                 extrude=0.003, bevel=0)
    print(f"  🏷️  4 nameplates on table front (z={plate_z_base:.2f})")


def add_coffee_mugs(pos):
    """Ceramic mugs sitting on detected table top."""
    mug_mat = make_material("Mug", base_color=COLOR_CREAM,
                            texture_type='CERAMIC', metallic=0.05, roughness=0.4)
    coffee_mat = make_material("Coffee", base_color=(0.15, 0.07, 0.03, 1),
                               texture_type='PLAIN', roughness=0.3)

    table_top = pos['table_top_z']
    mug_z = table_top + 0.05      # cylinder center, bottom touches table
    mug_y = (pos['table_front_y'] + pos['table_back_y']) / 2  # middle of table

    for name, x in AVATAR_X_POSITIONS.items():
        mug_x = x + 0.35
        add_cylinder(PREFIX + f"Mug_{name}",
                     (mug_x, mug_y, mug_z),
                     radius=0.045, depth=0.10, material=mug_mat)
        add_torus(PREFIX + f"MugHandle_{name}",
                  (mug_x + 0.055, mug_y, mug_z),
                  radius_major=0.025, radius_minor=0.007,
                  rotation=(0, math.pi/2, 0), material=mug_mat)
        add_cylinder(PREFIX + f"Coffee_{name}",
                     (mug_x, mug_y, mug_z + 0.035),
                     radius=0.042, depth=0.005, material=coffee_mat)
    print(f"  ☕ 4 mugs on table (z={mug_z:.2f})")


def add_notebooks(pos):
    """Leather notebooks on detected table top."""
    mat = make_material("Notebook", base_color=COLOR_LEATHER_BURGUNDY,
                        texture_type='LEATHER', metallic=0.05, roughness=0.6)
    table_top = pos['table_top_z']
    book_z = table_top + 0.013
    book_y = (pos['table_front_y'] + pos['table_back_y']) / 2

    for name, x in AVATAR_X_POSITIONS.items():
        add_cube(PREFIX + f"Notebook_{name}",
                 location=(x - 0.28, book_y, book_z),
                 scale=(0.18, 0.26, 0.025),
                 rotation=(0, 0, math.radians(8)), material=mat)
    print(f"  📓 4 notebooks on table (z={book_z:.2f})")


def add_plants(pos):
    """Potted plants in corners (on floor)."""
    pot_mat = make_material("Pot", base_color=COLOR_TERRACOTTA,
                            texture_type='TERRACOTTA', roughness=0.7)
    leaf_mat = make_material("Leaf", base_color=COLOR_PLANT_GREEN,
                             texture_type='PLAIN', roughness=0.4)
    leaf_dark_mat = make_material("LeafDark", base_color=COLOR_PLANT_GREEN_DARK,
                                  texture_type='PLAIN', roughness=0.4)

    x_l, y_l = pos['left_wall_x'] + 0.45, pos['table_front_y'] - 0.5
    add_cylinder(PREFIX + "Pot_L", (x_l, y_l, 0.25),
                 radius=0.22, depth=0.50, material=pot_mat)
    for i, (z_off, r, scale) in enumerate([
        (0.62, 0.28, (1.2, 1.2, 0.7)),
        (0.85, 0.22, (1.0, 1.0, 0.8)),
        (1.05, 0.16, (0.9, 0.9, 0.9)),
    ]):
        mat = leaf_mat if i % 2 == 0 else leaf_dark_mat
        add_sphere(PREFIX + f"PlantL_{i}",
                   (x_l + (i*0.03 - 0.03), y_l + (i*0.02 - 0.02), z_off),
                   radius=r, material=mat, scale=scale)

    x_r, y_r = pos['right_wall_x'] - 0.45, pos['table_front_y'] - 0.5
    add_cylinder(PREFIX + "Pot_R", (x_r, y_r, 0.18),
                 radius=0.18, depth=0.36, material=pot_mat)
    add_sphere(PREFIX + "PlantR_0", (x_r, y_r, 0.45),
               radius=0.25, material=leaf_mat, scale=(1.0, 1.0, 0.6))
    add_sphere(PREFIX + "PlantR_1", (x_r - 0.10, y_r + 0.05, 0.50),
               radius=0.15, material=leaf_dark_mat, scale=(1.0, 1.0, 0.7))
    add_sphere(PREFIX + "PlantR_2", (x_r + 0.12, y_r - 0.03, 0.52),
               radius=0.13, material=leaf_mat, scale=(1.0, 1.0, 0.7))
    print(f"  🌿 2 plants in corners")


def add_on_air_sign(pos):
    """ON AIR sign on right wall."""
    bg_mat = make_material("OnAirBG", base_color=(0.05, 0.05, 0.05, 1),
                           texture_type='BRASS', roughness=0.4, metallic=0.3)
    frame_mat = make_material("OnAirFrame", base_color=COLOR_BRASS,
                              texture_type='BRASS', metallic=0.85, roughness=0.3)
    text_mat = make_material("OnAirText", base_color=(1, 0.2, 0.2, 1),
                             texture_type='PLAIN',
                             emission_color=COLOR_RED_GLOW,
                             emission_strength=10.0)

    sign_x = pos['right_wall_x'] - 0.06
    sign_y, sign_z = 0.6, 2.40

    add_cube(PREFIX + "OnAir_BG", (sign_x, sign_y, sign_z),
             (0.08, 0.70, 0.25), material=bg_mat)
    add_cube(PREFIX + "OnAir_FT", (sign_x, sign_y, sign_z + 0.13),
             (0.08, 0.74, 0.02), material=frame_mat)
    add_cube(PREFIX + "OnAir_FB", (sign_x, sign_y, sign_z - 0.13),
             (0.08, 0.74, 0.02), material=frame_mat)
    add_text(PREFIX + "OnAir_Text", "ON AIR",
             location=(sign_x - 0.06, sign_y, sign_z),
             rotation=(math.pi/2, 0, -math.pi/2),
             size=0.13, material=text_mat,
             extrude=0.015, bevel=0.002)
    print(f"  🔴 'ON AIR' sign")


def add_warm_lighting(pos):
    """Cool studio rim lights + accent spots (function kept named for compat)."""
    cool_color = (0.85, 0.92, 1.0)  # cool white, slight blue
    rim_z = pos['table_top_z'] + 1.20

    for name, x in AVATAR_X_POSITIONS.items():
        add_light(PREFIX + f"RimLight_{name}",
                  location=(x, pos['back_wall_y'] - 0.8, rim_z),
                  light_type='AREA', energy=80, color=cool_color,
                  rotation=(math.radians(135), 0, 0), size=0.7)
    add_light(PREFIX + "BannerSpot",
              location=(0, pos['back_wall_y'] - 1.0,
                        pos['backdrop_top_z'] + 0.5),
              light_type='SPOT', energy=120,
              color=(0.90, 0.95, 1.0),
              rotation=(math.radians(120), 0, 0))
    add_light(PREFIX + "OnAirSpot",
              location=(pos['right_wall_x'] - 0.8, 0.6, 2.80),
              light_type='SPOT', energy=60,
              color=(1.0, 0.85, 0.65),
              rotation=(math.radians(110), 0, math.radians(-90)))
    print(f"  💡 4 cool rim lights + banner spot + on-air warm spot")


# ============================================================
# MAIN
# ============================================================

def main():
    print("\n" + "=" * 60)
    print("J6 v2.3 — COZY LIBRARY DECOR (banner above bookshelves)")
    print("=" * 60 + "\n")

    cleanup_decor()
    print()

    print("🔍 Detecting scene positions:")
    pos = detect_scene_positions()
    print()

    print("🎬 Adding decor:")
    add_studio_banner(pos)
    add_nameplates(pos)
    add_coffee_mugs(pos)
    add_notebooks(pos)
    add_plants(pos)
    add_on_air_sign(pos)
    add_warm_lighting(pos)

    print("\n✅ Decor enhancement complete!")
    print(f"\n📊 Used positions:")
    print(f"   - Table top z: {pos['table_top_z']:.2f}")
    print(f"   - Backdrop top z: {pos['backdrop_top_z']:.2f}")
    print(f"   - Bookshelf top z: {pos['bookshelf_top_z']:.2f}")
    print(f"   - Banner z: {pos['banner_clearance_z'] + BANNER_OFFSET_ABOVE:.2f}")
    print(f"   - Back wall y: {pos['back_wall_y']:.2f}")
    print(f"\n💡 To raise banner more: increase BANNER_OFFSET_ABOVE (currently {BANNER_OFFSET_ABOVE})")
    print(f"\n⚠️  IMPORTANT — if avatar hands appear floating:")
    print(f"     The avatars need to be RAISED to table level ({pos['table_top_z']:.2f}m).")
    print(f"     Re-run adjust_avatar_heights.py with higher Z values.\n")


if __name__ == "__main__":
    main()
