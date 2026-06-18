"""
Cleanup script — remove the 89 VRM Collider empties cluttering the scene.

These are Unity-specific physics colliders that VRM imports add but Blender
doesn't use. Safe to remove — they don't affect rendering or animation.

HOW TO RUN: Scripting > Text > Open > Run Script
"""

import bpy


def cleanup():
    removed = 0
    for obj in list(bpy.data.objects):
        if obj.type == "EMPTY" and "Collider" in obj.name:
            bpy.data.objects.remove(obj, do_unlink=True)
            removed += 1
    print(f"\n✅ Removed {removed} collider empties from the scene.\n")


if __name__ == "__main__":
    cleanup()
