import os
import pathlib
import sys
import tempfile
import types
import json


REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

for module_name, package_path in (
    ("rawkee4maya", REPOSITORY_ROOT / "rawkee4maya"),
    ("rawkee4maya.maya", REPOSITORY_ROOT / "rawkee4maya" / "maya"),
):
    module = types.ModuleType(module_name)
    module.__path__ = [str(package_path)]
    sys.modules[module_name] = module

import maya.standalone

maya.standalone.initialize(name="rawkee_smoke")

import maya.cmds as cmds

from rawkee.io.RKLoadSceneFromFile import RKLoadSceneFromFile
from rawkee.io.RKx3d import Scene, X3D
from rawkee.io.RKExportContract import summarize_scene
from rawkee4maya.maya.RKOrganizer import RKOrganizer


STRING_OPTIONS = {
    "rkCastlePrjDir": "",
    "rkSunrizePrjDir": "",
    "rkPrjDir": "",
    "rkImagePath": "images/",
    "rkAudioPath": "audio/",
    "rkMatXPath": "mtlx/",
}

INT_OPTIONS = {
    "rkUseHAnimSites": 0,
    "rkSkinInfluence": 0,
    "rkAdjTexSize": 0,
    "rkDefTexWidth": 256,
    "rkDefTexHeight": 256,
    "rkExportMtlxInfo": 0,
    "rkMtlx2Uri": 0,
    "rkHDRtoPNG": 0,
    "rkConsolidate": 0,
    "rkProcTexType": 0,
    "rkFileTexType": 0,
    "rkMovieTexType": 0,
    "rkAudioClipType": 0,
    "rkProcTexFormat": 0,
    "rkFileTexFormat": 0,
    "rkNormalOpts": 0,
    "rkColorOpts": 0,
    "rkIsTriangles": 1,
    "rkFDecimalLimit": 6,
    "rkExportTangents": 0,
    "rkExportMode": 0,
}

FLOAT_OPTIONS = {
    "rkCreaseAngle": 0.0,
}


def _configure_options(project_directory):
    STRING_OPTIONS["rkPrjDir"] = project_directory
    for name, value in STRING_OPTIONS.items():
        cmds.optionVar(stringValue=(name, value))
    for name, value in INT_OPTIONS.items():
        cmds.optionVar(intValue=(name, value))
    for name, value in FLOAT_OPTIONS.items():
        cmds.optionVar(floatValue=(name, value))


def main():
    cmds.file(new=True, force=True)
    cube = cmds.polyCube(name="RawKeeSmokeCube")[0]
    cmds.select(cube, replace=True)

    with tempfile.TemporaryDirectory(prefix="rawkee_maya_") as directory:
        _configure_options(directory)
        organizer = RKOrganizer()
        parent_paths, dag_nodes = organizer.getSelectedDagNodes()
        document = X3D(Scene=Scene())
        output = os.path.join(directory, "smoke.x3d")

        organizer.maya2x3d(
            document.Scene,
            Scene(),
            parent_paths,
            dag_nodes,
            "test",
            output,
            "x3d",
        )
        organizer.trv.x3d2disk(document, output, "x3d")

        loaded = RKLoadSceneFromFile().disk2x3d(output)
        if loaded is None or not loaded.Scene.children:
            raise AssertionError("Maya smoke export did not reload")
        contract = summarize_scene(loaded)
        if not (contract.has_transform and contract.has_geometry
                and contract.has_appearance and contract.has_material):
            raise AssertionError("Maya smoke export violated the shared scene contract")
        print("RAWKEE_CONTRACT=" + json.dumps(contract.shape_signature(), sort_keys=True))

    print("RawKee Maya smoke test passed.")
    maya.standalone.uninitialize()


if __name__ == "__main__":
    main()
