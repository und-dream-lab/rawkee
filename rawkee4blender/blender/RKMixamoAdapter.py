"""Mixamo-specific Blender character adapter."""

from dataclasses import replace

from rawkee.rig.RKJointMapping import infer_hanim_joint
from rawkee.rig.RKRigAdapter import (
    RKDetectionEvidence,
    RKDetectionStatus,
    RKJointReference,
    RKRigDetection,
    RKRigSystem,
)
from rawkee4blender.blender.RKGenericRigAdapter import (
    RKGenericBlenderRigAdapter,
)


class RKMixamoRigAdapter(RKGenericBlenderRigAdapter):
    system = RKRigSystem.MIXAMO

    _ROOTS = ("hips", "mixamorig:hips", "mixamorig_hips")
    _CONTROL_TOKENS = (
        "ctrl", "control", "ik", "fk", "pole", "picker", "master",
    )

    def detect(self, selected_nodes):
        rigs = [
            armature for armature in self._selected_armatures(selected_nodes)
            if self._is_mixamo(armature)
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
                    "mixamo_names",
                    "Found Mixamo Hips and humanoid bone naming",
                    0.97,
                ),
            ),
            warnings=(
                ("Multiple Mixamo rigs were selected.",)
                if len(rigs) > 1 else ()
            ),
        )

    def _joint_references(self, armature):
        result = []
        for bone in self._deform_bones(armature):
            name = bone.name.split(":", 1)[-1]
            semantic, confidence, evidence = infer_hanim_joint(
                name, rig_system="mixamo"
            )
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

    def describe(self, character_root):
        character = super().describe(character_root)
        armature = self._armature(character_root)
        controls = self._pose_controls(armature)
        return replace(
            character,
            control_roots=(character.character_root,) if controls else (),
        )

    def _deform_bones(self, armature):
        deform = tuple(
            bone for bone in armature.data.bones
            if bone.use_deform
            and not self._is_control_name(bone.name)
        )
        return deform or super()._deform_bones(armature)

    def _pose_controls(self, armature):
        return tuple(
            bone for bone in armature.pose.bones
            if self._is_control_name(bone.name)
        )

    def _is_mixamo(self, armature):
        if armature.type != "ARMATURE":
            return False
        names = [bone.name.lower() for bone in armature.data.bones]
        normalized = [name.split(":", 1)[-1] for name in names]
        required = {
            "hips", "spine", "spine1", "head",
            "leftarm", "rightarm", "leftupleg", "rightupleg",
        }
        score = len(required.intersection(normalized))
        return score >= 6 and any(
            ":" in name for name in names
        ) or score >= 7

    @classmethod
    def _is_control_name(cls, name):
        lower = name.lower()
        return any(token in lower for token in cls._CONTROL_TOKENS)
