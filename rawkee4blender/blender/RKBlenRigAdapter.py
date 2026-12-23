"""BlenRig-specific Blender character adapter."""

from dataclasses import replace

from rawkee.rig.RKRigAdapter import (
    RKDetectionEvidence,
    RKDetectionStatus,
    RKRigDetection,
    RKRigSystem,
)
from rawkee4blender.blender.RKGenericRigAdapter import (
    RKGenericBlenderRigAdapter,
)


class RKBlenRigAdapter(RKGenericBlenderRigAdapter):
    system = RKRigSystem.BLENRIG

    _MARKERS = (
        "blenrig",
        "blenrig_version",
        "rigging_assistant",
        "biped_rig",
    )

    def detect(self, selected_nodes):
        rigs = [
            armature for armature in self._selected_armatures(selected_nodes)
            if self._is_blenrig(armature)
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
            confidence=0.97,
            character_roots=tuple(rig.name for rig in rigs),
            evidence=(
                RKDetectionEvidence(
                    "blenrig_markers",
                    "Found BlenRig metadata and generated deformation controls",
                    0.97,
                ),
            ),
            warnings=(
                ("Multiple BlenRig rigs were selected.",)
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

    def _deform_bones(self, armature):
        deform = tuple(
            bone for bone in armature.data.bones
            if bone.use_deform
            and not bone.name.lower().startswith((
                "mch-", "ctrl-", "ctl-", "org-"
            ))
            and not bone.name.lower().endswith(("_ctrl", "_con"))
        )
        return deform or super()._deform_bones(armature)

    def _pose_capture_bones(self, armature):
        return self._pose_controls(armature)

    @staticmethod
    def _pose_controls(armature):
        return tuple(
            bone for bone in armature.pose.bones
            if (
                not bone.bone.use_deform
                and not bone.name.lower().startswith(("mch-", "org-"))
            )
        )

    def _is_blenrig(self, armature):
        if armature.type != "ARMATURE":
            return False
        properties = {
            str(key).lower() for key in armature.keys()
        } | {
            str(key).lower() for key in armature.data.keys()
        }
        if any(marker in key for marker in self._MARKERS for key in properties):
            return True
        names = [bone.name.lower() for bone in armature.data.bones]
        facial = sum(self._is_facial_name(name) for name in names)
        controls = sum(
            name.startswith(("ctrl-", "ctl-"))
            or name.endswith(("_ctrl", "_con"))
            for name in names
        )
        return facial >= 3 and controls >= 3 and any(
            "master" in name or "root" in name for name in names
        )

    @staticmethod
    def _is_facial_name(name):
        lower = name.lower()
        return any(token in lower for token in (
            "face", "facial", "brow", "eye", "eyelid", "lid",
            "lip", "mouth", "jaw", "cheek", "nose", "tongue", "teeth",
        ))
