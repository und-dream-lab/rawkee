"""Blender rig adapter registry and JSON report."""

import json

import bpy

from rawkee.rig.RKRigAdapter import RKRigAdapterRegistry
from rawkee4blender.blender.RKGenericRigAdapter import (
    RKGenericBlenderRigAdapter,
)
from rawkee4blender.blender.RKRigifyAdapter import RKRigifyRigAdapter
from rawkee4blender.blender.RKAdvancedSkeletonAdapter import (
    RKAdvancedSkeletonBlenderAdapter,
)
from rawkee4blender.blender.RKCloudRigAdapter import RKCloudRigAdapter
from rawkee4blender.blender.RKAutoRigProAdapter import (
    RKAutoRigProRigAdapter,
)
from rawkee4blender.blender.RKBlenRigAdapter import RKBlenRigAdapter
from rawkee4blender.blender.RKMixamoAdapter import RKMixamoRigAdapter
from rawkee4blender.blender.RKHumanGeneratorAdapter import (
    RKHumanGeneratorRigAdapter,
)
from rawkee4blender.blender.RKCCiCloneAdapter import RKCCiCloneRigAdapter


def default_registry():
    return RKRigAdapterRegistry((
        RKAdvancedSkeletonBlenderAdapter(),
        RKCloudRigAdapter(),
        RKAutoRigProRigAdapter(),
        RKBlenRigAdapter(),
        RKMixamoRigAdapter(),
        RKHumanGeneratorRigAdapter(),
        RKCCiCloneRigAdapter(),
        RKRigifyRigAdapter(),
        RKGenericBlenderRigAdapter(),
    ))


def rig_report(selected_nodes=None):
    if selected_nodes is None:
        selected_nodes = [
            obj.name for obj in bpy.context.selected_objects
        ]
    registry = default_registry()
    report = registry.detect(selected_nodes)
    data = report.to_dict()
    if not report.is_ambiguous and report.selected.character_roots:
        data["character"] = registry.describe(
            selected_nodes, report
        ).to_dict()
    return data


def print_rig_report(selected_nodes=None):
    text = json.dumps(rig_report(selected_nodes), indent=2, sort_keys=True)
    print(text)
    return text
