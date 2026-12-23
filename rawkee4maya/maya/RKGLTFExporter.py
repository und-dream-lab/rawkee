"""Maya geometry completion and glTF 2.0 serialization."""

import base64
import json
import struct

import maya.api.OpenMaya as aom
import maya.api.OpenMayaAnim as aoma
import maya.cmds as cmds

from rawkee.io.RKGLTFProjection import project_gltf


class RKGLTFExporter:
    def export(self, character, output_path):
        projection = project_gltf(character)
        document = projection.document
        self._set_joint_transforms(character, projection)
        for skin_index, skin in enumerate(character.skins):
            mesh = aom.MFnMesh(self._dag_path(skin.mesh))
            mesh_projection_index = self._mesh_index(
                document, skin.mesh
            )
            primitive = document["meshes"][mesh_projection_index][
                "primitives"
            ][0]
            primitive["attributes"]["POSITION"] = self._add_accessor(
                document,
                self._points(mesh),
                5126,
                "VEC3",
                target=34962,
                bounds=True,
            )
            primitive["indices"] = self._add_accessor(
                document,
                self._triangle_indices(mesh),
                5125,
                "SCALAR",
                target=34963,
            )
            joints, weights = self._skin_attributes(
                mesh, skin, character
            )
            primitive["attributes"]["JOINTS_0"] = self._add_accessor(
                document, joints, 5123, "VEC4", target=34962
            )
            primitive["attributes"]["WEIGHTS_0"] = self._add_accessor(
                document, weights, 5126, "VEC4", target=34962
            )
            document["skins"][skin_index]["inverseBindMatrices"] = (
                self._add_accessor(
                    document,
                    self._inverse_bind_matrices(character, skin),
                    5126,
                    "MAT4",
                )
            )
        if output_path.lower().endswith(".glb"):
            self.export_glb(document, output_path)
        else:
            with open(output_path, "w", encoding="utf-8") as stream:
                json.dump(document, stream, indent=2, sort_keys=True)
        return document

    @classmethod
    def export_glb(cls, document, output_path):
        document = json.loads(json.dumps(document))
        binary = bytearray()
        buffer_map = {}
        for old_index, buffer in enumerate(document.get("buffers", ())):
            uri = buffer.get("uri", "")
            if not uri.startswith("data:"):
                raise ValueError(
                    "GLB packaging requires embedded glTF buffers."
                )
            payload = base64.b64decode(uri.split(",", 1)[1])
            while len(binary) % 4:
                binary.append(0)
            buffer_map[old_index] = len(binary)
            binary.extend(payload)
        for view in document.get("bufferViews", ()):
            view["byteOffset"] = (
                view.get("byteOffset", 0)
                + buffer_map[view["buffer"]]
            )
            view["buffer"] = 0
        document["buffers"] = [{"byteLength": len(binary)}]
        while len(binary) % 4:
            binary.append(0)
        document["buffers"][0]["byteLength"] = len(binary)
        json_payload = json.dumps(
            document, separators=(",", ":"), sort_keys=True
        ).encode("utf-8")
        json_payload += b" " * ((-len(json_payload)) % 4)
        binary += b"\0" * ((-len(binary)) % 4)
        total_length = 12 + 8 + len(json_payload) + 8 + len(binary)
        with open(output_path, "wb") as stream:
            stream.write(struct.pack("<4sII", b"glTF", 2, total_length))
            stream.write(struct.pack("<I4s", len(json_payload), b"JSON"))
            stream.write(json_payload)
            stream.write(struct.pack("<I4s", len(binary), b"BIN\0"))
            stream.write(binary)
        return document

    @staticmethod
    def _dag_path(node):
        selection = aom.MSelectionList()
        selection.add(node)
        return selection.getDagPath(0)

    @staticmethod
    def _points(mesh):
        return [
            (float(point.x), float(point.y), float(point.z))
            for point in mesh.getPoints(aom.MSpace.kObject)
        ]

    @staticmethod
    def _triangle_indices(mesh):
        return list(mesh.getTriangles()[1])

    def _skin_attributes(self, mesh, skin, character):
        history = cmds.listHistory(mesh.name()) or []
        clusters = cmds.ls(history, type="skinCluster") or []
        matching = [
            cluster for cluster in clusters
            if cluster == skin.skin_cluster
            or cluster.rsplit("|", 1)[-1]
            == skin.skin_cluster.rsplit("|", 1)[-1]
        ]
        if not matching:
            raise ValueError(
                "Skin cluster '{}' was not found on mesh '{}'.".format(
                    skin.skin_cluster, mesh.name()
                )
            )
        selection = aom.MSelectionList()
        selection.add(matching[0])
        cluster = aoma.MFnSkinCluster(selection.getDependNode(0))
        influence = cluster.influenceObjects()
        influence_names = [
            aom.MFnDagNode(path.node()).name() for path in influence
        ]
        joint_rank = {
            _short_name(name): index
            for index, name in enumerate(skin.joints)
        }
        component = aom.MFnSingleIndexedComponent()
        vertices = component.create(aom.MFn.kMeshVertComponent)
        component.addElements(range(mesh.numVertices))
        raw_weights, influence_count = cluster.getWeights(
            mesh.dagPath(), vertices
        )
        joints = []
        weights = []
        for vertex in range(mesh.numVertices):
            values = []
            for influence_index in range(influence_count):
                weight_index = vertex * influence_count + influence_index
                weight = float(raw_weights[weight_index])
                joint_index = joint_rank.get(
                    _short_name(influence_names[influence_index])
                )
                if weight and joint_index is not None:
                    values.append((joint_index, weight))
            values = sorted(values, key=lambda item: item[1], reverse=True)[:4]
            total = sum(weight for _, weight in values)
            if total:
                values = [
                    (joint_index, weight / total)
                    for joint_index, weight in values
                ]
            while len(values) < 4:
                values.append((0, 0.0))
            joints.append(tuple(value[0] for value in values))
            weights.append(tuple(value[1] for value in values))
        return joints, weights

    def _inverse_bind_matrices(self, character, skin):
        ranks = {
            _short_name(native): index
            for index, native in enumerate(skin.joints)
        }
        matrices = []
        ordered = sorted(
            character.joints,
            key=lambda joint: ranks.get(
                _short_name(joint.native_name), len(ranks)
            ),
        )
        for joint in ordered:
            if _short_name(joint.native_name) not in ranks:
                continue
            path = self._dag_path(joint.native_name)
            matrices.append(self._flatten(path.inclusiveMatrix().inverse()))
        return matrices

    @staticmethod
    def _flatten(matrix):
        """Maya's row-vector matrix, flattened row by row, is already the
        column-major layout of the equivalent glTF column-vector matrix."""
        return tuple(
            float(matrix.getElement(row, column))
            for row in range(4)
            for column in range(4)
        )

    def _set_joint_transforms(self, character, projection):
        """Give each projected joint node its local transform, so the
        skeleton stands in the bind pose the inverse bind matrices expect."""
        identity = tuple(float(i == j) for i in range(4) for j in range(4))
        joint_names = {joint.native_name for joint in character.joints}
        for joint in character.joints:
            world = self._dag_path(joint.native_name).inclusiveMatrix()
            if joint.parent_name and joint.parent_name in joint_names:
                world = world * self._dag_path(
                    joint.parent_name
                ).inclusiveMatrix().inverse()
            matrix = self._flatten(world)
            if any(abs(a - b) > 1e-9 for a, b in zip(matrix, identity)):
                projection.document["nodes"][
                    projection.node_indices[joint.native_name]
                ]["matrix"] = list(matrix)

    @staticmethod
    def _mesh_index(document, mesh_name):
        short_name = _short_name(mesh_name)
        for index, mesh in enumerate(document["meshes"]):
            if mesh["name"] == short_name:
                return index
        raise ValueError(
            "No glTF mesh projection found for '{}'.".format(mesh_name)
        )

    @classmethod
    def _add_accessor(
        cls, document, values, component_type, value_type, target=None,
        bounds=False,
    ):
        flattened = []
        if value_type == "SCALAR":
            flattened = list(values)
        else:
            for value in values:
                flattened.extend(value)
        if component_type == 5123:
            byte_format = "H"
        elif component_type == 5125:
            byte_format = "I"
        else:
            byte_format = "f"
        payload = struct.pack(
            "<{}{}".format(len(flattened), byte_format), *flattened
        )
        document.setdefault("buffers", []).append({
            "byteLength": len(payload),
            "uri": "data:application/octet-stream;base64,{}".format(
                base64.b64encode(payload).decode("ascii")
            ),
        })
        buffer_view = {
            "buffer": len(document["buffers"]) - 1,
            "byteOffset": 0,
            "byteLength": len(payload),
        }
        if target is not None:
            buffer_view["target"] = target
        document.setdefault("bufferViews", []).append(buffer_view)
        accessor = {
            "bufferView": len(document["bufferViews"]) - 1,
            "byteOffset": 0,
            "componentType": component_type,
            "count": len(values),
            "type": value_type,
        }
        if bounds and values:
            # glTF requires component-wise bounds on POSITION accessors.
            accessor["min"] = [
                min(value[axis] for value in values) for axis in range(3)
            ]
            accessor["max"] = [
                max(value[axis] for value in values) for axis in range(3)
            ]
        document.setdefault("accessors", []).append(accessor)
        return len(document["accessors"]) - 1


def _short_name(name):
    return str(name).rsplit("|", 1)[-1].rsplit(":", 1)[-1]
