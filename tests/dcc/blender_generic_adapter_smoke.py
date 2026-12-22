import pathlib
import site
import sys


ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
user_site = site.getusersitepackages()
if user_site not in sys.path:
    sys.path.insert(0, user_site)

import bpy

from rawkee.rig.RKRigAdapter import RKDetectionStatus, RKRigSystem
from rawkee4blender.blender.RKGenericRigAdapter import (
    RKGenericBlenderRigAdapter,
)
from rawkee4blender.blender.RKRigDetection import rig_report
from rawkee4blender.blender.RKRigifyAdapter import RKRigifyRigAdapter
from rawkee4blender.blender.RKAdvancedSkeletonAdapter import (
    RKAdvancedSkeletonBlenderAdapter,
)
from rawkee4blender.blender.RKCloudRigAdapter import RKCloudRigAdapter
from rawkee4blender.blender.RKAutoRigProAdapter import RKAutoRigProRigAdapter
from rawkee4blender.blender.RKBlenRigAdapter import RKBlenRigAdapter
from rawkee4blender.blender.RKMixamoAdapter import RKMixamoRigAdapter
from rawkee4blender.blender.RKHumanGeneratorAdapter import (
    RKHumanGeneratorRigAdapter,
)
from rawkee4blender.blender.RKCCiCloneAdapter import RKCCiCloneRigAdapter


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    data = bpy.data.armatures.new("GenericArmature")
    armature = bpy.data.objects.new("GenericRig", data)
    bpy.context.collection.objects.link(armature)
    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    root = data.edit_bones.new("Root")
    root.head = (0.0, 0.0, 0.0)
    root.tail = (0.0, 0.0, 1.0)
    spine = data.edit_bones.new("Spine")
    spine.head = root.tail
    spine.tail = (0.0, 0.0, 2.0)
    spine.parent = root
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.mesh.primitive_cube_add()
    mesh = bpy.context.object
    mesh.name = "Body"
    for bone_name in ("Root", "Spine"):
        group = mesh.vertex_groups.new(name=bone_name)
        group.add(range(len(mesh.data.vertices)), 0.5, "REPLACE")
    modifier = mesh.modifiers.new("Armature", "ARMATURE")
    modifier.object = armature
    basis = mesh.shape_key_add(name="Basis", from_mix=False)
    smile = mesh.shape_key_add(name="Smile", from_mix=False)
    smile.data[0].co.x += 0.25

    site = bpy.data.objects.new("HandPoint", None)
    site.empty_display_type = "PLAIN_AXES"
    bpy.context.collection.objects.link(site)
    site["rk_site"] = True
    site["rk_site_name"] = "l_hand_pt"
    site.parent = armature
    site.parent_type = "BONE"
    site.parent_bone = "Spine"
    site.location = (1.0, 2.0, 3.0)
    site.rotation_euler = (0.0, 1.5707963267948966, 0.0)
    site.scale = (2.0, 2.0, 2.0)

    action = bpy.data.actions.new("Walk")
    armature.animation_data_create()
    armature.animation_data.action = action
    pose_bone = armature.pose.bones["Spine"]
    pose_bone.location = (0.1, 0.0, 0.0)
    pose_bone.rotation_mode = "XYZ"
    pose_bone.rotation_euler.z = 0.2
    pose_bone.keyframe_insert("location", frame=1)
    pose_bone.keyframe_insert("rotation_euler", frame=1)

    adapter = RKGenericBlenderRigAdapter()
    detection = adapter.detect([armature.name])
    if (
        detection.system != RKRigSystem.GENERIC
        or detection.status != RKDetectionStatus.GENERIC_FALLBACK
    ):
        raise AssertionError("generic Blender armature was not detected")
    character = adapter.describe(armature.name)
    if {joint.semantic_name for joint in character.joints} < {
        "humanoid_root", "vl5"
    }:
        raise AssertionError("Blender semantic joints were not mapped")
    if not character.skins or set(character.skins[0].joints) != {
        "Root", "Spine"
    }:
        raise AssertionError("Blender skin references were not discovered")
    if len(character.facial.morphs) != 1:
        raise AssertionError("Blender shape keys were not discovered")
    morph = character.facial.morphs[0]
    if morph.coord_index != (0,) or morph.vertex_count != 8:
        raise AssertionError("Blender morph delta was not normalized")
    if not character.sites:
        raise AssertionError("Blender HAnim site was not discovered")
    if character.sites[0].parent_joint != "Spine":
        raise AssertionError("Blender site parent bone was not discovered")
    if len(character.motions) != 1:
        raise AssertionError("Blender action was not discovered")

    pose = adapter.capture_pose(
        armature.name, "ExportPose", "iPose", True
    )
    pose_bone.location = (0.0, 0.0, 0.0)
    adapter.apply_export_pose(armature.name)
    if abs(pose_bone.location.x - 0.1) > 0.0001:
        raise AssertionError("Blender export pose was not restored")
    report = rig_report([armature.name])
    if report["selected"]["system"] != "generic":
        raise AssertionError("Blender registry did not select generic rig")
    if report["character"]["facial"]["morphs"][0]["target"] != "Smile":
        raise AssertionError("Blender registry omitted shape-key data")

    for bone in armature.data.bones:
        bone.use_deform = False
    armature.data.bones["Root"].use_deform = True
    armature.data.bones["Root"].name = "DEF-root"
    armature.data.bones["Spine"].name = "DEF-spine"
    armature.data.bones["DEF-spine"].use_deform = True
    control = armature.data.bones.new("face_lip_L") if False else None
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    control_edit = armature.data.edit_bones.new("face_lip_L")
    control_edit.head = (1.0, 0.0, 1.0)
    control_edit.tail = (1.0, 0.0, 2.0)
    control_edit.use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    rigify = RKRigifyRigAdapter()
    rigify_detection = rigify.detect([armature.name])
    if rigify_detection.system != RKRigSystem.RIGIFY:
        raise AssertionError("Rigify adapter did not detect DEF bones")
    rigify_character = rigify.describe(armature.name)
    if {joint.native_name for joint in rigify_character.joints} != {
        "DEF-root", "DEF-spine"
    }:
        raise AssertionError("Rigify adapter included control bones")
    if "face_lip_L" not in rigify_character.facial.controls:
        raise AssertionError("Rigify facial control was not discovered")

    armature["as_rig"] = True
    as_bones = {}
    for bone in armature.data.bones:
        as_bones[bone.name] = bone
    armature.data.bones["DEF-root"].name = "Root_M"
    armature.data.bones["DEF-spine"].name = "Spine1_M"
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    main = armature.data.edit_bones.new("Main")
    main.head = (-1.0, 0.0, 0.0)
    main.tail = (-1.0, 0.0, 1.0)
    main.use_deform = False
    driver = armature.data.edit_bones.new("DrivingSystem")
    driver.head = (-1.5, 0.0, 0.0)
    driver.tail = (-1.5, 0.0, 1.0)
    driver.use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    advanced = RKAdvancedSkeletonBlenderAdapter()
    as_detection = advanced.detect([armature.name])
    if as_detection.system != RKRigSystem.ADVANCED_SKELETON:
        raise AssertionError(
            "Advanced Skeleton Blender adapter was not detected"
        )
    as_character = advanced.describe(armature.name)
    if {joint.native_name for joint in as_character.joints} != {
        "Root_M", "Spine1_M"
    }:
        raise AssertionError(
            "Advanced Skeleton Blender controls entered deform skeleton"
        )
    if "face_lip_L" not in as_character.facial.controls:
        raise AssertionError(
            "Advanced Skeleton Blender facial control was not discovered"
        )

    armature["cloudrig_generated"] = True
    cloudrig = RKCloudRigAdapter()
    cloud_detection = cloudrig.detect([armature.name])
    if cloud_detection.system != RKRigSystem.CLOUDRIG:
        raise AssertionError("CloudRig adapter did not detect metadata")
    cloud_character = cloudrig.describe(armature.name)
    if all(
        joint.native_name.startswith(("MCH-", "ORG-", "CTRL-"))
        for joint in cloud_character.joints
    ):
        raise AssertionError("CloudRig control bones entered skeleton")

    del armature["cloudrig_generated"]
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    for name in ("c_root_master.x", "c_hand_ik.l", "root_ref.x"):
        edit_bone = armature.data.edit_bones.new(name)
        edit_bone.head = (2.0, 0.0, 0.0)
        edit_bone.tail = (2.0, 0.0, 1.0)
        edit_bone.use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    arp = RKAutoRigProRigAdapter()
    arp_detection = arp.detect([armature.name])
    if arp_detection.system != RKRigSystem.AUTO_RIG_PRO:
        raise AssertionError("Auto-Rig Pro adapter did not detect c_ rig")
    arp_character = arp.describe(armature.name)
    if any(
        joint.native_name.startswith("c_")
        for joint in arp_character.joints
    ):
        raise AssertionError("Auto-Rig Pro controls entered skeleton")
    pose = arp.capture_pose(armature.name, "ARPExport", "iPose", True)
    if not any(name.startswith("c_") for name in pose.values):
        raise AssertionError("Auto-Rig Pro pose did not capture controls")

    armature["blenrig"] = True
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    for name in (
        "CTRL-face-master", "CTRL-eye_L", "CTRL-lip_L", "brow_def_L"
    ):
        bone = armature.data.edit_bones.new(name)
        bone.head = (3.0, 0.0, 0.0)
        bone.tail = (3.0, 0.0, 1.0)
        bone.use_deform = name == "brow_def_L"
    bpy.ops.object.mode_set(mode="OBJECT")
    blenrig = RKBlenRigAdapter()
    detection = blenrig.detect([armature.name])
    if detection.system != RKRigSystem.BLENRIG:
        raise AssertionError("BlenRig adapter did not detect metadata")
    blenrig_character = blenrig.describe(armature.name)
    if len(blenrig_character.facial.controls) < 3:
        raise AssertionError("BlenRig facial controls were not classified")
    if "brow_def_L" not in blenrig_character.facial.deformation_joints:
        raise AssertionError("BlenRig facial deformation joint was not found")

    mixamo_names = (
        "mixamorig:Hips", "mixamorig:Spine", "mixamorig:Spine1",
        "mixamorig:Head", "mixamorig:LeftArm",
        "mixamorig:RightArm", "mixamorig:LeftUpLeg",
        "mixamorig:RightUpLeg",
    )
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    for name in mixamo_names:
        bone = armature.data.edit_bones.new(name)
        bone.head = (4.0, 0.0, 0.0)
        bone.tail = (4.0, 0.0, 1.0)
        bone.use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")
    mixamo = RKMixamoRigAdapter()
    detection = mixamo.detect([armature.name])
    if detection.system != RKRigSystem.MIXAMO:
        raise AssertionError("Mixamo adapter did not detect Mixamo skeleton")
    mixamo_character = mixamo.describe(armature.name)
    hips = next(
        joint for joint in mixamo_character.joints
        if joint.native_name == "mixamorig:Hips"
    )
    if hips.semantic_name != "humanoid_root":
        raise AssertionError("Mixamo hips mapping failed")

    armature["mpfb"] = True
    human = RKHumanGeneratorRigAdapter()
    detection = human.detect([armature.name])
    if detection.system != RKRigSystem.HUMAN_GENERATOR:
        raise AssertionError("Human Generator adapter did not detect MPFB")
    human_character = human.describe(armature.name)
    if not human_character.facial.morphs:
        raise AssertionError("Human Generator shape keys were not retained")

    armature["cc4"] = True
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    for name in (
        "CC_Base_Pelvis", "CC_Base_Spine01", "CC_Base_Neck",
        "CC_Base_Head", "CC_Base_L_Clavicle", "CC_Base_R_Clavicle",
        "CTRL_FaceMaster", "CTRL_Jaw",
    ):
        bone = armature.data.edit_bones.new(name)
        bone.head = (5.0, 0.0, 0.0)
        bone.tail = (5.0, 0.0, 1.0)
        bone.use_deform = not name.startswith("CTRL_")
    bpy.ops.object.mode_set(mode="OBJECT")
    cc = RKCCiCloneRigAdapter()
    detection = cc.detect([armature.name])
    if detection.system != RKRigSystem.CC_ICLONE:
        raise AssertionError("Character Creator/iClone adapter did not detect")
    cc_character = cc.describe(armature.name)
    if "CTRL_Jaw" not in cc_character.facial.controls:
        raise AssertionError("CC expression control was not discovered")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    armature_data = bpy.data.armatures.new("UnknownRig")
    unknown = bpy.data.objects.new("UnknownRig", armature_data)
    bpy.context.collection.objects.link(unknown)
    bpy.context.view_layer.objects.active = unknown
    unknown.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    export_bone = armature_data.edit_bones.new("body_export")
    export_bone.head = (0.0, 0.0, 0.0)
    export_bone.tail = (0.0, 0.0, 1.0)
    export_bone.use_deform = True
    helper = armature_data.edit_bones.new("MCH-helper")
    helper.head = (1.0, 0.0, 0.0)
    helper.tail = (1.0, 0.0, 1.0)
    helper.use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.mesh.primitive_cube_add()
    unknown_mesh = bpy.context.object
    group = unknown_mesh.vertex_groups.new(name="body_export")
    group.add(range(8), 1.0, "REPLACE")
    modifier = unknown_mesh.modifiers.new("Armature", "ARMATURE")
    modifier.object = unknown
    fallback = RKGenericBlenderRigAdapter()
    fallback_character = fallback.describe(unknown.name)
    if [joint.native_name for joint in fallback_character.joints] != [
        "body_export"
    ]:
        raise AssertionError("unknown rig helper was not excluded")
    if not any(
        "helper/deformer" in warning
        for warning in fallback_character.warnings
    ):
        raise AssertionError("unknown rig helpers were not reported")
    print("RawKee Blender generic rig adapter smoke test passed.")


if __name__ == "__main__":
    main()
