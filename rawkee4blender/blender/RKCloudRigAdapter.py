"""CloudRig-specific Blender character adapter."""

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


class RKCloudRigAdapter(RKGenericBlenderRigAdapter):
    system = RKRigSystem.CLOUDRIG

    _MARKER_PROPERTIES = (
        "cloudrig", "cloud_rig", "cloudrig_component",
        "cloudrig_generated", "cloudrig_version",
    )

    def detect(self, selected_nodes):
        rigs = [
            armature for armature in self._selected_armatures(selected_nodes)
            if self._is_cloudrig(armature)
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
                    "cloudrig_metadata",
                    "Found CloudRig generation metadata and component bones",
                    0.96,
                ),
            ),
            warnings=(
                ("Multiple CloudRig rigs were selected.",)
                if len(rigs) > 1 else ()
            ),
        )

    def describe(self, character_root):
        character = super().describe(character_root)
        controls = self._pose_controls(self._armature(character_root))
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
                "mch-", "org-", "ctrl-", "ctl-"
            ))
        )
        return deform or super()._deform_bones(armature)

    def _pose_capture_bones(self, armature):
        return self._pose_controls(armature)

    def _pose_controls(self, armature):
        return tuple(
            bone for bone in armature.pose.bones
            if (
                not bone.bone.use_deform
                and not bone.name.lower().startswith(("mch-", "org-"))
            )
        )

    def _is_cloudrig(self, armature):
        if armature.type != "ARMATURE":
            return False
        properties = {
            str(key).lower() for key in armature.keys()
        } | {
            str(key).lower() for key in armature.data.keys()
        }
        if any(
            marker in key
            for marker in self._MARKER_PROPERTIES
            for key in properties
        ):
            return True
        component_bones = sum(
            bool(
                set(str(key).lower() for key in bone.keys())
                & set(self._MARKER_PROPERTIES)
            )
            or bone.name.lower().startswith(("def-", "mch-", "org-", "ctrl-"))
            for bone in armature.data.bones
        )
        return (
            component_bones >= 4
            and any(
                "cloud" in str(script).lower()
                for script in armature.data.texts
            ) if hasattr(armature.data, "texts") else False
        )

    @staticmethod
    def _is_facial_name(name):
        lower = name.lower()
        return any(token in lower for token in (
            "face", "facial", "brow", "eye", "lid", "lip",
            "mouth", "jaw", "cheek", "nose", "tongue", "teeth",
        ))
