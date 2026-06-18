"""
Discover the actual finger bone names in each avatar's armature.

VRoid/VRM models can use different naming conventions depending on the
export tool version. This script lists ALL bones that look like finger
bones, so we can update FINGER_BONES_PROXIMAL accordingly.
"""

import bpy


AVATARS = ["CLAUDIO", "CHATTY", "GEMI", "GRON"]

# Keywords to filter finger-like bones (case insensitive)
FINGER_KEYWORDS = [
    "thumb", "index", "middle", "ring", "little", "pinky",
    "finger", "Thumb", "Index", "Middle", "Ring", "Little", "Pinky"
]

# Also flag hand-related bones in case fingers are children
HAND_KEYWORDS = ["hand", "Hand", "wrist", "Wrist"]


def is_finger_bone(name):
    name_lower = name.lower()
    return any(kw.lower() in name_lower for kw in FINGER_KEYWORDS)


def is_hand_bone(name):
    name_lower = name.lower()
    return any(kw.lower() in name_lower for kw in HAND_KEYWORDS)


def main():
    print("\n" + "=" * 70)
    print("FINGER BONE DISCOVERY")
    print("=" * 70)

    for name in AVATARS:
        armature = bpy.data.objects.get(name)
        if not armature or armature.type != "ARMATURE":
            print(f"\n⚠️  {name}: armature not found")
            continue

        bones = armature.pose.bones
        all_bone_names = sorted([b.name for b in bones])
        total = len(all_bone_names)

        finger_bones = [b for b in all_bone_names if is_finger_bone(b)]
        hand_bones = [b for b in all_bone_names
                      if is_hand_bone(b) and not is_finger_bone(b)]

        print(f"\n🦴 {name} ({total} bones total)")
        print(f"\n   ✋ HAND-RELATED ({len(hand_bones)}):")
        for b in hand_bones:
            print(f"      {b}")

        print(f"\n   ✌️  FINGER BONES ({len(finger_bones)}):")
        if finger_bones:
            for b in finger_bones:
                # Show hierarchy: bone name + parent
                bone_obj = bones.get(b)
                parent = bone_obj.parent.name if bone_obj.parent else "(root)"
                print(f"      {b}  →  parent: {parent}")
        else:
            print("      ❌ No finger bones found by keyword filter!")
            print("      Listing all child bones of hand bones instead:")
            for hand_name in hand_bones:
                hand_bone = bones.get(hand_name)
                if hand_bone:
                    for child in hand_bone.children:
                        print(f"      [{hand_name}] → {child.name}")
                        # Also list grandchildren
                        for grandchild in child.children:
                            print(f"         └→ {grandchild.name}")

    print("\n" + "=" * 70)
    print("📋 Copy the finger bone names from above to update")
    print("   FINGER_BONES_PROXIMAL in apply_body_animation.py")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
