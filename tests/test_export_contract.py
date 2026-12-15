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

from rawkee.io.RKExportContract import (
    CAPABILITY_MATRIX,
    ExportOptions,
    ExportPaths,
    summarize_scene,
)
from rawkee.io.RKx3d import (
    Appearance,
    Group,
    IndexedFaceSet,
    IndexedLineSet,
    GaussianSplats,
    Material,
    PointSet,
    Scene,
    Shape,
    Transform,
    X3D,
)


class ExportContractTests(unittest.TestCase):
    def test_options_normalize_maya_and_blender_inputs(self):
        common = {
            "project": "project",
            "images": "textures/",
            "normal_mode": 1,
            "force_triangles": True,
            "export_tangents": True,
            "maximum_influences": 4,
            "decimal_places": 8,
            "encoding": "x3dj",
        }
        maya = ExportOptions.from_mapping("maya", common)
        blender = ExportOptions.from_mapping("blender", common)
        self.assertEqual(maya.paths, blender.paths)
        self.assertEqual(maya.geometry, blender.geometry)
        self.assertEqual(maya.hanim, blender.hanim)
        self.assertNotEqual(maya.source, blender.source)

    def test_explicit_empty_media_paths_are_preserved(self):
        options = ExportOptions.from_mapping("blender", {
            "images": "",
            "audio": "",
            "inline": "",
            "materialx": "",
        })
        self.assertEqual("", options.paths.images)
        self.assertEqual("", options.paths.audio)
        self.assertEqual("", options.paths.inline)
        self.assertEqual("", options.paths.materialx)

        defaults = ExportOptions.from_mapping("blender", {
            "images": None,
            "audio": None,
            "inline": None,
            "materialx": None,
        }).paths
        self.assertEqual("images/", defaults.images)
        self.assertEqual("audio/", defaults.audio)
        self.assertEqual("inline/", defaults.inline)
        self.assertEqual("mtlx/", defaults.materialx)

    def test_capability_matrix_has_required_feature_categories(self):
        features = {capability.feature for capability in CAPABILITY_MATRIX}
        self.assertTrue({
            "indexed mesh geometry",
            "PBR materials",
            "HAnim",
            "Castle CGE skin",
            "glTF and GLB",
        }.issubset(features))

    def test_media_paths_use_one_output_relative_contract(self):
        output = os.path.join("project", "scenes", "sample.x3d")
        paths = ExportPaths(
            images="media/images/",
            audio="media/audio/",
            inline="inline/",
            materialx="shaders/",
        ).resolve_directories(output)
        expected_base = os.path.dirname(os.path.abspath(output))
        self.assertEqual(
            os.path.normpath(os.path.join(expected_base, "media", "images")),
            paths["images"],
        )
        self.assertEqual(
            os.path.normpath(os.path.join(expected_base, "media", "audio")),
            paths["audio"],
        )
        self.assertEqual(
            os.path.normpath(os.path.join(expected_base, "inline")),
            paths["inline"],
        )

    def test_scene_summary_is_structural_and_dcc_independent(self):
        document = X3D(Scene=Scene(children=[
            Transform(children=[
                Shape(
                    appearance=Appearance(material=Material()),
                    geometry=IndexedFaceSet(),
                )
            ])
        ]))
        contract = summarize_scene(document)
        signature = contract.shape_signature()
        self.assertEqual(1, signature["root_count"])
        self.assertTrue(signature["has_transform"])
        self.assertTrue(signature["has_geometry"])
        self.assertTrue(signature["has_appearance"])
        self.assertTrue(signature["has_material"])
        self.assertEqual(1, signature["node_counts"]["IndexedFaceSet"])

    def test_geometry_contract_uses_x3d_geometry_interfaces(self):
        for geometry in (IndexedLineSet(), PointSet(), IndexedFaceSet()):
            with self.subTest(geometry=type(geometry).__name__):
                document = X3D(Scene=Scene(children=[
                    Shape(geometry=geometry)
                ]))
                self.assertTrue(summarize_scene(document).has_geometry)
        document = X3D(Scene=Scene(children=[GaussianSplats()]))
        self.assertTrue(summarize_scene(document).has_geometry)


if __name__ == "__main__":
    unittest.main()
