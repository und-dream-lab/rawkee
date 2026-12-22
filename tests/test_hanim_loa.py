import os
import sys
import unittest


REPOSITORY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPOSITORY_ROOT, "rawkee", "rig"))

from RKHAnimLOA import LOA_JOINTS, articulation_level


class HAnimLevelOfArticulationTests(unittest.TestCase):
    def test_each_level_contains_the_levels_below_it(self):
        self.assertEqual(
            [1, 18, 72, 94, 146, 150],
            [len(LOA_JOINTS[level]) for level in range(6)],
        )
        for level in range(1, 6):
            self.assertLess(LOA_JOINTS[level - 1], LOA_JOINTS[level])

    def test_highest_fully_present_level_is_returned(self):
        self.assertEqual(-1, articulation_level(["sacroiliac"]))
        self.assertEqual(0, articulation_level(["humanoid_root"]))
        self.assertEqual(1, articulation_level(LOA_JOINTS[1]))
        self.assertEqual(5, articulation_level(LOA_JOINTS[5]))

    def test_extra_joints_are_allowed_but_missing_ones_are_not(self):
        level_two = set(LOA_JOINTS[2]) | {"my_prop_joint"}
        self.assertEqual(2, articulation_level(level_two))
        level_two.discard("l_carpal_interphalangeal_1")
        self.assertEqual(1, articulation_level(level_two))


if __name__ == "__main__":
    unittest.main()
