"""GUI-independent workflow service for RawKee character-rig integration."""

import json
import re

import maya.api.OpenMaya as om
import maya.api.OpenMayaAnim as oma
import maya.cmds as cmds
import maya.mel as mel
import rawkee4maya.maya.nodes.sticker as stk

from rawkee.rig.RKHAnimLOA import articulation_level
from rawkee.rig.RKJointMapping import hanim_joint_from_label
from rawkee.rig.RKRigAdapter import RKDetectionStatus
from rawkee4maya.maya.RKRigDetection import (
    advanced_skeleton_rig_root,
    default_registry,
    find_advanced_skeleton_main,
)


class RKCharacterRigService:
    """Resolve a selected character and expose normalized UI operations."""

    def __init__(self, registry=None):
        self.registry = registry or default_registry()
        self.selection = ()
        self.report = None
        self.character = None
        self.adapter = None
        self._character_root_uuid = []
        self._skin_state = []

    def inspect(self, selected_nodes=None):
        selection = (
            list(selected_nodes)
            if selected_nodes is not None
            else cmds.ls(selection=True, long=True) or []
        )
        if not selection:
            raise ValueError("Select a character rig or deformation joint.")
        report = self.registry.detect(selection)
        if report.selected.status == RKDetectionStatus.UNSUPPORTED:
            raise LookupError(
                report.selected.warnings[0]
                if report.selected.warnings else
                "No supported rig system was detected."
            )
        if report.selected.status == RKDetectionStatus.AMBIGUOUS:
            raise ValueError(
                "Rig detection is ambiguous; select one character."
            )
        adapter = self.registry.adapter_for(report.selected.system)
        character = self.registry.describe(selection, report)
        self.selection = tuple(selection)
        self.report = report
        self.character = character
        self.adapter = adapter
        self._character_root_uuid = cmds.ls(
            character.character_root, uuid=True
        )
        data = report.to_dict()
        data["character"] = character.to_dict()
        return data

    def capture_pose(
        self,
        pose_name,
        semantic_name="exportPose",
        is_export_pose=True,
    ):
        self._require_character()
        pose = self.adapter.capture_pose(
            self._character_root(),
            pose_name,
            semantic_name,
            is_export_pose,
        )
        if is_export_pose:
            for previous in self.adapter.list_poses(
                self._character_root()
            ):
                if (
                    previous.source_id
                    and previous.source_id != pose.source_id
                    and previous.is_export_pose
                ):
                    if not cmds.attributeQuery(
                        "rkPoseExport",
                        node=previous.source_id,
                        exists=True,
                    ):
                        cmds.addAttr(
                            previous.source_id,
                            longName="rkPoseExport",
                            attributeType="bool",
                        )
                    cmds.setAttr(
                        "{}.rkPoseExport".format(previous.source_id),
                        False,
                    )
            self.character = self.adapter.describe(self._character_root())
        return pose.to_dict()

    def apply_export_pose(self):
        self._require_character()
        pose = self.adapter.apply_export_pose(self._character_root())
        return pose.to_dict()

    def list_named_poses(self):
        """Poses captured from the controls of the inspected character."""
        self._require_character()
        return [
            pose.to_dict()
            for pose in self.adapter.list_poses(self._character_root())
            if pose.values
        ]

    def add_named_pose(self, pose_name):
        """Capture the controls' current values as a new, named pose."""
        name = (pose_name or "").strip()
        if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name):
            raise ValueError(
                "A pose name must start with a letter or underscore and "
                "contain only letters, digits and underscores."
            )
        if cmds.objExists(name):
            raise ValueError(
                "A node named '{}' already exists in the scene; choose "
                "another pose name.".format(name)
            )
        return self.capture_pose(name, "", False)

    def apply_named_pose(self, source_id):
        pose = self._find_named_pose(source_id)
        self.adapter.apply_pose(self._character_root(), pose)
        return pose.to_dict()

    def delete_named_pose(self, source_id):
        pose = self._find_named_pose(source_id)
        cmds.delete(pose.source_id)
        self.character = self.adapter.describe(self._character_root())

    def _find_named_pose(self, source_id):
        self._require_character()
        for pose in self.adapter.list_poses(self._character_root()):
            if pose.source_id == source_id and pose.values:
                return pose
        raise LookupError(
            "The pose '{}' was not found on the inspected character.".format(
                source_id
            )
        )

    @staticmethod
    def _freeze_to_offset_parent_matrix(root_joint):
        """Freeze a joint hierarchy, then move each translation into
        offsetParentMatrix so every joint has an identity local transform."""
        cmds.makeIdentity(
            root_joint,
            apply=True,
            translate=True,
            rotate=True,
            scale=True,
            jointOrient=True,
        )
        for joint in [root_joint] + sorted(
            cmds.listRelatives(
                root_joint, allDescendents=True, type="joint",
                fullPath=True,
            ) or [],
            key=lambda path: path.count("|"),
        ):
            x, y, z = cmds.getAttr(joint + ".translate")[0]
            cmds.setAttr(
                joint + ".offsetParentMatrix",
                [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1],
                type="matrix",
            )
            cmds.setAttr(joint + ".translate", 0.0, 0.0, 0.0, type="double3")

    def _capture_default_export_pose(self):
        """Capture the character's current pose as its default export pose,
        the way Capture Export Pose does, and return the pose node."""
        base = "{}_default_export_pose".format(self._rig_name(self.character))
        name, index = base, 1
        while cmds.objExists(name):
            name = "{}{}".format(base, index)
            index += 1
        try:
            return self.capture_pose(name, "exportPose", True)["source_id"]
        except (LookupError, RuntimeError, ValueError, NotImplementedError) as error:
            cmds.warning(
                "RawKee could not capture a default export pose: {}".format(
                    error
                )
            )
            return ""

    @staticmethod
    def _attach_default_export_pose(container, pose_node):
        """Record which pose is the container's default export pose, so the
        exporter can find it."""
        if not pose_node or not cmds.objExists(pose_node):
            return
        if not cmds.attributeQuery(
            "rkDefaultExportPose", node=container, exists=True
        ):
            cmds.addAttr(
                container,
                longName="rkDefaultExportPose",
                attributeType="message",
            )
        cmds.connectAttr(
            pose_node + ".message",
            container + ".rkDefaultExportPose",
            force=True,
        )

    @staticmethod
    def _prune_joints_under_transforms(root):
        """Delete every joint whose parent is a transform, with the joints
        below it. A joint under a transform is not part of the HAnim
        skeleton."""
        pruned = []
        for joint in sorted(
            cmds.listRelatives(
                root, allDescendents=True, type="joint", fullPath=True
            ) or [],
            key=lambda path: path.count("|"),
        ):
            if not cmds.objExists(joint):
                continue
            parent = cmds.listRelatives(joint, parent=True, fullPath=True)[0]
            if cmds.nodeType(parent) != "joint":
                pruned.append(joint.rsplit("|", 1)[-1])
                cmds.delete(joint)
        if pruned:
            print(
                "// RawKee: pruned {} joints under transforms: {}".format(
                    len(pruned), ", ".join(pruned)
                )
            )
        return pruned

    def _apply_detected_loa(self, container):
        """Set the container's LOA from the labels of its export skeleton."""
        joints = []
        for root in cmds.listRelatives(
            container, children=True, type="joint", fullPath=True
        ) or []:
            joints.append(root)
            joints.extend(cmds.listRelatives(
                root, allDescendents=True, type="joint", fullPath=True
            ) or [])
        names = [
            hanim_joint_from_label(
                joint,
                cmds.getAttr(joint + ".type"),
                cmds.getAttr(joint + ".otherType"),
                cmds.getAttr(joint + ".side"),
            )[0]
            for joint in joints
        ]
        loa = articulation_level(name for name in names if name)
        cmds.setAttr(container + ".LOA", loa)
        return loa

    def convert(
        self,
        export_type,
        skeletal_configuration="RAWKEE",
    ):
        self._require_character()
        export_type = export_type.upper()
        if export_type not in ("HANIMHUMANOID", "CGESKIN"):
            raise ValueError(
                "Export type must be HAnimHumanoid or CGESkin."
            )
        if self.character.system.value == "advanced_skeleton":
            return self._convert_advanced_skeleton(
                export_type, skeletal_configuration
            )
        if self.character.system.value == "mgear":
            return self._convert_mgear(export_type, skeletal_configuration)
        canonical_type = (
            "HAnimHumanoid"
            if export_type == "HANIMHUMANOID" else "CGESkin"
        )
        container_name = "HAnim_{}".format(
            self._rig_name(self.character)
        )
        container = cmds.group(
            empty=True,
            name=container_name,
        )
        root = self.character.skeleton_root
        cmds.addAttr(
            container,
            longName="x3dGroupType",
            dataType="string",
            keyable=False,
        )
        cmds.setAttr(
            container + ".x3dGroupType",
            canonical_type,
            type="string",
            lock=True,
        )
        if canonical_type == "HAnimHumanoid":
            cmds.addAttr(
                container,
                longName="hanimName",
                dataType="string",
            )
            cmds.setAttr(
                container + ".hanimName",
                container.rsplit("|", 1)[-1],
                type="string",
            )
            if not cmds.attributeQuery(
                "LOA", node=container, exists=True
            ):
                cmds.addAttr(
                    container,
                    longName="levelOfArticulation",
                    shortName="LOA",
                    attributeType="long",
                    keyable=False,
                    defaultValue=-1,
                    minValue=-1,
                    maxValue=5,
                )
            if not cmds.attributeQuery(
                "skeletalConfiguration", node=container, exists=True
            ):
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
        sticker = (
            "x3dHAnimHumanoid.png"
            if canonical_type == "HAnimHumanoid"
            else "x3dCGESkin.png"
        )
        try:
            stk.put(container, sticker)
        except Exception as error:
            cmds.warning(
                "RawKee conversion completed but the outliner icon failed: "
                "{}".format(error)
            )

        source_rig = self._source_rig_transform(root)
        source_rig_uuid = cmds.ls(source_rig, uuid=True) if source_rig else []
        source_parent = (
            cmds.listRelatives(
                source_rig, parent=True, fullPath=True
            )[0]
            if source_rig and cmds.listRelatives(
                source_rig, parent=True, fullPath=True
            )
            else ""
        )
        root_uuid = cmds.ls(root, uuid=True)
        root_parent = (
            cmds.listRelatives(root, parent=True, fullPath=True) or [""]
        )[0]
        character_root_uuid = cmds.ls(
            self.character.character_root, uuid=True
        )
        # RAWKEE exports the joints' local transforms as they are, so the
        # source skeleton itself becomes the export skeleton; every other
        # conversion builds a duplicate skeleton that follows the source.
        in_place = (
            canonical_type == "HAnimHumanoid"
            and skeletal_configuration == "RAWKEE"
        )
        joint_pairs = []
        self._skin_state = []
        if in_place:
            # The source skeleton is the export skeleton, so it is pruned,
            # and then its pose is captured.
            self._prune_joints_under_transforms(root)
            self._attach_default_export_pose(
                container, self._capture_default_export_pose()
            )
            meshes = []
            for skin in self.character.skins:
                mesh_shape = cmds.ls(skin.mesh, long=True)
                if mesh_shape:
                    meshes.append(cmds.listRelatives(
                        mesh_shape[0], parent=True, fullPath=True
                    )[0])
            cmds.parent(root, container)
            exported_root = cmds.ls(root_uuid, long=True)[0]
            joint_map = {
                joint: joint for joint in [exported_root] + (
                    cmds.listRelatives(
                        exported_root, allDescendents=True,
                        type="joint", fullPath=True,
                    ) or []
                )
            }
            constraints = []
        else:
            # Capture the default export pose from the rig as it is, then
            # duplicate the skeleton and rebind the meshes with the rig in
            # its bind pose, then put the rig back in the pose it was in.
            self._attach_default_export_pose(
                container, self._capture_default_export_pose()
            )
            current_pose = self._force_bind_pose(root)
            try:
                exported_root = cmds.duplicate(
                    root, renameChildren=True
                )[0]
                cmds.parent(exported_root, container)
                joint_map = self._map_joint_hierarchy(root, exported_root)
                # Only the duplicate is pruned; the source rig is not touched.
                self._prune_joints_under_transforms(exported_root)
                joint_map = {
                    source: target for source, target in joint_map.items()
                    if cmds.objExists(target)
                }
                # CGESkin and RAWKEE export the joints' local transforms, so
                # only the BASIC HAnim configuration is frozen.
                if (
                    canonical_type == "HAnimHumanoid"
                    and skeletal_configuration == "BASIC"
                ):
                    self._freeze_to_offset_parent_matrix(exported_root)
                self._validate_source_joint_labels(joint_map)
                constraints = self._constrain_export_skeleton(joint_map)
                # The source rig may hold the meshes, so move it only after
                # the skin clusters have been retargeted.
                meshes = self._retarget_skin_clusters(joint_map)
                # By UUID, since the source rig moves under the container.
                joint_pairs = [
                    [cmds.ls(source, uuid=True)[0], cmds.ls(target, uuid=True)[0]]
                    for source, target in joint_map.items()
                ]
            finally:
                self._restore_pose(current_pose)
        exported_root_uuid = cmds.ls(exported_root, uuid=True)
        loa = (
            self._apply_detected_loa(container)
            if canonical_type == "HAnimHumanoid" else None
        )
        if source_rig:
            cmds.parent(source_rig, container)
            source_rig = cmds.ls(source_rig_uuid, long=True)[0]
            verified_parent = cmds.listRelatives(
                source_rig, parent=True, fullPath=True
            ) or []
            if verified_parent != cmds.ls(container, long=True):
                raise RuntimeError(
                    "Source rig transform '{}' could not be parented under "
                    "HAnim container '{}'.".format(source_rig, container)
                )
        exported_root = cmds.ls(exported_root_uuid, long=True)[0]
        cmds.addAttr(
            container,
            longName="rkSourceSkeleton",
            dataType="string",
        )
        cmds.setAttr(
            container + ".rkSourceSkeleton",
            cmds.ls(root_uuid, long=True)[0],
            type="string",
        )
        cmds.addAttr(
            container,
            longName="rkSourceRig",
            dataType="string",
        )
        cmds.setAttr(
            container + ".rkSourceRig",
            source_rig or "",
            type="string",
        )
        cmds.addAttr(
            container,
            longName="rkRawKeeConversion",
            dataType="string",
        )
        cmds.setAttr(
            container + ".rkRawKeeConversion",
            json.dumps({
                "source_rig": source_rig or "",
                "source_parent": source_parent,
                "in_place": in_place,
                "skeleton_uuid": root_uuid[0] if root_uuid else "",
                "skeleton_parent": root_parent,
                "root": exported_root,
                "meshes": meshes,
                "constraints": constraints,
                "joint_pairs": joint_pairs,
                "skins": self._skin_state,
            }),
            type="string",
        )
        cmds.select(container, replace=True)
        try:
            self._reinspect_after_conversion(character_root_uuid)
        except (LookupError, ValueError):
            # The source skeleton no longer carries the skin, so it is not
            # detected again. The inspected character is kept: its root is
            # looked up by UUID, and poses live on the source skeleton.
            pass
        result = {
            "container": container,
            "export_type": canonical_type,
            "root_joint": exported_root,
            "joint_count": len(joint_map),
            "mesh_count": len(meshes),
            "meshes": meshes,
            "constraints": constraints,
        }
        if canonical_type == "HAnimHumanoid":
            result["loa"] = loa
        return result

    def _convert_advanced_skeleton(self, export_type, skeletal_configuration):
        is_hanim = export_type == "HANIMHUMANOID"
        rig_root = advanced_skeleton_rig_root(
            find_advanced_skeleton_main(self.selection)
        )
        rig_root_uuid = cmds.ls(rig_root, uuid=True)
        default_pose = self._capture_default_export_pose()
        if is_hanim:
            cmds.rkAdvancedSkeleton()
        else:
            cmds.rkAdvancedSkeleton("CGESkin")
        selected = cmds.ls(selection=True, long=True) or []
        if not selected:
            raise RuntimeError(
                "rkAdvancedSkeleton did not leave a container selected."
            )
        container = selected[0]
        self._attach_default_export_pose(container, default_pose)
        cmds.parent(rig_root, container)
        if is_hanim:
            cmds.setAttr(
                container + ".skeletalConfiguration",
                skeletal_configuration,
                type="string",
            )
        if is_hanim and skeletal_configuration == "BASIC":
            # The game skeleton is constrained to the rig; release it so it
            # can be frozen, then reconnect it.
            mel.eval("asCustomOrientJointsDisconnect()")
            self._freeze_to_offset_parent_matrix(
                cmds.listRelatives(
                    container, children=True, type="joint", fullPath=True
                )[0]
            )
            mel.eval("asCustomOrientJointsConnect()")
        cmds.rkTransferSkinASGS()
        loa = self._apply_detected_loa(container) if is_hanim else None
        roots = cmds.listRelatives(
            container, children=True, type="joint", fullPath=True
        ) or []
        if len(roots) != 1:
            raise RuntimeError(
                "Expected one generated export skeleton root under {}; "
                "found {}.".format(container, len(roots))
            )
        root = roots[0]
        exported_joints = [root] + (
            cmds.listRelatives(
                root, allDescendents=True, type="joint", fullPath=True
            ) or []
        )
        constraints = []
        for joint in exported_joints:
            existing = cmds.listRelatives(
                joint, children=True, type="parentConstraint"
            ) or []
            if not existing:
                raise RuntimeError(
                    "Advanced Skeleton export joint {} has no "
                    "_ha_parentConstraint.".format(joint)
                )
            constraints.extend(existing)
        meshes = []
        for skin in self.character.skins:
            mesh = cmds.ls(skin.mesh, long=True)
            if mesh:
                meshes.append(mesh[0])
        cmds.select(container, replace=True)
        self._reinspect_after_conversion(rig_root_uuid)
        result = {
            "container": container,
            "export_type": "HAnimHumanoid" if is_hanim else "CGESkin",
            "root_joint": root,
            "rig_root": rig_root,
            "joint_count": len(exported_joints),
            "mesh_count": len(meshes),
            "meshes": meshes,
            "constraints": constraints,
        }
        if is_hanim:
            result["loa"] = loa
        return result

    def _convert_mgear(self, export_type, skeletal_configuration):
        root = self.character.skeleton_root
        rig_root_uuid = cmds.ls(
            self.adapter._rig_marker(self.character.character_root),
            uuid=True,
        )
        default_pose = self._capture_default_export_pose()
        # Saving the pose selects the new dagPose node; the mGear commands
        # read the skeleton root from the selection.
        cmds.select(root, replace=True)
        if export_type == "HANIMHUMANOID":
            container = cmds.rkMGearSkelToHAnim(skeletal_configuration)
            if isinstance(container, (list, tuple)):
                container = container[0] if container else ""
            if not container:
                raise RuntimeError(
                    "rkMGearSkelToHAnim did not create an HAnim container."
                )
            loa = self._apply_detected_loa(container)
        else:
            cmds.rkMGearSkelToCGESkin()
            # The mGear rig root is the CGESkin container.
            container = (cmds.ls(rig_root_uuid, long=True) or [""])[0]
        self._attach_default_export_pose(container, default_pose)
        self._reinspect_after_conversion(rig_root_uuid)
        result = {
            "system": "mgear",
            "export_type": (
                "HAnimHumanoid"
                if export_type == "HANIMHUMANOID" else "CGESkin"
            ),
            "source_joint": root,
        }
        if export_type == "HANIMHUMANOID":
            result["loa"] = loa
        return result

    def _reinspect_after_conversion(self, rig_root_uuid):
        """Conversion moves or deletes the nodes inspected earlier."""
        rig_root = cmds.ls(rig_root_uuid, long=True)
        if rig_root:
            self.inspect(rig_root)

    def remove_conversion(self):
        selected = cmds.ls(selection=True, long=True) or []
        candidates = [
            node for node in selected
            if cmds.attributeQuery(
                "rkRawKeeConversion", node=node, exists=True
            )
        ]
        if not candidates:
            candidates = []
        if len(candidates) != 1:
            raise LookupError(
                "Select the RawKee export character to remove, or leave "
                "only one generated export character in the scene."
            )
        node = candidates[0]
        short_node = cmds.ls(node, shortNames=True)[0]
        state = json.loads(cmds.getAttr(
            node + ".rkRawKeeConversion"
        ))
        source_rig = state.get("source_rig", "")
        source_parent = state.get("source_parent", "")
        if source_rig and cmds.objExists(source_rig):
            if source_parent and cmds.objExists(source_parent):
                cmds.parent(source_rig, source_parent)
            else:
                cmds.parent(source_rig, world=True)
        if state.get("in_place"):
            # The skeleton was moved here, not duplicated: put it back before
            # the container is deleted.
            skeleton = (
                cmds.ls(state["skeleton_uuid"], long=True)
                if state.get("skeleton_uuid") else []
            )
            skeleton_parent = state.get("skeleton_parent", "")
            if skeleton:
                if skeleton_parent and cmds.objExists(skeleton_parent):
                    cmds.parent(skeleton[0], skeleton_parent)
                else:
                    cmds.parent(skeleton[0], world=True)
        default_poses = (
            cmds.listConnections(
                node + ".rkDefaultExportPose", source=True, destination=False
            ) or []
            if cmds.attributeQuery(
                "rkDefaultExportPose", node=node, exists=True
            ) else []
        )
        if not state.get("in_place"):
            # The meshes are bound to the export skeleton that is about to be
            # deleted; bind them back to the source skeleton first.
            self._restore_source_skins(state)
        cmds.delete(node)
        for pose in default_poses:
            if cmds.objExists(pose):
                cmds.delete(pose)
        return short_node

    @staticmethod
    def _rig_name(character):
        marker = character.character_root.rsplit("|", 1)[-1]
        return marker.replace(":", "_")

    def _source_rig_transform(self, root):
        for selected in self.selection:
            if (
                cmds.objExists(selected)
                and cmds.nodeType(selected) == "transform"
                and cmds.attributeQuery(
                    "is_rig", node=selected, exists=True
                )
                and cmds.listRelatives(
                    selected, allDescendents=True, type="joint",
                    fullPath=True
                )
            ):
                descendants = cmds.listRelatives(
                    selected, allDescendents=True, type="joint",
                    fullPath=True
                ) or []
                if root in descendants or any(
                    cmds.ls(root, shortNames=True)[0]
                    == cmds.ls(joint, shortNames=True)[0]
                    for joint in descendants
                ):
                    return selected
        current = root
        while True:
            parent = cmds.listRelatives(
                current, parent=True, fullPath=True
            ) or []
            if not parent:
                return self._character_group(root, current)
            current = parent[0]
            if cmds.attributeQuery(
                "is_rig", node=current, exists=True
            ):
                return current

    @staticmethod
    def _character_group(root, top):
        """The top-level transform above ``root`` if it holds only this skeleton.

        Rigs with no marker (such as a HumanIK character) still keep their
        meshes and skeleton under one group; that group is the character's
        transform. A group shared with other skeletons is left alone.
        """
        if top == root:
            return ""
        group_joints = set(cmds.listRelatives(
            top, allDescendents=True, type="joint", fullPath=True
        ) or [])
        skeleton = {root}.union(cmds.listRelatives(
            root, allDescendents=True, type="joint", fullPath=True
        ) or [])
        return top if group_joints == skeleton else ""

    def _map_joint_hierarchy(self, source_root, exported_root):
        sources = [source_root] + (
            cmds.listRelatives(
                source_root, allDescendents=True,
                fullPath=True, type="joint"
            ) or []
        )
        exports = [exported_root] + (
            cmds.listRelatives(
                exported_root, allDescendents=True,
                fullPath=True, type="joint"
            ) or []
        )
        if len(sources) != len(exports):
            raise ValueError(
                "Duplicated skeleton does not match the source hierarchy."
            )
        return dict(zip(sources, exports))

    @staticmethod
    def _validate_source_joint_labels(joint_map):
        for source, target in joint_map.items():
            for attribute in ("type", "side", "otherType"):
                if not cmds.attributeQuery(
                    attribute, node=source, exists=True
                ):
                    continue
                if not cmds.attributeQuery(
                    attribute, node=target, exists=True
                ):
                    raise RuntimeError(
                        "Export joint {} is missing Maya label attribute {}."
                        .format(target, attribute)
                    )
                value = cmds.getAttr(source + "." + attribute)
                if attribute == "otherType":
                    cmds.setAttr(
                        target + "." + attribute, value or "", type="string"
                    )
                else:
                    cmds.setAttr(target + "." + attribute, value)

    @staticmethod
    def _constrain_export_skeleton(joint_map):
        constraints = []
        for source, target in joint_map.items():
            created = cmds.parentConstraint(
                source,
                target,
                maintainOffset=True,
                name=cmds.ls(target, shortNames=True)[0]
                + "_ha_parentConstraint1",
            )
            constraint = created[0]
            targets = cmds.parentConstraint(
                constraint, query=True, targetList=True
            ) or []
            if not targets or cmds.ls(targets[0], long=True) != cmds.ls(
                source, long=True
            ):
                raise RuntimeError(
                    "Parent constraint {} did not target the expected "
                    "source joint {}.".format(constraint, source)
                )
            constraints.append(constraint)
        return constraints

    _SKIN_SETTINGS = (
        "skinningMethod", "normalizeWeights", "maxInfluences",
        "maintainMaxInfluences", "weightDistribution", "envelope",
    )

    @classmethod
    def _skin_settings(cls, cluster):
        return {
            attribute: cmds.getAttr("{}.{}".format(cluster, attribute))
            for attribute in cls._SKIN_SETTINGS
            if cmds.attributeQuery(attribute, node=cluster, exists=True)
        }

    @staticmethod
    def _apply_skin_settings(cluster, settings):
        for attribute, value in settings.items():
            try:
                cmds.setAttr("{}.{}".format(cluster, attribute), value)
            except RuntimeError:
                pass

    def _rebind_skin(self, mesh_shape, old_cluster, new_influence):
        """Replace a skinCluster by one bound to other joints, with the same
        weights. ``new_influence`` maps each old influence's path to the
        joint that takes its place."""
        mesh_transform = cmds.listRelatives(
            mesh_shape, parent=True, fullPath=True
        )[0]
        old_fn = self._skin_cluster_fn(old_cluster)
        mesh_path = self._dag_path(mesh_shape)
        vertices = om.MFnSingleIndexedComponent()
        components = vertices.create(om.MFn.kMeshVertComponent)
        vertices.addElements(
            list(range(om.MFnMesh(mesh_path).numVertices))
        )
        # Read the weights straight from the cluster, one value per
        # vertex per influence, in the cluster's influence order.
        weights, _ = old_fn.getWeights(mesh_path, components)
        old_influences = [
            path.fullPathName() for path in old_fn.influenceObjects()
        ]
        new_influences = [new_influence(name) for name in old_influences]
        cmds.delete(old_cluster)
        new_cluster = cmds.skinCluster(
            new_influences,
            mesh_transform,
            toSelectedBones=True,
        )[0]
        new_fn = self._skin_cluster_fn(new_cluster)
        new_paths = [
            path.fullPathName() for path in new_fn.influenceObjects()
        ]
        indices = om.MIntArray([
            new_paths.index(cmds.ls(joint, long=True)[0])
            for joint in new_influences
        ])
        new_fn.setWeights(
            self._dag_path(mesh_shape),
            components,
            indices,
            weights,
            normalize=False,
            returnOldWeights=False,
        )
        return new_cluster

    def _retarget_skin_clusters(self, joint_map):
        new_by_short = {
            source.rsplit("|", 1)[-1]: target
            for source, target in joint_map.items()
        }

        def export_joint(name):
            return joint_map.get(name) or new_by_short[name.rsplit("|", 1)[-1]]

        meshes = []
        self._skin_state = []
        for skin in self.character.skins:
            mesh_shape = cmds.ls(skin.mesh, long=True)
            if not mesh_shape:
                continue
            mesh_transform = cmds.listRelatives(
                mesh_shape[0], parent=True, fullPath=True
            )[0]
            # What the conversion replaces is recorded, so removing the
            # conversion can put it back.
            settings = self._skin_settings(skin.skin_cluster)
            new_cluster = self._rebind_skin(
                mesh_shape[0], skin.skin_cluster, export_joint
            )
            self._apply_skin_settings(new_cluster, settings)
            self._skin_state.append({
                "mesh": cmds.ls(mesh_transform, uuid=True)[0],
                "settings": settings,
            })
            meshes.append(mesh_transform)
        return list(dict.fromkeys(meshes))

    def _restore_source_skins(self, state):
        """Bind the meshes back to the source skeleton, with the weights and
        settings they have now, before the export skeleton is deleted."""
        source_by_export = {
            export_uuid: source_uuid
            for source_uuid, export_uuid in state.get("joint_pairs", ())
        }

        def source_joint(name):
            source_uuid = source_by_export.get(cmds.ls(name, uuid=True)[0])
            found = cmds.ls(source_uuid, long=True) if source_uuid else []
            if not found:
                raise LookupError(name)
            return found[0]

        for skin in state.get("skins", ()):
            mesh = cmds.ls(skin["mesh"], long=True)
            shapes = cmds.listRelatives(
                mesh[0], shapes=True, fullPath=True, noIntermediate=True,
                type="mesh",
            ) if mesh else []
            clusters = cmds.ls(
                cmds.listHistory(shapes[0]) or [], type="skinCluster"
            ) if shapes else []
            if not clusters:
                continue
            try:
                new_cluster = self._rebind_skin(
                    shapes[0], clusters[0], source_joint
                )
            except LookupError as error:
                cmds.warning(
                    "RawKee: '{}' could not be bound back to the source "
                    "skeleton; {} has no source joint.".format(
                        mesh[0], error
                    )
                )
                continue
            self._apply_skin_settings(new_cluster, skin.get("settings", {}))

    @staticmethod
    def _force_bind_pose(root):
        """Put the skeleton in its bind pose.

        Returns the node holding the pose it was in, or an empty string if
        the skeleton has no bind pose.
        """
        bind_poses = cmds.dagPose(root, query=True, bindPose=True) or []
        if not bind_poses:
            return ""
        current_pose = cmds.dagPose(root, save=True, selection=False)
        cmds.dagPose(bind_poses[0], restore=True)
        return current_pose

    @staticmethod
    def _restore_pose(pose_node):
        if pose_node and cmds.objExists(pose_node):
            cmds.dagPose(pose_node, restore=True)
            cmds.delete(pose_node)

    @staticmethod
    def _dag_path(node):
        selection = om.MSelectionList()
        selection.add(node)
        return selection.getDagPath(0)

    @staticmethod
    def _skin_cluster_fn(cluster):
        selection = om.MSelectionList()
        selection.add(cluster)
        return oma.MFnSkinCluster(selection.getDependNode(0))

    def inspect_text(self, selected_nodes=None):
        return json.dumps(
            self.inspect(selected_nodes),
            indent=2,
            sort_keys=True,
        )

    def _require_character(self):
        if self.character is None or self.adapter is None:
            raise RuntimeError("Inspect a character before using pose actions.")

    def _character_root(self):
        """The inspected root's current path.

        A conversion made elsewhere, such as from the Outliner menu, moves
        the inspected nodes, so the stored path is looked up again by UUID.
        """
        moved = cmds.ls(self._character_root_uuid, long=True)
        return moved[0] if moved else self.character.character_root
