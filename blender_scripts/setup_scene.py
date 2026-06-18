"""
JOUR 2 — Blender scene setup for AI Debates podcast.

HOW TO RUN:
  1. Open Blender (4.2 LTS recommended)
  2. Make sure the VRM Add-on is installed & enabled
     (Edit > Preferences > Add-ons > search "VRM")
  3. Switch to the "Scripting" workspace (top tab bar)
  4. Text > Open > select this file (setup_scene.py)
  5. ⚠️ EDIT the AVATAR_DIR path below to match YOUR machine
  6. Click "Run Script" (the ▶ play button)

WHAT IT DOES:
  - Clears the default cube/camera/light
  - Imports the 4 VRM avatars
  - Positions them in a row facing the camera
  - Adds a camera framed on all 4
  - Adds 3-point-ish lighting
  - Configures Eevee + render resolution

If avatars face AWAY from camera, change FACING_ROTATION_DEG to 180.
If they're too spread out / too close, tweak SPACING.
"""

import bpy
import math
from pathlib import Path


# =========================================================
# CONFIG — EDIT THESE TO MATCH YOUR SETUP
# =========================================================

# ⚠️ CHANGE THIS to your actual avatars folder
AVATAR_DIR = r"C:\Users\Admin\PycharmProjects\Podcast\blender_assets\avatars"

# Order left-to-right as seen by the camera
AVATAR_ORDER = ["CLAUDIO", "CHATTY", "GEMI", "GRON"]

# Horizontal spacing between avatars (meters)
SPACING = 1.2

# Rotation so avatars FACE the camera.
# VRM imports often face +Y. Camera is on -Y looking toward +Y.
# If they face AWAY from cam after running, set this to 180.
FACING_ROTATION_DEG = 180

# Camera framing
CAMERA_DISTANCE = 4.5     # how far back (on -Y) the camera sits
CAMERA_HEIGHT = 1.35      # eye-level height (meters)
CAMERA_LOOK_HEIGHT = 1.3  # where the camera aims (chest/head height)

# Render output
RESOLUTION_X = 1920       # 16:9 for now (we'll add a 9:16 TikTok cam in J4-J5)
RESOLUTION_Y = 1080
FPS = 30


# =========================================================
# HELPERS
# =========================================================

def clear_default_objects():
    """Remove the default cube, camera, and light if present."""
    for name in ("Cube", "Camera", "Light"):
        obj = bpy.data.objects.get(name)
        if obj:
            bpy.data.objects.remove(obj, do_unlink=True)


def clear_previous_run():
    """Remove objects from a previous run of this script so re-running is safe.
    
    Only removes our explicitly named objects. If VRM import left extra
    objects with generic names, the safest reset is File > New > General.
    """
    names_to_remove = list(AVATAR_ORDER) + [
        "PodcastCam", "CamTarget", "KeyLight", "FillLight", "BackLight",
    ]
    for name in names_to_remove:
        obj = bpy.data.objects.get(name)
        if obj:
            bpy.data.objects.remove(obj, do_unlink=True)


def set_eevee_engine():
    """Set Eevee engine, handling Blender 4.2+ (Eevee Next) vs older."""
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = engine
            print(f"  Render engine set to: {engine}")
            return
        except (TypeError, Exception):
            continue
    print("  ⚠️ Could not set Eevee engine — check manually")


def import_vrm(filepath: Path):
    """Import a single VRM file. Returns the imported root object (armature)."""
    before = set(bpy.data.objects)
    try:
        bpy.ops.import_scene.vrm(filepath=str(filepath))
    except AttributeError:
        raise RuntimeError(
            "VRM import operator not found. Is the VRM Add-on installed AND "
            "enabled in Edit > Preferences > Add-ons?"
        )
    after = set(bpy.data.objects)
    new_objs = after - before
    # The armature is the root; find it among new objects
    for obj in new_objs:
        if obj.type == "ARMATURE":
            return obj
    # Fallback: return any new object
    return next(iter(new_objs), None)


def add_camera():
    """Create a camera in front of the avatars, looking at them."""
    cam_data = bpy.data.cameras.new("PodcastCam")
    cam_obj = bpy.data.objects.new("PodcastCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)

    # Center the row of avatars on X
    row_width = (len(AVATAR_ORDER) - 1) * SPACING
    center_x = 0.0  # we'll center avatars around 0 below

    cam_obj.location = (center_x, -CAMERA_DISTANCE, CAMERA_HEIGHT)

    # Point the camera at the group (add an empty as a look-at target)
    target = bpy.data.objects.new("CamTarget", None)
    target.location = (center_x, 0, CAMERA_LOOK_HEIGHT)
    bpy.context.collection.objects.link(target)

    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    # Make this the active scene camera
    bpy.context.scene.camera = cam_obj
    return cam_obj


def add_lighting():
    """Add a simple key + fill + back light setup."""
    def make_light(name, kind, location, energy, size=2.0):
        data = bpy.data.lights.new(name, type=kind)
        data.energy = energy
        if kind == "AREA":
            data.size = size
        obj = bpy.data.objects.new(name, data)
        obj.location = location
        bpy.context.collection.objects.link(obj)
        return obj

    # Key light (front-left, bright)
    make_light("KeyLight", "AREA", (-2.5, -3.0, 3.0), energy=300, size=3.0)
    # Fill light (front-right, softer)
    make_light("FillLight", "AREA", (2.5, -2.5, 2.5), energy=120, size=3.0)
    # Back/rim light (behind, for separation)
    make_light("BackLight", "AREA", (0, 3.0, 3.5), energy=200, size=2.5)

    # Brighten world ambient a touch
    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("World")
        bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[1].default_value = 0.5  # ambient strength


def set_render_settings():
    scene = bpy.context.scene
    scene.render.resolution_x = RESOLUTION_X
    scene.render.resolution_y = RESOLUTION_Y
    scene.render.fps = FPS
    # NOTE: Video output format (FFMPEG/H264) is configured later in the J5
    # render script, with proper guards. Setting it here can fail on some
    # Blender builds where the enum isn't populated until render time.
    # For J2 we only need resolution + fps to preview the scene.
    print(f"  Resolution: {RESOLUTION_X}x{RESOLUTION_Y} @ {FPS}fps")


# =========================================================
# MAIN
# =========================================================

def main():
    print("\n=== AI DEBATES — Scene Setup (J2) ===")

    clear_default_objects()
    clear_previous_run()
    set_eevee_engine()

    avatar_dir = Path(AVATAR_DIR)
    if not avatar_dir.exists():
        raise RuntimeError(f"AVATAR_DIR does not exist: {avatar_dir}")

    n = len(AVATAR_ORDER)
    row_width = (n - 1) * SPACING
    start_x = -row_width / 2  # center the row around X=0

    facing_rad = math.radians(FACING_ROTATION_DEG)

    for i, name in enumerate(AVATAR_ORDER):
        filepath = avatar_dir / f"{name}.vrm"
        if not filepath.exists():
            print(f"  ⚠️ Missing: {filepath} — skipping")
            continue

        print(f"  Importing {name}...")
        root = import_vrm(filepath)
        if root is None:
            print(f"  ⚠️ Could not find imported object for {name}")
            continue

        root.name = name
        x = start_x + i * SPACING
        root.location = (x, 0, 0)
        root.rotation_euler[2] = facing_rad
        print(f"    Placed {name} at x={x:.2f}")

    add_camera()
    add_lighting()
    set_render_settings()

    print("=== Setup complete! ===")
    print("Next: press Numpad 0 to look through the camera.")
    print("If avatars face away, set FACING_ROTATION_DEG = 0 and re-run.\n")


if __name__ == "__main__":
    main()
