import json
import os
import pathlib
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
    blendshape = cmds.blendShape(target, mesh, name="FaceBS")[0]
    attribute = cmds.listAttr(blendshape + ".weight[0]", shortNames=True)[0]
    cmds.aliasAttr("smile", blendshape + "." + attribute)
    cmds.select(root, child, mesh, replace=True)
    cmds.skinCluster(root, child, mesh, toSelectedBones=True)

    character = RKGenericMayaRigAdapter().describe(root)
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
        cmds.file(new=True, force=True)
        imported = RKGLTFImporter().import_file(output)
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
    print("RawKee Maya glTF character smoke test passed.")
    maya.standalone.uninitialize()


if __name__ == "__main__":
    main()
