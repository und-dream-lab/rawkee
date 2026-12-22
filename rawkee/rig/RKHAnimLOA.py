"""HAnim 2.1 draft joint names for each level of articulation (LOA 0-5).

Source: ISO/IEC 19774-1 V2.1 working draft, clause 4.11.6 (Hierarchy).
Each level contains every joint of the levels below it. LOA-5 adds no
joints beyond the face joints listed here; its extra bones and cartilage
are segment components, not joints.
"""

from typing import Iterable, Tuple


def _both(*names):
    return tuple(side + name for side in ("l_", "r_") for name in names)


_HAND_DIGIT_JOINTS = (
    "carpometacarpal_1", "carpometacarpal_2", "carpometacarpal_3",
    "carpometacarpal_4", "carpometacarpal_5",
    "metacarpophalangeal_1", "metacarpophalangeal_2",
    "metacarpophalangeal_3", "metacarpophalangeal_4",
    "metacarpophalangeal_5",
    "carpal_interphalangeal_1",
    "carpal_proximal_interphalangeal_2", "carpal_proximal_interphalangeal_3",
    "carpal_proximal_interphalangeal_4", "carpal_proximal_interphalangeal_5",
    "carpal_distal_interphalangeal_2", "carpal_distal_interphalangeal_3",
    "carpal_distal_interphalangeal_4", "carpal_distal_interphalangeal_5",
)

_LOA_ADDITIONS = {
    0: ("humanoid_root",),
    1: (
        "sacroiliac", "vl5", "skullbase",
    ) + _both(
        "hip", "knee", "talocrural", "metatarsophalangeal_2",
        "shoulder", "elbow", "radiocarpal",
    ),
    2: (
        "vc2", "vc4", "vc7", "vl1", "vl3", "vt1", "vt6", "vt10",
    ) + _both(
        "sternoclavicular", "acromioclavicular",
        "tarsometatarsal_2", "tarsal_distal_interphalangeal_2",
    ) + _both(*_HAND_DIGIT_JOINTS),
    3: (
        "temporomandibular",
        "vc1", "vc3", "vc5", "vc6", "vl2", "vl4",
        "vt2", "vt3", "vt4", "vt5", "vt7", "vt8", "vt9", "vt11", "vt12",
    ) + _both("eyelid_joint", "eyeball_joint", "eyebrow_joint"),
    4: _both(
        "talocalcaneonavicular", "calcaneocuboid", "transversetarsal",
        "cuneonavicular_1", "cuneonavicular_2", "cuneonavicular_3",
        "tarsometatarsal_1", "tarsometatarsal_3",
        "tarsometatarsal_4", "tarsometatarsal_5",
        "metatarsophalangeal_1", "metatarsophalangeal_3",
        "metatarsophalangeal_4", "metatarsophalangeal_5",
        "tarsal_interphalangeal_1",
        "tarsal_proximal_interphalangeal_2",
        "tarsal_proximal_interphalangeal_3",
        "tarsal_proximal_interphalangeal_4",
        "tarsal_proximal_interphalangeal_5",
        "tarsal_distal_interphalangeal_3",
        "tarsal_distal_interphalangeal_4",
        "tarsal_distal_interphalangeal_5",
        "midcarpal_1", "midcarpal_2", "midcarpal_3", "midcarpal_4_5",
    ),
    5: _both("ear_joint") + ("tongue_base_joint", "tongue_middle_joint"),
}


def _cumulative():
    levels = {}
    joints = frozenset()
    for level in sorted(_LOA_ADDITIONS):
        joints = joints | frozenset(_LOA_ADDITIONS[level])
        levels[level] = joints
    return levels


LOA_JOINTS = _cumulative()
HIGHEST_LOA = max(LOA_JOINTS)


def articulation_level(joint_names: Iterable[str]) -> int:
    """Return the highest LOA whose joints are all in ``joint_names``.

    Extra joints are allowed. Returns -1 when not even LOA-0
    (``humanoid_root``) is satisfied, meaning no LOA conformance.
    """
    names = set(joint_names)
    level = -1
    for candidate in sorted(LOA_JOINTS):
        if not LOA_JOINTS[candidate] <= names:
            break
        level = candidate
    return level


def missing_joints(level: int, joint_names: Iterable[str]) -> Tuple[str, ...]:
    """Joint names LOA ``level`` needs that ``joint_names`` lacks."""
    return tuple(sorted(LOA_JOINTS[level] - set(joint_names)))
