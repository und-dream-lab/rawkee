"""Human Generator / MPFB Blender character adapter."""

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


class RKHumanGeneratorRigAdapter(RKGenericBlenderRigAdapter):
    system = RKRigSystem.HUMAN_GENERATOR

    _ROOT_MARKERS = (
        "human_generator", "humgen", "mpfb", "makehuman",
        "mblab", "character_generator",
    )

    def detect(self, selected_nodes):
        rigs = [
            armature for armature in self._selected_armatures(selected_nodes)
            if self._is_human_generator(armature)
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
            confidence=0.94,
            character_roots=tuple(rig.name for rig in rigs),
            evidence=(
                RKDetectionEvidence(
                    "human_generator_metadata",
                    "Found Human Generator/MPFB character or rig metadata",
                    0.94,
                ),
            ),
            warnings=(
                ("Multiple generated-human rigs were selected.",)
                if len(rigs) > 1 else ()
            ),
        )

    def describe(self, character_root):
        character = super().describe(character_root)
        armature = self._armature(character_root)
        facial_joints = tuple(
            joint.native_name for joint in character.joints
            if self._is_facial_name(joint.native_name)
        )
        controls = tuple(
            bone.name for bone in armature.pose.bones
            if not bone.bone.use_deform
            and self._is_facial_name(bone.name)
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
        rigify_bones = tuple(
            bone for bone in armature.data.bones
            if bone.use_deform and bone.name.startswith("DEF-")
        )
        if rigify_bones:
            return rigify_bones
        return tuple(
            bone for bone in armature.data.bones
            if bone.use_deform and not self._is_helper_name(bone.name)
        )

    def _is_human_generator(self, armature):
        if armature.type != "ARMATURE":
            return False
        properties = {
            str(key).lower() for key in armature.keys()
        } | {
            str(key).lower() for key in armature.data.keys()
        }
        if any(
            marker in key
            for marker in self._ROOT_MARKERS
            for key in properties
        ):
            return True
        related = set()
        for obj in armature.children_recursive:
            related.update(str(key).lower() for key in obj.keys())
        if any(
            marker in key
            for marker in self._ROOT_MARKERS
            for key in related
        ):
            return True
        names = [bone.name.lower() for bone in armature.data.bones]
        human_signals = (
            "pelvis", "spine", "neck", "head",
            "upper_arm", "forearm", "thigh", "shin",
        )
        return sum(
            any(signal in name for name in names)
            for signal in human_signals
        ) >= 7 and any(
            self._is_facial_name(name) for name in names
        )

    @staticmethod
    def _is_helper_name(name):
        lower = name.lower()
        return lower.startswith((
            "mch-", "org-", "ctrl-", "ctl-", "helper"
        ))

    @staticmethod
    def _is_facial_name(name):
        lower = name.lower()
        return any(token in lower for token in (
            "face", "facial", "brow", "eye", "eyelid", "lid",
            "lip", "mouth", "jaw", "cheek", "nose", "tongue", "teeth",
        ))
