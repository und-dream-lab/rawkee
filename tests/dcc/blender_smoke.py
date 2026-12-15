import os
import pathlib
import sys
import tempfile


REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

import bpy

from rawkee.io.RKLoadSceneFromFile import RKLoadSceneFromFile
from rawkee.io.RKx3d import Scene, X3D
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

    print("RawKee Blender smoke test passed.")


if __name__ == "__main__":
    main()
