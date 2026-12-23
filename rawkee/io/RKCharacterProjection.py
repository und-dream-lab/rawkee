"""Project normalized character rigs into HAnim and CGESkin X3D nodes."""

import math
import re
from dataclasses import dataclass

from rawkee.io import RKx3d
from rawkee.rig.RKRigAdapter import RKCharacterRig


@dataclass(frozen=True)
class RKCharacterProjection:
    humanoid: object
    cge_skins: tuple
    export_pose: object = None
    warnings: tuple = ()


def project_character(character: RKCharacterRig) -> RKCharacterProjection:
    """Create structural HAnim/CGESkin projections without Maya dependencies."""
    if not character.joints:
        raise ValueError("Cannot project a character without joints.")

    by_native = {
        _node_key(joint.native_name): joint for joint in character.joints
    }
    if len(by_native) != len(character.joints):
        raise ValueError("Character contains duplicate native joint names.")

    roots = [
        joint for joint in character.joints
        if (
            not joint.parent_name
            or _node_key(joint.parent_name) not in by_native
        )
    ]
    if len(roots) != 1:
        raise ValueError(
            "Character must have exactly one skeleton root; got {}.".format(
                len(roots)
            )
        )

    export_poses = [
        pose for pose in character.poses if pose.is_export_pose
    ]
    if len(export_poses) > 1:
        raise ValueError(
            "Character must designate at most one export pose; got {}."
            .format(len(export_poses))
        )

    warnings = list(character.warnings)
    humanoid_name = _short_name(
        character.skeleton_root or character.character_root or "Humanoid"
    )
    humanoid_def = _safe_def(humanoid_name)
    unmapped = [
        joint.native_name for joint in character.joints
        if not joint.semantic_name
    ]
    if unmapped:
        warnings.append(
            "HAnim used native names for {} unmapped joints.".format(
                len(unmapped)
            )
        )
    if export_poses and not export_poses[0].values:
        warnings.append(
            "Export pose '{}' has no portable values.".format(
                export_poses[0].name
            )
        )
    if character.skins:
        warnings.append(
            "CGESkin shapes and inverse bind matrices must be supplied by "
            "the DCC geometry exporter."
        )
    used_defs = set()
    displacers = []
    for morph in character.facial.morphs:
        if len(morph.coord_index) != len(morph.displacements):
            raise ValueError(
                "Morph '{}' has mismatched coordinates and displacements."
                .format(morph.semantic_name or morph.target)
            )
        if not morph.displacements:
            warnings.append(
                "Morph '{}' has no extracted displacement geometry.".format(
                    morph.semantic_name or morph.target
                )
            )
        displacers.append(
            RKx3d.HAnimDisplacer(
                DEF=_unique_def(
                    "{}_{}".format(
                        humanoid_def,
                        morph.semantic_name or morph.target,
                    ),
                    used_defs,
                ),
                name=morph.semantic_name or morph.target,
                coordIndex=list(morph.coord_index),
                displacements=list(morph.displacements),
                weight=morph.weight,
            )
        )

    joint_nodes = {}
    for joint in character.joints:
        name = joint.semantic_name or _short_name(joint.native_name)
        joint_nodes[_node_key(joint.native_name)] = RKx3d.HAnimJoint(
            DEF=_unique_def(
                "{}_{}".format(humanoid_def, name), used_defs
            ),
            name=name,
            children=[],
        )

    for joint in character.joints:
        parent = joint_nodes.get(_node_key(joint.parent_name))
        if parent is not None:
            parent.children.append(
                joint_nodes[_node_key(joint.native_name)]
            )

    site_nodes = []
    for site in character.sites:
        node = RKx3d.HAnimSite(
            DEF=_unique_def(
                "{}_{}".format(humanoid_def, site.semantic_name),
                used_defs,
            ),
            name=site.semantic_name,
            translation=site.translation,
            # The adapters keep axis-angle angles in degrees; X3D wants
            # radians.
            rotation=_rotation_in_radians(site.rotation),
            scale=site.scale,
            children=[],
        )
        site_nodes.append(node)
        parent = joint_nodes.get(_node_key(site.parent_joint))
        if parent is not None:
            parent.children.append(node)
        else:
            warnings.append(
                "HAnim site '{}' has no projected parent joint.".format(
                    site.semantic_name
                )
            )

    ordered_joints = tuple(joint_nodes[_node_key(joint.native_name)]
                           for joint in character.joints)
    root_node = joint_nodes[_node_key(roots[0].native_name)]
    humanoid = RKx3d.HAnimHumanoid(
        DEF=humanoid_def,
        name=humanoid_name,
        skeleton=[root_node],
        joints=list(ordered_joints),
        sites=site_nodes,
        skin=[],
        displacers=displacers,
        motions=[
            RKx3d.HAnimMotion(
                DEF=_unique_def(
                    "{}_{}".format(humanoid_def, motion.name), used_defs
                ),
                name=motion.name,
                joints=" ".join(motion.joints),
                channels=motion.channels,
                channelsEnabled=list(motion.channels_enabled),
                values=list(motion.values),
                startFrame=motion.start_frame,
                endFrame=motion.end_frame,
                frameDuration=motion.frame_duration,
                frameIncrement=motion.frame_increment,
                frameIndex=motion.frame_index,
                description=motion.description,
                enabled=motion.enabled,
                loop=motion.loop,
                loa=motion.loa,
            )
            for motion in character.motions
        ],
    )

    cge_skins = tuple(
        _project_cge_skin(character, skin, index)
        for index, skin in enumerate(character.skins)
    )
    return RKCharacterProjection(
        humanoid=humanoid,
        cge_skins=cge_skins,
        export_pose=(export_poses[0] if export_poses else None),
        warnings=tuple(warnings),
    )


def _project_cge_skin(character, skin, index):
    cge_nodes = {}
    for joint in character.joints:
        cge_nodes[_node_key(joint.native_name)] = RKx3d.Transform(
            DEF=_safe_def(_short_name(joint.native_name)),
            children=[],
        )
    for joint in character.joints:
        parent = cge_nodes.get(_node_key(joint.parent_name))
        if parent is not None:
            parent.children.append(
                cge_nodes[_node_key(joint.native_name)]
            )

    roots = [
        joint for joint in character.joints
        if (
            not joint.parent_name
            or _node_key(joint.parent_name) not in cge_nodes
        )
    ]
    joint_set = {_node_key(joint) for joint in skin.joints}
    ordered = [
        cge_nodes[_node_key(joint.native_name)]
        for joint in character.joints
        if _node_key(joint.native_name) in joint_set
    ]
    return RKx3d.CGESkin(
        DEF=_safe_def("CGESkin_{}".format(index)),
        skeleton=(
            cge_nodes[_node_key(roots[0].native_name)] if roots else None
        ),
        joints=ordered,
        shapes=[],
        inverseBindMatrices=[],
    )


def _rotation_in_radians(rotation):
    x, y, z, angle = rotation
    return (x, y, z, math.radians(angle))


def _short_name(name):
    return str(name).rsplit("|", 1)[-1].rsplit(":", 1)[-1]


def _node_key(name):
    return _short_name(name).lower()


def _safe_def(name):
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", str(name))
    return cleaned or "Node"


def _unique_def(name, used):
    base = _safe_def(name)
    result = base
    index = 1
    while result in used:
        result = "{}_{}".format(base, index)
        index += 1
    used.add(result)
    return result
