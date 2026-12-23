import pathlib
import sys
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

maya.standalone.initialize(name="rawkee_rig_detection_smoke")

import maya.cmds as cmds

from rawkee.rig.RKRigAdapter import RKDetectionStatus
from rawkee4maya.maya.RKRigDetection import (
    RKAdvancedSkeletonRigAdapter,
    RKMGearRigAdapter,
)


def advanced_skeleton_character(name, with_face_marker=False):
    cmds.select(clear=True)
    root = cmds.group(empty=True, name=name)
    first = cmds.group(empty=True, name=name + "_a", parent=root)
    second = cmds.group(empty=True, name=name + "_b", parent=first)
    main = cmds.group(empty=True, name=name + "_Main", parent=second)
    cmds.addAttr(main, longName="version", attributeType="long")
    if with_face_marker:
        face = cmds.group(empty=True, name=name + "_FaceGroup", parent=main)
        cmds.group(empty=True, name=name + "_deep", parent=face)
    return cmds.ls(root, long=True)[0], cmds.ls(main, long=True)[0]


def mgear_rig(name):
    cmds.select(clear=True)
    rig = cmds.group(empty=True, name=name)
    cmds.addAttr(rig, longName="is_rig", attributeType="bool")
    cmds.setAttr(rig + ".is_rig", True)
    org = cmds.group(empty=True, name=name + "_jnt_org", parent=rig)
    cmds.select(clear=True)
    joint = cmds.joint(name=name + "_root")
    joint = cmds.parent(joint, org)[0]
    return cmds.ls(rig, long=True)[0], cmds.ls(joint, long=True)[0]


def main():
    cmds.file(new=True, force=True)
    adapter = RKAdvancedSkeletonRigAdapter()
    first_root, first_main = advanced_skeleton_character("chA", True)
    detection = adapter.detect([first_main])
    if detection.character_roots != (first_root,):
        raise AssertionError(
            "one character reported roots {}".format(detection.character_roots)
        )
    second_root, second_main = advanced_skeleton_character("chB")
    detection = adapter.detect([first_main, second_main])
    if detection.status != RKDetectionStatus.AMBIGUOUS:
        raise AssertionError("two Advanced Skeleton characters were not ambiguous")
    if set(detection.character_roots) != {first_root, second_root}:
        raise AssertionError("both Advanced Skeleton roots were not reported")

    cmds.file(new=True, force=True)
    rig_a, joint_a = mgear_rig("rigA")
    rig_b, joint_b = mgear_rig("rigB")
    mgear = RKMGearRigAdapter()
    if mgear._rig_marker(joint_b) != rig_b:
        raise AssertionError("mGear skeleton was matched to another rig")
    if mgear._rig_marker(joint_a) != rig_a:
        raise AssertionError("mGear skeleton did not find its own rig")
    cmds.delete(rig_b)
    if mgear._rig_marker(joint_a) != rig_a:
        raise AssertionError("mGear skeleton lost its rig")
    print("RawKee Maya rig detection smoke test passed.")


main()
