import json
import inspect
import os
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET


REPOSITORY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for module_name, package_path in (
    ("rawkee", os.path.join(REPOSITORY_ROOT, "rawkee")),
    ("rawkee.io", os.path.join(REPOSITORY_ROOT, "rawkee", "io")),
):
    module = types.ModuleType(module_name)
    module.__path__ = [package_path]
    sys.modules[module_name] = module

from rawkee.io.RKLoadSceneFromFile import RKLoadSceneFromFile
from rawkee.io.RKSceneTraversal import RKSceneTraversal
from rawkee.io.RKx3d import (
    MFQuaternion,
    SFQuaternion,
    Scene,
    Script,
    X3D,
    field,
    isValidMFQuaternion,
    isValidSFQuaternion,
)
import x3d
from rawkee.io import RKx3d


class ScriptRoundTripTests(unittest.TestCase):
    source = 'var pattern=/\\d+/; var path="C:\\\\tmp"; var end="]]>";'

    def round_trip(self, script, extension):
        scene = X3D(Scene=Scene(children=[script]))
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "script." + extension)
            RKSceneTraversal().x3d2disk(scene, path, extension)
            with open(path, encoding="utf-8") as exported:
                text = exported.read()
            if extension == "x3d":
                ET.parse(path)
            elif extension == "x3dj":
                json.loads(text)
            loaded = RKLoadSceneFromFile().disk2x3d(path)
            self.assertIsNotNone(loaded)
            return loaded.Scene.children[0], text

    def test_source_and_external_url_round_trip_in_all_encodings(self):
        for extension in ("x3dv", "x3d", "x3dj"):
            with self.subTest(extension=extension):
                script = Script(url=["fallback.js"], sourceCode=self.source)
                loaded, text = self.round_trip(script, extension)
                self.assertEqual(self.source, loaded.sourceCode)
                self.assertTrue(loaded.url[0].replace("\\", "/").endswith("/fallback.js")
                                or loaded.url[0] == "fallback.js")
                if extension == "x3dv":
                    self.assertIn("ecmascript:", text)
                    self.assertEqual(1, text.count("url ["))

    def test_typed_udf_defaults_round_trip_in_all_encodings(self):
        values = {
            "SFBool": True,
            "MFBool": [True, False],
            "SFString": r"a \b & <value>",
            "MFString": ["one", "two"],
            "MFFloat": [1.0, 2.0],
            "MFVec3f": [(1.0, 2.0, 3.0), (4.0, 5.0, 6.0)],
            "SFQuaternion": (0.0, 0.0, 0.0, 1.0),
            "MFQuaternion": [(0.0, 0.0, 0.0, 1.0)],
        }
        declarations = [
            field(type=field_type, name=field_type, accessType="initializeOnly", value=value)
            for field_type, value in values.items()
        ]
        declarations.extend([
            field(type="SFNode", name="emptySFNode", accessType="initializeOnly"),
            field(type="MFNode", name="emptyMFNode", accessType="initializeOnly"),
        ])

        for extension in ("x3dv", "x3d", "x3dj"):
            with self.subTest(extension=extension):
                loaded, text = self.round_trip(Script(field=declarations), extension)
                self.assertEqual(values, {item.name: item.value for item in loaded.field[:-2]})
                self.assertEqual([], loaded.field[-2].children)
                self.assertEqual([], loaded.field[-1].children)
                if extension == "x3dv":
                    self.assertIn("initializeOnly SFNode emptySFNode NULL", text)
                    self.assertIn("initializeOnly MFNode emptyMFNode [\n\t]", text)

    def test_classic_event_fields_have_no_initializers(self):
        declarations = [
            field(type="SFNode", name="nodeInput", accessType="inputOnly"),
            field(type="SFNode", name="nodeOutput", accessType="outputOnly"),
            field(type="MFNode", name="nodesInput", accessType="inputOnly"),
            field(type="MFNode", name="nodesOutput", accessType="outputOnly"),
            field(type="SFFloat", name="valueInput", accessType="inputOnly", value=3.0),
            field(type="SFFloat", name="valueOutput", accessType="outputOnly", value=4.0),
        ]

        loaded, text = self.round_trip(Script(field=declarations), "x3dv")

        self.assertIn("inputOnly SFNode nodeInput\n", text)
        self.assertIn("outputOnly SFNode nodeOutput\n", text)
        self.assertIn("inputOnly MFNode nodesInput\n", text)
        self.assertIn("outputOnly MFNode nodesOutput\n", text)
        self.assertIn("inputOnly SFFloat valueInput\n", text)
        self.assertIn("outputOnly SFFloat valueOutput\n", text)
        self.assertNotIn("nodeInput NULL", text)
        self.assertNotIn("nodeOutput NULL", text)
        self.assertNotIn("nodesInput [", text)
        self.assertNotIn("nodesOutput [", text)
        self.assertEqual(6, len(loaded.field))

    def test_classic_quoted_fields_preserve_backslashes(self):
        script = Script(
            url=[r"C:\textures\file.png"],
            field=[field(type="SFString", name="path", accessType="initializeOnly", value=r"C:\tmp\name")],
        )
        loaded, text = self.round_trip(script, "x3dv")
        self.assertEqual(r"C:\textures\file.png", loaded.url[0])
        self.assertEqual(r"C:\tmp\name", loaded.field[0].value)
        self.assertIn(r'C:\\textures\\file.png', text)

    def test_quaternion_types_reject_malformed_values(self):
        self.assertTrue(isValidSFQuaternion((0, 0, 0, 1)))
        self.assertFalse(isValidSFQuaternion((0, 0, 1)))
        self.assertFalse(isValidSFQuaternion("bad"))
        self.assertFalse(isValidMFQuaternion("bad"))
        self.assertFalse(isValidMFQuaternion([(0, 0, 1)]))
        self.assertTrue(isValidMFQuaternion([]))
        self.assertEqual(
            [(0.0, 0.0, 0.0, 1.0)],
            MFQuaternion([(0.0, 0.0, 0.0, 1.0)]).value,
        )
        with self.assertRaises(Exception):
            RKx3d.GaussianSplats(orientations=[(0, 0, 1)])

    def test_standard_nodes_come_from_pypi_x3d(self):
        self.assertEqual("4.0.65.8", RKx3d.X3D_PACKAGE_VERSION)
        self.assertIs(x3d.Script, RKx3d.Script)
        for name in ("FontLibrary", "HAnimPose", "InlineGeometry", "RenderedTexture"):
            node, _ = RKx3d.instantiateNodeFromString(name)
            self.assertIsInstance(node, getattr(x3d, name))
        for name in dir(x3d):
            node_type = getattr(x3d, name)
            if (not name.startswith("_") and inspect.isclass(node_type)
                    and hasattr(node_type, "FIELD_DECLARATIONS")):
                with self.subTest(node=name):
                    node, _ = RKx3d.instantiateNodeFromString(name)
                    self.assertIsInstance(node, node_type)

    def test_extension_nodes_inherit_upstream_classes(self):
        self.assertTrue(issubclass(RKx3d.CGEIndexedFaceSet, x3d.IndexedFaceSet))
        self.assertTrue(issubclass(RKx3d.CGEIndexedTriangleSet, x3d.IndexedTriangleSet))
        self.assertTrue(issubclass(RKx3d.PhysicalMaterialExt, x3d.PhysicalMaterial))
        self.assertTrue(issubclass(RKx3d.CGESkin, RKx3d._X3DChildNode))
        for name in (
            "CGEIndexedFaceSet", "CGEIndexedTriangleSet", "CGESkin",
            "PhysicalMaterialExt", "PhysicalMaterial_X3DOM",
            "AnisotropyMaterialExtension", "ClearcoatMaterialExtension",
            "DiffuseTransmissionMaterialExtension", "DispersionMaterialExtension",
            "EmissiveStrengthMaterialExtension", "IORMaterialExtension",
            "IridescenceMaterialExtension", "SheenMaterialExtension",
            "SpecularMaterialExtension", "TransmissionMaterialExtension",
            "VolumeMaterialExtension", "VolumeScatterMaterialExtension",
        ):
            with self.subTest(extension=name):
                node, _ = RKx3d.instantiateNodeFromString(name)
                self.assertIsInstance(node, getattr(RKx3d, name))


if __name__ == "__main__":
    unittest.main()
