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

from rawkee.rig.RKJointMapping import hanim_joint_from_label, infer_hanim_joint


class JointMappingTests(unittest.TestCase):
    def test_common_vendor_names_map_to_hanim(self):
        cases = {
            "Root_M": "humanoid_root",
            "pelvis": "sacroiliac",
            "left_UpperArm": "l_shoulder",
            "r_elbow": "r_elbow",
            "RightUpLeg": "r_hip",
            "L_wrist_JNT": "l_radiocarpal",
            "head": "skullbase",
        }
        for native_name, expected in cases.items():
            with self.subTest(native_name=native_name):
                semantic, confidence, _ = infer_hanim_joint(native_name)
                self.assertEqual(expected, semantic)
                self.assertGreater(confidence, 0.0)

    def test_maya_other_type_has_highest_priority(self):
        semantic, confidence, evidence = infer_hanim_joint(
            "joint_abc", maya_type=18, other_type="l_metatarsophalangeal"
        )
        self.assertEqual("l_metatarsophalangeal", semantic)
        self.assertGreaterEqual(confidence, 0.98)
        self.assertEqual("Maya joint otherType", evidence)

    def test_maya_standard_label_type_maps_without_other_type(self):
        semantic, confidence, evidence = infer_hanim_joint(
            "GameSkeletonElbow_R",
            maya_type=11,
            maya_side=2,
        )
        self.assertEqual("r_elbow", semantic)
        self.assertGreaterEqual(confidence, 0.9)
        self.assertIn("Right_Elbow", evidence)

    def test_unknown_joint_remains_unmapped(self):
        self.assertEqual(("", 0.0, ""), infer_hanim_joint("deform_helper_17"))

    def test_label_only_mapping_ignores_the_joint_name(self):
        self.assertEqual(
            ("", 0.0, ""), hanim_joint_from_label("Root_M", maya_type=0)
        )
        self.assertEqual(
            "humanoid_root",
            hanim_joint_from_label(
                "joint1", maya_type=18, other_type="humanoid_root"
            )[0],
        )

    def test_advanced_skeleton_names_use_vendor_mapping(self):
        cases = {
            "Scapula_L": "l_acromioclavicular",
            "ThumbFinger3_L": "l_thumb_distal",
            "IndexFinger2_R": "r_index_proximal",
            "PinkyFinger4_R": "r_pinky_distal",
        }
        for native_name, expected in cases.items():
            with self.subTest(native_name=native_name):
                semantic, confidence, evidence = infer_hanim_joint(
                    native_name, rig_system="advanced_skeleton"
                )
                self.assertEqual(expected, semantic)
                self.assertGreaterEqual(confidence, 0.9)
                self.assertIn("advanced_skeleton", evidence)

    def test_mgear_names_use_vendor_mapping(self):
        cases = {
            "arm_L0_hand": "l_radiocarpal",
            "leg_R0_foot": "r_talocrural",
            "body_C0_pelvis": "sacroiliac",
        }
        for native_name, expected in cases.items():
            with self.subTest(native_name=native_name):
                semantic, confidence, evidence = infer_hanim_joint(
                    native_name, rig_system="mgear"
                )
                self.assertEqual(expected, semantic)
                self.assertGreaterEqual(confidence, 0.9)
                self.assertIn("mgear", evidence)

    def test_mixamo_names_keep_their_digits_and_sides(self):
        cases = {
            "mixamorig:Spine": "vl5",
            "mixamorig:Spine1": "vt10",
            "mixamorig:Spine2": "vt1",
            "mixamorig:LeftShoulder": "l_acromioclavicular",
            "mixamorig:RightShoulder": "r_acromioclavicular",
            "mixamorig:LeftToeBase": "l_metatarsophalangeal",
        }
        for native_name, expected in cases.items():
            with self.subTest(native_name=native_name):
                semantic, confidence, evidence = infer_hanim_joint(
                    native_name, rig_system="mixamo"
                )
                self.assertEqual(expected, semantic)
                self.assertIn("mixamo", evidence)


if __name__ == "__main__":
    unittest.main()
