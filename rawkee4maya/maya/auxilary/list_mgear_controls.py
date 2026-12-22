"""List the controls of an mGear character rig.

Starting at the top-level mGear transform (the one with the ``is_rig``
attribute), this walks the DAG below it and collects every transform that
mGear marked as a rig control (``isCtl``).

Run it in Maya's Script Editor (Python tab) with the rig root selected:

    import list_mgear_controls
    list_mgear_controls.main()

or pass the root explicitly:

    list_mgear_controls.main("|Stormtrooper")

Headless (mayapy) use needs only maya.standalone to be initialized.
"""

import maya.cmds as cmds


def find_rig_roots():
    """Return every top-level mGear transform in the scene."""
    roots = []
    for node in cmds.ls("*.is_rig", objectsOnly=True, long=True) or []:
        if cmds.nodeType(node) != "transform":
            continue
        try:
            if cmds.getAttr(node + ".is_rig"):
                roots.append(node)
        except RuntimeError:
            continue
    return roots


def resolve_rig_root(node=None):
    """Return the mGear rig root for ``node`` or for the current selection.

    A node inside the rig resolves to the rig root above it. With no node
    and no selection, a scene that contains exactly one rig uses that rig.
    """
    if node is None:
        selected = cmds.ls(selection=True, long=True) or []
        if selected:
            node = selected[0]
    if node is None:
        roots = find_rig_roots()
        if len(roots) == 1:
            return roots[0]
        if not roots:
            raise LookupError("No mGear rig (is_rig) was found in the scene.")
        raise ValueError(
            "More than one mGear rig was found; select one: {}".format(roots)
        )

    paths = cmds.ls(node, long=True) or []
    if len(paths) != 1:
        raise LookupError("Cannot resolve a single node from {!r}.".format(node))
    current = paths[0]
    while current:
        if (
            cmds.nodeType(current) == "transform"
            and cmds.attributeQuery("is_rig", node=current, exists=True)
            and cmds.getAttr(current + ".is_rig")
        ):
            return current
        parents = cmds.listRelatives(current, parent=True, fullPath=True) or []
        current = parents[0] if parents else ""
    raise LookupError("{} is not part of an mGear rig.".format(paths[0]))


def list_controls(rig_root):
    """Walk the DAG under ``rig_root`` and return its mGear controls.

    Each entry is a dict with the control's long path, short name, its
    depth below the rig root, the mGear role and the owning component.
    Controls are returned in DAG order, parents before children.
    """
    controls = []

    def visit(node, depth):
        for child in cmds.listRelatives(
                node, children=True, type="transform", fullPath=True) or []:
            # mGear creates isCtl without setting it, so it reads False on
            # every control. The attribute's presence is the marker.
            if cmds.attributeQuery("isCtl", node=child, exists=True):
                controls.append({
                    "path": child,
                    "name": child.rsplit("|", 1)[-1],
                    "depth": depth,
                    "role": _string_attribute(child, "ctl_role"),
                    "component": _string_attribute(child, "compRoot"),
                })
            visit(child, depth + 1)

    visit(rig_root, 1)
    return controls


def _string_attribute(node, attribute):
    if not cmds.attributeQuery(attribute, node=node, exists=True):
        return ""
    try:
        value = cmds.getAttr("{}.{}".format(node, attribute))
    except RuntimeError:
        return ""
    return "" if value is None else str(value)


def main(node=None):
    """Print the controls of the mGear rig and return them as a list."""
    rig_root = resolve_rig_root(node)
    controls = list_controls(rig_root)
    print("mGear rig: {}".format(rig_root))
    print("Controls found: {}".format(len(controls)))
    for control in controls:
        print("  {}".format(control["path"]))
    return controls


if __name__ == "__main__":
    main()
