"""Project normalized character rigs into minimal valid glTF 2.0 structures."""

import base64
import json
import struct
from dataclasses import dataclass

from rawkee.rig.RKRigAdapter import RKCharacterRig


@dataclass(frozen=True)
class RKGLTFProjection:
    document: dict
    node_indices: dict
    skin_indices: dict
    warnings: tuple = ()

    def to_json(self):
        return json.dumps(self.document, indent=2, sort_keys=True)


def project_gltf(character: RKCharacterRig) -> RKGLTFProjection:
    if not character.joints:
        raise ValueError("Cannot project glTF character without joints.")

    node_indices = {}
    nodes = []
    normalized_names = {}
    for joint in character.joints:
        key = _node_key(joint.native_name)
        if key in normalized_names:
            raise ValueError(
                "Character contains duplicate normalized joint names."
            )
        normalized_names[key] = joint
        node_indices[joint.native_name] = len(nodes)
        nodes.append({"name": joint.semantic_name or _short_name(
            joint.native_name
        )})

    for joint in character.joints:
        parent_index = node_indices.get(joint.parent_name)
        if parent_index is None and joint.parent_name:
            parent_index = node_indices.get(
                next((
                    name for name in node_indices
                    if _node_key(name) == _node_key(joint.parent_name)
                ), "")
            )
        if parent_index is not None:
            nodes[parent_index].setdefault("children", []).append(
                node_indices[joint.native_name]
            )

    root_indices = [
        index for index, joint in enumerate(character.joints)
        if not joint.parent_name
        or _node_key(joint.parent_name) not in normalized_names
    ]
    if len(root_indices) != 1:
        raise ValueError(
            "glTF projection requires exactly one joint root; got {}."
            .format(len(root_indices))
        )

    warnings = list(character.warnings)
    buffers = []
    buffer_views = []
    accessors = []
    target_names_by_mesh = {}
    targets_by_mesh = {}
    for morph in character.facial.morphs:
        if morph.vertex_count <= 0:
            warnings.append(
                "glTF morph '{}' has no vertex count; target omitted."
                .format(morph.semantic_name or morph.target)
            )
            continue
        if len(morph.coord_index) != len(morph.displacements):
            raise ValueError(
                "glTF morph '{}' has mismatched coordinates and "
                "displacements.".format(
                    morph.semantic_name or morph.target
                )
            )
        points = [(0.0, 0.0, 0.0)] * morph.vertex_count
        for index, displacement in zip(
            morph.coord_index, morph.displacements
        ):
            if index < 0 or index >= morph.vertex_count:
                raise ValueError(
                    "glTF morph '{}' contains invalid vertex index {}."
                    .format(morph.semantic_name or morph.target, index)
                )
            points[index] = displacement
        accessor = _add_vec3_accessor(
            points, buffers, buffer_views, accessors
        )
        mesh_key = _node_key(morph.mesh)
        targets_by_mesh.setdefault(mesh_key, []).append(
            {"POSITION": accessor}
        )
        target_names_by_mesh.setdefault(mesh_key, []).append(
            morph.semantic_name or morph.target
        )

    meshes = []
    mesh_indices = {}
    for skin in character.skins:
        mesh_key = _node_key(skin.mesh)
        if mesh_key in mesh_indices:
            continue
        targets = targets_by_mesh.get(mesh_key, [])
        primitive = {"attributes": {}}
        if targets:
            primitive["targets"] = targets
        mesh = {
            "name": _short_name(skin.mesh),
            "primitives": [primitive],
        }
        names = target_names_by_mesh.get(mesh_key, [])
        if names:
            mesh["extras"] = {"targetNames": names}
        mesh_indices[mesh_key] = len(meshes)
        meshes.append(mesh)

    skin_indices = {}
    skins = []
    for skin in character.skins:
        # The exporter writes JOINTS_0 indices and inverse bind matrices in
        # skin.joints order, so the projected skin keeps that order.
        node_by_key = {
            _node_key(joint.native_name): node_indices[joint.native_name]
            for joint in character.joints
        }
        missing = [
            value for value in skin.joints
            if _node_key(value) not in node_by_key
        ]
        if missing:
            raise ValueError(
                "glTF skin '{}' has influences that are not projected "
                "joints: {}".format(skin.skin_cluster, ", ".join(missing[:5]))
            )
        joints = [node_by_key[_node_key(value)] for value in skin.joints]
        if not joints:
            raise ValueError(
                "glTF skin '{}' has no projected joints.".format(
                    skin.skin_cluster
                )
            )
        entry = {
            "name": skin.skin_cluster,
            "skeleton": node_indices[character.joints[root_indices[0]].native_name],
            "joints": joints,
        }
        skin_indices[skin.skin_cluster] = len(skins)
        skins.append(entry)
        mesh_index = mesh_indices.get(_node_key(skin.mesh))
        if mesh_index is not None:
            nodes.append({
                "name": _short_name(skin.mesh),
                "mesh": mesh_index,
                "skin": skin_indices[skin.skin_cluster],
            })
            warnings.append(
                "glTF mesh '{}' still requires POSITION and JOINTS_0/"
                "WEIGHTS_0 accessors from the DCC geometry exporter."
                .format(_short_name(skin.mesh))
            )

    if character.skins:
        warnings.append(
            "glTF inverseBindMatrices are omitted until the DCC exporter "
            "supplies authoritative inverse bind values."
        )
    scene_nodes = [root_indices[0]] + list(range(
        len(nodes) - len(character.skins), len(nodes)
    ))
    document = {
        "asset": {"version": "2.0", "generator": "RawKee"},
        "scene": 0,
        "scenes": [{"nodes": scene_nodes}],
        "nodes": nodes,
        "meshes": meshes,
        "skins": skins,
    }
    if buffers:
        document.update({
            "buffers": buffers,
            "bufferViews": buffer_views,
            "accessors": accessors,
        })
    return RKGLTFProjection(
        document=document,
        node_indices=node_indices,
        skin_indices=skin_indices,
        warnings=tuple(warnings),
    )


def _add_vec3_accessor(points, buffers, buffer_views, accessors):
    payload = struct.pack(
        "<{}f".format(len(points) * 3),
        *(component for point in points for component in point),
    )
    buffer_index = len(buffers)
    buffers.append({
        "byteLength": len(payload),
        "uri": "data:application/octet-stream;base64,{}".format(
            base64.b64encode(payload).decode("ascii")
        ),
    })
    buffer_view = len(buffer_views)
    buffer_views.append({
        "buffer": buffer_index,
        "byteOffset": 0,
        "byteLength": len(payload),
        "target": 34962,
    })
    accessor = len(accessors)
    accessors.append({
        "bufferView": buffer_view,
        "byteOffset": 0,
        "componentType": 5126,
        "count": len(points),
        "type": "VEC3",
        # glTF requires bounds on every POSITION accessor, morph targets
        # included.
        "min": [min(point[axis] for point in points) for axis in range(3)]
        if points else [0.0, 0.0, 0.0],
        "max": [max(point[axis] for point in points) for axis in range(3)]
        if points else [0.0, 0.0, 0.0],
    })
    return accessor


def _short_name(name):
    return str(name).rsplit("|", 1)[-1].rsplit(":", 1)[-1]


def _node_key(name):
    return _short_name(name).lower()
