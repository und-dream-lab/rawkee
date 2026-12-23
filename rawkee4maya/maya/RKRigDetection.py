"""Maya-specific rig-system detectors and registry."""

import json
from dataclasses import replace

import maya.cmds as cmds

from rawkee.rig.RKRigAdapter import (
    RKDetectionEvidence,
    RKDetectionStatus,
    RKPoseReference,
    RKRigAdapterRegistry,
    RKRigDetection,
    RKRigSystem,
)
from rawkee4maya.maya.RKGenericRigAdapter import RKGenericMayaRigAdapter


def find_advanced_skeleton_main(nodes):
    """Return the Advanced Skeleton Main transform at or below ``nodes``."""
    found = []
    for node in nodes or []:
        if not cmds.objExists(node):
            continue
        candidates = cmds.ls(node, long=True) + (
            cmds.listRelatives(
                node, allDescendents=True, type="transform", fullPath=True
            ) or []
        )
        for candidate in candidates:
            short_name = candidate.rsplit("|", 1)[-1].rsplit(":", 1)[-1]
            if (
                short_name == "Main"
                and cmds.attributeQuery(
                    "version", node=candidate, exists=True
                )
                and candidate not in found
            ):
                found.append(candidate)
    if not found:
        raise LookupError(
            "No Advanced Skeleton Main transform was found at or below the "
            "selected node."
        )
    if len(found) > 1:
        raise ValueError(
            "Multiple Advanced Skeleton Main transforms were found; select "
            "one rig root."
        )
    return found[0]


def advanced_skeleton_rig_root(main):
    """Return the rig root: the great-grandparent of Main."""
    rig_root = main
    for _ in range(3):
        parents = cmds.listRelatives(
            rig_root, parent=True, fullPath=True
        ) or []
        if not parents:
            raise ValueError(
                "Advanced Skeleton Main {} has no rig-root "
                "great-grandparent.".format(main)
            )
        rig_root = parents[0]
    return rig_root


class RKAdvancedSkeletonRigAdapter(RKGenericMayaRigAdapter):
    system = RKRigSystem.ADVANCED_SKELETON

    _CONTROL_SET_NAMES = ("ControlSet", "FaceControlSet")

    def detect(self, selected_nodes):
        roots, evidence = self._advanced_skeleton_roots(selected_nodes)
        if not roots:
            return RKRigDetection(
                self.system, RKDetectionStatus.UNSUPPORTED, 0.0
            )
        return RKRigDetection(
            system=self.system,
            status=(
                RKDetectionStatus.AMBIGUOUS
                if len(roots) > 1 else RKDetectionStatus.DETECTED
            ),
            confidence=0.95,
            character_roots=tuple(roots),
            evidence=tuple(evidence),
            warnings=(
                ("Multiple Advanced Skeleton characters found.",)
                if len(roots) > 1 else ()
            ),
        )

    def _advanced_skeleton_roots(self, selected_nodes):
        markers = []
        roots = []
        evidence = []
        related = self._related_nodes(selected_nodes)
        for node in related:
            short = cmds.ls(node, shortNames=True)
            name = short[0].lower() if short else node.lower()
            marker = (
                name.endswith("main")
                and cmds.attributeQuery("version", node=node, exists=True)
            ) or name.endswith(("facefitskeleton", "facegroup")) or any(
                cmds.attributeQuery(attribute, node=node, exists=True)
                for attribute in ("RigType", "GameEngine", "isRig")
            )
            if marker and node not in markers:
                markers.append(node)
        for marker in markers:
            rig_root = marker
            parent = cmds.listRelatives(
                rig_root, parent=True, fullPath=True
            ) or []
            for _ in range(3):
                if not parent:
                    rig_root = ""
                    break
                rig_root = parent[0]
                parent = cmds.listRelatives(
                    rig_root, parent=True, fullPath=True
                ) or []
            if rig_root and rig_root not in roots:
                roots.append(rig_root)
                evidence.append(
                    RKDetectionEvidence(
                        "advanced_skeleton_marker",
                        "Found Advanced Skeleton marker on {}".format(marker),
                        0.95,
                    )
                )
        # Markers at different depths of one character give nested roots;
        # only roots that are separate characters count.
        roots = [
            root for root in roots
            if not any(
                root != other and root.startswith(other + "|")
                for other in roots
            )
        ]
        return roots, evidence

    def describe(self, character_root):
        character = super().describe(character_root)
        return replace(
            character,
            control_roots=self._control_sets(character_root),
        )

    def _resolve_joint_root(self, node):
        deformation_systems = cmds.listRelatives(
            node, allDescendents=True, type="transform", fullPath=True
        ) or []
        deformation_systems.extend(cmds.ls(node, long=True) or [])
        for candidate in deformation_systems:
            short_name = (
                cmds.ls(candidate, shortNames=True) or [candidate]
            )[0].rsplit(":", 1)[-1]
            if short_name.lower() != "deformationsystem":
                continue
            joints = cmds.listRelatives(
                candidate,
                allDescendents=True,
                type="joint",
                fullPath=True,
            ) or []
            roots = self._unique([
                self._joint_root(joint) for joint in joints
            ])
            if len(roots) == 1:
                return roots[0]
        return super()._resolve_joint_root(node)

    def _face_reference(self, root):
        facial = super()._face_reference(root)
        face_set = next((
            control_set for control_set in self._control_sets(root)
            if control_set.rsplit(":", 1)[-1].lower()
            == "facecontrolset"
        ), "")
        controls = tuple(
            member for member in (
                cmds.sets(face_set, query=True) or []
            )
            if cmds.objExists(member) and cmds.nodeType(member) != "objectSet"
        )
        deformation_joints = self._facial_deformation_joints(root, controls)
        mode = self._face_mode(bool(deformation_joints), bool(facial.morphs))
        warnings = list(facial.warnings)
        if "asFaceBS" in " ".join(facial.blendshape_nodes) and not facial.morphs:
            warnings.append(
                "Advanced Skeleton face blendShape nodes contain no direct "
                "exportable mesh targets."
            )
        return replace(
            facial,
            mode=mode,
            controls=controls,
            deformation_joints=deformation_joints,
            warnings=tuple(warnings),
        )

    def capture_pose(
        self,
        character_root,
        pose_name,
        semantic_name="",
        is_export_pose=False,
    ):
        root = self._resolve_joint_root(character_root)
        controls = self._control_nodes(root)
        if not controls:
            raise ValueError(
                "Advanced Skeleton control sets contain no controls."
            )
        values = self._capture_control_values(controls)
        if not values:
            raise ValueError(
                "Advanced Skeleton controls contain no writable keyable values."
            )
        pose = super().capture_pose(
            character_root,
            pose_name,
            semantic_name,
            is_export_pose,
        )
        encoded = json.dumps(values, sort_keys=True, separators=(",", ":"))
        self._set_pose_attribute(
            pose.source_id, "rkPoseValues", "string", encoded
        )
        return replace(
            pose,
            values=values,
            is_export_pose=(
                is_export_pose
                or semantic_name in ("iPose", "exportPose")
            ),
        )

    def apply_pose(self, character_root, pose):
        controls = set(self._control_nodes(character_root))
        if not pose.values:
            raise ValueError(
                "Advanced Skeleton pose '{}' has no control values.".format(
                    pose.name
                )
            )
        foreign = [
            plug.split(".", 1)[0]
            for plug in pose.values
            if plug.split(".", 1)[0] not in controls
        ]
        if foreign:
            raise ValueError(
                "Advanced Skeleton pose '{}' contains controls outside "
                "the rig: {}".format(pose.name, ", ".join(sorted(set(foreign))))
            )
        for plug, value in pose.values.items():
            if not cmds.objExists(plug):
                raise ValueError(
                    "Advanced Skeleton pose '{}' references missing control "
                    "attribute {}.".format(pose.name, plug)
                )
            self._set_control_value(plug, value)

    def _control_sets(self, character_root):
        short_names = cmds.ls(character_root, shortNames=True) or []
        short_name = short_names[0] if short_names else character_root
        namespace = short_name.rpartition(":")[0]
        prefix = namespace + ":" if namespace else ""
        return tuple(
            prefix + name for name in self._CONTROL_SET_NAMES
            if cmds.objExists(prefix + name)
        )

    def _control_nodes(self, character_root):
        controls = []
        for control_set in self._control_sets(character_root):
            for member in cmds.sets(control_set, query=True) or []:
                if cmds.objExists(member) and member not in controls:
                    controls.append(member)
        return tuple(controls)

    @staticmethod
    def _capture_control_values(controls):
        values = {}
        for control in controls:
            attributes = cmds.listAttr(
                control, keyable=True, unlocked=True
            ) or []
            for attribute in attributes:
                plug = "{}.{}".format(control, attribute)
                attribute_type = cmds.attributeQuery(
                    attribute, node=control, attributeType=True
                )
                if attribute_type not in (
                    "bool", "byte", "short", "long", "float", "double",
                    "enum", "time", "angle", "distance",
                    "doubleLinear", "doubleAngle", "doubleTime",
                    "string",
                ):
                    continue
                values[plug] = cmds.getAttr(plug)
        return values

    @staticmethod
    def _set_control_value(plug, value):
        if cmds.getAttr(plug, type=True) == "string":
            cmds.setAttr(plug, value, type="string")
        elif isinstance(value, (list, tuple)):
            cmds.setAttr(plug, *[float(component) for component in value])
        else:
            cmds.setAttr(plug, value)

    @staticmethod
    def _related_nodes(selected_nodes):
        related = []
        for node in selected_nodes or []:
            if not cmds.objExists(node):
                continue
            related.append(node)
            related.extend(cmds.listRelatives(
                node, allParents=True, type="transform", fullPath=True
            ) or [])
            related.extend(cmds.listRelatives(
                node, allDescendents=True, type="transform", fullPath=True
            ) or [])
        return list(dict.fromkeys(related))


class RKMGearRigAdapter(RKGenericMayaRigAdapter):
    system = RKRigSystem.MGEAR

    def detect(self, selected_nodes):
        roots = []
        evidence = []
        related_nodes = self._related_nodes(selected_nodes)
        selected_markers = [
            node for node in selected_nodes or []
            if node in related_nodes
            and cmds.attributeQuery("is_rig", node=node, exists=True)
        ]
        candidate_markers = (
            selected_markers or related_nodes
        )
        for node in candidate_markers:
            if cmds.attributeQuery("is_rig", node=node, exists=True):
                try:
                    if not bool(cmds.getAttr(node + ".is_rig")):
                        continue
                except RuntimeError:
                    continue
                root = self._skinned_joint_root_from_rig(node)
                if root:
                    roots.append(root)
                evidence.append(
                    RKDetectionEvidence(
                        "mgear_is_rig",
                        "Found mGear is_rig marker on {}".format(node),
                        0.98,
                    )
                )
        roots = self._unique([root for root in roots if root])
        if not roots:
            return RKRigDetection(
                self.system, RKDetectionStatus.UNSUPPORTED, 0.0
            )
        return RKRigDetection(
            system=self.system,
            status=(
                RKDetectionStatus.AMBIGUOUS
                if len(roots) > 1 else RKDetectionStatus.DETECTED
            ),
            confidence=0.98,
            character_roots=tuple(roots),
            evidence=tuple(evidence),
            warnings=(
                ("Multiple mGear rig roots were found.",)
                if len(roots) > 1 else ()
            ),
        )

    def _skinned_joint_root_from_rig(self, rig):
        meshes = cmds.listRelatives(
            rig,
            allDescendents=True,
            type="mesh",
            fullPath=True,
        ) or []
        for mesh in meshes:
            history = cmds.listHistory(mesh) or []
            for skin in cmds.ls(history, type="skinCluster") or []:
                influencers = cmds.skinCluster(
                    skin, query=True, influence=True
                ) or []
                for influencer in influencers:
                    root = self._joint_root(influencer)
                    if root:
                        return root
        return ""

    @staticmethod
    def _related_nodes(selected_nodes):
        related = []
        for node in selected_nodes or []:
            if not cmds.objExists(node):
                continue
            related.append(node)
            related.extend(cmds.listRelatives(
                node, allParents=True, type="transform", fullPath=True
            ) or [])
            related.extend(cmds.listRelatives(
                node, allDescendents=True, type="transform", fullPath=True
            ) or [])
        return list(dict.fromkeys(related))

    def describe(self, character_root):
        character = super().describe(character_root)
        return replace(
            character,
            control_roots=self._control_sets(character_root),
        )

    def _face_reference(self, root):
        facial = super()._face_reference(root)
        controls = tuple(
            control for control in self._control_nodes(root)
            if self._is_facial_name(control)
            or self._controls_facial_joint(control)
        )
        deformation_joints = self._facial_deformation_joints(
            root, controls
        )
        mode = self._face_mode(bool(deformation_joints), bool(facial.morphs))
        warnings = list(facial.warnings)
        if facial.blendshape_nodes and not facial.morphs:
            warnings.append(
                "mGear blendShape nodes appear to be internal rig mechanics "
                "and were excluded from morph export."
            )
        return replace(
            facial,
            mode=mode,
            controls=controls,
            deformation_joints=deformation_joints,
            warnings=tuple(warnings),
        )

    @staticmethod
    def _is_facial_name(node):
        lower = str(node).rsplit(":", 1)[-1].lower()
        return any(token in lower for token in (
            "face", "facial", "brow", "eye", "eyelid", "lip",
            "mouth", "jaw", "cheek", "nose", "tongue", "teeth",
        ))

    def _controls_facial_joint(self, control):
        joints = cmds.listConnections(
            control, destination=True, source=False, type="joint"
        ) or []
        if joints:
            return any(self._is_facial_name(joint) for joint in joints)
        downstream = cmds.listHistory(control, future=True) or []
        return any(
            cmds.nodeType(node) == "joint" and self._is_facial_name(node)
            for node in downstream
        )

    def capture_pose(
        self,
        character_root,
        pose_name,
        semantic_name="",
        is_export_pose=False,
    ):
        controls = self._control_nodes(character_root)
        if not controls:
            raise ValueError(
                "mGear controllers group contains no controls."
            )
        values = RKAdvancedSkeletonRigAdapter._capture_control_values(
            controls
        )
        if not values:
            raise ValueError(
                "mGear controls contain no writable keyable values."
            )
        if not pose_name or not pose_name.strip():
            raise ValueError("Pose name cannot be empty.")
        rig_root = self._rig_marker(character_root)
        if not rig_root:
            raise ValueError(
                "No mGear rig root (is_rig) was found to store the pose on."
            )
        export = bool(is_export_pose) or semantic_name in (
            "iPose", "exportPose"
        )
        # Poses hang off the rig root, not the skeleton: the HAnim conversion
        # deletes the original skeleton, and a pose stored on it would go too.
        pose_node = cmds.createNode("network", name=pose_name.strip())
        self._set_pose_attribute(
            pose_node, "x3dHAnimPose", "string", semantic_name
        )
        self._set_pose_attribute(pose_node, "rkPoseExport", "bool", export)
        self._set_pose_attribute(
            pose_node,
            "rkPoseValues",
            "string",
            json.dumps(values, sort_keys=True, separators=(",", ":")),
        )
        if not cmds.attributeQuery("rkPoses", node=rig_root, exists=True):
            cmds.addAttr(
                rig_root,
                longName="rkPoses",
                attributeType="message",
                multi=True,
                indexMatters=False,
            )
        cmds.connectAttr(
            pose_node + ".message", rig_root + ".rkPoses", nextAvailable=True
        )
        return RKPoseReference(
            name=(cmds.ls(pose_node, shortNames=True) or [pose_node])[0],
            semantic_name=semantic_name,
            is_export_pose=export,
            values=values,
            source_id=pose_node,
        )

    def list_poses(self, character_root):
        poses = []
        try:
            poses.extend(super().list_poses(character_root))
        except (ValueError, RuntimeError):
            # No joint root to read poses from: the skeleton was replaced.
            pass
        rig_root = self._rig_marker(character_root)
        if rig_root and cmds.attributeQuery(
                "rkPoses", node=rig_root, exists=True):
            known = {pose.source_id for pose in poses}
            for pose_node in cmds.listConnections(
                    rig_root + ".rkPoses", source=True, destination=False
            ) or []:
                if pose_node not in known:
                    poses.append(self._pose_from_node(pose_node))
        return tuple(poses)

    def apply_pose(self, character_root, pose):
        controls = set(self._control_nodes(character_root))
        if not pose.values:
            raise ValueError(
                "mGear pose '{}' has no control values.".format(pose.name)
            )
        foreign = [
            plug.split(".", 1)[0]
            for plug in pose.values
            if plug.split(".", 1)[0] not in controls
        ]
        if foreign:
            raise ValueError(
                "mGear pose '{}' contains controls outside the rig: {}"
                .format(pose.name, ", ".join(sorted(set(foreign))))
            )
        for plug, value in pose.values.items():
            if not cmds.objExists(plug):
                raise ValueError(
                    "mGear pose '{}' references missing control attribute {}."
                    .format(pose.name, plug)
                )
            RKAdvancedSkeletonRigAdapter._set_control_value(plug, value)

    def _rig_marker(self, character_root):
        """The is_rig node that owns the skeleton.

        The skeleton's own ancestors come first. After a conversion the
        skeleton is a copy under a container that also holds the rig, so
        each ancestor's subtree is searched next. Only when the scene holds
        a single rig is that one used; another character's rig never is.
        """
        def is_rig(node):
            if not cmds.attributeQuery("is_rig", node=node, exists=True):
                return False
            try:
                return bool(cmds.getAttr(node + ".is_rig"))
            except RuntimeError:
                return False

        if not character_root or not cmds.objExists(character_root):
            rigs = [
                node for node in cmds.ls("*.is_rig", objectsOnly=True) or []
                if is_rig(node)
            ]
            return rigs[0] if len(rigs) == 1 else ""
        ancestors = []
        parent = cmds.listRelatives(
            character_root, parent=True, fullPath=True
        ) or []
        while parent:
            ancestors.append(parent[0])
            parent = cmds.listRelatives(
                parent[0], parent=True, fullPath=True
            ) or []
        for node in [character_root] + ancestors:
            if is_rig(node):
                return node
        for ancestor in ancestors:
            rigs = [
                node for node in cmds.listRelatives(
                    ancestor, allDescendents=True, type="transform",
                    fullPath=True,
                ) or []
                if is_rig(node)
            ]
            if rigs:
                return rigs[0] if len(rigs) == 1 else ""
        rigs = [
            node for node in cmds.ls("*.is_rig", objectsOnly=True) or []
            if is_rig(node)
        ]
        return rigs[0] if len(rigs) == 1 else ""

    def _control_sets(self, character_root):
        marker = self._rig_marker(character_root)
        if not marker:
            return ()
        marker_short = (cmds.ls(marker, shortNames=True) or [marker])[0]
        namespace = marker_short.rpartition(":")[0]
        prefix = namespace + ":" if namespace else ""
        candidate_sets = cmds.listConnections(
            marker, type="objectSet"
        ) or []
        expected_name = prefix + marker_short.rsplit(":", 1)[-1] + (
            "_controllers_grp"
        )
        if cmds.objExists(expected_name):
            candidate_sets.append(expected_name)
        result = []
        for control_set in candidate_sets:
            short_name = (cmds.ls(control_set, shortNames=True) or [control_set])[0]
            if "controllers_grp" not in short_name.lower():
                continue
            if control_set not in result:
                result.append(control_set)
        return tuple(result)

    def _control_nodes(self, character_root):
        controls = []
        for control_set in self._control_sets(character_root):
            pending = [control_set]
            visited_sets = set()
            while pending:
                current_set = pending.pop()
                if current_set in visited_sets:
                    continue
                visited_sets.add(current_set)
                for member in cmds.sets(current_set, query=True) or []:
                    if not cmds.objExists(member):
                        continue
                    if cmds.nodeType(member) == "objectSet":
                        pending.append(member)
                    elif member not in controls:
                        controls.append(member)
        return tuple(controls)


class RKHumanIKRigAdapter(RKGenericMayaRigAdapter):
    system = RKRigSystem.HUMAN_IK

    _HIK_CONTROL_TYPES = (
        "hikIKEffector",
        "hikFKJoint",
        "hikEffector",
        "hikHandle",
    )

    def detect(self, selected_nodes):
        roots = []
        evidence = []
        registered_types = set(cmds.ls(nodeTypes=True) or [])
        supported_types = [
            node_type for node_type in self._HIK_CONTROL_TYPES
            if node_type in registered_types
        ]
        hik_nodes = []
        related = []
        for node in selected_nodes or []:
            if not cmds.objExists(node):
                continue
            related.append(node)
            related.extend(cmds.listRelatives(
                node, allDescendents=True, fullPath=True
            ) or [])
            related.extend(cmds.listRelatives(
                node, allParents=True, fullPath=True
            ) or [])
        for node in dict.fromkeys(related):
            if cmds.nodeType(node) in supported_types and node not in hik_nodes:
                hik_nodes.append(node)
            for node_type in supported_types:
                for control in cmds.listConnections(
                    node, type=node_type
                ) or []:
                    if control not in hik_nodes:
                        hik_nodes.append(control)
        if not selected_nodes:
            for node_type in supported_types:
                hik_nodes.extend(cmds.ls(type=node_type) or [])
        hik_nodes = list(dict.fromkeys(hik_nodes))
        if not hik_nodes:
            return RKRigDetection(
                self.system, RKDetectionStatus.UNSUPPORTED, 0.0
            )
        for hik_node in hik_nodes:
            related_joints = cmds.listConnections(
                hik_node, type="joint"
            ) or []
            for joint in related_joints:
                roots.extend(self._joint_roots_from_node(joint))
            evidence.append(
                RKDetectionEvidence(
                    "humanik_control",
                    "Found HumanIK control {}".format(hik_node),
                    0.9,
                )
            )
        roots = self._unique(roots)
        if not roots:
            return RKRigDetection(
                system=self.system,
                status=RKDetectionStatus.UNSUPPORTED,
                confidence=0.0,
                warnings=(
                    "HumanIK controls exist but no linked joint skeleton "
                    "was found.",
                ),
            )

        return RKRigDetection(
            system=self.system,
            status=(
                RKDetectionStatus.AMBIGUOUS
                if len(roots) > 1 else RKDetectionStatus.DETECTED
            ),
            confidence=0.9,
            character_roots=tuple(roots),
            evidence=tuple(evidence),
            warnings=(
                ("Multiple HumanIK skeletons were found.",)
                if len(roots) > 1 else ()
            ),
        )

    def describe(self, character_root):
        character = super().describe(character_root)
        return replace(
            character,
            control_roots=self._control_nodes(character_root),
        )

    def capture_pose(
        self,
        character_root,
        pose_name,
        semantic_name="",
        is_export_pose=False,
    ):
        controls = self._control_nodes(character_root)
        if not controls:
            raise ValueError(
                "HumanIK skeleton has no linked control nodes."
            )
        values = RKAdvancedSkeletonRigAdapter._capture_control_values(
            controls
        )
        if not values:
            raise ValueError(
                "HumanIK controls contain no writable keyable values."
            )
        pose = super().capture_pose(
            character_root,
            pose_name,
            semantic_name,
            is_export_pose,
        )
        self._set_pose_attribute(
            pose.source_id,
            "rkPoseValues",
            "string",
            json.dumps(values, sort_keys=True, separators=(",", ":")),
        )
        return replace(
            pose,
            values=values,
            is_export_pose=(
                is_export_pose
                or semantic_name in ("iPose", "exportPose")
            ),
        )

    def apply_pose(self, character_root, pose):
        controls = set(self._control_nodes(character_root))
        if not pose.values:
            raise ValueError(
                "HumanIK pose '{}' has no control values.".format(pose.name)
            )
        foreign = [
            plug.split(".", 1)[0]
            for plug in pose.values
            if plug.split(".", 1)[0] not in controls
        ]
        if foreign:
            raise ValueError(
                "HumanIK pose '{}' contains controls outside the rig: {}"
                .format(pose.name, ", ".join(sorted(set(foreign))))
            )
        for plug, value in pose.values.items():
            if not cmds.objExists(plug):
                raise ValueError(
                    "HumanIK pose '{}' references missing control attribute {}."
                    .format(pose.name, plug)
                )
            RKAdvancedSkeletonRigAdapter._set_control_value(plug, value)

    def _control_nodes(self, character_root):
        controls = []
        root = self._resolve_joint_root(character_root)
        registered_types = set(cmds.ls(nodeTypes=True) or [])
        for node in self._joint_names(root):
            for node_type in self._HIK_CONTROL_TYPES:
                if node_type not in registered_types:
                    continue
                for control in cmds.listConnections(
                    node, type=node_type
                ) or []:
                    if control not in controls:
                        controls.append(control)
        return tuple(controls)


def default_registry():
    return RKRigAdapterRegistry((
        RKAdvancedSkeletonRigAdapter(),
        RKMGearRigAdapter(),
        RKHumanIKRigAdapter(),
        RKGenericMayaRigAdapter(),
    ))


def rig_report(selected_nodes=None):
    """Return a JSON-serializable rig detection report for Maya tooling."""
    if selected_nodes is None:
        selected_nodes = cmds.ls(selection=True, long=True) or []
    registry = default_registry()
    report = registry.detect(selected_nodes)
    data = report.to_dict()
    selected = report.selected
    if selected.status not in (
        RKDetectionStatus.UNSUPPORTED,
        RKDetectionStatus.AMBIGUOUS,
    ) and len(selected.character_roots) == 1:
        data["character"] = registry.describe(
            selected_nodes, report
        ).to_dict()
    return data


def print_rig_report(selected_nodes=None):
    text = json.dumps(rig_report(selected_nodes), indent=2, sort_keys=True)
    print(text)
    return text
