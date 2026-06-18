"""
Capture current arm rotations to use as rest pose.

Use case: pose arms MANUALLY in Pose Mode in Blender, then run this
to print the exact rotation values you need.
"""

import bpy
import math


def main():
    bpy.context.scene.frame_set(1)
    avatars = ['CLAUDIO', 'CHATTY', 'GEMI', 'GRON']

    for armature in bpy.data.objects:
        if armature.type != 'ARMATURE':
            continue
        if not any(a in armature.name for a in avatars):
            continue
        print(f"\n{armature.name}:")
        bones = [
            'J_Bip_L_UpperArm', 'J_Bip_R_UpperArm',
            'J_Bip_L_LowerArm', 'J_Bip_R_LowerArm',
            'J_Bip_L_Hand', 'J_Bip_R_Hand',
        ]
        for bn in bones:
            if bn not in armature.pose.bones:
                continue
            b = armature.pose.bones[bn]
            r = b.rotation_euler
            print(f"  {bn:25} X={math.degrees(r.x):+6.1f}° "
                  f"Y={math.degrees(r.y):+6.1f}° "
                  f"Z={math.degrees(r.z):+6.1f}°")


if __name__ == "__main__":
    main()
