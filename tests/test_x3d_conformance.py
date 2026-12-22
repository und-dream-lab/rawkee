import ast
import inspect
import io
import os
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout


REPOSITORY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for module_name, package_path in (
    ("rawkee", os.path.join(REPOSITORY_ROOT, "rawkee")),
    ("rawkee.io", os.path.join(REPOSITORY_ROOT, "rawkee", "io")),
):
    module = types.ModuleType(module_name)
    module.__path__ = [package_path]
    sys.modules[module_name] = module

import x3d
from x3d.x3d import _X3DNode
from rawkee.io import RKx3d
from rawkee.io.RKLoadSceneFromFile import RKLoadSceneFromFile
from rawkee.io.RKSceneTraversal import RKSceneTraversal


EDITOR_PATH = os.path.join(
    REPOSITORY_ROOT, "rawkee", "editor", "RKSceneEditor.py"
)


def _load_editor_traversal_harness():
    with open(EDITOR_PATH, encoding="utf-8") as source_file:
        source = source_file.read()
    tree = ast.parse(source, filename=EDITOR_PATH)
    editor_class = next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "RKSceneEditor"
    )
    selected = []
    for node in editor_class.body:
        if isinstance(node, ast.FunctionDef) and node.name in (
            "_collect_sai_cmds", "_scalar_to_json", "_file_load_js",
            "_ensure_editor_defs", "_collect_existing_defs",
        ):
            selected.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name)
            and target.id in ("_SKIP_FIELDS", "_MAX_SAI_PAYLOAD")
            for target in node.targets
        ):
            selected.append(node)
    harness_class = ast.ClassDef(
        name="EditorTraversalHarness",
        bases=[],
        keywords=[],
        body=selected,
        decorator_list=[],
    )
    namespace = {"json": __import__("json")}
    module = ast.fix_missing_locations(
        ast.Module(body=[harness_class], type_ignores=[])
    )
    exec(compile(module,
                 EDITOR_PATH, "exec"), namespace)
    return namespace["EditorTraversalHarness"]


class X3DConformanceTests(unittest.TestCase):
    extensions = (
        "CGEIndexedFaceSet",
        "CGEIndexedTriangleSet",
        "CGESkin",
        "PhysicalMaterialExt",
        "PhysicalMaterial_X3DOM",
        "AnisotropyMaterialExtension",
        "ClearcoatMaterialExtension",
        "DiffuseTransmissionMaterialExtension",
        "DispersionMaterialExtension",
        "EmissiveStrengthMaterialExtension",
        "IORMaterialExtension",
        "IridescenceMaterialExtension",
        "SheenMaterialExtension",
        "SpecularMaterialExtension",
        "TransmissionMaterialExtension",
        "VolumeMaterialExtension",
        "VolumeScatterMaterialExtension",
    )

    extension_factories = {
        "CGEIndexedFaceSet": lambda: RKx3d.CGEIndexedFaceSet(
            skinJoints0=[1], skinWeights0=[(0.5, 0.5, 0.0, 0.0)]
        ),
        "CGEIndexedTriangleSet": lambda: RKx3d.CGEIndexedTriangleSet(
            skinJoints1=[2], skinWeights1=[(0.25, 0.75, 0.0, 0.0)]
        ),
        "PhysicalMaterialExt": lambda: RKx3d.PhysicalMaterialExt(
            extensions=[RKx3d.ClearcoatMaterialExtension(clearcoat=0.25)]
        ),
        "PhysicalMaterial_X3DOM": lambda: RKx3d.PhysicalMaterial_X3DOM(
            alphaMode="BLEND", unlit=True
        ),
    }

    extension_assertions = {
        "CGEIndexedFaceSet": ("skinJoints0", [1]),
        "CGEIndexedTriangleSet": ("skinJoints1", [2]),
        "PhysicalMaterial_X3DOM": ("alphaMode", "BLEND"),
    }

    @staticmethod
    def _round_trip(node, extension, directory):
        path = os.path.join(directory, type(node).__name__ + "." + extension)
        document = RKx3d.X3D(Scene=RKx3d.Scene(children=[node]))
        RKSceneTraversal().x3d2disk(document, path, extension)
        with redirect_stdout(io.StringIO()):
            loaded = RKLoadSceneFromFile().disk2x3d(path)
        if loaded is None or not loaded.Scene.children:
            raise AssertionError("failed to reload {}".format(path))
        return loaded.Scene.children[0]

    def test_every_upstream_scene_node_round_trips(self):
        scene_node_types = []
        for name in dir(x3d):
            node_type = getattr(x3d, name)
            if (not name.startswith("_") and inspect.isclass(node_type)
                    and issubclass(node_type, _X3DNode)):
                scene_node_types.append(name)

        self.assertGreater(len(scene_node_types), 250)
        with tempfile.TemporaryDirectory() as directory:
            for name in scene_node_types:
                node, _ = RKx3d.instantiateNodeFromString(name)
                for extension in ("x3d", "x3dj", "x3dv"):
                    with self.subTest(node=name, encoding=extension):
                        loaded = self._round_trip(node, extension, directory)
                        self.assertIsInstance(loaded, getattr(x3d, name))

    def test_every_rawkee_extension_round_trips(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in self.extensions:
                factory = self.extension_factories.get(name)
                if factory:
                    node = factory()
                else:
                    node, _ = RKx3d.instantiateNodeFromString(name)
                for extension in ("x3d", "x3dj", "x3dv"):
                    with self.subTest(extension_name=name, encoding=extension):
                        loaded = self._round_trip(node, extension, directory)
                        self.assertIsInstance(loaded, getattr(RKx3d, name))
                        assertion = self.extension_assertions.get(name)
                        if assertion:
                            field_name, expected = assertion
                            self.assertEqual(expected, getattr(loaded, field_name))
                        elif name == "PhysicalMaterialExt":
                            self.assertEqual(1, len(loaded.extensions))
                            self.assertIsInstance(
                                loaded.extensions[0],
                                RKx3d.ClearcoatMaterialExtension,
                            )

    def test_standard_physical_material_is_not_misclassified_by_alias_fields(self):
        material = RKx3d.PhysicalMaterial(
            id_="mat",
            class_="material-class",
            style_="pbr",
            metallic=0.25,
        )
        with tempfile.TemporaryDirectory() as directory:
            for extension in ("x3d", "x3dj"):
                with self.subTest(encoding=extension):
                    loaded = self._round_trip(material, extension, directory)
                    self.assertIsInstance(loaded, x3d.PhysicalMaterial)
                    self.assertNotIsInstance(loaded, RKx3d.PhysicalMaterial_X3DOM)
                    self.assertNotIsInstance(loaded, RKx3d.PhysicalMaterialExt)
                    self.assertEqual(0.25, loaded.metallic)
                    self.assertEqual("mat", loaded.id_)
                    self.assertEqual("material-class", loaded.class_)
                    self.assertEqual("pbr", loaded.style_)

    def test_classic_unknown_field_does_not_replace_parsed_node(self):
        source = """#X3D 4.1 utf8
PROFILE Core

Shape {
    appearance Appearance {
        material PhysicalMaterial {
            metallic 0.25
            vendorFlag TRUE
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "unknown-field.x3dv")
            with open(path, "w", encoding="utf-8") as source_file:
                source_file.write(source)
            with redirect_stdout(io.StringIO()):
                loaded = RKLoadSceneFromFile().disk2x3d(path)
            material = loaded.Scene.children[0].appearance.material
            self.assertIsInstance(material, x3d.PhysicalMaterial)
            self.assertNotIsInstance(material, RKx3d.PhysicalMaterial_X3DOM)
            self.assertEqual(0.25, material.metallic)

    def test_editor_sai_traversal_ignores_upstream_parent_backrefs(self):
        texture = x3d.ImageCubeMapTexture()
        environment = x3d.EnvironmentLight(diffuseTexture=texture)
        self.assertIs(environment, texture._parentNode)

        EditorTraversalHarness = _load_editor_traversal_harness()
        editor = EditorTraversalHarness()
        editor._auto_def_counter = 0
        editor._node_def_map = {}
        commands = []
        editor._collect_sai_cmds(
            [environment], None, "children", commands, []
        )
        self.assertEqual(2, len(commands))
        self.assertFalse(
            any("_parentNode" in command for command in commands)
        )
        self.assertLess(
            EditorTraversalHarness._MAX_SAI_PAYLOAD, 1000000
        )

        load_js = EditorTraversalHarness._file_load_js("test.x3d?t=1")
        self.assertLess(load_js.index("RK.resetReady()"), load_js.index("loadURL"))
        self.assertLess(load_js.index("loadURL"), load_js.index("RK.invalidate()"))
        self.assertLess(
            load_js.index("RK.invalidate()"),
            load_js.index("RK._onSceneReady()"),
        )

    def test_profile_collection_ignores_upstream_parent_backrefs(self):
        texture = x3d.ImageCubeMapTexture()
        environment = x3d.EnvironmentLight(diffuseTexture=texture)
        document = RKx3d.X3D(Scene=RKx3d.Scene(children=[environment]))
        traversal = RKSceneTraversal()
        traversal.collectProfileFromScene(document)
        self.assertIn("Lighting", traversal.profDict)

    def test_fallback_sync_preserves_synthetic_defs(self):
        group = RKx3d.Group(children=[
            RKx3d.Shape(geometry=RKx3d.Box())
        ])
        EditorTraversalHarness = _load_editor_traversal_harness()
        editor = EditorTraversalHarness()
        editor._auto_def_counter = 0
        editor._node_def_map = {}
        editor._ensure_editor_defs([group])

        self.assertTrue(group.DEF.startswith("__rk_"))
        self.assertTrue(group.children[0].DEF.startswith("__rk_"))
        self.assertEqual(
            group.DEF, editor._node_def_map[id(group)]
        )
        self.assertEqual(
            group.children[0].DEF,
            editor._node_def_map[id(group.children[0])],
        )


if __name__ == "__main__":
    unittest.main()
