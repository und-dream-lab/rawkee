import os
import pathlib
import sys
import tempfile
import types
import xml.etree.ElementTree as ET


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

maya.standalone.initialize(name="rawkee_character_export_smoke")

import maya.cmds as cmds
import maya.api.OpenMaya as aom

from rawkee.io import RKx3d
from rawkee.io.RKLoadSceneFromFile import RKLoadSceneFromFile
from rawkee4maya.maya.RKOrganizer import RKOrganizer


def configure_options(directory):
    options = {
        "rkPrjDir": directory,
        "rkImagePath": "images/",
        "rkAudioPath": "audio/",
        "rkMatXPath": "mtlx/",
        "rkCastlePrjDir": "",
        "rkSunrizePrjDir": "",
    }
    for name, value in options.items():
        cmds.optionVar(stringValue=(name, value))
    for name, value in {
        "rkUseHAnimSites": 1,
        "rkSkinInfluence": 8,
        "rkNormalOpts": 0,
        "rkColorOpts": 0,
        "rkIsTriangles": 1,
        "rkFDecimalLimit": 6,
        "rkExportTangents": 0,
        "rkExportMode": 0,
        "rkConsolidate": 0,
        "rkProcTexType": 0,
        "rkFileTexType": 0,
        "rkMovieTexType": 0,
        "rkAudioClipType": 0,
        "rkProcTexFormat": 0,
        "rkFileTexFormat": 0,
        "rkExportMtlxInfo": 0,
        "rkMtlx2Uri": 0,
        "rkHDRtoPNG": 0,
        "rkAdjTexSize": 0,
        "rkDefTexWidth": 256,
        "rkDefTexHeight": 256,
    }.items():
        cmds.optionVar(intValue=(name, value))
    cmds.optionVar(floatValue=("rkCreaseAngle", 0.0))


def build_character(group_type):
    character = cmds.group(empty=True, name="ExportCharacter")
    cmds.addAttr(
        character, longName="x3dGroupType", dataType="string"
    )
    cmds.setAttr(
        character + ".x3dGroupType", group_type, type="string"
    )
    cmds.addAttr(
        character, longName="skeletalConfiguration", dataType="string"
    )
    cmds.setAttr(
        character + ".skeletalConfiguration", "RAWKEE", type="string"
    )
    cmds.addAttr(
        character, longName="LOA", attributeType="long", defaultValue=-1
    )
    root = cmds.joint(name="Root_M", position=(0, 0, 0))
    child = cmds.joint(name="Spine1_M", position=(0, 2, 0))
    cmds.addAttr(
        root, longName="x3dHAnimJoint", dataType="string"
    )
    cmds.setAttr(root + ".type", 18)
    cmds.setAttr(root + ".otherType", "humanoid_root", type="string")
    cmds.setAttr(child + ".type", 18)
    cmds.setAttr(child + ".otherType", "vl5", type="string")
    cmds.parent(root, character)

    site = cmds.spaceLocator(name="LeftHandPoint")[0]
    cmds.addAttr(site, longName="rkSite", attributeType="bool", defaultValue=True)
    cmds.addAttr(site, longName="rkSiteName", dataType="string")
    cmds.setAttr(site + ".rkSiteName", "l_hand_pt", type="string")
    cmds.parent(site, child)

    mesh = cmds.polyCube(
        name="CharacterBody", width=1, height=2, depth=1
    )[0]
    cmds.select(root, child, mesh, replace=True)
    cmds.skinCluster(root, child, mesh, toSelectedBones=True)
    cmds.parent(mesh, character)
    if group_type == "HAnimHumanoid":
        pack = cmds.createNode(
            "transform", name="WalkPack", parent=character
        )
        for name, attribute_type, value in (
            ("mimickedType", "long", 2),
            ("keyFrameStep", "long", 1),
            ("timelineStartFrame", "long", 0),
            ("timelineStopFrame", "long", 1),
            ("framesPerSecond", "double", 30.0),
            ("enabled", "bool", True),
            ("loop", "bool", False),
        ):
            cmds.addAttr(
                pack, longName=name, attributeType=attribute_type
            )
            cmds.setAttr(pack + "." + name, value)
        cmds.addAttr(
            pack,
            longName="levelOfArticulation",
            shortName="loa",
            attributeType="long",
            defaultValue=-1,
        )
        cmds.addAttr(pack, longName="description", dataType="string")
        cmds.setAttr(
            pack + ".description", "fixture walk", type="string"
        )
        expression = cmds.createNode("expression", name="WalkRotationExpr")
        cmds.addAttr(expression, longName="receivedData", attributeType="double3")
        cmds.addAttr(
            expression, longName="receivedDataX",
            attributeType="doubleAngle", parent="receivedData",
        )
        cmds.addAttr(
            expression, longName="receivedDataY",
            attributeType="doubleAngle", parent="receivedData",
        )
        cmds.addAttr(
            expression, longName="receivedDataZ",
            attributeType="doubleAngle", parent="receivedData",
        )
        cmds.connectAttr(child + ".rotate", expression + ".receivedData")
        cmds.setAttr(
            expression + ".expression",
            "string $msg; $msg = {}.message;".format(pack),
            type="string",
        )
        cmds.currentTime(0)
        cmds.setAttr(child + ".rotateZ", 0.0)
        cmds.setKeyframe(child, attribute="rotateZ", time=0)
        cmds.currentTime(1)
        cmds.setAttr(child + ".rotateZ", 20.0)
        cmds.setKeyframe(child, attribute="rotateZ", time=1)
        cmds.currentTime(0)
        cmds.addAttr(
            pack, longName="rkHAnimMotionPack",
            attributeType="bool", defaultValue=True,
        )
    return character


def export_character(character, output):
    cmds.select(character, replace=True)
    organizer = RKOrganizer()
    parent_paths, dag_nodes = organizer.getSelectedDagNodes()
    document = RKx3d.X3D(Scene=RKx3d.Scene())
    organizer.maya2x3d(
        document.Scene,
        RKx3d.Scene(),
        parent_paths,
        dag_nodes,
        "character",
        output,
        "x3d",
    )
    packs = cmds.ls("*.rkHAnimMotionPack", objectsOnly=True) or []
    for pack in packs:
        selection = aom.MSelectionList()
        selection.add(pack)
        humanoid = organizer.trv.findExisting(character)
        organizer.processHAnimMotion(
            character, aom.MFnDagNode(selection.getDagPath(0)), humanoid
        )
        organizer.collectInterpolatorData()
    organizer.trv.x3d2disk(document, output, "x3d")
    return RKLoadSceneFromFile().disk2x3d(output)


def descendants(root):
    pending = [root]
    visited = set()
    while pending:
        node = pending.pop()
        identity = id(node)
        if identity in visited:
            continue
        visited.add(identity)
        yield node
        for field in ("children", "skeleton", "joints", "sites", "skin", "shapes"):
            value = getattr(node, field, None)
            if value is None:
                continue
            pending.extend(value if isinstance(value, (list, tuple)) else [value])


def validate_hanim(path):
    root = ET.parse(path).getroot()
    humanoids = list(root.iter("HAnimHumanoid"))
    if len(humanoids) != 1:
        raise AssertionError("Expected one HAnimHumanoid")
    humanoid = humanoids[0]
    semantic_names = {
        joint.attrib.get("name") for joint in root.iter("HAnimJoint")
    }
    if not {"humanoid_root", "vl5"}.issubset(semantic_names):
        raise AssertionError("HAnim semantic joint names were not exported")
    if not any(
        site.attrib.get("name") == "l_hand_pt"
        for site in root.iter("HAnimSite")
    ):
        raise AssertionError("HAnim site was not exported")
    if not list(humanoid.iter("Shape")):
        raise AssertionError("HAnim skin shapes were not exported")
    if not any("skinCoordIndex" in joint.attrib
               for joint in root.iter("HAnimJoint")):
        raise AssertionError("HAnim joint skin weights were not exported")
    for field in (
        "jointBindingPositions",
        "jointBindingRotations",
        "jointBindingScales",
    ):
        if field not in humanoid.attrib:
            raise AssertionError(
                "HAnim binding field {} was not exported".format(field)
            )
    motions = list(root.iter("HAnimMotion"))
    if len(motions) != 1:
        raise AssertionError("rkAnimPack motion was not exported")
    motion = motions[0]
    if motion.attrib.get("joints") != "vl5":
        raise AssertionError(
            "HAnimMotion did not use the semantic joint name"
        )
    if not motion.attrib.get("values"):
        raise AssertionError("HAnimMotion values were not sampled")


def validate_cge(path):
    root = ET.parse(path).getroot()
    skins = list(root.iter("Skin"))
    if len(skins) != 1:
        raise AssertionError("Expected one CGESkin")
    skin = skins[0]
    if len(list(skin.iter("Transform"))) < 2:
        raise AssertionError("CGESkin joint order is incomplete")
    if not list(skin.iter("Shape")):
        raise AssertionError("CGESkin shapes were not exported")
    if len(skin.attrib.get("inverseBindMatrices", "").split()) < 32:
        raise AssertionError("CGESkin inverse bind matrices are incomplete")
    if not any(
        "skinJoints0" in geometry.attrib
        or "skinJoints1" in geometry.attrib
        for geometry in list(skin.iter("IndexedTriangleSet"))
        + list(skin.iter("IndexedFaceSet"))
    ):
        raise AssertionError("CGESkin weights were not exported")


def main():
    with tempfile.TemporaryDirectory(prefix="rawkee_character_") as directory:
        configure_options(directory)
        character = build_character("HAnimHumanoid")
        hanim_path = os.path.join(directory, "character.x3d")

        # A default export pose is restored for the export only; the
        # character's own pose and the current frame come back afterwards.
        child = cmds.ls("Spine1_M", long=True)[0]
        root = cmds.ls("Root_M", long=True)[0]
        pose = cmds.dagPose(root, save=True, selection=False, name="ExportCharacter_default_export_pose")
        cmds.addAttr(character, longName="rkDefaultExportPose", attributeType="message")
        cmds.connectAttr(pose + ".message", character + ".rkDefaultExportPose")
        cmds.currentTime(1)
        user_rotation = cmds.getAttr(child + ".rotateZ")
        export_character(character, hanim_path)
        if cmds.currentTime(query=True) != 1:
            raise AssertionError("the export left the timeline at another frame")
        if abs(cmds.getAttr(child + ".rotateZ") - user_rotation) > 1e-6:
            raise AssertionError("the export did not put the user's pose back")
        validate_hanim(hanim_path)

        cmds.file(new=True, force=True)
        configure_options(directory)
        character = build_character("CGESkin")
        cge_path = os.path.join(directory, "character_cge.x3d")
        export_character(character, cge_path)
        validate_cge(cge_path)

    print("RawKee Maya HAnim/CGESkin export smoke test passed.")
    maya.standalone.uninitialize()


if __name__ == "__main__":
    main()
