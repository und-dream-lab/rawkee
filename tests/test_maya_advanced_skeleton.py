import ast
import os
import tempfile
import unittest


REPOSITORY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EDITOR_PATH = os.path.join(
    REPOSITORY_ROOT, "rawkee4maya", "maya", "RKCharacterEditor.py"
)


def _load_functions(*names):
    with open(EDITOR_PATH, encoding="utf-8") as source_file:
        tree = ast.parse(source_file.read(), filename=EDITOR_PATH)
    namespace = {"os": os, "re": __import__("re")}
    functions = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in names
    ]
    exec(compile(ast.Module(body=functions, type_ignores=[]), EDITOR_PATH, "exec"),
         namespace)
    return tuple(namespace[name] for name in names)


def _load_finder():
    return _load_functions("_find_advanced_skeleton_script")[0]


class AdvancedSkeletonDetectionTests(unittest.TestCase):
    def test_finds_direct_install_without_opening_ui(self):
        finder = _load_finder()
        with tempfile.TemporaryDirectory() as directory:
            script = os.path.join(directory, "AdvancedSkeleton.mel")
            with open(script, "w", encoding="utf-8"):
                pass
            self.assertEqual(script, finder([directory]))

    def test_finds_versioned_nested_install_directory(self):
        finder = _load_finder()
        with tempfile.TemporaryDirectory() as directory:
            install = os.path.join(directory, "AdvancedSkeleton5")
            os.makedirs(install)
            script = os.path.join(install, "AdvancedSkeleton.mel")
            with open(script, "w", encoding="utf-8"):
                pass
            self.assertEqual(script, finder([directory]))

    def test_returns_none_when_not_installed(self):
        finder = _load_finder()
        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNone(finder([directory, "missing-path"]))

    def test_relative_shelf_source_is_tried_without_opening_ui(self):
        ensure, = _load_functions("_ensure_advanced_skeleton_loaded")
        calls = []
        loaded = {"value": False}

        class FakeMel:
            @staticmethod
            def eval(command):
                calls.append(command)
                if command == "exists asCreateGameEngineRootMotion":
                    return loaded["value"]
                if command == "getenv MAYA_SCRIPT_PATH":
                    return ""
                if command == 'source "AdvancedSkeletonFiles/../AdvancedSkeleton.mel"':
                    loaded["value"] = True
                    return True
                raise RuntimeError(command)

        ensure.__globals__["mel"] = FakeMel()
        ensure.__globals__["_find_advanced_skeleton_script"] = lambda paths: None
        ensure.__globals__["_find_advanced_skeleton_from_shelves"] = (
            lambda paths: None
        )
        self.assertTrue(ensure())
        self.assertIn(
            'source "AdvancedSkeletonFiles/../AdvancedSkeleton.mel"',
            calls,
        )

    def test_finds_absolute_source_command_in_maya_shelf(self):
        finder, = _load_functions("_find_advanced_skeleton_from_shelves")
        with tempfile.TemporaryDirectory() as prefs:
            shelves = os.path.join(prefs, "shelves")
            install = os.path.join(prefs, "AdvancedSkeleton")
            os.makedirs(shelves)
            os.makedirs(install)
            script = os.path.join(install, "AdvancedSkeleton.mel")
            with open(script, "w", encoding="utf-8"):
                pass
            with open(os.path.join(shelves, "shelf_CustomTools.mel"), "w",
                      encoding="utf-8") as shelf:
                shelf.write(
                    '-command "source \\"{}\\";AdvancedSkeleton;"'.format(
                        script.replace("\\", "/")
                    )
                )
            self.assertEqual(script, finder([shelves]))

    def test_shelf_path_need_not_have_advanced_skeleton_directory(self):
        finder, = _load_functions("_find_advanced_skeleton_from_shelves")
        with tempfile.TemporaryDirectory() as prefs:
            shelves = os.path.join(prefs, "shelves")
            install = os.path.join(prefs, "tools", "rigging_tools")
            os.makedirs(shelves)
            os.makedirs(install)
            script = os.path.join(install, "AdvancedSkeleton.mel")
            with open(script, "w", encoding="utf-8"):
                pass
            with open(os.path.join(shelves, "shelf_Custom.mel"), "w",
                      encoding="utf-8") as shelf:
                shelf.write(
                    '-command "source \\"{}\\";AdvancedSkeleton;"'.format(
                        script.replace("\\", "/")
                    )
                )
            self.assertEqual(script, finder([shelves]))

    def test_finds_shelf_from_prefs_scripts_sibling(self):
        finder, = _load_functions("_find_advanced_skeleton_from_shelves")
        with tempfile.TemporaryDirectory() as prefs:
            scripts = os.path.join(prefs, "scripts")
            shelves = os.path.join(prefs, "shelves")
            install = os.path.join(prefs, "AdvancedSkeleton")
            os.makedirs(scripts)
            os.makedirs(shelves)
            os.makedirs(install)
            script = os.path.join(install, "AdvancedSkeleton.mel")
            with open(script, "w", encoding="utf-8"):
                pass
            with open(os.path.join(shelves, "shelf_Custom.mel"), "w",
                      encoding="utf-8") as shelf:
                shelf.write(
                    '-command "source \\"{}\\";AdvancedSkeleton;"'.format(
                        script.replace("\\", "/")
                    )
                )
            self.assertEqual(script, finder([scripts]))

    def test_finds_biped_selector_beside_main_script(self):
        finder, = _load_functions(
            "_find_advanced_skeleton_selector",
        )
        with tempfile.TemporaryDirectory() as directory:
            install = os.path.join(directory, "AdvancedSkeleton")
            selector = os.path.join(
                install, "AdvancedSkeletonFiles", "Selector", "biped.mel"
            )
            os.makedirs(os.path.dirname(selector))
            script = os.path.join(install, "AdvancedSkeleton.mel")
            with open(script, "w", encoding="utf-8"):
                pass
            with open(selector, "w", encoding="utf-8"):
                pass
            finder.__globals__["_find_advanced_skeleton_script"] = (
                lambda paths: script
            )
            finder.__globals__["_find_advanced_skeleton_from_shelves"] = (
                lambda paths: None
            )
            self.assertEqual(selector, finder([directory]))


if __name__ == "__main__":
    unittest.main()
