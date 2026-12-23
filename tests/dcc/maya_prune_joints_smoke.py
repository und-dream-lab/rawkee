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

maya.standalone.initialize(name="rawkee_prune_joints_smoke")

import maya.cmds as cmds

from rawkee4maya.maya.RKCharacterRigService import RKCharacterRigService


def build_rig():
    """Two end joints under plain transforms, outside the skin."""
    cmds.file(new=True, force=True)
    root = cmds.joint(name="hips", position=(0, 0, 0))
    spine = cmds.joint(name="spine", position=(0, 2, 0))
    arm = cmds.joint(name="armA", position=(1, 2, 0))
    rotated = cmds.group(empty=True, name="transformA")
    cmds.parent(rotated, spine, relative=True)
    cmds.setAttr(rotated + ".translate", 0.5, 1.0, 0.0)
    cmds.setAttr(rotated + ".rotate", 0, 0, 30)
    cmds.select(clear=True)
    end_a = cmds.joint(name="endA")
    cmds.parent(end_a, rotated, relative=True)
    plain = cmds.group(empty=True, name="transformB")
    cmds.parent(plain, arm, relative=True)
    cmds.select(clear=True)
    end_b = cmds.joint(name="endB")
    cmds.parent(end_b, plain, relative=True)
    cmds.setKeyframe(end_b, attribute="rotateZ", time=1, value=0)
    cmds.setKeyframe(end_b, attribute="rotateZ", time=10, value=45)
    mesh = cmds.polyCylinder(
        name="body", height=4, radius=0.5, subdivisionsY=8
    )[0]
    cmds.move(0, 2, 0, mesh)
    cmds.makeIdentity(mesh, apply=True, translate=True)
    cmds.select(root, spine, arm, mesh)
    cmds.skinCluster(
        root, spine, arm, mesh, toSelectedBones=True, maximumInfluences=3,
    )
    cmds.dagPose(root, bindPose=True, save=True)
    return root, mesh


def vertices(mesh):
    cmds.currentTime(1)
    return cmds.xform(mesh + ".vtx[*]", query=True, worldSpace=True, t=True)


def skin_state(mesh):
    """Influence short name -> weights per vertex, and the skinning method."""
    cluster = cmds.ls(cmds.listHistory(mesh) or [], type="skinCluster")[0]
    influences = cmds.skinCluster(cluster, query=True, influence=True)
    count = cmds.polyEvaluate(mesh, vertex=True)
    weights = {}
    for vertex in range(count):
        values = cmds.skinPercent(
            cluster, "{}.vtx[{}]".format(mesh, vertex), query=True, value=True
        )
        for influence, value in zip(influences, values):
            weights[(vertex, influence.rsplit("|", 1)[-1])] = value
    return weights, cmds.getAttr(cluster + ".skinningMethod")


def main():
    for export_type, configuration in (
        ("HAnimHumanoid", "RAWKEE"),
        ("HAnimHumanoid", "BASIC"),
        ("CGESkin", "RAWKEE"),
    ):
        label = "{} {}".format(export_type, configuration)
        root, mesh = build_rig()
        cluster = cmds.ls(cmds.listHistory(mesh) or [], type="skinCluster")[0]
        cmds.setAttr(cluster + ".skinningMethod", 1)
        original_skin = skin_state(mesh)
        before = vertices(mesh)
        service = RKCharacterRigService()
        service.inspect([root])
        # The Outliner menu converts with its own service, leaving this one
        # holding the paths of the rig that was moved.
        stale_service = RKCharacterRigService()
        stale_service.inspect([root])
        stale_service.add_named_pose("beforeConversion")
        result = service.convert(export_type, configuration)
        container = result["container"]
        cmds.select(container)
        stale_service.add_named_pose("afterConversion")
        listed = {
            pose["name"]: pose for pose in stale_service.list_named_poses()
        }
        if set(listed) != {
            "beforeConversion", "afterConversion", "hips_default_export_pose"
        }:
            raise AssertionError(
                "{}: poses after a conversion by another service: {}".format(
                    label, sorted(listed)
                )
            )

        export_root = result["root_joint"]
        default_poses = cmds.listConnections(
            container + ".rkDefaultExportPose", source=True, destination=False
        ) or []
        if len(default_poses) != 1 or not default_poses[0].endswith(
            "_default_export_pose"
        ):
            raise AssertionError(
                "{}: no default export pose on the container".format(label)
            )
        export_joints = [export_root] + cmds.listRelatives(
            export_root, allDescendents=True, type="joint", fullPath=True
        )
        if any("end" in joint.rsplit("|", 1)[-1] for joint in export_joints):
            raise AssertionError(
                "{}: a joint under a transform was not pruned".format(label)
            )
        if len(export_joints) != 3:
            raise AssertionError(
                "{}: expected 3 export joints, found {}".format(
                    label, len(export_joints)
                )
            )
        moved = max(abs(a - b) for a, b in zip(before, vertices(mesh)))
        if moved > 0.001:
            raise AssertionError(
                "{}: the mesh moved by {}".format(label, moved)
            )
        # The original rig keeps its joints unless it is the export skeleton.
        source_has_ends = bool(cmds.ls("endA", "endB", type="joint"))
        if source_has_ends == (configuration == "RAWKEE" and
                               export_type == "HAnimHumanoid"):
            raise AssertionError(
                "{}: the original rig was pruned unexpectedly".format(label)
            )

        # A pose saved before the conversion still applies.
        stale_service.apply_named_pose(listed["beforeConversion"]["source_id"])

        cmds.select(container)
        service.remove_conversion()
        if cmds.objExists(default_poses[0]):
            raise AssertionError(
                "{}: the default export pose outlived the conversion".format(
                    label
                )
            )
        # The meshes are bound to the source skeleton again, with the weights
        # and settings they had.
        restored_skin = skin_state(cmds.ls("body", long=True)[0])
        if restored_skin[1] != original_skin[1]:
            raise AssertionError(
                "{}: the skinning method was not restored".format(label)
            )
        if set(restored_skin[0]) != set(original_skin[0]) or any(
            abs(restored_skin[0][key] - original_skin[0][key]) > 1e-4
            for key in original_skin[0]
        ):
            raise AssertionError(
                "{}: the skin weights were not restored".format(label)
            )
    print("PRUNE_JOINTS_OK")


main()
