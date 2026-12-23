"""DCC-independent contracts for Maya character-rig adapters."""

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Mapping, Sequence, Tuple


class RKRigSystem(Enum):
    ADVANCED_SKELETON = "advanced_skeleton"
    RIGIFY = "rigify"
    CLOUDRIG = "cloudrig"
    AUTO_RIG_PRO = "auto_rig_pro"
    BLENRIG = "blenrig"
    MIXAMO = "mixamo"
    HUMAN_GENERATOR = "human_generator"
    CC_ICLONE = "cc_iclone"
    MGEAR = "mgear"
    HUMAN_IK = "human_ik"
    GENERIC = "generic"
    UNKNOWN = "unknown"


class RKDetectionStatus(Enum):
    DETECTED = "detected"
    AMBIGUOUS = "ambiguous"
    GENERIC_FALLBACK = "generic_fallback"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class RKDetectionEvidence:
    code: str
    message: str
    confidence: float

    def __post_init__(self):
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be in the range [0, 1]")


@dataclass(frozen=True)
class RKRigDetection:
    system: RKRigSystem
    status: RKDetectionStatus
    confidence: float
    character_roots: Tuple[str, ...] = ()
    evidence: Tuple[RKDetectionEvidence, ...] = ()
    warnings: Tuple[str, ...] = ()

    def __post_init__(self):
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be in the range [0, 1]")

    def to_dict(self):
        data = asdict(self)
        data["system"] = self.system.value
        data["status"] = self.status.value
        return data


@dataclass(frozen=True)
class RKJointReference:
    native_name: str
    semantic_name: str = ""
    semantic_confidence: float = 0.0
    semantic_evidence: str = ""
    parent_name: str = ""
    source_id: str = ""


@dataclass(frozen=True)
class RKSkinReference:
    mesh: str
    skin_cluster: str
    joints: Tuple[str, ...] = ()
    source_id: str = ""


@dataclass(frozen=True)
class RKSiteReference:
    native_name: str
    semantic_name: str
    purpose: str = "POINT"
    parent_joint: str = ""
    mesh_vertex_index: int = -1
    source_id: str = ""
    translation: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    rotation: Tuple[float, float, float, float] = (0.0, 0.0, 1.0, 0.0)
    scale: Tuple[float, float, float] = (1.0, 1.0, 1.0)


@dataclass(frozen=True)
class RKMorphReference:
    node: str
    target: str
    mesh: str
    semantic_name: str = ""
    weight_index: int = -1
    source_id: str = ""
    has_geometry: bool = False
    coord_index: Tuple[int, ...] = ()
    displacements: Tuple[Tuple[float, float, float], ...] = ()
    weight: float = 0.0
    vertex_count: int = 0


@dataclass(frozen=True)
class RKFaceReference:
    system: str = ""
    mode: str = "unknown"
    controls: Tuple[str, ...] = ()
    deformation_joints: Tuple[str, ...] = ()
    blendshape_nodes: Tuple[str, ...] = ()
    morphs: Tuple[RKMorphReference, ...] = ()
    warnings: Tuple[str, ...] = ()


@dataclass(frozen=True)
class RKPoseReference:
    name: str
    semantic_name: str = ""
    is_export_pose: bool = False
    values: Mapping[str, object] = field(default_factory=dict)
    source_id: str = ""

    def to_dict(self):
        data = asdict(self)
        data["values"] = dict(self.values)
        return data


@dataclass(frozen=True)
class RKMotionReference:
    name: str
    joints: Tuple[str, ...] = ()
    channels: str = ""
    channels_enabled: Tuple[bool, ...] = ()
    values: Tuple[float, ...] = ()
    start_frame: int = 0
    end_frame: int = 0
    frame_duration: float = 0.1
    frame_increment: int = 1
    frame_index: int = 0
    description: str = ""
    enabled: bool = True
    loop: bool = False
    loa: int = -1
    source_id: str = ""


@dataclass(frozen=True)
class RKCharacterRig:
    system: RKRigSystem
    character_root: str
    skeleton_root: str = ""
    control_roots: Tuple[str, ...] = ()
    joints: Tuple[RKJointReference, ...] = ()
    skins: Tuple[RKSkinReference, ...] = ()
    sites: Tuple[RKSiteReference, ...] = ()
    facial: RKFaceReference = field(default_factory=RKFaceReference)
    poses: Tuple[RKPoseReference, ...] = ()
    motions: Tuple[RKMotionReference, ...] = ()
    warnings: Tuple[str, ...] = ()

    def to_dict(self):
        data = asdict(self)
        data["system"] = self.system.value
        return data


class RKRigAdapter(ABC):
    """Contract implemented by Maya rig-system adapters."""

    @property
    @abstractmethod
    def system(self):
        """Return the RKRigSystem handled by this adapter."""

    @abstractmethod
    def detect(self, selected_nodes: Sequence[str]) -> RKRigDetection:
        """Inspect selected Maya nodes and report whether this adapter applies."""

    @abstractmethod
    def describe(self, character_root: str) -> RKCharacterRig:
        """Build a normalized character report without modifying the rig."""

    @abstractmethod
    def list_poses(self, character_root: str) -> Tuple[RKPoseReference, ...]:
        """Return reusable pose references available for the character."""

    @abstractmethod
    def capture_pose(
        self,
        character_root: str,
        pose_name: str,
        semantic_name: str = "",
        is_export_pose: bool = False,
    ) -> RKPoseReference:
        """Capture the current rig state under the adapter's pose semantics."""

    @abstractmethod
    def apply_pose(
        self,
        character_root: str,
        pose: RKPoseReference,
    ) -> None:
        """Apply a captured pose without changing the rig structure."""

    def find_pose(
        self,
        character_root: str,
        name: str = "",
        semantic_name: str = "",
        export_pose: bool = False,
    ) -> RKPoseReference:
        """Return the unique pose matching the requested identity."""
        matches = [
            pose for pose in self.list_poses(character_root)
            if (not name or pose.name == name)
            and (not semantic_name or pose.semantic_name == semantic_name)
            and (not export_pose or pose.is_export_pose)
        ]
        if not matches:
            raise LookupError("No matching RawKee pose was found.")
        if len(matches) > 1:
            raise ValueError(
                "Pose query matched multiple poses: {}".format(
                    ", ".join(pose.name for pose in matches)
                )
            )
        return matches[0]

    def apply_export_pose(self, character_root: str) -> RKPoseReference:
        """Apply the character's single designated X3D export pose."""
        pose = self.find_pose(character_root, export_pose=True)
        self.apply_pose(character_root, pose)
        return pose

    @abstractmethod
    def validate(
        self,
        character: RKCharacterRig,
    ) -> Tuple[str, ...]:
        """Return actionable export warnings and validation errors."""


@dataclass(frozen=True)
class RKRigDetectionReport:
    selected: RKRigDetection
    candidates: Tuple[RKRigDetection, ...]

    @property
    def is_ambiguous(self):
        return self.selected.status == RKDetectionStatus.AMBIGUOUS

    def to_dict(self):
        return {
            "selected": self.selected.to_dict(),
            "candidates": [
                candidate.to_dict() for candidate in self.candidates
            ],
            "ambiguous": self.is_ambiguous,
        }


class RKRigAdapterRegistry:
    """Runs adapters in priority order and resolves ambiguous detections."""

    # Evidence that comes from the vendor's own metadata or markers, not from
    # bone or node names that other rigs can share.
    _EXPLICIT_VENDOR_EVIDENCE = frozenset((
        "advanced_skeleton_marker",
        "mgear_is_rig",
        "cloudrig_metadata",
        "blenrig_markers",
        "human_generator_metadata",
        "cc_iclone_metadata",
    ))

    def _has_explicit_evidence(self, detection):
        return any(
            evidence.code in self._EXPLICIT_VENDOR_EVIDENCE
            for evidence in detection.evidence
        )

    def __init__(self, adapters=()):
        self._adapters = []
        for adapter in adapters:
            self.register(adapter)

    def register(self, adapter):
        if not isinstance(adapter, RKRigAdapter):
            raise TypeError("adapter must implement RKRigAdapter")
        self._adapters = [
            existing for existing in self._adapters
            if existing.system != adapter.system
        ] + [adapter]

    def detect(self, selected_nodes: Sequence[str]) -> RKRigDetectionReport:
        candidates = []
        for adapter in self._adapters:
            detection = adapter.detect(selected_nodes)
            if detection.status != RKDetectionStatus.UNSUPPORTED:
                candidates.append(detection)
        # A match on vendor metadata outranks a match on shared bone names
        # at the same confidence (CloudRig and Rigify both use DEF- bones).
        candidates = tuple(sorted(
            candidates,
            key=lambda candidate: (
                self._has_explicit_evidence(candidate), candidate.confidence
            ),
            reverse=True,
        ))
        if not candidates:
            selected = RKRigDetection(
                system=RKRigSystem.UNKNOWN,
                status=RKDetectionStatus.UNSUPPORTED,
                confidence=0.0,
                warnings=("No supported rig system was detected.",),
            )
            return RKRigDetectionReport(selected, ())

        winner = candidates[0]
        has_explicit_vendor_evidence = self._has_explicit_evidence(winner)
        close_candidates = [
            candidate for candidate in candidates[1:]
            if candidate.system != winner.system
            and winner.confidence - candidate.confidence <= 0.15
        ]
        if (
            close_candidates
            and not has_explicit_vendor_evidence
            and winner.status != RKDetectionStatus.AMBIGUOUS
        ):
            selected = RKRigDetection(
                system=winner.system,
                status=RKDetectionStatus.AMBIGUOUS,
                confidence=winner.confidence,
                character_roots=winner.character_roots,
                evidence=winner.evidence,
                warnings=winner.warnings + (
                    "Multiple adapters produced similar confidence scores; "
                    "manual selection is required.",
                ),
            )
        else:
            selected = winner
        return RKRigDetectionReport(selected, candidates)

    def describe(
        self,
        selected_nodes: Sequence[str],
        detection_report: RKRigDetectionReport = None,
    ) -> RKCharacterRig:
        """Describe the uniquely selected rig without modifying it."""
        report = detection_report or self.detect(selected_nodes)
        selected = report.selected
        if selected.status == RKDetectionStatus.UNSUPPORTED:
            raise LookupError(selected.warnings[0] if selected.warnings else (
                "No supported rig system was detected."
            ))
        if selected.status == RKDetectionStatus.AMBIGUOUS:
            raise ValueError(
                "Rig selection is ambiguous; select one character or adapter."
            )
        if len(selected.character_roots) != 1:
            raise ValueError(
                "Rig selection must identify exactly one character root; got {}."
                .format(len(selected.character_roots))
            )
        adapter = self.adapter_for(selected.system)
        return adapter.describe(selected.character_roots[0])

    def adapter_for(self, system):
        for adapter in self._adapters:
            if adapter.system == system:
                return adapter
        raise KeyError("No adapter registered for {}".format(system))
