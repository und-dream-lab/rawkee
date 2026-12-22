"""Rigify-specific Blender character adapter."""

import json
from dataclasses import replace

import bpy

from rawkee.rig.RKRigAdapter import (
    RKDetectionEvidence,
    RKDetectionStatus,
    RKRigDetection,
    RKRigSystem,
)
from rawkee4blender.blender.RKGenericRigAdapter import (
    RKGenericBlenderRigAdapter,
)


class RKRigifyRigAdapter(RKGenericBlenderRigAdapter):
    system = RKRigSystem.RIGIFY

    def detect(self, selected_nodes):
        rigs = [
            armature for armature in self._selected_armatures(selected_nodes)
            if self._is_rigify(armature)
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
            confidence=0.96,
            character_roots=tuple(rig.name for rig in rigs),
            evidence=(
                RKDetectionEvidence(
                    "rigify_def_bones",
                    "Found Rigify DEF/ORG bone structure",
                    0.96,
                ),
            ),
            warnings=(
                ("Multiple Rigify rigs were selected.",)
                if len(rigs) > 1 else ()
            ),
        )

    def describe(self, character_root):
        character = super().describe(character_root)
        return replace(
            character,
            control_roots=(character.character_root,),
            facial=replace(
                character.facial,
                controls=self._facial_controls(character.character_root),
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
        values = {
            bone.name: [
                list(row) for row in bone.matrix_basis
            ]
            for bone in controls
        }
        if not values:
            raise ValueError("Rigify rig contains no writable pose controls.")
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
        from rawkee.rig.RKRigAdapter import RKPoseReference
        return RKPoseReference(
            name=pose_name,
            semantic_name=semantic_name,
            is_export_pose=metadata[pose_name]["is_export_pose"],
            values=values,
            source_id=pose_name,
        )

    def _deform_bones(self, armature):
        deform = tuple(
            bone for bone in armature.data.bones
            if bone.use_deform and bone.name.startswith("DEF-")
        )
        return deform or super()._deform_bones(armature)

    @staticmethod
    def _is_rigify(armature):
        if armature.type != "ARMATURE":
            return False
        if getattr(armature.data, "rigify_layers", None) is not None:
            return True
        return any(
            bone.name.startswith(("DEF-", "ORG-"))
            or "rigify_type" in bone
            for bone in armature.data.bones
        )

    def _pose_controls(self, armature):
        return tuple(
            bone for bone in armature.pose.bones
            if (
                not bone.bone.use_deform
                and not bone.name.startswith(("ORG-", "MCH-"))
            )
        )

    def _facial_controls(self, character_root):
        armature = self._armature(character_root)
        return tuple(
            bone.name for bone in self._pose_controls(armature)
            if any(token in bone.name.lower() for token in (
                "face", "eye", "brow", "lid", "lip", "mouth",
                "jaw", "cheek", "nose", "tongue", "teeth",
            ))
        )
