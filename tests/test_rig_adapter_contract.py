import os
import sys
import types
import unittest


REPOSITORY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for module_name, package_path in (
    ("rawkee", os.path.join(REPOSITORY_ROOT, "rawkee")),
    ("rawkee.io", os.path.join(REPOSITORY_ROOT, "rawkee", "io")),
):
    module = types.ModuleType(module_name)
    module.__path__ = [package_path]
    sys.modules[module_name] = module

from rawkee.rig.RKRigAdapter import (
    RKCharacterRig,
    RKDetectionEvidence,
    RKDetectionStatus,
    RKJointReference,
    RKMorphReference,
    RKFaceReference,
    RKMotionReference,
    RKRigAdapter,
    RKRigAdapterRegistry,
    RKRigDetection,
    RKRigSystem,
    RKPoseReference,
    RKSkinReference,
    RKSiteReference,
)
from rawkee.io.RKCharacterProjection import project_character
from rawkee.io.RKGLTFProjection import project_gltf


class GenericAdapter(RKRigAdapter):
    system = RKRigSystem.GENERIC

    def detect(self, selected_nodes):
        return RKRigDetection(
            system=self.system,
            status=RKDetectionStatus.GENERIC_FALLBACK,
            confidence=0.7,
            character_roots=("charRoot",),
            evidence=(
                RKDetectionEvidence("skin_cluster", "Found skinned joints", 0.7),
            ),
        )

    def describe(self, character_root):
        return RKCharacterRig(
            system=self.system,
            character_root=character_root,
            skeleton_root="rootJoint",
            skins=(RKSkinReference("bodyMesh", "skinCluster1", ("rootJoint",)),),
            sites=(RKSiteReference("handLocator", "l_hand_pt", "POINT"),),
            facial=RKFaceReference(mode="joints"),
        )

    def list_poses(self, character_root):
        return ()

    def capture_pose(
        self, character_root, pose_name, semantic_name="", is_export_pose=False
    ):
        return RKPoseReference(
            pose_name, semantic_name, is_export_pose, {"rootJoint.rotation": 0.0}
        )

    def apply_pose(self, character_root, pose):
        self.applied = pose

    def validate(self, character):
        return ()


class RKRigAdapterContractTests(unittest.TestCase):
    def test_detection_report_is_serializable(self):
        report = GenericAdapter().detect(["rootJoint"])
        serialized = report.to_dict()
        self.assertEqual("generic", serialized["system"])
        self.assertEqual("generic_fallback", serialized["status"])
        self.assertEqual("skin_cluster", serialized["evidence"][0]["code"])

    def test_character_report_preserves_skin_site_and_face_data(self):
        adapter = GenericAdapter()
        character = adapter.describe("charRoot")
        self.assertEqual(RKRigSystem.GENERIC, character.system)
        self.assertEqual("skinCluster1", character.skins[0].skin_cluster)
        self.assertEqual("l_hand_pt", character.sites[0].semantic_name)
        self.assertEqual("joints", character.facial.mode)
        self.assertEqual("generic", character.to_dict()["system"])

    def test_pose_can_be_captured_and_applied(self):
        adapter = GenericAdapter()
        pose = adapter.capture_pose(
            "charRoot", "export_i_pose", "iPose", is_export_pose=True
        )
        adapter.apply_pose("charRoot", pose)
        self.assertIs(pose, adapter.applied)
        self.assertTrue(pose.is_export_pose)
        self.assertEqual({"rootJoint.rotation": 0.0}, dict(pose.values))

    def test_pose_library_selects_unique_export_pose(self):
        class PoseAdapter(GenericAdapter):
            def __init__(self):
                self.poses = (
                    RKPoseReference("bind", "bindPose"),
                    RKPoseReference(
                        "export", "iPose", True, {"rootJoint.rotation": 0.0}
                    ),
                )

            def list_poses(self, character_root):
                return self.poses

        adapter = PoseAdapter()
        pose = adapter.apply_export_pose("charRoot")
        self.assertEqual("export", pose.name)
        self.assertIs(pose, adapter.applied)

    def test_pose_library_rejects_multiple_export_poses(self):
        class PoseAdapter(GenericAdapter):
            def list_poses(self, character_root):
                return (
                    RKPoseReference("export_a", "iPose", True),
                    RKPoseReference("export_b", "exportPose", True),
                )

        with self.assertRaisesRegex(ValueError, "multiple poses"):
            PoseAdapter().find_pose("charRoot", export_pose=True)

    def test_character_projects_to_hanim_and_cge_skin(self):
        character = RKCharacterRig(
            system=RKRigSystem.GENERIC,
            character_root="charRoot",
            skeleton_root="rootJoint",
            joints=(
                RKJointReference("rootJoint", "humanoid_root"),
                RKJointReference(
                    "spineJoint", "vl5", parent_name="rootJoint"
                ),
            ),
            skins=(
                RKSkinReference(
                    "bodyMesh", "skinCluster1",
                    ("rootJoint", "spineJoint"),
                ),
            ),
            sites=(
                RKSiteReference(
                    "handPoint",
                    "l_hand_pt",
                    parent_joint="spineJoint",
                    translation=(1.0, 2.0, 3.0),
                    rotation=(0.0, 1.0, 0.0, 90.0),
                    scale=(2.0, 2.0, 2.0),
                ),
            ),
            poses=(
                RKPoseReference(
                    "export", "iPose", True, {"spineJoint": {}}
                ),
            ),
        )
        projection = project_character(character)
        self.assertEqual(
            "humanoid_root", projection.humanoid.skeleton[0].name
        )
        self.assertEqual(2, len(projection.humanoid.joints))
        self.assertEqual(
            "l_hand_pt", projection.humanoid.sites[0].name
        )
        self.assertEqual(
            (1.0, 2.0, 3.0),
            projection.humanoid.sites[0].translation,
        )
        self.assertEqual(
            (2.0, 2.0, 2.0), projection.humanoid.sites[0].scale
        )
        self.assertIs(character.poses[0], projection.export_pose)
        self.assertEqual(1, len(projection.cge_skins))
        self.assertEqual(
            2, len(projection.cge_skins[0].joints)
        )

    def test_character_projection_rejects_multiple_export_poses(self):
        character = RKCharacterRig(
            system=RKRigSystem.GENERIC,
            character_root="charRoot",
            joints=(RKJointReference("rootJoint", "humanoid_root"),),
            poses=(
                RKPoseReference("a", "iPose", True),
                RKPoseReference("b", "exportPose", True),
            ),
        )
        with self.assertRaisesRegex(ValueError, "at most one export pose"):
            project_character(character)

    def test_character_projection_creates_hanim_displacer(self):
        character = RKCharacterRig(
            system=RKRigSystem.GENERIC,
            character_root="charRoot",
            joints=(RKJointReference("rootJoint", "humanoid_root"),),
            facial=RKFaceReference(
                mode="blendshapes",
                morphs=(
                    RKMorphReference(
                        "faceBlendShape",
                        "smile",
                        "headShape",
                        semantic_name="smile",
                        coord_index=(2,),
                        displacements=((0.0, 0.1, 0.0),),
                        weight=0.25,
                    ),
                ),
            ),
        )
        projection = project_character(character)
        self.assertEqual(1, len(projection.humanoid.displacers))
        self.assertEqual("smile", projection.humanoid.displacers[0].name)

    def test_character_projection_creates_hanim_motion(self):
        character = RKCharacterRig(
            system=RKRigSystem.GENERIC,
            character_root="charRoot",
            joints=(RKJointReference("rootJoint", "humanoid_root"),),
            motions=(
                RKMotionReference(
                    "Walk",
                    joints=("humanoid_root",),
                    channels="3 Zrotation Yrotation Xrotation",
                    channels_enabled=(True,),
                    values=(0.0, 10.0, 0.0),
                    end_frame=1,
                    frame_duration=1.0 / 30.0,
                ),
            ),
        )
        projection = project_character(character)
        self.assertEqual(1, len(projection.humanoid.motions))
        motion = projection.humanoid.motions[0]
        self.assertEqual("humanoid_root", motion.joints)
        self.assertEqual([0.0, 10.0, 0.0], motion.values)

    def test_character_projects_to_gltf_skin_and_morph_target(self):
        character = RKCharacterRig(
            system=RKRigSystem.GENERIC,
            character_root="charRoot",
            joints=(
                RKJointReference("rootJoint", "humanoid_root"),
                RKJointReference(
                    "spineJoint", "vl5", parent_name="rootJoint"
                ),
            ),
            skins=(
                RKSkinReference(
                    "headShape", "skinCluster1",
                    ("rootJoint", "spineJoint"),
                ),
            ),
            facial=RKFaceReference(
                mode="blendshapes",
                morphs=(
                    RKMorphReference(
                        "faceBlendShape",
                        "smile",
                        "headShape",
                        semantic_name="smile",
                        coord_index=(1,),
                        displacements=((0.0, 0.1, 0.0),),
                        vertex_count=2,
                    ),
                ),
            ),
        )
        projection = project_gltf(character)
        document = projection.document
        self.assertEqual([0, 1], document["skins"][0]["joints"])
        self.assertEqual(
            0, document["nodes"][2]["skin"]
        )
        self.assertEqual(
            "smile", document["meshes"][0]["extras"]["targetNames"][0]
        )
        accessor = document["meshes"][0]["primitives"][0]["targets"][0][
            "POSITION"
        ]
        self.assertEqual(2, document["accessors"][accessor]["count"])
        self.assertTrue(document["buffers"][0]["uri"].startswith("data:"))

    def test_evidence_rejects_invalid_confidence(self):
        with self.assertRaises(ValueError):
            RKDetectionEvidence("invalid", "invalid confidence", 1.1)

    def test_adapter_contract_is_abstract(self):
        with self.assertRaises(TypeError):
            RKRigAdapter()

    def test_registry_prioritizes_confidence_and_reports_ambiguity(self):
        class NamedAdapter(GenericAdapter):
            def __init__(self, system, confidence):
                self.system = system
                self.confidence = confidence

            def detect(self, selected_nodes):
                return RKRigDetection(
                    system=self.system,
                    status=RKDetectionStatus.DETECTED,
                    confidence=self.confidence,
                    character_roots=("charRoot",),
                )

        registry = RKRigAdapterRegistry((
            NamedAdapter(RKRigSystem.MGEAR, 0.9),
            NamedAdapter(RKRigSystem.GENERIC, 0.82),
        ))
        report = registry.detect(["selected"])
        self.assertTrue(report.is_ambiguous)
        self.assertEqual(RKRigSystem.MGEAR, report.selected.system)
        self.assertEqual(2, len(report.candidates))

    def test_registry_selects_explicit_vendor_marker_over_inferred_match(self):
        class NamedAdapter(GenericAdapter):
            def __init__(self, system, confidence, evidence_code=None):
                self.system = system
                self.confidence = confidence
                self.evidence_code = evidence_code

            def detect(self, selected_nodes):
                evidence = ()
                if self.evidence_code:
                    evidence = (
                        RKDetectionEvidence(
                            self.evidence_code,
                            "Explicit vendor marker",
                            self.confidence,
                        ),
                    )
                return RKRigDetection(
                    system=self.system,
                    status=RKDetectionStatus.DETECTED,
                    confidence=self.confidence,
                    character_roots=("charRoot",),
                    evidence=evidence,
                )

        registry = RKRigAdapterRegistry((
            NamedAdapter(RKRigSystem.MGEAR, 0.98, "mgear_is_rig"),
            NamedAdapter(RKRigSystem.HUMAN_IK, 0.9, "humanik_control"),
        ))
        report = registry.detect(["selected"])
        self.assertFalse(report.is_ambiguous)
        self.assertEqual(RKRigSystem.MGEAR, report.selected.system)
        self.assertEqual(2, len(report.candidates))

    def test_registry_prefers_vendor_metadata_over_shared_bone_names(self):
        class NamedAdapter(GenericAdapter):
            def __init__(self, system, evidence_code):
                self.system = system
                self.evidence_code = evidence_code

            def detect(self, selected_nodes):
                return RKRigDetection(
                    system=self.system,
                    status=RKDetectionStatus.DETECTED,
                    confidence=0.96,
                    character_roots=("charRoot",),
                    evidence=(
                        RKDetectionEvidence(
                            self.evidence_code, "evidence", 0.96
                        ),
                    ),
                )

        # Rigify is listed first, so the tie alone would pick it and call
        # the match ambiguous.
        registry = RKRigAdapterRegistry((
            NamedAdapter(RKRigSystem.RIGIFY, "rigify_def_bones"),
            NamedAdapter(RKRigSystem.CLOUDRIG, "cloudrig_metadata"),
        ))
        report = registry.detect(["selected"])
        self.assertFalse(report.is_ambiguous)
        self.assertEqual(RKRigSystem.CLOUDRIG, report.selected.system)

    def test_registry_selects_single_clear_winner(self):
        generic = GenericAdapter()
        registry = RKRigAdapterRegistry((generic,))
        report = registry.detect(["selected"])
        self.assertFalse(report.is_ambiguous)
        self.assertEqual(RKRigSystem.GENERIC, report.selected.system)
        self.assertIs(generic, registry.adapter_for(RKRigSystem.GENERIC))
        character = registry.describe(["selected"], report)
        self.assertEqual("charRoot", character.character_root)
        self.assertEqual(RKRigSystem.GENERIC, character.system)

    def test_registry_describe_rejects_ambiguous_detection(self):
        class NamedAdapter(GenericAdapter):
            def __init__(self, system, confidence):
                self.system = system
                self.confidence = confidence

            def detect(self, selected_nodes):
                return RKRigDetection(
                    system=self.system,
                    status=RKDetectionStatus.DETECTED,
                    confidence=self.confidence,
                    character_roots=("charRoot",),
                )

        registry = RKRigAdapterRegistry((
            NamedAdapter(RKRigSystem.MGEAR, 0.9),
            NamedAdapter(RKRigSystem.GENERIC, 0.85),
        ))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            registry.describe(["selected"])

    def test_registry_describe_rejects_unsupported_detection(self):
        registry = RKRigAdapterRegistry()
        with self.assertRaisesRegex(LookupError, "No supported rig"):
            registry.describe(["selected"])


if __name__ == "__main__":
    unittest.main()
