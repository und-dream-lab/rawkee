import base64
import json
import os
import pathlib
import struct
import sys
import tempfile
import types


ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
for name, path in (
    ("rawkee4maya", ROOT / "rawkee4maya"),
    ("rawkee4maya.maya", ROOT / "rawkee4maya" / "maya"),
):
    module = types.ModuleType(name)
    module.__path__ = [str(path)]
    sys.modules[name] = module

import maya.standalone

maya.standalone.initialize(name="rawkee_gltf_character")

import maya.cmds as cmds

from rawkee4maya.maya.RKGenericRigAdapter import RKGenericMayaRigAdapter
from rawkee4maya.maya.RKGLTFExporter import RKGLTFExporter
from rawkee4maya.maya.RKGLTFImporter import RKGLTFImporter


def main():
    cmds.file(new=True, force=True)
    root = cmds.joint(name="Root_M", position=(0, 0, 0))
    child = cmds.joint(name="Spine1_M", position=(0, 2, 0))
    mesh = cmds.polyCube(name="Head", width=1, height=2, depth=1)[0]
    target = cmds.polyCube(name="Smile", width=1, height=2, depth=1)[0]
    cmds.move(0.2, 0, 0, target + ".vtx[0]", relative=True)
    frown = cmds.polyCube(name="Frown", width=1, height=2, depth=1)[0]
    cmds.move(0, -0.2, 0, frown + ".vtx[1]", relative=True)
    blendshape = cmds.blendShape(target, frown, mesh, name="FaceBS")[0]
    attribute = cmds.listAttr(blendshape + ".weight[0]", shortNames=True)[0]
    cmds.aliasAttr("smile", blendshape + "." + attribute)
    attribute = cmds.listAttr(blendshape + ".weight[1]", shortNames=True)[0]
    cmds.aliasAttr("frown", blendshape + "." + attribute)
    cmds.select(root, child, mesh, replace=True)
    cmds.skinCluster(root, child, mesh, toSelectedBones=True)

    character = RKGenericMayaRigAdapter().describe(root)
    # Every blendShape target, not only the first, carries its geometry.
    if len(character.facial.morphs) != 2 or not all(
        morph.coord_index for morph in character.facial.morphs
    ):
        raise AssertionError("blendShape targets lost their geometry")
    with tempfile.TemporaryDirectory(prefix="rawkee_gltf_") as directory:
        output = os.path.join(directory, "character.gltf")
        document = RKGLTFExporter().export(character, output)
        with open(output, encoding="utf-8") as stream:
            serialized = json.load(stream)
        primitive = serialized["meshes"][0]["primitives"][0]
        required = {"POSITION", "JOINTS_0", "WEIGHTS_0"}
        if not required.issubset(primitive["attributes"]):
            raise AssertionError("glTF skin attributes are incomplete")
        if "indices" not in primitive:
            raise AssertionError("glTF geometry indices are missing")
        if "inverseBindMatrices" not in serialized["skins"][0]:
            raise AssertionError("glTF inverse bind matrices are missing")
        if "targets" not in primitive:
            raise AssertionError("glTF morph targets are missing")
        if document != serialized:
            raise AssertionError("glTF document did not round trip")

        def accessor_values(index):
            accessor = serialized["accessors"][index]
            view = serialized["bufferViews"][accessor["bufferView"]]
            payload = base64.b64decode(
                serialized["buffers"][view["buffer"]]["uri"].split(",", 1)[1]
            )
            components = {"SCALAR": 1, "VEC3": 3, "VEC4": 4, "MAT4": 16}[
                accessor["type"]
            ]
            fmt = {5123: "H", 5125: "I", 5126: "f"}[accessor["componentType"]]
            return struct.unpack_from(
                "<{}{}".format(accessor["count"] * components, fmt),
                payload, view.get("byteOffset", 0),
            )

        # The child joint sits at y = 2: its node carries that translation,
        # and its inverse bind matrix carries the opposite one, both in
        # glTF's column-major slots 12 to 14.
        skin = serialized["skins"][0]
        child_node = serialized["nodes"][skin["joints"][1]]
        if child_node.get("matrix", [0] * 16)[12:15] != [0.0, 2.0, 0.0]:
            raise AssertionError("glTF joint node has no local transform")
        inverse = accessor_values(skin["inverseBindMatrices"])
        if [round(v, 6) for v in inverse[16 + 12:16 + 15]] != [0.0, -2.0, 0.0]:
            raise AssertionError("glTF inverse bind matrix is transposed")
        position = serialized["accessors"][primitive["attributes"]["POSITION"]]
        morph = serialized["accessors"][primitive["targets"][0]["POSITION"]]
        for accessor in (position, morph):
            if "min" not in accessor or "max" not in accessor:
                raise AssertionError("glTF POSITION accessor has no bounds")
        cmds.file(new=True, force=True)
        imported = RKGLTFImporter().import_file(output)
        imported_child = imported["nodes"][skin["joints"][1]]
        if abs(cmds.xform(imported_child, q=True, ws=True, t=True)[1] - 2.0) > 1e-4:
            raise AssertionError("glTF bind matrix did not import in place")
        if len(imported["roots"]) != 1:
            raise AssertionError("glTF skeleton root did not import")
        if len(imported["skins"]) != 1:
            raise AssertionError("glTF skin did not import")
        roundtrip = RKGenericMayaRigAdapter().describe(
            imported["roots"][0]
        )
        if not roundtrip.skins:
            raise AssertionError("imported skin was not rediscoverable")
        if not roundtrip.facial.morphs:
            raise AssertionError("imported morph target was not rediscoverable")
        glb_output = os.path.join(directory, "character.glb")
        cmds.file(new=True, force=True)
        root = cmds.joint(name="GLBRoot")
        mesh = cmds.polyCube(name="GLBMesh")[0]
        cmds.select(root, mesh, replace=True)
        cmds.skinCluster(root, mesh, toSelectedBones=True)
        glb_character = RKGenericMayaRigAdapter().describe(root)
        RKGLTFExporter().export(glb_character, glb_output)
        cmds.file(new=True, force=True)
        glb_import = RKGLTFImporter().import_file(glb_output)
        if not glb_import["skins"]:
            raise AssertionError("GLB skin did not import")

        # Namespaced influences must keep their weights.
        cmds.file(new=True, force=True)
        cmds.namespace(add="char")
        cmds.namespace(set="char")
        ns_root = cmds.joint(name="Hip", position=(0, 0, 0))
        ns_mesh = cmds.polyCube(name="Body")[0]
        cmds.namespace(set=":")
        cmds.select(ns_root, ns_mesh, replace=True)
        cmds.skinCluster(ns_root, ns_mesh, toSelectedBones=True)
        ns_output = os.path.join(directory, "namespaced.gltf")
        ns_document = RKGLTFExporter().export(
            RKGenericMayaRigAdapter().describe(ns_root), ns_output
        )
        weights_index = ns_document["meshes"][0]["primitives"][0][
            "attributes"
        ]["WEIGHTS_0"]
        weights_view = ns_document["bufferViews"][
            ns_document["accessors"][weights_index]["bufferView"]
        ]
        weights = struct.unpack_from(
            "<4f",
            base64.b64decode(
                ns_document["buffers"][weights_view["buffer"]]["uri"]
                .split(",", 1)[1]
            ),
            weights_view.get("byteOffset", 0),
        )
        if abs(sum(weights) - 1.0) > 1e-5:
            raise AssertionError("namespaced influences lost their weights")
    print("RawKee Maya glTF character smoke test passed.")
    maya.standalone.uninitialize()


if __name__ == "__main__":
    main()
