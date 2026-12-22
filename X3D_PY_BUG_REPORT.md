# x3d.py Bug Report: HAnim Internal Node References

## Summary

In `x3d==4.0.65.8`, `HAnimJoint.FIELD_DECLARATIONS()` and
`HAnimSite.FIELD_DECLARATIONS()` include `_humanoidNode` as an `SFNode`.

`_humanoidNode` is an internal back-reference, not an X3D scene field. Once
the HAnim hierarchy assigns its owning humanoid, a generic traversal based on
`FIELD_DECLARATIONS()` follows this node and creates a cycle:

```text
HAnimHumanoid
  -> HAnimJoint
     -> _humanoidNode
        -> HAnimHumanoid
           -> HAnimJoint
              -> ...
```

## Expected behavior

Internal implementation references should not be included among serializable
X3D field declarations, or they should be explicitly marked so serializers can
distinguish them from standard scene fields.

An HAnim node should serialize its declared standard fields without traversing
the parent/humanoid back-references.

## Actual behavior

The returned declarations include all three implementation fields:

```python
[
    # ...
    "_humanoidNode",
    "_parentNode",
    "_containerField",
]
```

The RawKee serializer observed repeated traversal of the HAnim hierarchy and
eventually raised:

```text
RecursionError: maximum recursion depth exceeded
```

Subsequent exceptions mentioning `MFFloat` or `SFString` occurred at the point
where recursion depth was exhausted. They are secondary symptoms, not separate
verified constructor-validation defects.

## Minimal reproduction

```python
from x3d.x3d import HAnimHumanoid, HAnimJoint

joint = HAnimJoint(DEF="Humanoid_humanoid_root", name="humanoid_root")
humanoid = HAnimHumanoid(
    DEF="Humanoid",
    name="Humanoid",
    skeleton=[joint],
    joints=[joint],
)

print([name for name, *_ in HAnimJoint.FIELD_DECLARATIONS()])
# Contains "_humanoidNode", "_parentNode", "_containerField"

print(joint._humanoidNode)
# References the humanoid after parent assignment in a normal HAnim hierarchy.

# A generic serializer that visits every SFNode/MFNode declaration will now
# recurse through _humanoidNode indefinitely.
```

## Suggested x3d.py fix

Exclude `_humanoidNode`, `_parentNode`, and `_containerField` from
`FIELD_DECLARATIONS()`, or mark them as Python-only/internal metadata.

At minimum, `_humanoidNode` needs treatment consistent with `_parentNode` and
`_containerField`.

## RawKee workaround

RawKee explicitly skips internal fields while using declaration-driven
serialization:

```python
if field_name in (
    "IS", "_humanoidNode", "_parentNode", "_containerField"
):
    continue
```

## Environment

- x3d.py package: `4.0.65.8`
- Maya: Autodesk Maya 2027
- Python: Maya 2027 embedded Python 3.13
- Serialization format: X3D XML
- Affected nodes: `HAnimJoint`, `HAnimSite`

## Classification

This is a field-introspection/serialization cycle issue. Constructors and
normal direct HAnim object creation were verified to work; the failure appears
when a generic serializer treats internal back-references as authored X3D
fields.
