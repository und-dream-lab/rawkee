"""Character Creator / iClone Blender character adapter."""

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


class RKCCiCloneRigAdapter(RKGenericBlenderRigAdapter):
    system = RKRigSystem.CC_ICLONE

    _MARKERS = (
        "cc3", "cc4", "character_creator", "iclone", "rl_avatar",
        "actorcore", "cc_blender", "cc_rig",
    )

    def detect(self, selected_nodes):
        rigs = [
            armature for armature in self._selected_armatures(selected_nodes)
            if self._is_cc_iclone(armature)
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
                    "cc_iclone_metadata",
                    "Found Character Creator/iClone metadata or CC bone naming",
                    0.97,
                ),
            ),
            warnings=(
                ("Multiple Character Creator/iClone rigs were selected.",)
                if len(rigs) > 1 else ()
            ),
        )

    def describe(self, character_root):
        character = super().describe(character_root)
        armature = self._armature(character_root)
        controls = tuple(
            bone.name for bone in armature.pose.bones
            if self._is_expression_control(bone.name)
        )
        facial_joints = tuple(
            joint.native_name for joint in character.joints
            if self._is_facial_name(joint.native_name)
        )
        return replace(
            character,
            control_roots=(character.character_root,) if controls else (),
            facial=replace(
                character.facial,
                mode=self._face_mode(
                    bool(facial_joints), bool(character.facial.morphs)
                ),
                controls=controls,
                deformation_joints=facial_joints,
            ),
        )

    def _deform_bones(self, armature):
        # Deform bones for the eyes, jaw and so on are real joints; only
        # bones named as expression controls are left out.
        deform = tuple(
            bone for bone in armature.data.bones
            if bone.use_deform
            and not self._has_control_marker(bone.name)
            and not bone.name.lower().startswith((
                "ctrl_", "ctl_", "mch-", "org-"
            ))
        )
        return deform or super()._deform_bones(armature)

    @staticmethod
    def _has_control_marker(name):
        lower = name.lower()
        return any(token in lower for token in (
            "expression", "arkit", "viseme",
        ))

    def _is_cc_iclone(self, armature):
        if armature.type != "ARMATURE":
            return False
        properties = {
            str(key).lower() for key in armature.keys()
        } | {
            str(key).lower() for key in armature.data.keys()
        }
        if any(
            marker in key
            for marker in self._MARKERS
            for key in properties
        ):
            return True
        names = [bone.name.lower() for bone in armature.data.bones]
        required = {
            "pelvis", "spine", "spine1", "spine2",
            "neck", "head", "jaw", "l_clavicle", "r_clavicle",
        }
        normalized = {
            self._normalize_cc_name(name) for name in names
        }
        expression = sum(
            self._is_expression_control(name) for name in names
        )
        return (
            len(required.intersection(normalized)) >= 6
            and (expression > 0 or any("_arm" in name for name in names))
        )

    @staticmethod
    def _normalize_cc_name(name):
        lower = name.lower().split(":", 1)[-1]
        return lower.replace(".", "_").replace("-", "_")

    @staticmethod
    def _is_expression_control(name):
        lower = name.lower()
        return any(token in lower for token in (
            "expression", "facial", "face", "brow", "eye",
            "lip", "mouth", "jaw", "arkit", "viseme",
        ))

    @staticmethod
    def _is_facial_name(name):
        lower = name.lower()
        return any(token in lower for token in (
            "face", "facial", "brow", "eye", "eyelid", "lid",
            "lip", "mouth", "jaw", "cheek", "nose", "tongue", "teeth",
        ))
