"""Import RawKee glTF character skins, geometry, and morph targets."""

import base64
import json
import os
import struct

import maya.api.OpenMaya as aom
import maya.cmds as cmds


class RKGLTFImporter:
    def import_file(self, path):
        if path.lower().endswith(".glb"):
            document, buffers = self._load_glb(path)
        else:
            with open(path, encoding="utf-8") as stream:
                document = json.load(stream)
            buffers = [self._load_buffer(document, path, item)
                       for item in document.get("buffers", ())]
        node_names = self._create_joint_nodes(document)
        imported_skins = []
        for skin_index, skin in enumerate(document.get("skins", ())):
            inverse_bind = self._read_accessor(
                document, buffers, skin.get("inverseBindMatrices")
            )
            joint_nodes = [node_names[index] for index in skin["joints"]]
            self._apply_inverse_bind_matrices(
                joint_nodes, inverse_bind, document["nodes"], skin["joints"]
            )
            for node_index, node in enumerate(document["nodes"]):
                if node.get("skin") != skin_index:
                    continue
                mesh_name, mesh_shape = self._create_mesh(
                    document, buffers, node
                )
                cluster = cmds.skinCluster(
                    joint_nodes, mesh_name, toSelectedBones=True
                )[0]
                self._apply_skin_weights(
                    document, buffers, node, cluster, joint_nodes
                )
                blendshape = self._create_morph_targets(
                    document, buffers, node, mesh_name, mesh_shape
                )
                imported_skins.append({
                    "mesh": mesh_name,
                    "skin": cluster,
                    "blendshape": blendshape,
                })
        roots = [
            node_names[index]
            for index in document["scenes"][document["scene"]]["nodes"]
            if index in node_names
        ]
        return {
            "roots": roots,
            "skins": imported_skins,
            "nodes": node_names,
        }

    def _create_joint_nodes(self, document):
        joint_indices = set()
        for skin in document.get("skins", ()):
            joint_indices.update(skin["joints"])
        node_names = {}
        for index in sorted(joint_indices):
            name = self._unique_name(document["nodes"][index].get(
                "name", "joint_{}".format(index)
            ))
            node_names[index] = cmds.joint(name=name)
        for parent_index, node in enumerate(document["nodes"]):
            if parent_index not in node_names:
                continue
            for child_index in node.get("children", ()):
                if child_index in node_names:
                    cmds.parent(node_names[child_index], node_names[parent_index])
        return node_names

    @staticmethod
    def _apply_inverse_bind_matrices(joint_nodes, matrices, nodes, indices):
        if not matrices:
            return
        if len(matrices) != len(joint_nodes):
            raise ValueError("Inverse bind matrix count does not match joints.")
        world_matrices = []
        for index, inverse in enumerate(matrices):
            matrix = aom.MMatrix([
                inverse[0], inverse[4], inverse[8], inverse[12],
                inverse[1], inverse[5], inverse[9], inverse[13],
                inverse[2], inverse[6], inverse[10], inverse[14],
                inverse[3], inverse[7], inverse[11], inverse[15],
            ]).inverse()
            cmds.xform(
                joint_nodes[index],
                matrix=[
                    matrix.getElement(row, column)
                    for row in range(4)
                    for column in range(4)
                ],
                worldSpace=True,
            )
            world_matrices.append(matrix)

    def _create_mesh(self, document, buffers, node):
        mesh = document["meshes"][node["mesh"]]
        primitive = mesh["primitives"][0]
        points = self._read_accessor(
            document, buffers, primitive["attributes"]["POSITION"]
        )
        indices = self._read_accessor(
            document, buffers, primitive["indices"]
        )
        if len(indices) % 3:
            raise ValueError("glTF mesh indices are not triangulated.")
        face_counts = [3] * (len(indices) // 3)
        vertices = aom.MPointArray([
            aom.MPoint(point[0], point[1], point[2])
            for point in points
        ])
        mesh_fn = aom.MFnMesh()
        mesh_fn.create(
            vertices,
            aom.MIntArray(face_counts),
            aom.MIntArray(list(indices)),
        )
        mesh_name = self._unique_name(
            node.get("name", mesh.get("name", "ImportedMesh"))
        )
        transform = aom.MFnDagNode(mesh_fn.parent(0)).fullPathName()
        mesh_transform = cmds.rename(transform, mesh_name)
        mesh_shape = cmds.listRelatives(
            mesh_transform, shapes=True, fullPath=True
        )[0]
        return mesh_transform, mesh_shape

    def _apply_skin_weights(
        self, document, buffers, node, cluster, joint_nodes
    ):
        primitive = document["meshes"][node["mesh"]]["primitives"][0]
        joints = self._read_accessor(
            document, buffers,
            primitive["attributes"]["JOINTS_0"],
        )
        weights = self._read_accessor(
            document, buffers,
            primitive["attributes"]["WEIGHTS_0"],
        )
        for vertex, (joint_tuple, weight_tuple) in enumerate(zip(
            joints, weights
        )):
            values = [
                (joint_nodes[joint], float(weight))
                for joint, weight in zip(joint_tuple, weight_tuple)
                if weight > 0.0
            ]
            if values:
                cmds.skinPercent(
                    cluster,
                    "{}.vtx[{}]".format(
                        cmds.skinCluster(
                            cluster, query=True, geometry=True
                        )[0],
                        vertex,
                    ),
                    transformValue=values,
                )

    def _create_morph_targets(
        self, document, buffers, node, mesh_name, mesh_shape
    ):
        primitive = document["meshes"][node["mesh"]]["primitives"][0]
        targets = primitive.get("targets", ())
        names = document["meshes"][node["mesh"]].get(
            "extras", {}
        ).get("targetNames", ())
        if not targets:
            return ""
        target_meshes = []
        for index, target in enumerate(targets):
            deltas = self._read_accessor(
                document, buffers, target["POSITION"]
            )
            duplicate = cmds.duplicate(mesh_name)[0]
            for vertex, delta in enumerate(deltas):
                cmds.xform(
                    "{}.vtx[{}]".format(duplicate, vertex),
                    relative=True,
                    translation=tuple(delta),
                    worldSpace=False,
                )
            target_meshes.append(duplicate)
        blendshape = cmds.blendShape(
            target_meshes, mesh_name, name="{}_BlendShape".format(mesh_name)
        )[0]
        for index, name in enumerate(names):
            attribute = cmds.listAttr(
                "{}.weight[{}]".format(blendshape, index),
                shortNames=True,
            )[0]
            cmds.aliasAttr(name, "{}.{}".format(blendshape, attribute))
        for target in target_meshes:
            cmds.delete(target)
        return blendshape

    @staticmethod
    def _load_buffer(document, path, buffer):
        uri = buffer.get("uri", "")
        if uri.startswith("data:"):
            return base64.b64decode(uri.split(",", 1)[1])
        with open(os.path.join(os.path.dirname(path), uri), "rb") as stream:
            return stream.read()

    @staticmethod
    def _load_glb(path):
        with open(path, "rb") as stream:
            magic, version, total_length = struct.unpack("<4sII", stream.read(12))
            if magic != b"glTF" or version != 2:
                raise ValueError("Unsupported GLB header.")
            json_length, json_type = struct.unpack("<I4s", stream.read(8))
            if json_type != b"JSON":
                raise ValueError("GLB JSON chunk is missing.")
            document = json.loads(stream.read(json_length).rstrip(b" \0"))
            bin_length, bin_type = struct.unpack("<I4s", stream.read(8))
            if bin_type != b"BIN\0":
                raise ValueError("GLB BIN chunk is missing.")
            binary = stream.read(bin_length)
            if (
                stream.tell() != total_length
                or len(binary) != bin_length
            ):
                raise ValueError("GLB length is inconsistent.")
            return document, [binary]

    def _read_accessor(self, document, buffers, accessor_index):
        if accessor_index is None:
            return []
        accessor = document["accessors"][accessor_index]
        view = document["bufferViews"][accessor["bufferView"]]
        data = buffers[view["buffer"]]
        offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        component_type = accessor["componentType"]
        formats = {5123: "H", 5125: "I", 5126: "f"}
        components = {
            "SCALAR": 1,
            "VEC2": 2,
            "VEC3": 3,
            "VEC4": 4,
            "MAT4": 16,
        }[accessor["type"]]
        total = accessor["count"] * components
        values = struct.unpack_from(
            "<{}{}".format(total, formats[component_type]),
            data,
            offset,
        )
        if components == 1:
            return list(values)
        return [
            tuple(values[index:index + components])
            for index in range(0, total, components)
        ]

    @staticmethod
    def _unique_name(name):
        candidate = name
        suffix = 1
        while cmds.objExists(candidate):
            candidate = "{}_{}".format(name, suffix)
            suffix += 1
        return candidate
