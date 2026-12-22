"""Auto-Rig Pro-specific Blender character adapter."""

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


class RKAutoRigProRigAdapter(RKGenericBlenderRigAdapter):
    system = RKRigSystem.AUTO_RIG_PRO

    def detect(self, selected_nodes):
        rigs = [
            armature for armature in self._selected_armatures(selected_nodes)
            if self._is_auto_rig_pro(armature)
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
                    "auto_rig_pro_controls",
                    "Found Auto-Rig Pro c_ controls, deform collection, "
                    "or character root",
                    0.98,
                ),
            ),
            warnings=(
                ("Multiple Auto-Rig Pro rigs were selected.",)
                if len(rigs) > 1 else ()
            ),
        )

    def describe(self, character_root):
        character = super().describe(character_root)
        armature = self._armature(character_root)
        controls = self._pose_controls(armature)
        facial_controls = tuple(
            bone.name for bone in controls
            if self._is_facial_name(bone.name)
        )
        facial_joints = tuple(
            joint.native_name for joint in character.joints
            if self._is_facial_name(joint.native_name)
        )
        return replace(
            character,
            control_roots=(character.character_root,),
            facial=replace(
                character.facial,
                mode=self._face_mode(
                    bool(facial_joints), bool(character.facial.morphs)
                ),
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
        values = {
            bone.name: [list(row) for row in bone.matrix_basis]
            for bone in controls
        }
        if not values:
            raise ValueError("Auto-Rig Pro rig contains no c_ controls.")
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
        deform_collection = self._collection_bones(armature, "deform")
        if deform_collection:
            return tuple(
                bone for bone in armature.data.bones
                if bone.name in deform_collection
            )
        deform = tuple(
            bone for bone in armature.data.bones
            if bone.use_deform
            and not bone.name.lower().startswith("c_")
            and not bone.name.lower().endswith("_ref")
        )
        return deform or super()._deform_bones(armature)

    def _pose_controls(self, armature):
        return tuple(
            bone for bone in armature.pose.bones
            if bone.name.lower().startswith(("c_", "cc_"))
        )

    def _is_auto_rig_pro(self, armature):
        if armature.type != "ARMATURE":
            return False
        properties = {
            str(key).lower() for key in armature.keys()
        } | {
            str(key).lower() for key in armature.data.keys()
        }
        if any(
            marker in key
            for marker in (
                "auto_rig_pro", "autorigpro", "arp_", "custom_bone"
            )
            for key in properties
        ):
            return True
        names = [bone.name.lower() for bone in armature.data.bones]
        controls = [name for name in names if name.startswith("c_")]
        references = [name for name in names if name.endswith("_ref")]
        root = armature.parent
        parent_marker = bool(
            root and (
                root.name.lower() == "char_grp"
                or "_rig" in root.name.lower()
            )
        )
        return (
            len(controls) >= 3
            and (
                bool(references)
                or parent_marker
                or bool(self._collection_bones(armature, "deform"))
            )
        )

    @staticmethod
    def _collection_bones(armature, collection_name):
        collections = getattr(armature.data, "collections", ())
        for collection in collections:
            if collection.name.lower() != collection_name.lower():
                continue
            bones = getattr(collection, "bones", ())
            return {
                bone.name for bone in bones
            }
        return set()

    @staticmethod
    def _is_facial_name(name):
        lower = name.lower()
        return any(token in lower for token in (
            "face", "facial", "brow", "eye", "lid", "lip",
            "mouth", "jaw", "cheek", "nose", "tongue", "teeth",
        ))
