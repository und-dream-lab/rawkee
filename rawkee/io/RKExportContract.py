"""Shared, DCC-independent contracts for RawKee exports."""

from collections import Counter
from dataclasses import dataclass
import os

from x3d.x3d import _X3DGeometryNode
from x3d import GaussianSplats


@dataclass(frozen=True)
class ExportPaths:
    project: str = ""
    images: str = "images/"
    audio: str = "audio/"
    inline: str = "inline/"
    materialx: str = "mtlx/"

    def resolve_directories(self, output_path):
        """Resolve every relative export media path beside the output file."""
        base = os.path.dirname(os.path.abspath(output_path))
        return {
            "images": os.path.normpath(os.path.join(base, self.images)),
            "audio": os.path.normpath(os.path.join(base, self.audio)),
            "inline": os.path.normpath(os.path.join(base, self.inline)),
            "materialx": os.path.normpath(os.path.join(base, self.materialx)),
        }


@dataclass(frozen=True)
class GeometryOptions:
    normal_mode: int = 0
    crease_angle: float = 0.0
    color_mode: int = 0
    force_triangles: bool = False
    export_tangents: bool = False
    decimal_places: int = 6


@dataclass(frozen=True)
class HAnimOptions:
    export_sites: bool = False
    maximum_influences: int = 0


@dataclass(frozen=True)
class ExportOptions:
    source: str
    paths: ExportPaths
    geometry: GeometryOptions
    hanim: HAnimOptions
    consolidate_media: bool = True
    export_metadata: bool = True
    export_animations: bool = True
    encoding: str = "x3d"

    @classmethod
    def from_mapping(cls, source, values):
        """Normalize the common Maya optionVar and Blender PropertyGroup fields."""
        def path_value(name, default):
            value = values.get(name)
            return default if value is None else str(value)

        return cls(
            source=source,
            paths=ExportPaths(
                project=path_value("project", ""),
                images=path_value("images", "images/"),
                audio=path_value("audio", "audio/"),
                inline=path_value("inline", "inline/"),
                materialx=path_value("materialx", "mtlx/"),
            ),
            geometry=GeometryOptions(
                normal_mode=int(values.get("normal_mode", 0)),
                crease_angle=float(values.get("crease_angle", 0.0)),
                color_mode=int(values.get("color_mode", 0)),
                force_triangles=bool(values.get("force_triangles", False)),
                export_tangents=bool(values.get("export_tangents", False)),
                decimal_places=int(values.get("decimal_places", 6)),
            ),
            hanim=HAnimOptions(
                export_sites=bool(values.get("export_sites", False)),
                maximum_influences=int(values.get("maximum_influences", 0)),
            ),
            consolidate_media=bool(values.get("consolidate_media", True)),
            export_metadata=bool(values.get("export_metadata", True)),
            export_animations=bool(values.get("export_animations", True)),
            encoding=str(values.get("encoding", "x3d") or "x3d"),
        )


@dataclass(frozen=True)
class Capability:
    feature: str
    maya: str
    blender: str
    notes: str = ""


CAPABILITY_MATRIX = (
    Capability("scene hierarchy", "supported", "supported"),
    Capability("selection export", "supported", "supported"),
    Capability("indexed mesh geometry", "supported", "supported"),
    Capability("normals", "supported", "supported"),
    Capability("tangents", "supported", "partial", "Blender tangent export is not implemented"),
    Capability("vertex colors", "supported", "partial"),
    Capability("UV coordinates", "supported", "supported"),
    Capability(
        "PBR materials",
        "supported",
        "partial",
        "Blender maps Principled BSDF and glTF MR, but dedicated texture/"
        "extension/version coverage is still incomplete",
    ),
    Capability(
        "MaterialX",
        "supported",
        "experimental",
        "Blender MaterialX/GLSL generation is dependency-sensitive and not "
        "covered by a dedicated end-to-end fixture",
    ),
    Capability("image textures", "supported", "supported"),
    Capability("cameras and lights", "supported", "supported"),
    Capability("audio", "supported", "supported"),
    Capability("object animation", "supported", "partial", "Blender currently samples basic transform actions"),
    Capability("HAnim", "supported", "partial"),
    Capability("Castle CGE skin", "supported", "unsupported"),
    Capability("metadata", "partial", "partial"),
    Capability("Script nodes", "supported", "unsupported"),
    Capability("X_ITE extensions", "supported", "partial"),
    Capability("XML JSON Classic encodings", "supported", "supported", "Shared RawKee serializer"),
    Capability(
        "glTF and GLB",
        "character export supported",
        "partial",
        "Maya character export/import is implemented; Blender character "
        "geometry completion still needs integration",
    ),
)


@dataclass(frozen=True)
class SceneContract:
    node_counts: dict
    root_count: int
    has_transform: bool
    has_geometry: bool
    has_appearance: bool
    has_material: bool

    def shape_signature(self):
        """Return stable structural facts suitable for Maya/Blender comparison."""
        return {
            "root_count": self.root_count,
            "has_transform": self.has_transform,
            "has_geometry": self.has_geometry,
            "has_appearance": self.has_appearance,
            "has_material": self.has_material,
            "node_counts": dict(sorted(self.node_counts.items())),
        }


def summarize_scene(document):
    """Summarize a RawKee X3D document without depending on a DCC."""
    counts = Counter()
    visited = set()
    geometry_found = False

    def walk(node):
        nonlocal geometry_found
        if node is None or id(node) in visited:
            return
        visited.add(id(node))
        if isinstance(node, (_X3DGeometryNode, GaussianSplats)):
            geometry_found = True
        node_name = node.NAME() if hasattr(node, "NAME") else type(node).__name__
        counts[node_name] += 1
        for declaration in type(node).FIELD_DECLARATIONS():
            field_name = declaration[0]
            if field_name in ("_parentNode", "_containerField"):
                continue
            try:
                value = getattr(node, field_name)
            except AttributeError:
                continue
            if isinstance(value, list):
                for child in value:
                    if hasattr(child, "FIELD_DECLARATIONS"):
                        walk(child)
            elif hasattr(value, "FIELD_DECLARATIONS"):
                walk(value)

    roots = list(document.Scene.children) if document and document.Scene else []
    for root in roots:
        walk(root)

    return SceneContract(
        node_counts=dict(counts),
        root_count=len(roots),
        has_transform=bool(counts["Transform"] or counts["Group"]),
        has_geometry=geometry_found,
        has_appearance=bool(counts["Appearance"]),
        has_material=bool(
            counts["Material"]
            or counts["PhysicalMaterial"]
            or counts["TwoSidedMaterial"]
            or counts["UnlitMaterial"]
        ),
    )
