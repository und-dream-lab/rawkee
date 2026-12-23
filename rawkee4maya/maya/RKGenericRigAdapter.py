"""Generic Maya joint/skinCluster implementation of RKRigAdapter."""

import json
import math
import re
from typing import Dict, List, Sequence, Tuple

import maya.cmds as cmds
import maya.api.OpenMaya as aom

from rawkee.rig.RKRigAdapter import (
    RKCharacterRig,
    RKDetectionEvidence,
    RKDetectionStatus,
    RKFaceReference,
    RKJointReference,
    RKMorphReference,
    RKMotionReference,
    RKRigAdapter,
    RKRigDetection,
    RKRigSystem,
    RKPoseReference,
    RKSkinReference,
    RKSiteReference,
)
from rawkee.rig.RKJointMapping import infer_hanim_joint

_UUID_PATTERN = re.compile(
    r"^[0-9A-Fa-f]{8}(-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}$"
)


class RKGenericMayaRigAdapter(RKRigAdapter):
    """Adapter for a Maya skeleton connected to one or more skinClusters."""

    system = RKRigSystem.GENERIC

    def detect(self, selected_nodes: Sequence[str]) -> RKRigDetection:
        roots = []
        evidence = []
        warnings = []
        for node in selected_nodes or []:
            if not cmds.objExists(node):
                continue
            roots.extend(self._joint_roots_from_node(node))

        roots = self._unique(roots)
        valid_roots = [
            root for root in roots
            if self._skinned_meshes(root)
        ]
        if not valid_roots:
            return RKRigDetection(
                system=self.system,
                status=RKDetectionStatus.UNSUPPORTED,
                confidence=0.0,
                warnings=("No skinned Maya joint hierarchy was found.",),
            )

        confidence = 0.6
        evidence.append(
            RKDetectionEvidence(
                "skin_cluster", "Found Maya joint hierarchy with skinClusters",
                confidence,
            )
        )
        if len(valid_roots) > 1:
            warnings.append("Multiple skinned roots were found; select one explicitly.")
            status = RKDetectionStatus.AMBIGUOUS
            confidence = 0.5
        else:
            status = RKDetectionStatus.GENERIC_FALLBACK

        return RKRigDetection(
            system=self.system,
            status=status,
            confidence=confidence,
            character_roots=tuple(valid_roots),
            evidence=tuple(evidence),
            warnings=tuple(warnings),
        )

    def describe(self, character_root: str) -> RKCharacterRig:
        root = self._resolve_joint_root(character_root)
        joints = self._joint_references(root)
        skins = self._skin_references(root)
        sites = self._site_references(root)
        return RKCharacterRig(
            system=self.system,
            character_root=character_root,
            skeleton_root=root,
            control_roots=(),
            joints=joints,
            skins=skins,
            sites=sites,
            facial=self._face_reference(root),
            poses=self.list_poses(character_root),
            motions=self._motion_references(character_root),
            warnings=tuple(self.validate_data(root, joints, skins)),
        )

    def list_poses(self, character_root: str) -> Tuple[RKPoseReference, ...]:
        root = self._pose_root(self._resolve_joint_root(character_root))
        poses = []
        for pose_node in cmds.listConnections(root, type="dagPose") or []:
            if any(pose.source_id == pose_node for pose in poses):
                continue
            poses.append(self._pose_from_node(pose_node))
        return tuple(poses)

    @staticmethod
    def _pose_root(root):
        """The skeleton that poses are stored on and applied to.

        A converted character's export skeleton is a duplicate that follows
        the source skeleton, so its poses belong to the source skeleton,
        which keeps its identity through the conversion.
        """
        parent = cmds.listRelatives(root, parent=True, fullPath=True) or []
        while parent:
            node = parent[0]
            if cmds.attributeQuery(
                "rkRawKeeConversion", node=node, exists=True
            ):
                state = json.loads(
                    cmds.getAttr(node + ".rkRawKeeConversion") or "{}"
                )
                source = (
                    cmds.ls(state["skeleton_uuid"], long=True)
                    if state.get("skeleton_uuid") else []
                )
                return source[0] if source else root
            parent = cmds.listRelatives(
                node, parent=True, fullPath=True
            ) or []
        return root

    @staticmethod
    def _pose_from_node(pose_node):
        """Read a RawKee pose from the node that stores it."""
        short_names = cmds.ls(pose_node, shortNames=True)
        name = short_names[0] if short_names else pose_node
        if cmds.attributeQuery("x3dHAnimPose", node=pose_node, exists=True):
            semantic_name = cmds.getAttr("{}.x3dHAnimPose".format(pose_node))
        else:
            semantic_name = ""
        is_export = semantic_name in ("iPose", "exportPose")
        if cmds.attributeQuery("rkPoseExport", node=pose_node, exists=True):
            is_export = bool(cmds.getAttr(pose_node + ".rkPoseExport"))
        values = {}
        if cmds.attributeQuery("rkPoseValues", node=pose_node, exists=True):
            encoded = cmds.getAttr(pose_node + ".rkPoseValues") or ""
            if encoded:
                try:
                    values = json.loads(encoded)
                except json.JSONDecodeError as error:
                    raise ValueError(
                        "Pose '{}' contains invalid RawKee data: {}".format(
                            name, error
                        )
                    )
        return RKPoseReference(
            name=name,
            semantic_name=semantic_name or "",
            is_export_pose=is_export,
            values=values,
            source_id=pose_node,
        )

    def capture_pose(
        self,
        character_root: str,
        pose_name: str,
        semantic_name: str = "",
        is_export_pose: bool = False,
    ) -> RKPoseReference:
        root = self._pose_root(self._resolve_joint_root(character_root))
        if not pose_name or not pose_name.strip():
            raise ValueError("Pose name cannot be empty.")
        # Joints are keyed by UUID: a conversion moves them in the DAG, but
        # they keep their UUIDs.
        values = {}
        for joint in self._joint_names(root):
            values[cmds.ls(joint, uuid=True)[0]] = {
                "name": joint.rsplit("|", 1)[-1],
                "translate": tuple(cmds.getAttr(joint + ".translate")[0]),
                "rotate": tuple(cmds.getAttr(joint + ".rotate")[0]),
                "scale": tuple(cmds.getAttr(joint + ".scale")[0]),
                "rotateOrder": int(cmds.getAttr(joint + ".rotateOrder")),
            }
        pose_node = cmds.dagPose(
            root, save=True, selection=False, name=pose_name
        )
        short_names = cmds.ls(pose_node, shortNames=True)
        stored_name = short_names[0] if short_names else pose_name
        self._set_pose_attribute(
            pose_node, "x3dHAnimPose", "string", semantic_name
        )
        self._set_pose_attribute(
            pose_node, "rkPoseExport", "bool", bool(is_export_pose)
            or semantic_name in ("iPose", "exportPose")
        )
        self._set_pose_attribute(
            pose_node,
            "rkPoseValues",
            "string",
            json.dumps(values, sort_keys=True, separators=(",", ":")),
        )
        return RKPoseReference(
            name=stored_name,
            semantic_name=semantic_name,
            is_export_pose=(
                bool(is_export_pose)
                or semantic_name in ("iPose", "exportPose")
            ),
            values=values,
            source_id=pose_node,
        )

    def apply_pose(
        self,
        character_root: str,
        pose: RKPoseReference,
    ) -> None:
        root = self._pose_root(self._resolve_joint_root(character_root))
        if not pose.values:
            if not pose.source_id or not cmds.objExists(pose.source_id):
                raise ValueError(
                    "Pose '{}' has no RawKee values or Maya pose node.".format(
                        pose.name
                    )
                )
            connected_poses = cmds.listConnections(
                root, type="dagPose"
            ) or []
            if pose.source_id not in connected_poses:
                raise ValueError(
                    "Pose '{}' is not connected to character root {}.".format(
                        pose.name, character_root
                    )
                )
            cmds.dagPose(pose.source_id, restore=True)
            return
        expected_joints = set(
            cmds.ls(self._joint_names(root), long=True) or []
        )
        resolved = {
            joint: self._resolve_pose_joint(joint)
            for joint in pose.values
        }
        # A UUID that no longer resolves belongs to a joint that was pruned
        # by a conversion, so the pose simply has nothing to set on it.
        resolved = {
            joint: found for joint, found in resolved.items()
            if found or not _UUID_PATTERN.match(joint)
        }
        pose_values = {joint: pose.values[joint] for joint in resolved}
        missing = [
            pose_values[joint].get("name", joint)
            for joint, found in resolved.items() if not found
        ]
        if missing:
            raise ValueError(
                "Pose '{}' references missing joints: {}".format(
                    pose.name, ", ".join(missing[:5])
                )
            )
        foreign = [
            joint for joint, found in resolved.items()
            if found not in expected_joints
        ]
        if foreign:
            raise ValueError(
                "Pose '{}' contains joints outside character root {}: {}".format(
                    pose.name, character_root, ", ".join(foreign[:5])
                )
            )
        for joint, value in pose_values.items():
            if not isinstance(value, dict):
                raise ValueError(
                    "Pose '{}' has invalid values for {}".format(
                        pose.name, joint
                    )
                )
            target = resolved[joint]
            if "rotateOrder" in value:
                cmds.setAttr(
                    target + ".rotateOrder", int(value["rotateOrder"])
                )
            for channel in ("translate", "rotate", "scale"):
                if channel in value:
                    cmds.setAttr(
                        target + "." + channel,
                        *[float(component) for component in value[channel]],
                    )

    @staticmethod
    def _resolve_pose_joint(key):
        """The joint a pose key refers to. Keys are UUIDs; poses saved
        before that were keyed by DAG path."""
        if _UUID_PATTERN.match(key):
            found = cmds.ls(key, long=True)
            return found[0] if found else ""
        if cmds.objExists(key):
            return cmds.ls(key, long=True)[0]
        matches = cmds.ls(key.rsplit("|", 1)[-1], long=True, type="joint")
        return matches[0] if len(matches) == 1 else ""

    @staticmethod
    def _set_pose_attribute(node, attribute, attribute_type, value):
        if not cmds.attributeQuery(attribute, node=node, exists=True):
            if attribute_type == "string":
                cmds.addAttr(node, longName=attribute, dataType="string")
            else:
                cmds.addAttr(
                    node, longName=attribute, attributeType=attribute_type
                )
        if attribute_type == "string":
            cmds.setAttr(
                "{}.{}".format(node, attribute), value, type="string"
            )
        else:
            cmds.setAttr("{}.{}".format(node, attribute), bool(value))

    def validate(self, character: RKCharacterRig) -> Tuple[str, ...]:
        return tuple(
            self.validate_data(
                character.skeleton_root, character.joints, character.skins
            )
        )

    def validate_data(self, root, joints, skins):
        warnings = []
        if not root or not cmds.objExists(root):
            return ["Skeleton root does not exist."]
        names = [joint.native_name for joint in joints]
        if not names:
            warnings.append("No deformation joints were found.")
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            warnings.append(
                "Duplicate joint names: {}".format(", ".join(duplicates[:5]))
            )
        if not skins:
            warnings.append("No skinned meshes were found.")
        for skin in skins:
            if not skin.joints:
                warnings.append(
                    "Skin cluster '{}' has no influences.".format(
                        skin.skin_cluster
                    )
                )
        return warnings

    def _joint_roots_from_node(self, node):
        node_type = cmds.nodeType(node)
        if node_type == "joint":
            root = self._joint_root(node)
            return [root] if root else []

        descendants = cmds.listRelatives(node, allDescendents=True, type="joint",
                                         fullPath=True) or []
        roots = [self._joint_root(joint) for joint in descendants]

        meshes = cmds.listRelatives(node, allDescendents=True, type="mesh") or []
        for mesh in meshes:
            history = cmds.listHistory(mesh) or []
            for skin_cluster in cmds.ls(history, type="skinCluster") or []:
                roots.extend(self._skin_influence_roots(skin_cluster))
        return self._unique([
            self._long_name(root) for root in roots if root
        ])

    @staticmethod
    def _joint_root(joint):
        if not cmds.objExists(joint):
            return ""
        root = cmds.listRelatives(joint, parent=True, fullPath=True) or []
        while root and cmds.nodeType(root[0]) == "joint":
            joint = root[0]
            root = cmds.listRelatives(joint, parent=True, fullPath=True) or []
        return joint

    def _skinned_meshes(self, root):
        meshes = []
        joints = self._joint_names(root)
        for joint in joints:
            for connection in cmds.listConnections(
                    joint + ".worldMatrix", destination=True,
                    source=False, type="skinCluster") or []:
                shape = cmds.skinCluster(connection, query=True, geometry=True) or []
                meshes.extend(shape)
        return self._unique(meshes)

    def _joint_references(self, root):
        references = []
        for joint in self._joint_names(root):
            parent = cmds.listRelatives(joint, parent=True, type="joint",
                                        fullPath=True) or [""]
            maya_type = 0
            maya_other_type = ""
            maya_side = None
            try:
                maya_type = int(cmds.getAttr(joint + ".type"))
            except (RuntimeError, ValueError, TypeError):
                pass
            try:
                maya_other_type = cmds.getAttr(joint + ".otherType") or ""
            except RuntimeError:
                pass
            try:
                maya_side = cmds.getAttr(joint + ".side")
            except RuntimeError:
                pass
            semantic, confidence, evidence = infer_hanim_joint(
                joint, maya_type, maya_other_type, maya_side,
                self.system.value,
            )
            references.append(
                RKJointReference(
                    native_name=joint,
                    semantic_name=semantic,
                    semantic_confidence=confidence,
                    semantic_evidence=evidence,
                    parent_name=parent[0],
                    source_id=self._node_uuid(joint),
                )
            )
        return tuple(references)

    def _skin_references(self, root):
        references = []
        for mesh in self._skinned_meshes(root):
            history = cmds.listHistory(mesh) or []
            for skin_cluster in cmds.ls(history, type="skinCluster") or []:
                influences = cmds.skinCluster(
                    skin_cluster, query=True, influence=True
                ) or []
                references.append(
                    RKSkinReference(
                        mesh=mesh,
                        skin_cluster=skin_cluster,
                        joints=tuple(influences),
                        source_id=self._node_uuid(skin_cluster),
                    )
                )
        return tuple(references)

    def _site_references(self, root):
        sites = []
        descendants = cmds.listRelatives(
            root, allDescendents=True, fullPath=True, type="transform"
        ) or []
        for node in descendants:
            short_names = cmds.ls(node, shortNames=True)
            short_name = short_names[0] if short_names else node
            lower = short_name.lower()
            purpose = ""
            if lower.endswith(("_view", "view")):
                purpose = "VIEW"
            elif lower.endswith(("_tip", "tip")):
                purpose = "TIP"
            elif lower.endswith(("_pt", "point")):
                purpose = "POINT"
            elif lower.endswith(("_connection", "connection")):
                purpose = "CONNECTION"
            tagged = cmds.attributeQuery("rkSite", node=node, exists=True)
            if not purpose and not tagged:
                continue
            semantic = (
                cmds.getAttr(node + ".rkSiteName")
                if cmds.attributeQuery("rkSiteName", node=node, exists=True)
                else short_name
            )
            parent = cmds.listRelatives(
                node, parent=True, type="joint", fullPath=True
            ) or [""]
            sites.append(
                RKSiteReference(
                    native_name=node,
                    semantic_name=semantic or short_name,
                    purpose=purpose or "POINT",
                    parent_joint=parent[0],
                    source_id=self._node_uuid(node),
                    translation=self._site_translation(node),
                    rotation=self._site_rotation(node),
                    scale=self._site_scale(node),
                )
            )
        return tuple(sites)

    @staticmethod
    def _site_translation(node):
        value = cmds.getAttr(node + ".translate")[0]
        return tuple(float(component) for component in value)

    @staticmethod
    def _site_scale(node):
        value = cmds.getAttr(node + ".scale")[0]
        return tuple(float(component) for component in value)

    @staticmethod
    def _site_rotation(node):
        order = int(cmds.getAttr(node + ".rotateOrder"))
        values = cmds.getAttr(node + ".rotate")[0]
        euler = aom.MEulerRotation(
            math.radians(values[0]),
            math.radians(values[1]),
            math.radians(values[2]),
            order,
        )
        axis, angle = euler.asQuaternion().asAxisAngle()
        return (
            float(axis.x),
            float(axis.y),
            float(axis.z),
            math.degrees(angle),
        )

    def _face_reference(self, root):
        blendshape_nodes = []
        morphs = []
        warnings = []
        for mesh in self._skinned_meshes(root):
            history = cmds.listHistory(mesh) or []
            for blendshape in cmds.ls(history, type="blendShape") or []:
                if blendshape not in blendshape_nodes:
                    blendshape_nodes.append(blendshape)
                geometry_index = self._blendshape_geometry_index(
                    blendshape, mesh
                )
                for index, target in self._blendshape_targets(blendshape):
                    semantic = target
                    source_nodes = self._blendshape_source_nodes(
                        blendshape, index, geometry_index
                    )
                    is_internal = self._is_internal_morph_curve(source_nodes)
                    if is_internal:
                        continue
                    coord_index, displacements = self._morph_coord_index(
                        mesh, source_nodes
                    )
                    morphs.append(
                        RKMorphReference(
                            node=blendshape,
                            target=target,
                            mesh=mesh,
                            semantic_name=semantic,
                            weight_index=index,
                            source_id=self._node_uuid(blendshape),
                            has_geometry=bool(source_nodes),
                            coord_index=coord_index,
                            displacements=displacements,
                            vertex_count=len(
                                self._mesh_object_points(mesh)
                            ),
                            weight=float(cmds.getAttr(
                                "{}.weight[{}]".format(blendshape, index)
                            )),
                        )
                    )
        mode = "blendshapes" if morphs else "unknown"
        return RKFaceReference(
            system=self.system.value,
            mode=mode,
            blendshape_nodes=tuple(blendshape_nodes),
            morphs=tuple(morphs),
            warnings=tuple(warnings),
        )

    @staticmethod
    def _face_mode(has_joints, has_morphs):
        if has_joints and has_morphs:
            return "mixed"
        if has_joints:
            return "joints"
        if has_morphs:
            return "blendshapes"
        return "unknown"

    def _facial_deformation_joints(self, root, controls):
        names = set()
        for skin in self._skin_references(root):
            for joint in skin.joints:
                if self._is_facial_joint_name(joint):
                    names.add(joint)
        for control in controls:
            connections = cmds.listConnections(
                control, destination=True, source=False, type="joint"
            ) or []
            for joint in connections:
                names.add(joint)
            for node in cmds.listHistory(control, future=True) or []:
                if cmds.nodeType(node) == "joint":
                    names.add(node)
        return tuple(sorted(names))

    @staticmethod
    def _is_facial_joint_name(joint):
        lower = str(joint).rsplit(":", 1)[-1].lower()
        return any(token in lower for token in (
            "face", "facial", "brow", "eye", "eyelid", "lip",
            "mouth", "jaw", "cheek", "nose", "tongue", "teeth",
        ))

    def _motion_references(self, root):
        registered_types = set(cmds.ls(nodeTypes=True) or [])
        if "rkAnimPack" not in registered_types:
            return ()
        motions = []
        descendants = cmds.listRelatives(
            root, allDescendents=True, fullPath=True, type="rkAnimPack"
        ) or []
        siblings = cmds.listRelatives(
            root, parent=True, fullPath=True
        ) or []
        candidates = descendants
        if siblings:
            candidates += cmds.listRelatives(
                siblings[0], children=True, fullPath=True,
                type="rkAnimPack"
            ) or []
        for pack in dict.fromkeys(candidates):
            if int(cmds.getAttr(pack + ".mimickedType")) != 2:
                continue
            joint_channels = self._motion_joint_channels(pack)
            if not joint_channels:
                continue
            joints, channels = zip(*joint_channels)
            channel_text = " ".join(
                "{} {}".format(count, names)
                for _, (count, names) in joint_channels
            )
            start = int(cmds.getAttr(pack + ".timelineStartFrame"))
            stop = int(cmds.getAttr(pack + ".timelineStopFrame"))
            fps = float(cmds.getAttr(pack + ".framesPerSecond"))
            motions.append(
                RKMotionReference(
                    name=cmds.ls(pack, shortNames=True)[0],
                    joints=tuple(joints),
                    channels=channel_text,
                    channels_enabled=(True,) * len(joints),
                    start_frame=start,
                    end_frame=stop - start,
                    frame_duration=1.0 / fps if fps else 0.1,
                    description=cmds.getAttr(pack + ".description") or "",
                    enabled=bool(cmds.getAttr(pack + ".enabled")),
                    loop=bool(cmds.getAttr(pack + ".loop")),
                    source_id=pack,
                )
            )
        return tuple(motions)

    @staticmethod
    def _motion_joint_channels(pack):
        found = {}
        expressions = cmds.listConnections(
            pack + ".message", destination=True, type="expression"
        ) or []
        for expression in expressions:
            plugs = cmds.listConnections(
                expression + ".receivedData",
                source=True, destination=False, plugs=True, type="joint"
            ) or []
            for plug in plugs:
                joint, attribute = plug.split(".", 1)
                if attribute == "translate":
                    found.setdefault(joint, set()).update((
                        "Xposition", "Yposition", "Zposition"
                    ))
                elif attribute == "rotate":
                    found.setdefault(joint, set()).update((
                        "Zrotation", "Yrotation", "Xrotation"
                    ))
        channel_order = (
            "Xposition", "Yposition", "Zposition",
            "Zrotation", "Yrotation", "Xrotation",
        )
        result = []
        for joint in sorted(found):
            names = [name for name in channel_order if name in found[joint]]
            result.append((joint, (len(names), " ".join(names))))
        return result

    @staticmethod
    def _blendshape_targets(blendshape):
        indices = cmds.getAttr(
            "{}.weight".format(blendshape), multiIndices=True
        ) or []
        targets = []
        for index in indices:
            aliases = cmds.listAttr(
                "{}.w[{}]".format(blendshape, index), shortNames=True
            ) or []
            aliases = aliases[0] if aliases else ""
            if not aliases:
                aliases = "target_{}".format(index)
            targets.append((int(index), str(aliases)))
        return tuple(targets)

    @staticmethod
    def _is_internal_morph_curve(source_meshes):
        for source in source_meshes or []:
            if cmds.nodeType(source) == "nurbsCurve":
                return True
            shapes = cmds.listRelatives(
                source, shapes=True, fullPath=True
            ) or []
            if any(cmds.nodeType(shape) == "nurbsCurve" for shape in shapes):
                return True
        return False

    @staticmethod
    def _blendshape_geometry_index(blendshape, mesh):
        """Index of the mesh among the blendShape's geometry, which is the
        first index of its inputTarget plugs; the weight index is the
        second."""
        geometry = cmds.blendShape(
            blendshape, query=True, geometry=True
        ) or []
        indices = cmds.blendShape(
            blendshape, query=True, geometryIndices=True
        ) or []
        short = mesh.rsplit("|", 1)[-1]
        for name, index in zip(geometry, indices):
            if name.rsplit("|", 1)[-1] == short:
                return int(index)
        return int(indices[0]) if indices else 0

    @staticmethod
    def _blendshape_source_nodes(blendshape, index, geometry_index=0):
        plug = (
            "{}.inputTarget[{}].inputTargetGroup[{}]"
            ".inputTargetItem[6000].inputGeomTarget"
        ).format(blendshape, geometry_index, index)
        connections = cmds.listConnections(
            plug, source=True, destination=False, shapes=True
        ) or []
        return tuple(dict.fromkeys(connections))

    @staticmethod
    def _morph_coord_index(mesh, source_nodes):
        if not source_nodes:
            return (), ()
        source = source_nodes[0]
        source_shape = source
        if cmds.nodeType(source) != "mesh":
            shapes = cmds.listRelatives(
                source, shapes=True, fullPath=True, type="mesh"
            ) or []
            if not shapes:
                return (), ()
            source_shape = shapes[0]
        base_points = RKGenericMayaRigAdapter._mesh_object_points(
            RKGenericMayaRigAdapter._base_morph_shape(mesh)
        )
        target_points = RKGenericMayaRigAdapter._mesh_object_points(
            source_shape
        )
        if len(base_points) != len(target_points):
            return (), ()
        indices = []
        displacements = []
        for index, (base, target) in enumerate(zip(
            base_points, target_points
        )):
            delta = (
                target[0] - base[0],
                target[1] - base[1],
                target[2] - base[2],
            )
            if delta != (0.0, 0.0, 0.0):
                indices.append(index)
                displacements.append(delta)
        return tuple(indices), tuple(displacements)

    @staticmethod
    def _mesh_object_points(node):
        selection = aom.MSelectionList()
        selection.add(node)
        mesh = aom.MFnMesh(selection.getDagPath(0))
        return tuple(
            (float(point.x), float(point.y), float(point.z))
            for point in mesh.getPoints(aom.MSpace.kObject)
        )

    @staticmethod
    def _base_morph_shape(mesh):
        parents = cmds.listRelatives(
            mesh, parent=True, fullPath=True
        ) or []
        if not parents:
            return mesh
        shapes = cmds.listRelatives(
            parents[0], shapes=True, fullPath=True, noIntermediate=False
        ) or []
        for shape in shapes:
            try:
                if cmds.getAttr(shape + ".intermediateObject"):
                    return shape
            except RuntimeError:
                continue
        return mesh

    @staticmethod
    def _node_uuid(node):
        try:
            return cmds.ls(node, uuid=True)[0]
        except (IndexError, RuntimeError):
            return ""

    @staticmethod
    def _long_name(node):
        if not node or not cmds.objExists(node):
            return ""
        names = cmds.ls(node, long=True)
        return names[0] if names else node

    @staticmethod
    def _joint_names(root):
        if not root or not cmds.objExists(root):
            return []
        return [root] + (
            cmds.listRelatives(root, allDescendents=True, type="joint",
                               fullPath=True) or []
        )

    @staticmethod
    def _unique(values):
        result = []
        for value in values:
            if value and value not in result:
                result.append(value)
        return result

    def _resolve_joint_root(self, node):
        roots = self._joint_roots_from_node(node)
        roots = self._unique(roots)
        if not roots:
            raise ValueError("No joint root found from {!r}".format(node))
        if len(roots) > 1:
            raise ValueError(
                "Selection resolves to multiple joint roots: {}".format(
                    ", ".join(roots)
                )
            )
        return roots[0]

    def _skin_influence_roots(self, skin_cluster):
        influences = cmds.skinCluster(
            skin_cluster, query=True, influence=True
        ) or []
        return [self._joint_root(joint) for joint in influences if joint]
