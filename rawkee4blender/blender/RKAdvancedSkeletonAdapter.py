"""Advanced Skeleton for Blender character adapter."""

import json
from dataclasses import replace

from rawkee.rig.RKRigAdapter import (
    RKDetectionEvidence,
    RKDetectionStatus,
    RKPoseReference,
    RKRigDetection,
    RKRigSystem,
)
from rawkee4blender.blender.RKGenericRigAdapter import (
    RKGenericBlenderRigAdapter,
)


class RKAdvancedSkeletonBlenderAdapter(RKGenericBlenderRigAdapter):
    system = RKRigSystem.ADVANCED_SKELETON

    _ROOT_PROPERTIES = (
        "as_rig",
        "advanced_skeleton",
        "rig_settings",
        "rk_advanced_skeleton",
    )

    def detect(self, selected_nodes):
        rigs = [
            armature for armature in self._selected_armatures(selected_nodes)
            if self._is_advanced_skeleton(armature)
        ]
        if not rigs:
            return RKRigDetection(
                system=self.system,
                status=RKDetectionStatus.UNSUPPORTED,
                confidence=0.0,
            )
        return RKRigDetection(
            system=self.system,
            status=(
                RKDetectionStatus.AMBIGUOUS
                if len(rigs) > 1 else RKDetectionStatus.DETECTED
            ),
            confidence=0.98,
            character_roots=tuple(rig.name for rig in rigs),
            evidence=(
                RKDetectionEvidence(
                    "advanced_skeleton_blender",
                    "Found Advanced Skeleton Blender control/skeleton markers",
                    0.98,
                ),
            ),
            warnings=(
                ("Multiple Advanced Skeleton Blender rigs were selected.",)
                if len(rigs) > 1 else ()
            ),
        )

    def describe(self, character_root):
        character = super().describe(character_root)
        armature = self._armature(character_root)
        facial_controls = self._facial_controls(armature)
        facial_joints = tuple(
            joint.native_name for joint in character.joints
            if self._is_facial_name(joint.native_name)
        )
        mode = self._face_mode(bool(facial_joints),
                               bool(character.facial.morphs))
        return replace(
            character,
            control_roots=(armature.name,),
            facial=replace(
                character.facial,
                mode=mode,
                controls=facial_controls,
                deformation_joints=facial_joints,
            ),
        )

    def capture_pose(
        self,
        character_root,
        pose_name,
        semantic_name="",
        is_export_pose=False,
    ):
        armature = self._armature(character_root)
        controls = self._pose_controls(armature)
        if not controls:
            raise ValueError(
                "Advanced Skeleton Blender rig contains no controls."
            )
        values = {
            bone.name: [list(row) for row in bone.matrix_basis]
            for bone in controls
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

    def _deform_bones(self, armature):
        marker = tuple(
            bone for bone in armature.data.bones
            if bone.use_deform and self._is_deformation_name(bone.name)
        )
        return marker or super()._deform_bones(armature)

    def _pose_controls(self, armature):
        controls = []
        for bone in armature.pose.bones:
            name = bone.name.lower()
            if not bone.bone.use_deform and (
                name.startswith(("fk", "ik", "ctrl", "main"))
                or any(token in name for token in (
                    "drivingsystem", "face", "facial", "picker"
                ))
            ):
                controls.append(bone)
        return tuple(controls)

    def _facial_controls(self, armature):
        return tuple(
            bone.name for bone in self._pose_controls(armature)
            if self._is_facial_name(bone.name)
        )

    def _is_advanced_skeleton(self, armature):
        if armature.type != "ARMATURE":
            return False
        properties = {
            str(key).lower() for key in armature.keys()
        } | {
            str(key).lower() for key in armature.data.keys()
        }
        if any(
            marker in key
            for marker in self._ROOT_PROPERTIES
            for key in properties
        ):
            return True
        names = [bone.name.lower() for bone in armature.data.bones]
        required = ("drivingsystem", "root", "main")
        strong = sum(
            any(token in name for name in names)
            for token in required
        )
        as_names = sum(
            self._is_advanced_skeleton_name(name) for name in names
        )
        return strong >= 2 and as_names >= 3

    @staticmethod
    def _is_advanced_skeleton_name(name):
        lower = name.lower()
        return (
            lower.endswith(("_m", "_l", "_r"))
            and any(token in lower for token in (
                "root", "spine", "chest", "neck", "head",
                "shoulder", "elbow", "wrist", "hip", "knee",
                "ankle", "thumb", "index", "middle", "ring", "pinky",
            ))
        )

    @staticmethod
    def _is_deformation_name(name):
        lower = name.lower()
        return (
            not lower.startswith(("fk", "ik", "ctrl", "mch", "org"))
            and "drivingsystem" not in lower
        )

    @staticmethod
    def _is_facial_name(name):
        lower = name.lower()
        return any(token in lower for token in (
            "face", "facial", "brow", "eye", "eyelid", "lid",
            "lip", "mouth", "jaw", "cheek", "nose", "tongue", "teeth",
        ))
