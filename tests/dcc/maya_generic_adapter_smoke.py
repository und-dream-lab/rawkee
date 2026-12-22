import pathlib
import json
import sys
import tempfile
import types


REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

for module_name, package_path in (
    ("rawkee4maya", REPOSITORY_ROOT / "rawkee4maya"),
    ("rawkee4maya.maya", REPOSITORY_ROOT / "rawkee4maya" / "maya"),
):
    module = types.ModuleType(module_name)
    module.__path__ = [str(package_path)]
    sys.modules[module_name] = module

import maya.standalone

maya.standalone.initialize(name="rawkee_generic_adapter_smoke")

import maya.cmds as cmds

from rawkee.rig.RKRigAdapter import RKDetectionStatus, RKRigSystem
from rawkee4maya.maya.RKGenericRigAdapter import RKGenericMayaRigAdapter
from rawkee4maya.maya.RKOrganizer import RKOrganizer
from rawkee4maya.maya.RKCharacterRigService import RKCharacterRigService
from rawkee4maya.maya.RKRigDetection import (
    RKAdvancedSkeletonRigAdapter,
    RKMGearRigAdapter,
    RKHumanIKRigAdapter,
    rig_report,
)


def main():
    cmds.file(new=True, force=True)
    root = cmds.joint(name="generic_root", position=(0, 0, 0))
    child = cmds.joint(name="generic_spine", position=(0, 2, 0))
    facial_joint = cmds.joint(name="EyeLid_JNT", position=(0.25, 2.5, 0))
    export_container = cmds.group(empty=True, name="existing_character")
    mesh = cmds.polyCube(name="generic_body", width=1, height=2, depth=1)[0]
    mesh_shape = cmds.listRelatives(mesh, shapes=True, fullPath=True)[0]
    morph = cmds.polyCube(name="smile_target", width=1, height=2, depth=1)[0]
    cmds.move(0.25, 0.0, 0.0, morph + ".vtx[0]", relative=True)
    blendshape = cmds.blendShape(morph, mesh, name="face_blendshape")[0]
    target_attribute = cmds.listAttr(
        "{}.weight[0]".format(blendshape), shortNames=True
    )[0]
    cmds.aliasAttr("smile", "{}.{}".format(blendshape, target_attribute))
    cmds.select(root, child, facial_joint, mesh, replace=True)
    skin_cluster = cmds.skinCluster(
        root, child, facial_joint, mesh, toSelectedBones=True
    )[0]
    site = cmds.spaceLocator(name="generic_hand_pt")[0]
    cmds.addAttr(site, longName="rkSite", attributeType="bool", defaultValue=True)
    cmds.addAttr(site, longName="rkSiteName", dataType="string")
    cmds.setAttr(site + ".rkSiteName", "l_hand_pt", type="string")
    cmds.parent(site, child)
    cmds.setAttr(site + ".translate", 1.0, 2.0, 3.0)
    cmds.setAttr(site + ".rotate", 0.0, 90.0, 0.0)
    cmds.setAttr(site + ".scale", 2.0, 2.0, 2.0)

    adapter = RKGenericMayaRigAdapter()
    detection = adapter.detect([root])
    if detection.system != RKRigSystem.GENERIC:
        raise AssertionError("generic rig was not detected")
    if detection.status not in (
        RKDetectionStatus.GENERIC_FALLBACK,
        RKDetectionStatus.DETECTED,
    ):
        raise AssertionError("generic rig detection status was not accepted")

    character = adapter.describe(root)
    if character.skeleton_root != root:
        raise AssertionError("incorrect skeleton root")
    if not any(skin.skin_cluster == skin_cluster for skin in character.skins):
        raise AssertionError("skin cluster was not discovered")
    if not any(site.semantic_name == "l_hand_pt" for site in character.sites):
        raise AssertionError("tagged HAnim site was not discovered")
    exported_site = next(
        site for site in character.sites
        if site.semantic_name == "l_hand_pt"
    )
    if exported_site.translation != (1.0, 2.0, 3.0):
        raise AssertionError("site translation was not discovered")
    if any(abs(actual - 2.0) > 0.0001 for actual in exported_site.scale):
        raise AssertionError("site scale was not discovered")
    if abs(exported_site.rotation[3] - 90.0) > 0.001:
        raise AssertionError("site rotation was not discovered")
    semantic_names = {
        joint.semantic_name for joint in character.joints
        if joint.semantic_name
    }
    if "humanoid_root" not in semantic_names:
        raise AssertionError("root joint semantic mapping was not discovered")
    if character.facial.mode != "blendshapes":
        raise AssertionError("blend-shape facial mode was not discovered")
    if not any(
        face.target == "smile"
        and face.mesh.rsplit("|", 1)[-1] == mesh_shape.rsplit("|", 1)[-1]
        and face.coord_index == (0,)
        and len(face.displacements) == 1
        for face in character.facial.morphs
    ):
        raise AssertionError(
            "direct mesh morph displacement geometry was not discovered"
        )

    mgear_marker = cmds.group(empty=True, name="mgear_rig")
    cmds.addAttr(
        mgear_marker, longName="is_rig", attributeType="bool",
        defaultValue=True,
    )
    cmds.parent(root, mgear_marker)
    cmds.parent(mesh, mgear_marker)

    rig_service = RKCharacterRigService()
    import rawkee.io.RKx3d as rkx3d

    def _no_x3d_nodes(*args, **kwargs):
        raise AssertionError("inspect() must not create x3d.py nodes")

    real_humanoid, real_joint = rkx3d.HAnimHumanoid, rkx3d.HAnimJoint
    rkx3d.HAnimHumanoid = rkx3d.HAnimJoint = _no_x3d_nodes
    try:
        service_report = rig_service.inspect([mgear_marker])
    finally:
        rkx3d.HAnimHumanoid, rkx3d.HAnimJoint = real_humanoid, real_joint
    if service_report["selected"]["system"] != "mgear":
        raise AssertionError("unified service did not detect mGear rig")
    if "projection" in service_report:
        raise AssertionError("inspect() must not report an export projection")
    if not any(
        morph["semantic_name"] == "smile"
        for morph in service_report["character"]["facial"]["morphs"]
    ):
        raise AssertionError("unified service omitted the character morphs")
    cmds.setAttr(child + ".rotateZ", 12.0)
    pose = adapter.capture_pose(root, "rk_test_export", "iPose")
    cmds.setAttr(child + ".rotateZ", 47.0)
    adapter.apply_export_pose(root)
    if abs(cmds.getAttr(child + ".rotateZ") - 12.0) > 0.0001:
        raise AssertionError("export pose was not applied deterministically")
    listed = adapter.find_pose(root, name="rk_test_export")
    if not listed.is_export_pose or not listed.values:
        raise AssertionError("captured RawKee pose was not persisted")
    as_control = cmds.circle(name="as_control")[0]
    cmds.addAttr(
        as_control, longName="poseBlend", attributeType="double",
        keyable=True,
    )
    cmds.setAttr(as_control + ".poseBlend", 0.25)
    cmds.sets(as_control, name="ControlSet")
    as_face_control = cmds.circle(name="FaceLipCorner_L")[0]
    cmds.sets(as_face_control, name="FaceControlSet")
    as_adapter = RKAdvancedSkeletonRigAdapter()
    as_character = as_adapter.describe(root)
    if "ControlSet" not in as_character.control_roots:
        raise AssertionError(
            "Advanced Skeleton control sets were not discovered"
        )
    if as_character.facial.mode != "mixed":
        raise AssertionError(
            "Advanced Skeleton facial mode was not classified as mixed"
        )
    as_pose = as_adapter.capture_pose(root, "as_export", "iPose")
    cmds.setAttr(as_control + ".poseBlend", 0.9)
    as_adapter.apply_pose(root, as_pose)
    if abs(cmds.getAttr(as_control + ".poseBlend") - 0.25) > 0.0001:
        raise AssertionError("Advanced Skeleton control pose was not restored")
    if abs(cmds.getAttr(child + ".rotateZ") - 12.0) > 0.0001:
        raise AssertionError(
            "Advanced Skeleton pose modified deformation joints"
        )

    mgear_control = cmds.circle(name="mgear_body_ctl")[0]
    cmds.addAttr(
        mgear_control, longName="poseBlend", attributeType="double",
        keyable=True,
    )
    cmds.setAttr(mgear_control + ".poseBlend", 0.4)
    cmds.sets(mgear_control, name="mgear_rig_controllers_grp")
    mgear_face_control = cmds.circle(name="body_eye_L_ctl")[0]
    cmds.sets(mgear_face_control, add="mgear_rig_controllers_grp")
    mgear_adapter = RKMGearRigAdapter()
    mgear_character = mgear_adapter.describe(mgear_marker)
    if "mgear_rig_controllers_grp" not in mgear_character.control_roots:
        raise AssertionError("mGear controller set was not discovered")
    if mgear_character.facial.mode != "mixed":
        raise AssertionError(
            "mGear facial mode was not classified as mixed"
        )
    if mgear_face_control not in mgear_character.facial.controls:
        raise AssertionError("mGear facial control was not discovered")
    mgear_pose = mgear_adapter.capture_pose(
        mgear_marker, "mgear_export", "iPose"
    )
    cmds.setAttr(mgear_control + ".poseBlend", 0.8)
    mgear_adapter.apply_pose(mgear_marker, mgear_pose)
    if abs(cmds.getAttr(mgear_control + ".poseBlend") - 0.4) > 0.0001:
        raise AssertionError("mGear control pose was not restored")
    if abs(cmds.getAttr(child + ".rotateZ") - 12.0) > 0.0001:
        raise AssertionError("mGear pose modified deformation joints")
    cmds.setAttr(mgear_control + ".poseBlend", 0.1)
    rig_service.add_named_pose("pose_a")
    cmds.setAttr(mgear_control + ".poseBlend", 0.9)
    rig_service.add_named_pose("pose_b")
    named = {pose["name"]: pose for pose in rig_service.list_named_poses()}
    if "pose_a" not in named or "pose_b" not in named:
        raise AssertionError("named poses were not listed")
    if named["pose_a"]["is_export_pose"] or named["pose_b"]["is_export_pose"]:
        raise AssertionError("named poses must not become export poses")
    for bad_name in ("", "1pose", "bad name", "pose_a"):
        try:
            rig_service.add_named_pose(bad_name)
        except ValueError:
            pass
        else:
            raise AssertionError(
                "pose name {!r} should have been rejected".format(bad_name)
            )
    rig_service.apply_named_pose(named["pose_a"]["source_id"])
    if cmds.nodeType(named["pose_a"]["source_id"]) != "network" or (
        cmds.ls(named["pose_a"]["source_id"], long=True)[0]
        not in (cmds.ls(
            cmds.listConnections(mgear_marker + ".rkPoses") or [], long=True
        ))
    ):
        raise AssertionError(
            "mGear poses must be stored on the rig root, not on the skeleton"
        )
    if abs(cmds.getAttr(mgear_control + ".poseBlend") - 0.1) > 0.0001:
        raise AssertionError("named pose a was not applied")
    rig_service.apply_named_pose(named["pose_b"]["source_id"])
    if abs(cmds.getAttr(mgear_control + ".poseBlend") - 0.9) > 0.0001:
        raise AssertionError("named pose b was not applied")
    rig_service.delete_named_pose(named["pose_a"]["source_id"])
    remaining = [pose["name"] for pose in rig_service.list_named_poses()]
    if "pose_a" in remaining or "pose_b" not in remaining:
        raise AssertionError("deleting a named pose removed the wrong pose")
    try:
        rig_service.delete_named_pose("pose_a")
    except LookupError:
        pass
    else:
        raise AssertionError("deleting a missing pose should fail")
    bind_poses = cmds.ls(type="dagPose")
    for node in bind_poses:
        if node != named["pose_b"]["source_id"] and not cmds.attributeQuery(
                "rkPoseValues", node=node, exists=True):
            try:
                rig_service.delete_named_pose(node)
            except LookupError:
                continue
            raise AssertionError(
                "a pose RawKee did not create must not be deletable"
            )
    rig_service.delete_named_pose(named["pose_b"]["source_id"])
    cmds.setAttr(mgear_control + ".poseBlend", 0.4)
    mgear_report = rig_report([mgear_marker])
    if mgear_report["selected"]["system"] != "mgear":
        raise AssertionError("registry did not select the mGear adapter")
    if "mgear_rig_controllers_grp" not in mgear_report["character"][
        "control_roots"
    ]:
        raise AssertionError(
            "mGear control roots were not present in rig report"
        )

    hik_control = cmds.createNode(
        "hikIKEffector", name="humanik_wrist"
    )
    cmds.addAttr(
        hik_control, longName="rkJointRef", attributeType="message"
    )
    cmds.addAttr(
        hik_control, longName="poseBlend", attributeType="double",
        keyable=True,
    )
    cmds.connectAttr(child + ".message", hik_control + ".rkJointRef")
    cmds.setAttr(hik_control + ".poseBlend", 0.35)
    humanik_adapter = RKHumanIKRigAdapter()
    humanik_detection = humanik_adapter.detect([root])
    if humanik_detection.system != RKRigSystem.HUMAN_IK:
        raise AssertionError("HumanIK control graph was not detected")
    humanik_character = humanik_adapter.describe(root)
    if hik_control not in humanik_character.control_roots:
        raise AssertionError("HumanIK control root was not discovered")
    humanik_pose = humanik_adapter.capture_pose(
        root, "humanik_export", "iPose"
    )
    cmds.setAttr(hik_control + ".poseBlend", 0.85)
    humanik_adapter.apply_pose(root, humanik_pose)
    if abs(
        cmds.getAttr(hik_control + ".poseBlend") - 0.35
    ) > 0.0001:
        raise AssertionError("HumanIK control pose was not restored")
    if abs(cmds.getAttr(child + ".rotateZ") - 12.0) > 0.0001:
        raise AssertionError("HumanIK pose modified deformation joints")
    warnings = adapter.validate(character)
    if warnings:
        raise AssertionError("generic adapter warnings: {}".format(warnings))
    report = rig_report([hik_control])
    if report["selected"]["system"] != "human_ik":
        raise AssertionError("registry did not select the HumanIK adapter")
    if hik_control not in report["character"][
        "control_roots"
    ]:
        raise AssertionError(
            "HumanIK controls were not present in rig report"
        )
    if not hasattr(cmds, "rkMGearSkelToHAnim"):
        fake_mgear_command = [True]
        fake_mgear_call_count = [0]

        def _fake_mgear_hanim(skeletal_configuration="BASIC"):
            fake_mgear_call_count[0] += 1
            container = cmds.group(
                empty=True, name="HAnim_generic_root"
            )
            cmds.addAttr(
                container, longName="x3dGroupType", dataType="string"
            )
            cmds.setAttr(
                container + ".x3dGroupType",
                "HAnimHumanoid",
                type="string",
            )
            cmds.addAttr(
                container,
                longName="levelOfArticulation",
                shortName="LOA",
                attributeType="long",
                defaultValue=0,
                minValue=-1,
                maxValue=5,
            )
            cmds.addAttr(
                container,
                longName="skeletalConfiguration",
                dataType="string",
            )
            cmds.setAttr(
                container + ".skeletalConfiguration",
                skeletal_configuration,
                type="string",
            )
            duplicated = cmds.duplicate(root)[0]
            cmds.parent(duplicated, container)
            cmds.parent(mgear_marker, container)
            cmds.addAttr(
                container, longName="customIconPath", dataType="string"
            )
            cmds.setAttr(
                container + ".customIconPath",
                "x3dHAnimHumanoid.png",
                type="string",
            )
            for source in [root] + (
                cmds.listRelatives(
                    root, allDescendents=True, type="joint",
                    fullPath=True,
                ) or []
            ):
                target = cmds.ls(source, long=True)[-1]
                short = target.rsplit("|", 1)[-1] + "1"
                if cmds.objExists(short):
                    cmds.parentConstraint(source, short, maintainOffset=True)
            return container
        cmds.rkMGearSkelToHAnim = _fake_mgear_hanim
    else:
        fake_mgear_command = [False]
    conversion = rig_service.convert("HAnimHumanoid", "RAWKEE")
    if fake_mgear_command[0] and fake_mgear_call_count[0] != 1:
        raise AssertionError("Unified Rig did not call the mGear command once")
    if conversion["system"] != "mgear":
        raise AssertionError("Unified Rig did not delegate to mGear")
    container = cmds.ls(
        "HAnim_generic_root", long=True
    )[-1]
    if cmds.getAttr(
        container + ".x3dGroupType"
    ) != "HAnimHumanoid":
        raise AssertionError("Unified Rig did not create HAnim character")
    if fake_mgear_command[0] and cmds.getAttr(
        container + ".skeletalConfiguration"
    ) != "RAWKEE":
        raise AssertionError("Unified Rig ignored skeletalConfiguration")
    if fake_mgear_command[0]:
        if cmds.getAttr(container + ".LOA") != -1:
            raise AssertionError("Unlabeled joints must give LOA -1")
        labeled_root = cmds.listRelatives(
            container, children=True, type="joint", fullPath=True
        )[0]
        cmds.setAttr(labeled_root + ".type", 18)
        cmds.setAttr(
            labeled_root + ".otherType", "humanoid_root", type="string"
        )
        if rig_service._apply_detected_loa(container) != 0:
            raise AssertionError("A humanoid_root label must give LOA 0")
    direct_children = cmds.listRelatives(
        container, children=True, fullPath=True
    ) or []
    child_types = {cmds.nodeType(child) for child in direct_children}
    if "joint" not in child_types or "transform" not in child_types:
        raise AssertionError(
            "RawKee character container lacks export skeleton and rig"
        )
    root_joint = next(
        child for child in direct_children
        if cmds.nodeType(child) == "joint"
    )
    if cmds.ls(root_joint, long=True)[0] not in direct_children:
        raise AssertionError("Export skeleton was not parented under HAnim")
    if cmds.ls(mgear_marker, long=True)[0] not in direct_children:
        raise AssertionError(
            "Existing mGear rig transform was not parented under HAnim"
        )
    source_rig_parent = cmds.listRelatives(
        mgear_marker, parent=True, fullPath=True
    ) or []
    if (
        not source_rig_parent
        or cmds.ls(source_rig_parent[0], shortNames=True)[0]
        != cmds.ls(container, shortNames=True)[0]
    ):
        raise AssertionError(
            "mGear rig transform was not retained as HAnim child"
        )
    if cmds.getAttr(
        container + ".customIconPath"
    ) != "x3dHAnimHumanoid.png":
        raise AssertionError("HAnim outliner icon was not applied")
    if (
        not fake_mgear_command[0]
        and len(cmds.listRelatives(
            root_joint, allDescendents=True, type="joint"
        ) or []) + 1
        != len(cmds.listRelatives(
            root_joint, allDescendents=True,
            type="parentConstraint"
        ) or [])
    ):
        raise AssertionError(
            "Every export joint must have a source parent constraint"
        )
    if not fake_mgear_command[0]:
        organizer = RKOrganizer()
        organizer_projection = organizer.prepareCharacterProjection(
            root_joint
        )
        exported_child = cmds.listRelatives(
            root_joint, children=True, type="joint",
            fullPath=True
        )[0]
        if organizer.semanticJointName(
            root_joint, exported_child
        ) != "vl5":
            raise AssertionError("export skeleton semantic mapping failed")
        if organizer_projection.humanoid.skeleton[0].name != "humanoid_root":
            raise AssertionError("export skeleton projection failed")
    print("RAWKEE_RIG_REPORT=" + json.dumps(report, sort_keys=True))

    print("RawKee generic Maya adapter smoke test passed.")
    maya.standalone.uninitialize()


if __name__ == "__main__":
    main()
