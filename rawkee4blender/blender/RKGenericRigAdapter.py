"""Generic Blender Armature implementation of RKRigAdapter."""

import json
import math
from dataclasses import replace

import bpy

from rawkee.rig.RKJointMapping import infer_hanim_joint
from rawkee.rig.RKRigAdapter import (
    RKCharacterRig,
    RKDetectionEvidence,
    RKDetectionStatus,
    RKFaceReference,
    RKJointReference,
    RKMorphReference,
    RKMotionReference,
    RKPoseReference,
    RKRigAdapter,
    RKRigDetection,
    RKRigSystem,
    RKSkinReference,
    RKSiteReference,
)


class RKGenericBlenderRigAdapter(RKRigAdapter):
    """Adapter for a Blender Armature and its skinned meshes."""

    system = RKRigSystem.GENERIC

    def detect(self, selected_nodes):
        armatures = self._selected_armatures(selected_nodes)
        valid = [
            armature for armature in armatures
            if self._skinned_meshes(armature)
        ]
        if not valid:
            return RKRigDetection(
                system=self.system,
                status=RKDetectionStatus.UNSUPPORTED,
                confidence=0.0,
                warnings=("No skinned Blender Armature was found.",),
            )
        status = (
            RKDetectionStatus.AMBIGUOUS
            if len(valid) > 1 else RKDetectionStatus.GENERIC_FALLBACK
        )
        return RKRigDetection(
            system=self.system,
            status=status,
            confidence=0.6 if len(valid) == 1 else 0.5,
            character_roots=tuple(armature.name for armature in valid),
            evidence=(
                RKDetectionEvidence(
                    "armature_modifier",
                    "Found Blender Armature with skinned meshes",
                    0.6 if len(valid) == 1 else 0.5,
                ),
            ),
            warnings=(
                ("Multiple skinned armatures were selected.",)
                if len(valid) > 1 else ()
            ),
        )

    def describe(self, character_root):
        armature = self._armature(character_root)
        joints = self._joint_references(armature)
        skins = self._skin_references(armature)
        sites = self._site_references(armature)
        facial = self._face_reference(armature)
        motions = self._motion_references(armature)
        character = RKCharacterRig(
            system=self.system,
            character_root=armature.name,
            skeleton_root=armature.name,
            joints=joints,
            skins=skins,
            sites=sites,
            facial=facial,
            poses=self.list_poses(character_root),
            motions=motions,
            warnings=tuple(self.validate_data(
                armature, joints, skins
            )),
        )
        return replace(
            character,
            warnings=character.warnings + self._unknown_control_warnings(
                armature
            ),
        )

    def list_poses(self, character_root):
        armature = self._armature(character_root)
        raw = json.loads(armature.get("rk_bp_data", "{}"))
        metadata = json.loads(armature.get("rk_bp_meta", "{}"))
        poses = []
        for name, values in raw.items():
            item = metadata.get(name, {})
            poses.append(RKPoseReference(
                name=name,
                semantic_name=item.get("semantic_name", ""),
                is_export_pose=bool(item.get("is_export_pose", False)),
                values=values,
                source_id=name,
            ))
        return tuple(poses)

    def capture_pose(
        self,
        character_root,
        pose_name,
        semantic_name="",
        is_export_pose=False,
    ):
        armature = self._armature(character_root)
        if not pose_name or not pose_name.strip():
            raise ValueError("Pose name cannot be empty.")
        values = {
            pose_bone.name: [
                list(row) for row in pose_bone.matrix_basis
            ]
            for pose_bone in self._pose_capture_bones(armature)
        }
        raw = json.loads(armature.get("rk_bp_data", "{}"))
        metadata = json.loads(armature.get("rk_bp_meta", "{}"))
        raw[pose_name] = values
        metadata[pose_name] = {
            "semantic_name": semantic_name,
            "is_export_pose": bool(is_export_pose)
            or semantic_name in ("iPose", "exportPose"),
        }
        armature["rk_bp_data"] = json.dumps(raw)
        armature["rk_bp_meta"] = json.dumps(metadata)
        return RKPoseReference(
            name=pose_name,
            semantic_name=semantic_name,
            is_export_pose=metadata[pose_name]["is_export_pose"],
            values=values,
            source_id=pose_name,
        )

    @staticmethod
    def _pose_capture_bones(armature):
        """The pose bones a saved pose records; rigs with controls record
        those instead of the deform bones."""
        return tuple(
            pose_bone for pose_bone in armature.pose.bones
            if pose_bone.bone.use_deform
        )

    def apply_pose(self, character_root, pose):
        armature = self._armature(character_root)
        missing = [
            name for name in pose.values
            if name not in armature.pose.bones
        ]
        if missing:
            raise ValueError(
                "Pose '{}' references missing bones: {}".format(
                    pose.name, ", ".join(missing[:5])
                )
            )
        for name, value in pose.values.items():
            matrix = self._matrix(value)
            armature.pose.bones[name].matrix_basis = matrix
        bpy.context.view_layer.update()

    def validate(self, character):
        return tuple(self.validate_data(
            self._armature(character.character_root),
            character.joints,
            character.skins,
        ))

    def validate_data(self, armature, joints, skins):
        warnings = []
        if not joints:
            warnings.append("No deform bones were found.")
        if not skins:
            warnings.append("No skinned meshes were found.")
        deform_names = {
            bone.name for bone in armature.data.bones if bone.use_deform
        }
        for skin in skins:
            missing = set(skin.joints) - deform_names
            if missing:
                warnings.append(
                    "Skin mesh '{}' references non-deform bones: {}"
                    .format(skin.mesh, ", ".join(sorted(missing)[:5]))
                )
        return warnings

    def _joint_references(self, armature):
        result = []
        for bone in self._deform_bones(armature):
            if not bone.use_deform:
                continue
            semantic, confidence, evidence = infer_hanim_joint(bone.name)
            parent = bone.parent.name if bone.parent else ""
            result.append(RKJointReference(
                native_name=bone.name,
                semantic_name=semantic,
                semantic_confidence=confidence,
                semantic_evidence=evidence,
                parent_name=parent,
                source_id="{}:{}".format(armature.name, bone.name),
            ))
        return tuple(result)

    def _skin_references(self, armature):
        references = []
        for mesh in self._skinned_meshes(armature):
            joints = []
            for modifier in mesh.modifiers:
                if modifier.type == "ARMATURE" and modifier.object == armature:
                    for group in mesh.vertex_groups:
                        bone = armature.data.bones.get(group.name)
                        if bone and bone in self._deform_bones(armature):
                            joints.append(group.name)
            references.append(RKSkinReference(
                mesh=mesh.name,
                skin_cluster="{}:{}".format(armature.name, mesh.name),
                joints=tuple(dict.fromkeys(joints)),
                source_id="{}:{}".format(
                    armature.name, mesh.name_full
                ),
            ))
        return tuple(references)

    def _deform_bones(self, armature):
        marked = self._marked_deform_bones(armature)
        if marked:
            return marked
        return tuple(
            bone for bone in armature.data.bones
            if bone.use_deform and not self._looks_like_helper(bone.name)
        )

    @staticmethod
    def _marked_deform_bones(armature):
        collections = getattr(armature.data, "collections", ())
        names = set()
        for collection in collections:
            lower = collection.name.lower()
            if not any(token in lower for token in (
                "deform", "export", "game", "skeleton"
            )):
                continue
            for bone in getattr(collection, "bones", ()):
                names.add(bone.name)
        if names:
            return tuple(
                bone for bone in armature.data.bones
                if bone.name in names and bone.use_deform
            )
        return ()

    @staticmethod
    def _looks_like_helper(name):
        lower = name.lower()
        return lower.startswith((
            "mch-", "org-", "ctrl-", "ctl-", "ik-", "fk-", "helper"
        )) or any(token in lower for token in (
            "drivingsystem", "mechanism", "picker"
        ))

    def _unknown_control_warnings(self, armature):
        total = len(armature.data.bones)
        deform = {bone.name for bone in self._deform_bones(armature)}
        excluded = [
            bone.name for bone in armature.data.bones
            if bone.name not in deform
            and bone.use_deform
        ]
        controls = [
            bone.name for bone in armature.data.bones
            if not bone.use_deform
        ]
        warnings = []
        if excluded:
            warnings.append(
                "Excluded {} marked helper/deformer bones from generic "
                "character export.".format(len(excluded))
            )
        if controls:
            warnings.append(
                "Generic rig has {} non-deform control/helper bones; "
                "pose these through their source rig or bake before export."
                .format(len(controls))
            )
        if total and len(deform) == 0:
            warnings.append(
                "Armature contains no exportable deform bones."
            )
        return tuple(warnings)

    def _site_references(self, armature):
        sites = []
        for obj in bpy.data.objects:
            if obj.type != "EMPTY" or obj.parent != armature:
                continue
            name = obj.name.lower()
            purpose = ""
            if name.endswith(("_view", "view")):
                purpose = "VIEW"
            elif name.endswith(("_tip", "tip")):
                purpose = "TIP"
            elif name.endswith(("_pt", "point")):
                purpose = "POINT"
            elif name.endswith(("_connection", "connection")):
                purpose = "CONNECTION"
            tagged = bool(obj.get("rk_site", False))
            if not purpose and not tagged:
                continue
            translation, rotation, scale = obj.matrix_basis.decompose()
            axis, angle = rotation.to_axis_angle()
            sites.append(RKSiteReference(
                native_name=obj.name,
                semantic_name=obj.get("rk_site_name", obj.name),
                purpose=purpose or "POINT",
                parent_joint=obj.parent_bone or "",
                source_id=obj.name_full,
                translation=tuple(float(value) for value in translation),
                rotation=(
                    float(axis.x), float(axis.y), float(axis.z),
                    math.degrees(angle),
                ),
                scale=tuple(float(value) for value in scale),
            ))
        return tuple(sites)

    def _face_reference(self, armature):
        morphs = []
        blendshape_nodes = []
        for mesh in self._skinned_meshes(armature):
            keys = mesh.data.shape_keys
            if not keys:
                continue
            basis = keys.key_blocks[0]
            if basis.name != "Basis":
                basis = keys.key_blocks.get("Basis")
            if basis is None:
                continue
            blendshape_nodes.append("{}:shape_keys".format(mesh.name))
            for index, key in enumerate(keys.key_blocks[1:], 1):
                if key == basis:
                    continue
                coords = []
                displacements = []
                for vertex_index, (base, target) in enumerate(zip(
                    basis.data, key.data
                )):
                    delta = tuple(
                        float(target.co[index] - base.co[index])
                        for index in range(3)
                    )
                    if delta != (0.0, 0.0, 0.0):
                        coords.append(vertex_index)
                        displacements.append(delta)
                morphs.append(RKMorphReference(
                    node="{}:shape_keys".format(mesh.name),
                    target=key.name,
                    mesh=mesh.name,
                    semantic_name=key.name,
                    weight_index=index,
                    source_id="{}:{}".format(mesh.name, key.name),
                    has_geometry=True,
                    coord_index=tuple(coords),
                    displacements=tuple(displacements),
                    weight=float(key.value),
                    vertex_count=len(mesh.data.vertices),
                ))
        return RKFaceReference(
            system=self.system.value,
            mode=("blendshapes" if morphs else "unknown"),
            blendshape_nodes=tuple(blendshape_nodes),
            morphs=tuple(morphs),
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

    def _motion_references(self, armature):
        actions = []
        animation = armature.animation_data
        if animation and animation.action:
            actions.append(animation.action)
        if animation and animation.nla_tracks:
            for track in animation.nla_tracks:
                for strip in track.strips:
                    if strip.action:
                        actions.append(strip.action)
        result = []
        for action in dict.fromkeys(actions):
            fcurves = self._action_fcurves(action)
            joints = sorted({
                curve.data_path.split('"', 2)[1]
                for curve in fcurves
                if curve.data_path.startswith("pose.bones[")
            })
            channels = []
            for _ in joints:
                channels.append("6 Xposition Yposition Zposition "
                                "Zrotation Yrotation Xrotation")
            frames = action.frame_range
            result.append(RKMotionReference(
                name=action.name,
                joints=tuple(joints),
                channels=" ".join(channels),
                channels_enabled=(True,) * len(joints),
                start_frame=0,
                end_frame=max(0, int(frames[1] - frames[0])),
                frame_duration=(
                    1.0 / bpy.context.scene.render.fps
                ),
                source_id=action.name,
            ))
        return tuple(result)

    @staticmethod
    def _action_fcurves(action):
        if hasattr(action, "fcurves"):
            return tuple(action.fcurves)
        curves = []
        for layer in action.layers:
            for strip in layer.strips:
                for channel_bag in strip.channelbags:
                    curves.extend(channel_bag.fcurves)
        return tuple(curves)

    @staticmethod
    def _matrix(value):
        from mathutils import Matrix
        return Matrix(value)

    def _selected_armatures(self, selected_nodes):
        selected = []
        for node in selected_nodes or []:
            obj = node if not isinstance(node, str) else bpy.data.objects.get(node)
            if obj is None:
                continue
            if obj.type == "ARMATURE":
                selected.append(obj)
            elif obj.parent and obj.parent.type == "ARMATURE":
                selected.append(obj.parent)
        if not selected:
            selected = [
                obj for obj in bpy.context.selected_objects
                if obj.type == "ARMATURE"
            ]
        return list(dict.fromkeys(selected))

    @staticmethod
    def _armature(character_root):
        obj = (
            character_root
            if not isinstance(character_root, str)
            else bpy.data.objects.get(character_root)
        )
        if obj is None or obj.type != "ARMATURE":
            raise ValueError(
                "No Blender Armature found for {!r}.".format(character_root)
            )
        return obj

    @staticmethod
    def _skinned_meshes(armature):
        return tuple(
            obj for obj in bpy.data.objects
            if obj.type == "MESH" and any(
                modifier.type == "ARMATURE"
                and modifier.object == armature
                for modifier in obj.modifiers
            )
        )
