"""Best-effort semantic mapping from Maya joint labels to HAnim names."""

import re


_ALIASES = (
    ("humanoid_root", ("humanoid_root", "hips", "root")),
    ("sacroiliac", ("sacroiliac", "pelvis", "pelvis01")),
    ("skullbase", ("skullbase", "head", "skull")),
    ("l_acromioclavicular", ("clavicle", "collar")),
    ("l_shoulder", ("shoulder", "upperarm", "upper_arm")),
    ("l_elbow", ("elbow", "lowerarm", "forearm")),
    ("l_radiocarpal", ("wrist", "radiocarpal", "hand")),
    ("l_hip", ("hip", "thigh", "upperleg", "upleg")),
    ("l_knee", ("knee", "lowerleg", "calf", "shin")),
    ("l_talocrural", ("ankle", "talocrural")),
    ("l_metatarsophalangeal", ("ball", "toe", "metatarsophalangeal")),
    ("l_shoulder", ("arm",)),
    ("vl5", ("spine", "chest", "spine1", "spine_01", "torso")),
    ("vt10", ("spine2", "spine_02")),
    ("vc7", ("neck", "neck1")),
)

_ADVANCED_SKELETON_ALIASES = {
    "scapula": "l_acromioclavicular",
    "toes": "l_metatarsophalangeal",
}

_MGEAR_ALIASES = {
    "hand": "l_radiocarpal",
    "foot": "l_talocrural",
    "pelvis": "sacroiliac",
}

_MIXAMO_ALIASES = {
    "hips": "humanoid_root",
    "spine": "vl5",
    "spine1": "vt10",
    "spine2": "vt1",
    "neck": "vc7",
    "head": "skullbase",
    "leftshoulder": "l_acromioclavicular",
    "leftarm": "l_shoulder",
    "leftforearm": "l_elbow",
    "lefthand": "l_radiocarpal",
    "rightshoulder": "r_acromioclavicular",
    "rightarm": "r_shoulder",
    "rightforearm": "r_elbow",
    "righthand": "r_radiocarpal",
    "leftupleg": "l_hip",
    "leftleg": "l_knee",
    "leftfoot": "l_talocrural",
    "lefttoebase": "l_metatarsophalangeal",
    "rightupleg": "r_hip",
    "rightleg": "r_knee",
    "rightfoot": "r_talocrural",
    "righttoebase": "r_metatarsophalangeal",
}

_MAYA_JOINT_TYPES = {
    0: "",
    1: "Root",
    2: "Hip",
    3: "Knee",
    4: "Foot",
    5: "Toe",
    6: "Spine",
    7: "Neck",
    8: "Head",
    9: "Collar",
    10: "Shoulder",
    11: "Elbow",
    12: "Hand",
    13: "Finger",
    14: "Thumb",
    15: "PropA",
    16: "PropB",
    17: "ProbC",
    18: "Other",
    19: "Index_Finger",
    20: "Middle_Finger",
    21: "Ring_Finger",
    22: "Pinky_Finger",
    23: "Extra_Finger",
    24: "Big_Toe",
    25: "Index_Toe",
    26: "Middle_Toe",
    27: "Ring_Toe",
    28: "Pinky_Toe",
    29: "Foot_Thumb",
}


def _side(native_name, maya_side=None):
    if maya_side is not None:
        side = str(maya_side).lower()
        if side in ("1", "left", "l"):
            return "l"
        if side in ("2", "right", "r"):
            return "r"
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", native_name)
    name = name.lower().replace("-", "_")
    tokens = [token for token in re.split(r"[^a-z0-9]+", name) if token]
    if (
        "left" in tokens or "l" in tokens
        or any(re.fullmatch(r"l\d+", token) for token in tokens)
        or name.endswith("_l")
        or name.startswith("left_")
    ):
        return "l"
    if (
        "right" in tokens or "r" in tokens
        or any(re.fullmatch(r"r\d+", token) for token in tokens)
        or name.endswith("_r")
        or name.startswith("right_")
    ):
        return "r"
    return ""


def _mirror_name(name, side):
    if not side or not name.startswith("l_"):
        return name
    return side + "_" + name[2:]


def hanim_joint_from_label(
    native_name, maya_type=None, other_type="", maya_side=None
):
    """Return (HAnim name, confidence, evidence) from the Maya joint label only.

    Returns an empty name when the label does not identify an HAnim joint,
    whatever the joint is called.
    """
    explicit = (other_type or "").strip()
    if maya_type == 18 and explicit:
        return explicit, 0.98, "Maya joint otherType"
    maya_label = _MAYA_JOINT_TYPES.get(maya_type, "")
    if maya_type not in (None, 0, 18) and maya_label:
        side = _side(native_name, maya_side)
        label_result = infer_hanim_joint(
            maya_label, maya_side=side
        )
        if label_result[0]:
            side_prefix = (
                "Left" if side == "l"
                else "Right" if side == "r"
                else "Center" if str(maya_side).lower() in ("0", "center")
                else "None"
            )
            return (
                label_result[0],
                0.9,
                "Maya joint label {}_{}".format(side_prefix, maya_label),
            )
    return "", 0.0, ""


def infer_hanim_joint(
    native_name, maya_type=None, other_type="", maya_side=None, rig_system="generic"
):
    """Return (semantic HAnim name, confidence, evidence)."""
    label_result = hanim_joint_from_label(
        native_name, maya_type, other_type, maya_side
    )
    if label_result[0]:
        return label_result

    short_name = native_name.rsplit("|", 1)[-1]
    if rig_system == "mixamo":
        # Mixamo names carry meaning in their digits and side prefixes
        # (Spine1, LeftShoulder), so they are matched before the generic
        # cleanup below removes them.
        original = re.sub(r"[^a-z0-9]", "", short_name.split(":")[-1].lower())
        original = re.sub(r"^mixamorig", "", original)
        mixamo_semantic = _MIXAMO_ALIASES.get(original, "")
        if mixamo_semantic:
            return mixamo_semantic, 0.92, "mixamo name convention"
    clean = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", short_name)
    clean = clean.lower().replace("-", "_")
    normalized = re.sub(r"_?\d+$", "", clean)
    normalized = re.sub(r"(def|deform|jnt|joint|bone)", "", normalized)
    normalized = normalized.strip("_")
    side = _side(short_name, maya_side)
    for prefix in ("left_", "right_", "l_", "r_"):
        if normalized.startswith(prefix):
            normalized = normalized[len(prefix):]
            break
    for suffix in ("_left", "_right", "_l", "_r"):
        if normalized.endswith(suffix):
            normalized = normalized[:-len(suffix)]
            break
    if normalized.endswith("_m"):
        normalized = normalized[:-2]
    compact = normalized.replace("_", "")

    vendor_semantic = ""
    if rig_system == "advanced_skeleton":
        vendor_semantic = _advanced_skeleton_semantic(compact, side)
    elif rig_system == "mgear":
        vendor_semantic = _MGEAR_ALIASES.get(compact, "")
    elif rig_system == "mixamo":
        vendor_semantic = _MIXAMO_ALIASES.get(compact, "")
    if vendor_semantic:
        if vendor_semantic.startswith("l_") and side:
            vendor_semantic = _mirror_name(vendor_semantic, side)
        return (
            vendor_semantic,
            0.92,
            "{} name convention".format(rig_system),
        )

    vendor_aliases = (
        _ADVANCED_SKELETON_ALIASES
        if rig_system == "advanced_skeleton" else _MGEAR_ALIASES
    )
    for alias, semantic in vendor_aliases.items():
        if compact == alias or compact.endswith(alias):
            if semantic.startswith("l_") and side:
                semantic = _mirror_name(semantic, side)
            return semantic, 0.92, "{} name convention".format(rig_system)

    for canonical, aliases in _ALIASES:
        for alias in aliases:
            if (
                normalized == alias
                or normalized.endswith("_" + alias)
                or compact == alias.replace("_", "")
                or compact.endswith(alias.replace("_", ""))
            ):
                semantic = canonical
                if canonical.startswith("l_") and side:
                    semantic = _mirror_name(canonical, side)
                return semantic, 0.82, "name alias '{}'".format(alias)

    if "root" in normalized and (
        "humanoid" in normalized or normalized == "root"
    ):
        return "humanoid_root", 0.75, "root name"

    return "", 0.0, ""


def _advanced_skeleton_semantic(normalized, side):
    semantic = _ADVANCED_SKELETON_ALIASES.get(normalized, "")
    if semantic:
        return semantic
    match = re.fullmatch(
        r"(thumb|index|middle|ring|pinky)finger([1-4])", normalized
    )
    if not match:
        return ""
    digit_name, digit_index = match.groups()
    digit_index = int(digit_index)
    if digit_name == "thumb":
        segments = ("metacarpal", "proximal", "distal", "")
    else:
        segments = ("metacarpal", "proximal", "intermediate", "distal")
    segment = segments[digit_index - 1]
    if not segment:
        return ""
    return "l_{}_{}".format(
        {"middle": "middle", "index": "index", "ring": "ring",
         "pinky": "pinky", "thumb": "thumb"}[digit_name],
        segment,
    )

