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

from rawkee.io.RKSceneTraversal import RKSceneTraversal, fromDEF, toDEF


class NamespaceDefTests(unittest.TestCase):
    def test_namespace_becomes_marker_and_round_trips(self):
        self.assertEqual("model_NAMESPACE_Hip", toDEF("model:Hip"))
        self.assertEqual("a_NAMESPACE_b_NAMESPACE_Hip", toDEF("a:b:Hip"))
        self.assertEqual("Hip", toDEF("Hip"))
        self.assertEqual("model:Hip", fromDEF("model_NAMESPACE_Hip"))
        self.assertEqual(toDEF("model:Hip"), toDEF(toDEF("model:Hip")))

    def test_nodes_are_found_by_either_form_of_the_name(self):
        traversal = RKSceneTraversal()
        scene = traversal.getSceneObject()
        first = traversal.processBasicNodeAddition(
            scene, "children", "Group", "model:Hip"
        )
        self.assertEqual("model_NAMESPACE_Hip", first.DEF)
        self.assertIs(first, traversal.findExisting("model:Hip"))
        self.assertIs(first, traversal.findExisting("model_NAMESPACE_Hip"))
        second = traversal.processBasicNodeAddition(
            scene, "children", "Group", "model:Hip"
        )
        self.assertIsNone(second)
        use_node = scene.children[-1]
        self.assertFalse(use_node.DEF)
        self.assertEqual("model_NAMESPACE_Hip", use_node.USE)


if __name__ == "__main__":
    unittest.main()
