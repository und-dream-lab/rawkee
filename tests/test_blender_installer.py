import ast
import os
import sys
import unittest


REPOSITORY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTALLER_PATH = os.path.join(REPOSITORY_ROOT, "blender_rawkee_install.py")


def _load_installer_function(function_name):
    with open(INSTALLER_PATH, encoding="utf-8") as source_file:
        tree = ast.parse(source_file.read(), filename=INSTALLER_PATH)
    function = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == function_name
    )
    namespace = {"os": os, "sys": sys}
    exec(compile(ast.Module(body=[function], type_ignores=[]), INSTALLER_PATH, "exec"),
         namespace)
    return namespace[function_name]


class BlenderInstallerTests(unittest.TestCase):
    def test_dependency_target_moves_to_front_of_sys_path(self):
        prioritize_path = _load_installer_function("_prioritize_path")
        old_path = ["old-x3d-location", "user-site", "other-location", "USER-SITE"]
        original_path = sys.path
        try:
            sys.path = old_path
            prioritize_path("user-site")
            expected = ["user-site", "old-x3d-location", "other-location"]
            if os.path.normcase("USER-SITE") != os.path.normcase("user-site"):
                expected.append("USER-SITE")
            self.assertEqual(expected, sys.path)
            self.assertEqual(os.path.normcase("user-site"),
                             os.path.normcase(sys.path[0]))
        finally:
            sys.path = original_path

    def test_unrelated_install_does_not_evict_x3d(self):
        refresh_cache = _load_installer_function("_refresh_x3d_import_cache")
        modules = {"x3d": object(), "x3d.x3d": object()}
        self.assertFalse(refresh_cache(["numpy"], modules))
        self.assertIn("x3d", modules)
        self.assertIn("x3d.x3d", modules)

    def test_x3d_reinstall_evicts_only_without_loaded_rawkee(self):
        refresh_cache = _load_installer_function("_refresh_x3d_import_cache")
        modules = {"x3d": object(), "x3d.x3d": object(), "numpy": object()}
        self.assertTrue(refresh_cache(["x3d==4.0.65.8"], modules))
        self.assertEqual(["numpy"], list(modules))

        modules = {
            "x3d": object(),
            "x3d.x3d": object(),
            "rawkee.io.RKx3d": object(),
        }
        self.assertFalse(refresh_cache(["x3d==4.0.65.8"], modules))
        self.assertIn("x3d", modules)


if __name__ == "__main__":
    unittest.main()
