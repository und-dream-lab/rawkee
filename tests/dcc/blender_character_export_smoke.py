import os
import pathlib
import site
import sys
import tempfile
import xml.etree.ElementTree as ET


ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
user_site = site.getusersitepackages()
if user_site not in sys.path:
    sys.path.insert(0, user_site)

import bpy

from rawkee.io import RKx3d
from rawkee4blender.blender.RKOrganizerBlender import RKOrganizerBlender


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    armature_data = bpy.data.armatures.new("CharacterArmature")
    armature = bpy.data.objects.new("Character", armature_data)
    bpy.context.collection.objects.link(armature)
    armature["rk_hanim_humanoid"] = True
    armature["rk_hanim_name"] = "Character"
    armature["rk_hanim_skel_conf"] = "RAWKEE"
    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    root = armature_data.edit_bones.new("Root")
    root.head = (0.0, 0.0, 0.0)
    root.tail = (0.0, 0.0, 1.0)
    spine = armature_data.edit_bones.new("Spine")
    spine.head = root.tail
    spine.tail = (0.0, 0.0, 2.0)
    spine.parent = root
    # Spine and Chest both map to the same semantic name (vl5).
    chest = armature_data.edit_bones.new("Chest")
    chest.head = spine.tail
    chest.tail = (0.0, 0.0, 3.0)
    chest.parent = spine
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.mesh.primitive_cube_add()
    mesh = bpy.context.object
    mesh.name = "Body"
    for bone in ("Root", "Spine", "Chest"):
        group = mesh.vertex_groups.new(name=bone)
        group.add(range(8), 0.5, "REPLACE")
    modifier = mesh.modifiers.new("Armature", "ARMATURE")
    modifier.object = armature
    mesh.parent = armature
    mesh.shape_key_add(name="Basis")
    smile = mesh.shape_key_add(name="Smile")
    smile.data[0].co.x += 0.2

    site = bpy.data.objects.new("HandPoint", None)
    bpy.context.collection.objects.link(site)
    site["rk_site"] = True
    site["rk_site_name"] = "l_hand_pt"
    site.parent = armature
    site.parent_type = "BONE"
    site.parent_bone = "Spine"
    site.location = (1.0, 2.0, 3.0)
    site.rotation_euler = (0.0, 1.5707963267948966, 0.0)

    with tempfile.TemporaryDirectory(prefix="rawkee_blender_character_") as directory:
        output = os.path.join(directory, "character.x3d")
        organizer = RKOrganizerBlender()
        organizer.rkUseHAnimSites = True
        document = RKx3d.X3D(Scene=RKx3d.Scene())
        organizer.blender2x3d(
            document.Scene, bpy.context, output, "x3d"
        )
        organizer.trv.x3d2disk(document, output, "x3d")
        root_element = ET.parse(output).getroot()
        humanoids = list(root_element.iter("HAnimHumanoid"))
        if len(humanoids) != 1:
            raise AssertionError("Expected one Blender HAnimHumanoid")
        joint_names = {
            node.attrib.get("name")
            for node in root_element.iter("HAnimJoint")
        }
        if not {"humanoid_root", "vl5"}.issubset(joint_names):
            raise AssertionError("Blender semantic joints were not exported")

        # Spine and Chest share a semantic name, so neither may be dropped.
        joint_defs = [
            node.attrib["DEF"] for node in root_element.iter("HAnimJoint")
            if "DEF" in node.attrib
        ]
        if not (
            any(name.endswith("_Spine") for name in joint_defs)
            and any(name.endswith("_Chest") for name in joint_defs)
        ):
            raise AssertionError("joints with the same semantic name collided")
        all_defs = [
            node.attrib["DEF"] for node in root_element.iter()
            if "DEF" in node.attrib
        ]
        if len(all_defs) != len(set(all_defs)):
            raise AssertionError("the export declares a DEF twice")
        humanoid = humanoids[0]
        if not all(
            "USE" in node.attrib for node in humanoid.findall("HAnimJoint")
            if node.attrib.get("containerField") == "joints"
        ):
            raise AssertionError("humanoid joints are not USE references")

        # The site hangs under the joint that holds it, its angle in radians,
        # and the humanoid refers to it.
        spine_joint = next(
            node for node in root_element.iter("HAnimJoint")
            if node.attrib.get("DEF", "").endswith("_Spine")
        )
        site_node = next(
            (node for node in spine_joint.findall("HAnimSite")
             if node.attrib.get("name") == "l_hand_pt"), None
        )
        if site_node is None:
            raise AssertionError("the site is not under its joint")
        if abs(float(site_node.attrib["rotation"].split()[3]) - 1.5708) > 1e-3:
            raise AssertionError("the site angle is not in radians")
        if not any(
            node.attrib.get("USE") == site_node.attrib["DEF"]
            for node in humanoid.findall("HAnimSite")
        ):
            raise AssertionError("the humanoid does not refer to its site")
        if not any(
            node.attrib.get("name") == "l_hand_pt"
            for node in root_element.iter("HAnimSite")
        ):
            raise AssertionError("Blender HAnimSite was not exported")
        if not list(root_element.iter("Shape")):
            raise AssertionError("Blender character skin was not exported")
        if not list(root_element.iter("HAnimDisplacer")):
            raise AssertionError("Blender shape key was not exported")

    # A tagged armature with no skinned mesh is still a humanoid.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bare_data = bpy.data.armatures.new("BareArmature")
    bare = bpy.data.objects.new("Bare", bare_data)
    bpy.context.collection.objects.link(bare)
    bare["rk_hanim_humanoid"] = True
    bare["rk_hanim_name"] = "Bare"
    bpy.context.view_layer.objects.active = bare
    bare.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bare_root = bare_data.edit_bones.new("Root")
    bare_root.head = (0.0, 0.0, 0.0)
    bare_root.tail = (0.0, 0.0, 1.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    with tempfile.TemporaryDirectory(prefix="rawkee_blender_bare_") as directory:
        output = os.path.join(directory, "bare.x3d")
        organizer = RKOrganizerBlender()
        document = RKx3d.X3D(Scene=RKx3d.Scene())
        organizer.blender2x3d(document.Scene, bpy.context, output, "x3d")
        organizer.trv.x3d2disk(document, output, "x3d")
        bare_root_element = ET.parse(output).getroot()
        if not list(bare_root_element.iter("HAnimJoint")):
            raise AssertionError("a skeleton-only humanoid was not exported")
    print("RawKee Blender character export smoke test passed.")


if __name__ == "__main__":
    main()
