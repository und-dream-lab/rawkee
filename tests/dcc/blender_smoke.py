import os
import pathlib
import site
import sys
import tempfile
import json


REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))
user_site = site.getusersitepackages()
if user_site not in sys.path:
    sys.path.insert(0, user_site)

import bpy

from rawkee.io.RKLoadSceneFromFile import RKLoadSceneFromFile
from rawkee.io.RKx3d import Scene, X3D
from rawkee.io.RKExportContract import summarize_scene
from rawkee4blender.blender.RKOrganizerBlender import RKOrganizerBlender


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cube = bpy.ops.mesh.primitive_cube_add()
    cube_object = bpy.context.active_object
    cube_object.name = "RawKeeSmokeCube"

    with tempfile.TemporaryDirectory(prefix="rawkee_blender_") as directory:
        output = os.path.join(directory, "smoke.x3d")
        organizer = RKOrganizerBlender()
        document = X3D(Scene=Scene())
        organizer.blender2x3d(document.Scene, bpy.context, output, "x3d")
        organizer.trv.x3d2disk(document, output, "x3d")

        loaded = RKLoadSceneFromFile().disk2x3d(output)
        if loaded is None or not loaded.Scene.children:
            raise AssertionError("Blender smoke export did not reload")
        contract = summarize_scene(loaded)
        if not (contract.has_transform and contract.has_geometry
                and contract.has_appearance and contract.has_material):
            raise AssertionError("Blender smoke export violated the shared scene contract")
        print("RAWKEE_CONTRACT=" + json.dumps(contract.shape_signature(), sort_keys=True))

    print("RawKee Blender smoke test passed.")


if __name__ == "__main__":
    main()
