"""
Recolor walls/floor/table by targeting OBJECTS (not material names).
More robust: finds any mesh starting with SET_ matching a pattern,
then updates whatever materials are assigned to that object.
"""

import bpy


# Object name (lowercase) substring → target color
OBJECT_COLORS = [
    # specific patterns first
    ('tabletop',  (0.18, 0.22, 0.27)),  # lighter navy-gray
    ('table',     (0.10, 0.13, 0.18)),  # dark navy-gray
    ('backwall',  (0.18, 0.20, 0.24)),  # cool dark gray
    ('sidewall',  (0.18, 0.20, 0.24)),  # cool dark gray
    ('floor',     (0.32, 0.34, 0.37)),  # cool medium gray
]


def get_principled(mat):
    if not mat or not mat.use_nodes:
        return None
    for node in mat.node_tree.nodes:
        if node.type == 'BSDF_PRINCIPLED':
            return node
    return None


def update_object_materials(obj, color):
    count = 0
    for slot in obj.material_slots:
        if slot.material is None:
            continue
        bsdf = get_principled(slot.material)
        if bsdf is None:
            continue
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        count += 1
    return count


def main():
    print("\n🎨 Recoloring set objects to modern studio palette\n")
    n_obj = 0
    n_mat = 0
    matched_objects = set()

    for pattern, color in OBJECT_COLORS:
        for obj in bpy.data.objects:
            if obj.type != 'MESH':
                continue
            if obj.name in matched_objects:
                continue
            if pattern not in obj.name.lower():
                continue
            c = update_object_materials(obj, color)
            if c > 0:
                print(f"  ✓ {obj.name:30} → ({color[0]:.2f}, {color[1]:.2f}, {color[2]:.2f}) [{c} mat]")
                n_obj += 1
                n_mat += c
                matched_objects.add(obj.name)
            else:
                print(f"  ⚠️  {obj.name:30} matched pattern but has no Principled BSDF")

    print(f"\n✅ Updated {n_obj} object(s), {n_mat} material(s)\n")

    # Always show what SET_ objects exist (helps debug)
    print("📋 All SET_ mesh objects + their materials:")
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        if not obj.name.startswith('SET_'):
            continue
        mats = [s.material.name if s.material else 'None'
                for s in obj.material_slots] or ['(no slots)']
        print(f"    {obj.name:30} → {mats}")


if __name__ == "__main__":
    main()
