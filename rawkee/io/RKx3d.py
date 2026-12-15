"""RawKee X3D node layer built on the official PyPI x3d package.

The standard X3D 4.1 draft node model is re-exported from x3d. RawKee-only
Castle Game Engine, X_ITE, and X3DOM nodes live here as extensions of that
upstream model.
"""

from importlib.metadata import version as _package_version

X3D_PACKAGE_VERSION = "4.0.65.8"

try:
    _installed_x3d_version = _package_version("x3d")
    if _installed_x3d_version != X3D_PACKAGE_VERSION:
        raise RuntimeError(
            "RawKee requires x3d=={}; installed version is {}. "
            "Re-run the RawKee installer.".format(
                X3D_PACKAGE_VERSION, _installed_x3d_version
            )
        )
    from x3d import *
    from x3d.x3d import (
        _X3DChildNode,
        _X3DNode,
        _X3DOneSidedMaterialNode,
        _X3DSingleTextureNode,
    )
except ImportError as exc:
    raise ImportError(
        "RawKee requires the official x3d=={} package. "
        "Re-run the RawKee installer.".format(X3D_PACKAGE_VERSION)
    ) from exc


def isValidSFQuaternion(value):
    """Return whether value is exactly four numeric quaternion components."""
    if isinstance(value, SFQuaternion):
        value = value.value
    return (
        isinstance(value, (tuple, list))
        and len(value) == 4
        and all(isinstance(component, (int, float)) and not isinstance(component, bool)
                for component in value)
    )


def assertValidSFQuaternion(value):
    """Validate and return an SFQuaternion value."""
    if not isValidSFQuaternion(value):
        raise X3DTypeError(
            "{} is not a valid SFQuaternion".format(str(value)[:100])
        )
    return True


def isValidMFQuaternion(value):
    """Return whether value is a valid collection of SFQuaternion values."""
    if isinstance(value, MFQuaternion):
        value = value.value
    if isinstance(value, SFQuaternion):
        return isValidSFQuaternion(value)
    if not isinstance(value, (tuple, list)):
        return False
    if not value:
        return True
    if all(isinstance(component, (int, float)) and not isinstance(component, bool)
           for component in value):
        return len(value) % 4 == 0
    return all(isValidSFQuaternion(component) for component in value)


def assertValidMFQuaternion(value):
    """Validate and return an MFQuaternion value."""
    if not isValidMFQuaternion(value):
        raise X3DTypeError(
            "{} is not a valid MFQuaternion".format(str(value)[:100])
        )
    return True


import x3d.x3d as _upstream_x3d
_upstream_x3d.isValidSFQuaternion = isValidSFQuaternion
_upstream_x3d.assertValidSFQuaternion = assertValidSFQuaternion
_upstream_x3d.isValidMFQuaternion = isValidMFQuaternion
_upstream_x3d.assertValidMFQuaternion = assertValidMFQuaternion


_UpstreamField = field


class field(_UpstreamField):
    """Upstream field statement with strict quaternion UDF validation."""

    @_UpstreamField.value.getter
    def value(self):
        return self._value

    @value.setter
    def value(self, value):
        if self.type == 'SFQuaternion':
            assertValidSFQuaternion(value)
        elif self.type == 'MFQuaternion':
            assertValidMFQuaternion(value)
        else:
            _UpstreamField.value.fset(self, value)
            return
        self._value = value


class CGESkin(_X3DChildNode):
    """
    Skin defines Castle Game Engine character.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'Skin'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://castle-engine.io/skin'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://castle-engine.io/skin'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('inverseBindMatrices', [], FieldType.MFMatrix4f, AccessType.initializeOnly, 'CGESkin'),
        ('shapes',              [], FieldType.MFNode,     AccessType.initializeOnly, 'CGESkin'),
        ('skeleton',          None, FieldType.SFNode,     AccessType.inputOutput,    'CGESkin'),
        ('joints',              [], FieldType.MFNode,     AccessType.initializeOnly, 'CGESkin'),
        ('DEF',                 '', FieldType.SFString,   AccessType.inputOutput, 'X3DNode'),
        ('USE',                 '', FieldType.SFString,   AccessType.inputOutput, 'X3DNode'),
        ('class_',              '', FieldType.SFString,   AccessType.inputOutput, 'X3DNode'),
        ('id_',                 '', FieldType.SFString,   AccessType.inputOutput, 'X3DNode'),
        ('style_',              '', FieldType.SFString,   AccessType.inputOutput, 'X3DNode'),
        ('IS',                None, FieldType.SFNode,     AccessType.inputOutput, 'X3DNode'),
        ('metadata',          None, FieldType.SFNode,     AccessType.inputOutput, 'X3DNode')]
        
    def __init__(self, DEF='', USE='', class_='', id_='', style_='', IS=None, metadata=None, inverseBindMatrices=None, shapes=None, skeleton=None, joints=None):
        # fields for _X3DNode only
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata)
        self.inverseBindMatrices = inverseBindMatrices
        self.shapes   = shapes
        self.skeleton = skeleton
        self.joints   = joints
    
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
        
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
        
    @property # getter - - - - - - - - - -
    def inverseBindMatrices(self):
        """inverseBindMatrices specifies an arbitrary collection of matrix inverseBindMatricess that will be passed to the shader as per-vertex information."""
        return self.__inverseBindMatrices
    @inverseBindMatrices.setter
    def inverseBindMatrices(self, inverseBindMatrices):
        if  inverseBindMatrices is None:
            inverseBindMatrices = MFMatrix4f.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set inverseBindMatrices to .DEFAULT_VALUE()=' + str(MFMatrix4f.DEFAULT_VALUE()))
        assertValidMFMatrix4f(inverseBindMatrices)
        self.__inverseBindMatrices = inverseBindMatrices

    @property # getter - - - - - - - - - -
    def shapes(self):
        """[Shapes] Multiple Shape nodes that serve as the Chracter meshes."""
        return self.__shapes
    @shapes.setter
    def shapes(self, shapes):
        if  shapes is None:
            shapes = MFNode.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(MFNode.DEFAULT_VALUE()))
        assertValidMFNode(shapes)
        self.__shapes = shapes

    @property # getter - - - - - - - - - -
    def skeleton(self):
        """[X3DGroupingNode] Single grouping node (Transform or HAnimJoint)"""
        return self.__skeleton
    @skeleton.setter
    def skeleton(self, skeleton):
        if  skeleton is None:
            skeleton = None  # default
        assertValidSFNode(skeleton)
        if not skeleton is None and not isinstance(skeleton, (Transform, HAnimJoint, ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(skeleton) + ' does not match required node type (Transform,HAnimJoint,ProtoInstance) and is invalid')
        self.__skeleton = skeleton

    @property # getter - - - - - - - - - -
    def joints(self):
        """[Transform/HAnimJoint nodes] list of joint nodes found in the decendents of Character's skeleton field."""
        return self.__joints
    @joints.setter
    def joints(self, joints):
        if  joints is None:
            joints = MFNode.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(MFNode.DEFAULT_VALUE()))
        assertValidMFNode(joints)
        self.__joints = joints

    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.shapes or self.skeleton or self.joints or self.IS or self.metadata

class CGEIndexedFaceSet(IndexedFaceSet):
    """
    IndexedFaceSet defines polygons using index lists corresponding to vertex coordinates.
    Extends IndexedFaceSet with skinning attributes (skinJoints0/1, skinWeights0/1).
    """
    @classmethod
    def NAME(cls): return super().NAME()
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return super().FIELD_DECLARATIONS() + [
        ('skinJoints0', [], FieldType.MFInt32, AccessType.initializeOnly, 'IndexedFaceSet'),
        ('skinJoints1', [], FieldType.MFInt32, AccessType.initializeOnly, 'IndexedFaceSet'),
        ('skinWeights0', [], FieldType.MFVec4f, AccessType.initializeOnly, 'IndexedFaceSet'),
        ('skinWeights1', [], FieldType.MFVec4f, AccessType.initializeOnly, 'IndexedFaceSet')]
    def __init__(self,
        DEF='',
        USE='',
        class_='',
        id_='',
        style_='',
        IS=None,
        metadata=None,
        ccw=True,
        colorIndex=None,
        colorPerVertex=True,
        convex=True,
        coordIndex=None,
        creaseAngle=0,
        normalIndex=None,
        normalPerVertex=True,
        solid=True,
        texCoordIndex=None,
        color=None,
        coord=None,
        fogCoord=None,
        normal=None,
        tangent=None,
        texCoord=None,
        attrib=None,
        skinJoints0=None,
        skinJoints1=None,
        skinWeights0=None,
        skinWeights1=None):
        # if _DEBUG: print('...DEBUG... in ConcreteNode CGEIndexedFaceSet __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(
            ccw=ccw,
            colorIndex=colorIndex,
            colorPerVertex=colorPerVertex,
            convex=convex,
            coordIndex=coordIndex,
            creaseAngle=creaseAngle,
            normalIndex=normalIndex,
            normalPerVertex=normalPerVertex,
            solid=solid,
            texCoordIndex=texCoordIndex,
            color=color,
            coord=coord,
            fogCoord=fogCoord,
            normal=normal,
            tangent=tangent,
            texCoord=texCoord,
            attrib=attrib,
            DEF=DEF,
            USE=USE,
            IS=IS,
            metadata=metadata,
            class_=class_,
            id_=id_,
            style_=style_)
        self.skinJoints0 = skinJoints0
        self.skinJoints1 = skinJoints1
        self.skinWeights0 = skinWeights0
        self.skinWeights1 = skinWeights1
    @property # getter - - - - - - - - - -
    def skinJoints0(self):
        """[0,+infinity) coordIndex indices provide the order in which coordinates are applied to construct each polygon face."""
        return self.__skinJoints0
    @skinJoints0.setter
    def skinJoints0(self, skinJoints0):
        if  skinJoints0 is None:
            skinJoints0 = MFInt32.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(MFInt32.DEFAULT_VALUE()))
        assertValidMFInt32(skinJoints0)
        assertGreaterThanEquals('skinJoints0', skinJoints0, 0)
        self.__skinJoints0 = skinJoints0
    @property # getter - - - - - - - - - -
    def skinJoints1(self):
        """[0,+infinity) coordIndex indices provide the order in which coordinates are applied to construct each polygon face."""
        return self.__skinJoints1
    @skinJoints1.setter
    def skinJoints1(self, skinJoints1):
        if  skinJoints1 is None:
            skinJoints1 = MFInt32.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(MFInt32.DEFAULT_VALUE()))
        assertValidMFInt32(skinJoints1)
        assertGreaterThanEquals('skinJoints1', skinJoints1, 0)
        self.__skinJoints1 = skinJoints1
    @property # getter - - - - - - - - - -
    def skinWeights0(self):
        """[0,1.0) coordIndex indices provide the order in which coordinates are applied to construct each polygon face."""
        return self.__skinWeights0
    @skinWeights0.setter
    def skinWeights0(self, skinWeights0):
        if  skinWeights0 is None:
            skinWeights0 = MFVec4f.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(MFInt32.DEFAULT_VALUE()))
        assertValidMFVec4f(skinWeights0)
        assertGreaterThanEquals('skinWeights0', skinWeights0, 0.0)
        assertLessThanEquals('skinWeights0', skinWeights0, 1.0)
        self.__skinWeights0 = skinWeights0
    @property # getter - - - - - - - - - -
    def skinWeights1(self):
        """[0,1.0) coordIndex indices provide the order in which coordinates are applied to construct each polygon face."""
        return self.__skinWeights1
    @skinWeights1.setter
    def skinWeights1(self, skinWeights1):
        if  skinWeights1 is None:
            skinWeights1 = MFVec4f.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(MFInt32.DEFAULT_VALUE()))
        assertValidMFVec4f(skinWeights1)
        assertGreaterThanEquals('skinWeights1', skinWeights1, 0.0)
        assertLessThanEquals('skinWeights1', skinWeights1, 1.0)
        self.__skinWeights1 = skinWeights1

    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return super().hasChild() or self.tangent

class CGEIndexedTriangleSet(IndexedTriangleSet):
    """
    IndexedTriangleSet is a geometry node containing a Coordinate|CoordinateDouble node, and can also contain Color|ColorRGBA, Normal and TextureCoordinate nodes.
    Extends IndexedTriangleSet with skinning attributes (skinJoints0/1, skinWeights0/1).
    """
    @classmethod
    def NAME(cls): return super().NAME()
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return super().FIELD_DECLARATIONS() + [
        ('skinJoints0', [], FieldType.MFInt32, AccessType.initializeOnly, 'IndexedTriangleSet'),
        ('skinJoints1', [], FieldType.MFInt32, AccessType.initializeOnly, 'IndexedTriangleSet'),
        ('skinWeights0', [], FieldType.MFVec4f, AccessType.initializeOnly, 'IndexedTriangleSet'),
        ('skinWeights1', [], FieldType.MFVec4f, AccessType.initializeOnly, 'IndexedTriangleSet')]
    def __init__(self,
        ccw=True,
        colorPerVertex=True,
        index=None,
        normalPerVertex=True,
        solid=True,
        color=None,
        coord=None,
        fogCoord=None,
        normal=None,
        tangent=None,
        texCoord=None,
        attrib=None,
        skinJoints0=None,
        skinJoints1=None,
        skinWeights0=None,
        skinWeights1=None,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode CGEIndexedTriangleSet __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(
            ccw=ccw,
            colorPerVertex=colorPerVertex,
            index=index,
            normalPerVertex=normalPerVertex,
            solid=solid,
            color=color,
            coord=coord,
            fogCoord=fogCoord,
            normal=normal,
            tangent=tangent,
            texCoord=texCoord,
            attrib=attrib,
            DEF=DEF,
            USE=USE,
            IS=IS,
            metadata=metadata,
            class_=class_,
            id_=id_,
            style_=style_)
        self.skinJoints0 = skinJoints0
        self.skinJoints1 = skinJoints1
        self.skinWeights0 = skinWeights0
        self.skinWeights1 = skinWeights1
    @property # getter - - - - - - - - - -
    def skinJoints0(self):
        """[0,+infinity) coordIndex indices provide the order in which coordinates are applied to construct each polygon face."""
        return self.__skinJoints0
    @skinJoints0.setter
    def skinJoints0(self, skinJoints0):
        if  skinJoints0 is None:
            skinJoints0 = MFInt32.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(MFInt32.DEFAULT_VALUE()))
        assertValidMFInt32(skinJoints0)
        assertGreaterThanEquals('skinJoints0', skinJoints0, 0)
        self.__skinJoints0 = skinJoints0
    @property # getter - - - - - - - - - -
    def skinJoints1(self):
        """[0,+infinity) coordIndex indices provide the order in which coordinates are applied to construct each polygon face."""
        return self.__skinJoints1
    @skinJoints1.setter
    def skinJoints1(self, skinJoints1):
        if  skinJoints1 is None:
            skinJoints1 = MFInt32.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(MFInt32.DEFAULT_VALUE()))
        assertValidMFInt32(skinJoints1)
        assertGreaterThanEquals('skinJoints1', skinJoints1, 0)
        self.__skinJoints1 = skinJoints1
    @property # getter - - - - - - - - - -
    def skinWeights0(self):
        """[0,1.0) coordIndex indices provide the order in which coordinates are applied to construct each polygon face."""
        return self.__skinWeights0
    @skinWeights0.setter
    def skinWeights0(self, skinWeights0):
        if  skinWeights0 is None:
            skinWeights0 = MFVec4f.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(MFInt32.DEFAULT_VALUE()))
        assertValidMFVec4f(skinWeights0)
        assertGreaterThanEquals('skinWeights0', skinWeights0, 0.0)
        assertLessThanEquals('skinWeights0', skinWeights0, 1.0)
        self.__skinWeights0 = skinWeights0
    @property # getter - - - - - - - - - -
    def skinWeights1(self):
        """[0,1.0) coordIndex indices provide the order in which coordinates are applied to construct each polygon face."""
        return self.__skinWeights1
    @skinWeights1.setter
    def skinWeights1(self, skinWeights1):
        if  skinWeights1 is None:
            skinWeights1 = MFVec4f.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(MFInt32.DEFAULT_VALUE()))
        assertValidMFVec4f(skinWeights1)
        assertGreaterThanEquals('skinWeights1', skinWeights1, 0.0)
        assertLessThanEquals('skinWeights1', skinWeights1, 1.0)
        self.__skinWeights1 = skinWeights1

    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return super().hasChild() or self.tangent

class _X3DMaterialExtensionNode(_X3DNode):
    """
    Add extensions to material nodes.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Abstract Type class. """
        return '_X3DMaterialExtensionNode'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'NA - Aaron does not have this infomration'

class PhysicalMaterialExt(PhysicalMaterial):
    """
    PhysicalMaterialExt specifies surface rendering properties for associated geometry nodes with an additional 'extensions' field.
    Extends PhysicalMaterial with the extensions MFNode field.
    """
    @classmethod
    def NAME(cls): return super().NAME()
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return super().FIELD_DECLARATIONS() + [
        ('extensions', [], FieldType.MFNode, AccessType.inputOutput, 'PhysicalMaterialExt')]
    def __init__(self,
        baseColor=(1, 1, 1),
        baseTextureMapping='',
        emissiveColor=(0, 0, 0),
        emissiveTextureMapping='',
        metallic=1,
        metallicRoughnessTextureMapping='',
        normalScale=1,
        normalTextureMapping='',
        occlusionStrength=1,
        occlusionTextureMapping='',
        roughness=1,
        transparency=0,
        baseTexture=None,
        emissiveTexture=None,
        extensions=None,
        metallicRoughnessTexture=None,
        normalTexture=None,
        occlusionTexture=None,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode PhysicalMaterialExt __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(
            baseColor=baseColor,
            baseTextureMapping=baseTextureMapping,
            emissiveColor=emissiveColor,
            emissiveTextureMapping=emissiveTextureMapping,
            metallic=metallic,
            metallicRoughnessTextureMapping=metallicRoughnessTextureMapping,
            normalScale=normalScale,
            normalTextureMapping=normalTextureMapping,
            occlusionStrength=occlusionStrength,
            occlusionTextureMapping=occlusionTextureMapping,
            roughness=roughness,
            transparency=transparency,
            baseTexture=baseTexture,
            emissiveTexture=emissiveTexture,
            metallicRoughnessTexture=metallicRoughnessTexture,
            normalTexture=normalTexture,
            occlusionTexture=occlusionTexture,
            DEF=DEF,
            USE=USE,
            IS=IS,
            metadata=metadata,
            class_=class_,
            id_=id_,
            style_=style_)
        self.extensions = extensions
    @property # getter - - - - - - - - - -
    def extensions(self):
        """[X3DMaterialExtensionNode] - stuff."""
        return self.__extensions
    @extensions.setter
    def extensions(self, extensions):
        if  extensions is None:
            extensions = MFNode.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(MFNode.DEFAULT_VALUE()))
        assertValidMFNode(extensions)
        self.__extensions = extensions
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return super().hasChild() or (len(self.extensions) > 0)

class AnisotropyMaterialExtension(_X3DMaterialExtensionNode):
    """
    AnisotropyMaterialExtension only works with X_ITE, hopefully other viewers ignore it.
    Adds Anisotropy to PhysicalMaterial nodes.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'AnisotropyMaterialExtension'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://create3000.github.io/x_ite/components/x-ite/anisotropymaterialextension/'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://create3000.github.io/x_ite/components/x-ite/anisotropymaterialextension/'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('anisotropyStrength', 0.0, FieldType.SFFloat, AccessType.inputOutput, 'AnisotropyMaterialExtension'),
        ('anisotropyRotation', 0.0, FieldType.SFFloat, AccessType.inputOutput, 'AnisotropyMaterialExtension'),
        ('anisotropyTextureMapping', '', FieldType.SFString, AccessType.inputOutput, 'AnisotropyMaterialExtension'),
        ('anisotropyTexture', None, FieldType.SFNode, AccessType.inputOutput, 'AnisotropyMaterialExtension'),
        ('DEF', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('USE', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('IS', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('metadata', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('class_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('id_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('style_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode')]
    def __init__(self,
        anisotropyStrength=0.0,
        anisotropyRotation=0.0,
        anisotropyTextureMapping='',
        anisotropyTexture=None,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode Group __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata) # fields for _X3DNode only
        self.anisotropyStrength = anisotropyStrength
        self.anisotropyRotation = anisotropyRotation
        self.anisotropyStrength = anisotropyStrength
        self.anisotropyRotation = anisotropyRotation
        self.id_ = id_
        self.style_ = style_
    @property # getter - - - - - - - - - -
    def anisotropyStrength(self):
        """The anisotropyStrength defines ior for PhysicalMaterial nodes."""
        return self.__anisotropyStrength
    @anisotropyStrength.setter
    def anisotropyStrength(self, anisotropyStrength):
        if  anisotropyStrength is None:
            anisotropyStrength = 0.0 # default
        assertValidSFFloat(anisotropyStrength)
        assertNonNegative('anisotropyStrength', anisotropyStrength)
        self.__anisotropyStrength = anisotropyStrength
    @property # getter - - - - - - - - - -
    def anisotropyRotation(self):
        """The anisotropyRotation defines ior for PhysicalMaterial nodes."""
        return self.__anisotropyRotation
    @anisotropyRotation.setter
    def anisotropyRotation(self, anisotropyRotation):
        if  anisotropyRotation is None:
            anisotropyRotation = 0.0 # default
        assertValidSFFloat(anisotropyRotation)
        self.__anisotropyRotation = anisotropyRotation
    @property # getter - - - - - - - - - -
    def anisotropyTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__anisotropyTextureMapping
    @anisotropyTextureMapping.setter
    def anisotropyTextureMapping(self, anisotropyTextureMapping):
        if  anisotropyTextureMapping is None:
            anisotropyTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(anisotropyTextureMapping)
        self.__anisotropyTextureMapping = anisotropyTextureMapping
    @property # getter - - - - - - - - - -
    def anisotropyTexture(self):
        """[X3DSingleTextureNode] When applying ambientIntensity for this material node, the contained texture provides Physically Based Rendering (PBR) modulation for each pixel."""
        return self.__anisotropyTexture
    @anisotropyTexture.setter
    def anisotropyTexture(self, anisotropyTexture):
        if  anisotropyTexture is None:
            anisotropyTexture = None  # default
        assertValidSFNode(anisotropyTexture)
        if not anisotropyTexture is None and not isinstance(anisotropyTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(anisotropyTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__anisotropyTexture = anisotropyTexture
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.IS or self.metadata

class ClearcoatMaterialExtension(_X3DMaterialExtensionNode):
    """
    ClearcoatMaterialExtension only works with X_ITE, hopefully other viewers ignore it.
    Adds Transmission/Transparency to PhysicalMaterial nodes.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'ClearcoatMaterialExtension'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://create3000.github.io/x_ite/components/x-ite/clearcoatmaterialextension/'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://create3000.github.io/x_ite/components/x-ite/clearcoatmaterialextension/'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('clearcoat', 0.0, FieldType.SFFloat, AccessType.inputOutput, 'ClearcoatMaterialExtension'),
        ('clearcoatTextureMapping', '', FieldType.SFString, AccessType.inputOutput, 'ClearcoatMaterialExtension'),
        ('clearcoatTexture', None, FieldType.SFNode, AccessType.inputOutput, 'ClearcoatMaterialExtension'),
        ('clearcoatRoughness', 0.0, FieldType.SFFloat, AccessType.inputOutput, 'ClearcoatMaterialExtension'),
        ('clearcoatRoughnessTextureMapping', '', FieldType.SFString, AccessType.inputOutput, 'ClearcoatMaterialExtension'),
        ('clearcoatRoughnessTexture', None, FieldType.SFNode, AccessType.inputOutput, 'ClearcoatMaterialExtension'),
        ('clearcoatNormalTextureMapping', '', FieldType.SFString, AccessType.inputOutput, 'ClearcoatMaterialExtension'),
        ('clearcoatNormalTexture', None, FieldType.SFNode, AccessType.inputOutput, 'ClearcoatMaterialExtension'),
        ('DEF', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('USE', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('IS', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('metadata', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('class_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('id_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('style_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode')]
    def __init__(self,
        clearcoat=0.0,
        clearcoatTextureMapping="",
        clearcoatTexture=None,
        clearcoatRoughness=0.0,
        clearcoatRoughnessTextureMapping="",
        clearcoatRoughnessTexture=None,
        clearcoatNormalTextureMapping="",
        clearcoatNormalTexture=None,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode Group __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata) # fields for _X3DNode only
        self.clearcoat = clearcoat
        self.clearcoatTextureMapping = clearcoatTextureMapping
        self.clearcoatTexture = clearcoatTexture
        self.clearcoatRoughness = clearcoatRoughness
        self.clearcoatRoughnessTextureMapping = clearcoatRoughnessTextureMapping
        self.clearcoatRoughnessTexture = clearcoatRoughnessTexture
        self.clearcoatNormalTextureMapping = clearcoatNormalTextureMapping
        self.clearcoatNormalTexture = clearcoatNormalTexture
        self.id_ = id_
        self.style_ = style_
    @property # getter - - - - - - - - - -
    def clearcoat(self):
        """The clearcoat - NA -  PhysicalMaterial nodes."""
        return self.__clearcoat
    @clearcoat.setter
    def clearcoat(self, clearcoat):
        if  clearcoat is None:
            clearcoat = 0.0 # default
        assertValidSFFloat(clearcoat)
        assertNonNegative('clearcoat', clearcoat)
        self.__clearcoat = clearcoat
    @property # getter - - - - - - - - - -
    def clearcoatTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__clearcoatTextureMapping
    @clearcoatTextureMapping.setter
    def clearcoatTextureMapping(self, clearcoatTextureMapping):
        if  clearcoatTextureMapping is None:
            clearcoatTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(clearcoatTextureMapping)
        self.__clearcoatTextureMapping = clearcoatTextureMapping
    @property # getter - - - - - - - - - -
    def clearcoatTexture(self):
        """[X3DSingleTextureNode] - IDK."""
        return self.__clearcoatTexture
    @clearcoatTexture.setter
    def clearcoatTexture(self, clearcoatTexture):
        if  clearcoatTexture is None:
            clearcoatTexture = None  # default
        assertValidSFNode(clearcoatTexture)
        if not clearcoatTexture is None and not isinstance(clearcoatTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(clearcoatTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__clearcoatTexture = clearcoatTexture
    @property # getter - - - - - - - - - -
    def clearcoatRoughness(self):
        """The clearcoatRoughness - NA -  PhysicalMaterial nodes."""
        return self.__clearcoatRoughness
    @clearcoatRoughness.setter
    def clearcoatRoughness(self, clearcoatRoughness):
        if  clearcoatRoughness is None:
            clearcoatRoughness = 0.0 # default
        assertValidSFFloat(clearcoatRoughness)
        assertNonNegative('clearcoatRoughness', clearcoatRoughness)
        self.__clearcoatRoughness = clearcoatRoughness
    @property # getter - - - - - - - - - -
    def clearcoatRoughnessTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__clearcoatRoughnessTextureMapping
    @clearcoatRoughnessTextureMapping.setter
    def clearcoatRoughnessTextureMapping(self, clearcoatRoughnessTextureMapping):
        if  clearcoatRoughnessTextureMapping is None:
            clearcoatRoughnessTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(clearcoatRoughnessTextureMapping)
        self.__clearcoatRoughnessTextureMapping = clearcoatRoughnessTextureMapping
    @property # getter - - - - - - - - - -
    def clearcoatRoughnessTexture(self):
        """[X3DSingleTextureNode] - IDK."""
        return self.__clearcoatRoughnessTexture
    @clearcoatRoughnessTexture.setter
    def clearcoatRoughnessTexture(self, clearcoatRoughnessTexture):
        if  clearcoatRoughnessTexture is None:
            clearcoatRoughnessTexture = None  # default
        assertValidSFNode(clearcoatRoughnessTexture)
        if not clearcoatRoughnessTexture is None and not isinstance(clearcoatRoughnessTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(clearcoatRoughnessTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__clearcoatRoughnessTexture = clearcoatRoughnessTexture
    @property # getter - - - - - - - - - -
    def clearcoatNormalTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__clearcoatNormalTextureMapping
    @clearcoatNormalTextureMapping.setter
    def clearcoatNormalTextureMapping(self, clearcoatNormalTextureMapping):
        if  clearcoatNormalTextureMapping is None:
            clearcoatNormalTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(clearcoatNormalTextureMapping)
        self.__clearcoatNormalTextureMapping = clearcoatNormalTextureMapping
    @property # getter - - - - - - - - - -
    def clearcoatNormalTexture(self):
        """[X3DSingleTextureNode] - IDK."""
        return self.__clearcoatNormalTexture
    @clearcoatNormalTexture.setter
    def clearcoatNormalTexture(self, clearcoatNormalTexture):
        if  clearcoatNormalTexture is None:
            clearcoatNormalTexture = None  # default
        assertValidSFNode(clearcoatNormalTexture)
        if not clearcoatNormalTexture is None and not isinstance(clearcoatNormalTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(clearcoatNormalTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__clearcoatNormalTexture = clearcoatNormalTexture
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.IS or self.metadata

class DiffuseTransmissionMaterialExtension(_X3DMaterialExtensionNode):
    """
    DiffuseTransmissionMaterialExtension only works with X_ITE, hopefully other viewers ignore it.
    Adds Transmission/Transparency to PhysicalMaterial nodes.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'DiffuseTransmissionMaterialExtension'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://create3000.github.io/x_ite/components/x-ite/diffusetransmissionmaterialextension/'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://create3000.github.io/x_ite/components/x-ite/diffusetransmissionmaterialextension/'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('diffuseTransmission', 0.0, FieldType.SFFloat, AccessType.inputOutput, 'DiffuseTransmissionMaterialExtension'),
        ('diffuseTransmissionTextureMapping', '', FieldType.SFString, AccessType.inputOutput, 'DiffuseTransmissionMaterialExtension'),
        ('diffuseTransmissionTexture', None, FieldType.SFNode, AccessType.inputOutput, 'DiffuseTransmissionMaterialExtension'),
        ('diffuseTransmissionColor', (1.0, 1.0, 1.0), FieldType.SFColor, AccessType.inputOutput, 'DiffuseTransmissionMaterialExtension'),
        ('diffuseTransmissionColorTextureMapping', '', FieldType.SFString, AccessType.inputOutput, 'DiffuseTransmissionMaterialExtension'),
        ('diffuseTransmissionColorTexture', None, FieldType.SFNode, AccessType.inputOutput, 'DiffuseTransmissionMaterialExtension'),
        ('DEF', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('USE', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('IS', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('metadata', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('class_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('id_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('style_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode')]
    def __init__(self,
        diffuseTransmission=0.0,
        diffuseTransmissionTextureMapping="",
        diffuseTransmissionTexture=None,
        diffuseTransmissionColor=(1.0, 1.0, 1.0),
        diffuseTransmissionColorTextureMapping="",
        diffuseTransmissionColorTexture=None,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode Group __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata) # fields for _X3DNode only
        self.diffuseTransmission = diffuseTransmission
        self.diffuseTransmissionTextureMapping = diffuseTransmissionTextureMapping
        self.diffuseTransmissionTexture = diffuseTransmissionTexture
        self.diffuseTransmissionColor   = diffuseTransmissionColor
        self.diffuseTransmissionColorTextureMapping = diffuseTransmissionColorTextureMapping
        self.diffuseTransmissionColorTexture = diffuseTransmissionColorTexture
        self.id_ = id_
        self.style_ = style_
    @property # getter - - - - - - - - - -
    def diffuseTransmission(self):
        """The specualr - NA -  PhysicalMaterial nodes."""
        return self.__diffuseTransmission
    @diffuseTransmission.setter
    def diffuseTransmission(self, diffuseTransmission):
        if  diffuseTransmission is None:
            diffuseTransmission = 0.0 # default
        assertValidSFFloat(diffuseTransmission)
        assertNonNegative('diffuseTransmission', diffuseTransmission)
        self.__diffuseTransmission = diffuseTransmission
    @property # getter - - - - - - - - - -
    def diffuseTransmissionTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__diffuseTransmissionTextureMapping
    @diffuseTransmissionTextureMapping.setter
    def diffuseTransmissionTextureMapping(self, diffuseTransmissionTextureMapping):
        if  diffuseTransmissionTextureMapping is None:
            diffuseTransmissionTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(diffuseTransmissionTextureMapping)
        self.__diffuseTransmissionTextureMapping = diffuseTransmissionTextureMapping
    @property # getter - - - - - - - - - -
    def diffuseTransmissionTexture(self):
        """[X3DSingleTextureNode] - IDK."""
        return self.__diffuseTransmissionTexture
    @diffuseTransmissionTexture.setter
    def diffuseTransmissionTexture(self, diffuseTransmissionTexture):
        if  diffuseTransmissionTexture is None:
            diffuseTransmissionTexture = None  # default
        assertValidSFNode(diffuseTransmissionTexture)
        if not diffuseTransmissionTexture is None and not isinstance(diffuseTransmissionTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(diffuseTransmissionTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__diffuseTransmissionTexture = diffuseTransmissionTexture
    @property # getter - - - - - - - - - -
    def diffuseTransmissionColor(self):
        """Initial starting value for this node."""
        return self.__diffuseTransmissionColor
    @diffuseTransmissionColor.setter
    def diffuseTransmissionColor(self, diffuseTransmissionColor):
        if  diffuseTransmissionColor is None:
            diffuseTransmissionColor = (1.0, 1.0, 1.0)  # default
        assertValidSFColor(diffuseTransmissionColor)
        assertZeroToOne('diffuseTransmissionColor', diffuseTransmissionColor)
        self.__diffuseTransmissionColor = diffuseTransmissionColor
    @property # getter - - - - - - - - - -
    def diffuseTransmissionColorTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__diffuseTransmissionColorTextureMapping
    @diffuseTransmissionColorTextureMapping.setter
    def diffuseTransmissionColorTextureMapping(self, diffuseTransmissionColorTextureMapping):
        if  diffuseTransmissionColorTextureMapping is None:
            diffuseTransmissionColorTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(diffuseTransmissionColorTextureMapping)
        self.__diffuseTransmissionColorTextureMapping = diffuseTransmissionColorTextureMapping
    @property # getter - - - - - - - - - -
    def diffuseTransmissionColorTexture(self):
        """[X3DSingleTextureNode] - IDK."""
        return self.__diffuseTransmissionColorTexture
    @diffuseTransmissionColorTexture.setter
    def diffuseTransmissionColorTexture(self, diffuseTransmissionColorTexture):
        if  diffuseTransmissionColorTexture is None:
            diffuseTransmissionColorTexture = None  # default
        assertValidSFNode(diffuseTransmissionColorTexture)
        if not diffuseTransmissionColorTexture is None and not isinstance(diffuseTransmissionColorTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(diffuseTransmissionColorTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__diffuseTransmissionColorTexture = diffuseTransmissionColorTexture
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.IS or self.metadata

class DispersionMaterialExtension(_X3DMaterialExtensionNode):
    """
    DispersionMaterialExtension only works with X_ITE, hopefully other viewers ignore it.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'DispersionMaterialExtension'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://create3000.github.io/x_ite/components/x-ite/dispersionmaterialextension/'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://create3000.github.io/x_ite/components/x-ite/dispersionmaterialextension/'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('dispersion', 0.0, FieldType.SFFloat, AccessType.inputOutput, 'DispersionMaterialExtension'),
        ('DEF', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('USE', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('IS', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('metadata', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('class_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('id_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('style_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode')]
    def __init__(self,
        dispersion=0.0,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode Group __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata) # fields for _X3DNode only
        self.dispersion = dispersion
        self.id_ = id_
        self.style_ = style_
    @property # getter - - - - - - - - - -
    def dispersion(self):
        """The dispersion - PhysicalMaterial nodes."""
        return self.__dispersion
    @dispersion.setter
    def dispersion(self, dispersion):
        if  dispersion is None:
            dispersion = 0.0 # default
        elif dispersion < 0.0:
            dispersion = 0.0
        assertValidSFFloat(dispersion)
        assertNonNegative('dispersion', dispersion)
        self.__dispersion = dispersion
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.IS or self.metadata

class EmissiveStrengthMaterialExtension(_X3DMaterialExtensionNode):
    """
    EmissiveStrengthMaterialExtension only works with X_ITE, hopefully other viewers ignore it.
    Adds EmissiveStrength/Intensity to PhysicalMaterial nodes.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'EmissiveStrengthMaterialExtension'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://create3000.github.io/x_ite/components/x-ite/emissivestrengthmaterialextension/'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://create3000.github.io/x_ite/components/x-ite/emissivestrengthmaterialextension/'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('emissiveStrength', 1.0, FieldType.SFFloat, AccessType.inputOutput, 'EmissiveStrengthMaterialExtension'),
        ('DEF', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('USE', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('IS', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('metadata', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('class_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('id_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('style_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode')]
    def __init__(self,
        emissiveStrength=1.0,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode Group __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata) # fields for _X3DNode only
        self.emissiveStrength = emissiveStrength
        self.id_ = id_
        self.style_ = style_
    @property # getter - - - - - - - - - -
    def emissiveStrength(self):
        """The emissiveStrength defines ior for PhysicalMaterial nodes."""
        return self.__emissiveStrength
    @emissiveStrength.setter
    def emissiveStrength(self, emissiveStrength):
        if  emissiveStrength is None:
            emissiveStrength = 1.0 # default
        assertValidSFFloat(emissiveStrength)
        assertNonNegative('emissiveStrength', emissiveStrength)
        self.__emissiveStrength = emissiveStrength
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.IS or self.metadata

class IORMaterialExtension(_X3DMaterialExtensionNode):
    """
    IORMaterialExtension only works with X_ITE, hopefully other viewers ignore it.
    Adds IOR to PhysicalMaterial nodes.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'IORMaterialExtension'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://create3000.github.io/x_ite/components/x-ite/iormaterialextension'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://create3000.github.io/x_ite/components/x-ite/iormaterialextension'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('indexOfRefraction', 1.5, FieldType.SFFloat, AccessType.inputOutput, 'IORMaterialExtension'),
        ('DEF', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('USE', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('IS', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('metadata', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('class_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('id_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('style_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode')]
    def __init__(self,
        indexOfRefraction=1.5,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode Group __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata) # fields for _X3DNode only
        self.indexOfRefraction = indexOfRefraction
        self.id_ = id_
        self.style_ = style_
    @property # getter - - - - - - - - - -
    def indexOfRefraction(self):
        """The indexOfRefraction defines ior for PhysicalMaterial nodes."""
        return self.__indexOfRefraction
    @indexOfRefraction.setter
    def indexOfRefraction(self, indexOfRefraction):
        if  indexOfRefraction is None:
            indexOfRefraction = 1.5 # default
        elif indexOfRefraction < 1.0:
            indexOfRefraction = 1.0
        assertValidSFFloat(indexOfRefraction)
        self.__indexOfRefraction = indexOfRefraction
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.IS or self.metadata

class IridescenceMaterialExtension(_X3DMaterialExtensionNode):
    """
    IridescenceMaterialExtension only works with X_ITE, hopefully other viewers ignore it.
    Adds Transmission/Transparency to PhysicalMaterial nodes.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'IridescenceMaterialExtension'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://create3000.github.io/x_ite/components/x-ite/iridescencematerialextension/'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://create3000.github.io/x_ite/components/x-ite/iridescencematerialextension/'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('iridescence', 0.0, FieldType.SFFloat, AccessType.inputOutput, 'IridescenceMaterialExtension'),
        ('iridescenceTextureMapping', '', FieldType.SFString, AccessType.inputOutput, 'IridescenceMaterialExtension'),
        ('iridescenceTexture', None, FieldType.SFNode, AccessType.inputOutput, 'IridescenceMaterialExtension'),
        ('iridescenceIndexOfRefraction',  1.3, FieldType.SFFloat, AccessType.inputOutput, 'IridescenceMaterialExtension'),
        ('iridescenceThicknessMinimum', 100.0, FieldType.SFFloat, AccessType.inputOutput, 'IridescenceMaterialExtension'),
        ('iridescenceThicknessMaximum', 400.0, FieldType.SFFloat, AccessType.inputOutput, 'IridescenceMaterialExtension'),
        ('iridescenceThicknessTextureMapping', '', FieldType.SFString, AccessType.inputOutput, 'IridescenceMaterialExtension'),
        ('iridescenceThicknessTexture', None, FieldType.SFNode, AccessType.inputOutput, 'IridescenceMaterialExtension'),
        ('DEF', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('USE', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('IS', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('metadata', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('class_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('id_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('style_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode')]
    def __init__(self,
        iridescence=0.0,
        iridescenceTextureMapping="",
        iridescenceTexture=None,
        iridescenceIndexOfRefraction=1.3,
        iridescenceThicknessMinimum=100.0,
        iridescenceThicknessMaximum=400.0,
        iridescenceThicknessTextureMapping="",
        iridescenceThicknessTexture=None,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode Group __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata) # fields for _X3DNode only
        self.iridescence = iridescence
        self.iridescenceTextureMapping = iridescenceTextureMapping
        self.iridescenceTexture = iridescenceTexture
        self.iridescenceIndexOfRefraction = iridescenceIndexOfRefraction
        self.iridescenceThicknessMinimum = iridescenceThicknessMinimum
        self.iridescenceThicknessMaximum = iridescenceThicknessMaximum
        self.iridescenceThicknessTextureMapping = iridescenceThicknessTextureMapping
        self.iridescenceThicknessTexture = iridescenceThicknessTexture
        self.id_ = id_
        self.style_ = style_
    @property # getter - - - - - - - - - -
    def iridescence(self):
        """The iridescence - NA -  PhysicalMaterial nodes."""
        return self.__iridescence
    @iridescence.setter
    def iridescence(self, iridescence):
        if  iridescence is None:
            iridescence = 0.0 # default
        assertValidSFFloat(iridescence)
        assertNonNegative('iridescence', iridescence)
        self.__iridescence = iridescence
    @property # getter - - - - - - - - - -
    def iridescenceTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__iridescenceTextureMapping
    @iridescenceTextureMapping.setter
    def iridescenceTextureMapping(self, iridescenceTextureMapping):
        if  iridescenceTextureMapping is None:
            iridescenceTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(iridescenceTextureMapping)
        self.__iridescenceTextureMapping = iridescenceTextureMapping
    @property # getter - - - - - - - - - -
    def iridescenceTexture(self):
        """[X3DSingleTextureNode] - IDK."""
        return self.__iridescenceTexture
    @iridescenceTexture.setter
    def iridescenceTexture(self, iridescenceTexture):
        if  iridescenceTexture is None:
            iridescenceTexture = None  # default
        assertValidSFNode(iridescenceTexture)
        if not iridescenceTexture is None and not isinstance(iridescenceTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(iridescenceTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__iridescenceTexture = iridescenceTexture
    @property # getter - - - - - - - - - -
    def iridescenceIndexOfRefraction(self):
        """The iridescenceIndexOfRefraction - NA -  PhysicalMaterial nodes."""
        return self.__iridescenceIndexOfRefraction
    @iridescenceIndexOfRefraction.setter
    def iridescenceIndexOfRefraction(self, iridescenceIndexOfRefraction):
        if  iridescenceIndexOfRefraction is None:
            iridescenceIndexOfRefraction = 1.3 # default
        assertValidSFFloat(iridescenceIndexOfRefraction)
        assertNonNegative('iridescenceIndexOfRefraction', iridescenceIndexOfRefraction)
        self.__iridescenceIndexOfRefraction = iridescenceIndexOfRefraction
    @property # getter - - - - - - - - - -
    def iridescenceThicknessMinimum(self):
        """The iridescenceThicknessMinimum - NA -  PhysicalMaterial nodes."""
        return self.__iridescenceThicknessMinimum
    @iridescenceThicknessMinimum.setter
    def iridescenceThicknessMinimum(self, iridescenceThicknessMinimum):
        if  iridescenceThicknessMinimum is None:
            iridescenceThicknessMinimum = 100.0 # default
        assertValidSFFloat(iridescenceThicknessMinimum)
        assertNonNegative('iridescenceThicknessMinimum', iridescenceThicknessMinimum)
        self.__iridescenceThicknessMinimum = iridescenceThicknessMinimum
    @property # getter - - - - - - - - - -
    def iridescenceThicknessMaximum(self):
        """The iridescenceThicknessMaximum - NA -  PhysicalMaterial nodes."""
        return self.__iridescenceThicknessMaximum
    @iridescenceThicknessMaximum.setter
    def iridescenceThicknessMaximum(self, iridescenceThicknessMaximum):
        if  iridescenceThicknessMaximum is None:
            iridescenceThicknessMaximum = 400.0 # default
        assertValidSFFloat(iridescenceThicknessMaximum)
        assertNonNegative('iridescenceThicknessMaximum', iridescenceThicknessMaximum)
        self.__iridescenceThicknessMaximum = iridescenceThicknessMaximum

    @property # getter - - - - - - - - - -
    def iridescenceThicknessTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__iridescenceThicknessMapping
    @iridescenceThicknessTextureMapping.setter
    def iridescenceThicknessTextureMapping(self, iridescenceThicknessTextureMapping):
        if  iridescenceThicknessTextureMapping is None:
            iridescenceThicknessTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(iridescenceThicknessTextureMapping)
        self.__iridescenceThicknessTextureMapping = iridescenceThicknessTextureMapping
    @property # getter - - - - - - - - - -
    def iridescenceThicknessTexture(self):
        """[X3DSingleTextureNode] - IDK."""
        return self.__iridescenceThickness
    @iridescenceThicknessTexture.setter
    def iridescenceThicknessTexture(self, iridescenceThicknessTexture):
        if  iridescenceThicknessTexture is None:
            iridescenceThicknessTexture = None  # default
        assertValidSFNode(iridescenceThicknessTexture)
        if not iridescenceThicknessTexture is None and not isinstance(iridescenceThicknessTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(iridescenceThicknessTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__iridescenceThicknessTexture = iridescenceThicknessTexture
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.IS or self.metadata

class SheenMaterialExtension(_X3DMaterialExtensionNode):
    """
    SheenMaterialExtension only works with X_ITE, hopefully other viewers ignore it.
    Adds Transmission/Transparency to PhysicalMaterial nodes.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'SheenMaterialExtension'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://create3000.github.io/x_ite/components/x-ite/sheenmaterialextension/'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://create3000.github.io/x_ite/components/x-ite/sheenmaterialextension/'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('sheenColor', (0.0, 0.0, 0.0), FieldType.SFColor, AccessType.inputOutput, 'SheenMaterialExtension'),
        ('sheenColorTextureMapping', '', FieldType.SFString, AccessType.inputOutput, 'SheenMaterialExtension'),
        ('sheenColorTexture', None, FieldType.SFNode, AccessType.inputOutput, 'SheenMaterialExtension'),
        ('sheenRoughness', 0.0, FieldType.SFFloat, AccessType.inputOutput, 'SheenMaterialExtension'),
        ('sheenRoughnessTextureMapping', '', FieldType.SFString, AccessType.inputOutput, 'SheenMaterialExtension'),
        ('sheenRoughnessTexture', None, FieldType.SFNode, AccessType.inputOutput, 'SheenMaterialExtension'),
        ('DEF', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('USE', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('IS', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('metadata', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('class_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('id_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('style_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode')]
    def __init__(self,
        sheenColor=(0.0, 0.0, 0.0),
        sheenColorTextureMapping="",
        sheenColorTexture=None,
        sheenRoughness=0.0,
        sheenRoughnessTextureMapping="",
        sheenRoughnessTexture=None,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode Group __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata) # fields for _X3DNode only
        self.sheenColor   = sheenColor
        self.sheenColorTextureMapping = sheenColorTextureMapping
        self.sheenColorTexture = sheenColorTexture
        self.sheenRoughness = sheenRoughness
        self.sheenRoughnessTextureMapping = sheenRoughnessTextureMapping
        self.sheenRoughnessTexture = sheenRoughnessTexture
        self.id_ = id_
        self.style_ = style_
    @property # getter - - - - - - - - - -
    def sheenColor(self):
        """Initial starting value for this node."""
        return self.__sheenColor
    @sheenColor.setter
    def sheenColor(self, sheenColor):
        if  sheenColor is None:
            sheenColor = (0.0, 0.0, 0.0)  # default
        assertValidSFColor(sheenColor)
        assertZeroToOne('sheenColor', sheenColor)
        self.__sheenColor = sheenColor
    @property # getter - - - - - - - - - -
    def sheenColorTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__sheenColorTextureMapping
    @sheenColorTextureMapping.setter
    def sheenColorTextureMapping(self, sheenColorTextureMapping):
        if  sheenColorTextureMapping is None:
            sheenColorTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(sheenColorTextureMapping)
        self.__sheenColorTextureMapping = sheenColorTextureMapping
    @property # getter - - - - - - - - - -
    def sheenColorTexture(self):
        """[X3DSingleTextureNode] - IDK."""
        return self.__sheenColorTexture
    @sheenColorTexture.setter
    def sheenColorTexture(self, sheenColorTexture):
        if  sheenColorTexture is None:
            sheenColorTexture = None  # default
        assertValidSFNode(sheenColorTexture)
        if not sheenColorTexture is None and not isinstance(sheenColorTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(sheenColorTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__sheenColorTexture = sheenColorTexture
    @property # getter - - - - - - - - - -
    def sheenRoughness(self):
        """The specualr - NA -  PhysicalMaterial nodes."""
        return self.__sheenRoughness
    @sheenRoughness.setter
    def sheenRoughness(self, sheenRoughness):
        if  sheenRoughness is None:
            sheenRoughness = 0.0 # default
        assertValidSFFloat(sheenRoughness)
        assertNonNegative('sheenRoughness', sheenRoughness)
        self.__sheenRoughness = sheenRoughness
    @property # getter - - - - - - - - - -
    def sheenRoughnessTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__sheenRoughnessTextureMapping
    @sheenRoughnessTextureMapping.setter
    def sheenRoughnessTextureMapping(self, sheenRoughnessTextureMapping):
        if  sheenRoughnessTextureMapping is None:
            sheenRoughnessTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(sheenRoughnessTextureMapping)
        self.__sheenRoughnessTextureMapping = sheenRoughnessTextureMapping
    @property # getter - - - - - - - - - -
    def sheenRoughnessTexture(self):
        """[X3DSingleTextureNode] - IDK."""
        return self.__sheenRoughnessTexture
    @sheenRoughnessTexture.setter
    def sheenRoughnessTexture(self, sheenRoughnessTexture):
        if  sheenRoughnessTexture is None:
            sheenRoughnessTexture = None  # default
        assertValidSFNode(sheenRoughnessTexture)
        if not sheenRoughnessTexture is None and not isinstance(sheenRoughnessTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(sheenRoughnessTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__sheenRoughnessTexture = sheenRoughnessTexture
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.IS or self.metadata

class SpecularMaterialExtension(_X3DMaterialExtensionNode):
    """
    SpecularMaterialExtension only works with X_ITE, hopefully other viewers ignore it.
    Adds Transmission/Transparency to PhysicalMaterial nodes.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'SpecularMaterialExtension'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://create3000.github.io/x_ite/components/x-ite/specularmaterialextension/'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://create3000.github.io/x_ite/components/x-ite/specularmaterialextension/'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('specular', 1.0, FieldType.SFFloat, AccessType.inputOutput, 'SpecularMaterialExtension'),
        ('specularTextureMapping', '', FieldType.SFString, AccessType.inputOutput, 'SpecularMaterialExtension'),
        ('specularTexture', None, FieldType.SFNode, AccessType.inputOutput, 'SpecularMaterialExtension'),
        ('specularColor', (1.0, 1.0, 1.0), FieldType.SFColor, AccessType.inputOutput, 'SpecularMaterialExtension'),
        ('specularColorTextureMapping', '', FieldType.SFString, AccessType.inputOutput, 'SpecularMaterialExtension'),
        ('specularColorTexture', None, FieldType.SFNode, AccessType.inputOutput, 'SpecularMaterialExtension'),
        ('specualrStrength', 1.0, FieldType.SFFloat, AccessType.inputOutput, 'SpecularMaterialExtension'),
        ('DEF', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('USE', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('IS', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('metadata', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('class_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('id_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('style_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode')]
    def __init__(self,
        specular=1.0,
        specularTextureMapping="",
        specularTexture=None,
        specularColor=(1.0, 1.0, 1.0),#Scatter
        specularColorTextureMapping="",
        specularColorTexture=None,
        specularStrength=1.0,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode Group __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata) # fields for _X3DNode only
        self.specular = specular
        self.specularTextureMapping = specularTextureMapping
        self.specularTexture = specularTexture
        self.specularColor   = specularColor
        self.specularColorTextureMapping = specularColorTextureMapping
        self.specularColorTexture = specularColorTexture
        self.specularStrength = specularStrength
        self.id_ = id_
        self.style_ = style_
    @property # getter - - - - - - - - - -
    def specular(self):
        """The specualr - NA -  PhysicalMaterial nodes."""
        return self.__specular
    @specular.setter
    def specular(self, specular):
        if  specular is None:
            specular = 1.0 # default
        assertValidSFFloat(specular)
        assertNonNegative('specular', specular)
        self.__specular = specular
    @property # getter - - - - - - - - - -
    def specularTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__specularTextureMapping
    @specularTextureMapping.setter
    def specularTextureMapping(self, specularTextureMapping):
        if  specularTextureMapping is None:
            specularTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(specularTextureMapping)
        self.__specularTextureMapping = specularTextureMapping
    @property # getter - - - - - - - - - -
    def specularTexture(self):
        """[X3DSingleTextureNode] - IDK."""
        return self.__specularTexture
    @specularTexture.setter
    def specularTexture(self, specularTexture):
        if  specularTexture is None:
            specularTexture = None  # default
        assertValidSFNode(specularTexture)
        if not specularTexture is None and not isinstance(specularTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(specularTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__specularTexture = specularTexture
    @property # getter - - - - - - - - - -
    def specularColor(self):
        """Initial starting value for this node."""
        return self.__specularColor
    @specularColor.setter
    def specularColor(self, specularColor):
        if  specularColor is None:
            specularColor = (1.0, 1.0, 1.0)  # default
        assertValidSFColor(specularColor)
        assertZeroToOne('specularColor', specularColor)
        self.__specularColor = specularColor
    @property # getter - - - - - - - - - -
    def specularColorTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__specularColorTextureMapping
    @specularColorTextureMapping.setter
    def specularColorTextureMapping(self, specularColorTextureMapping):
        if  specularColorTextureMapping is None:
            specularColorTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(specularColorTextureMapping)
        self.__specularColorTextureMapping = specularColorTextureMapping
    @property # getter - - - - - - - - - -
    def specularColorTexture(self):
        """[X3DSingleTextureNode] - IDK."""
        return self.__specularColorTexture
    @specularColorTexture.setter
    def specularColorTexture(self, specularColorTexture):
        if  specularColorTexture is None:
            specularColorTexture = None  # default
        assertValidSFNode(specularColorTexture)
        if not specularColorTexture is None and not isinstance(specularColorTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(specularColorTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__specularColorTexture = specularColorTexture
    @property # getter - - - - - - - - - -
    def specularStrength(self):
        """The specularStrength  - NA -  PhysicalMaterial nodes."""
        return self.__specularStrength
    @specularStrength.setter
    def specularStrength(self, specularStrength):
        if  specularStrength is None:
            specularStrength = 1.0 # default
        assertValidSFFloat(specularStrength)
        assertNonNegative('specularStrength', specularStrength)
        self.__specularStrength = specularStrength
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.IS or self.metadata

class TransmissionMaterialExtension(_X3DMaterialExtensionNode):
    """
    TransmissionMaterialExtension only works with X_ITE, hopefully other viewers ignore it.
    Adds Transmission/Transparency to PhysicalMaterial nodes.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'TransmissionMaterialExtension'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://create3000.github.io/x_ite/components/x-ite/transmissionmaterialextension/'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://create3000.github.io/x_ite/components/x-ite/transmissionmaterialextension/'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('transmission', 0.0, FieldType.SFFloat, AccessType.inputOutput, 'TransmissionMaterialExtension'),
        ('transmissionTextureMapping', '', FieldType.SFString, AccessType.inputOutput, 'TransmissionMaterialExtension'),
        ('transmissionTexture', None, FieldType.SFNode, AccessType.inputOutput, 'TransmissionMaterialExtension'),
        ('DEF', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('USE', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('IS', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('metadata', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('class_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('id_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('style_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode')]
    def __init__(self,
        transmission=0.0,
        transmissionTextureMapping="",
        transmissionTexture=None,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode Group __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata) # fields for _X3DNode only
        self.transmission = transmission
        self.transmissionTextureMapping = transmissionTextureMapping
        self.transmissionTexture = transmissionTexture
        self.id_ = id_
        self.style_ = style_
    @property # getter - - - - - - - - - -
    def transmission(self):
        """The transmission defines ior for PhysicalMaterial nodes."""
        return self.__transmission
    @transmission.setter
    def transmission(self, transmission):
        if  transmission is None:
            transmission = 0.0 # default
        assertValidSFFloat(transmission)
        assertNonNegative('transmission', transmission)
        self.__transmission = transmission
    @property # getter - - - - - - - - - -
    def transmissionTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__transmissionTextureMapping
    @transmissionTextureMapping.setter
    def transmissionTextureMapping(self, transmissionTextureMapping):
        if  transmissionTextureMapping is None:
            transmissionTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(transmissionTextureMapping)
        self.__transmissionTextureMapping = transmissionTextureMapping
    @property # getter - - - - - - - - - -
    def transmissionTexture(self):
        """[X3DSingleTextureNode] - IDK."""
        return self.__transmissionTexture
    @transmissionTexture.setter
    def transmissionTexture(self, transmissionTexture):
        if  transmissionTexture is None:
            transmissionTexture = None  # default
        assertValidSFNode(transmissionTexture)
        if not transmissionTexture is None and not isinstance(transmissionTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(transmissionTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__transmissionTexture = transmissionTexture
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.IS or self.metadata

class VolumeMaterialExtension(_X3DMaterialExtensionNode):
    """
    VolumeMaterialExtension only works with X_ITE, hopefully other viewers ignore it.
    Adds IOR to PhysicalMaterial nodes.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'VolumeMaterialExtension'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://create3000.github.io/x_ite/components/x-ite/volumematerialextension/'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://create3000.github.io/x_ite/components/x-ite/volumematerialextension/'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('thickness', 0.0, FieldType.SFFloat, AccessType.inputOutput, 'VolumeMaterialExtension'),
        ('thicknessTextureMapping',   '', FieldType.SFString, AccessType.inputOutput, 'VolumeMaterialExtension'),
        ('thicknessTexture',        None, FieldType.SFNode,   AccessType.inputOutput, 'VolumeMaterialExtension'),
        ('attenuationDistance', 1000000.0, FieldType.SFFloat, AccessType.inputOutput, 'VolumeMaterialExtension'),
        ('DEF', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('USE', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('IS', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('metadata', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('class_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('id_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('style_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode')]
    def __init__(self,
        thickness=0.0,
        thicknessTextureMapping='',
        thicknessTexture=None,
        attenuationDistance=1000000.0,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode Group __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata) # fields for _X3DNode only
        self.thickness = thickness
        self.thicknessTextureMapping = thicknessTextureMapping
        self.thicknessTexture = thicknessTexture
        self.attenuationDistance = attenuationDistance
        self.id_ = id_
        self.style_ = style_
    @property # getter - - - - - - - - - -
    def thickness(self):
        """thickness - PhysicalMaterial nodes."""
        return self.__thickness
    @thickness.setter
    def thickness(self, thickness):
        if  thickness is None:
            thickness = 0.0 # default
        assertValidSFFloat(thickness)
        assertNonNegative('thickness', thickness)
        self.__thickness = thickness
    @property # getter - - - - - - - - - -
    def thicknessTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__thicknessTextureMapping
    @thicknessTextureMapping.setter
    def thicknessTextureMapping(self, thicknessTextureMapping):
        if  thicknessTextureMapping is None:
            thicknessTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(thicknessTextureMapping)
        self.__thicknessTextureMapping = thicknessTextureMapping
    @property # getter - - - - - - - - - -
    def thicknessTexture(self):
        """[X3DSingleTextureNode] - IDK."""
        return self.__thicknessTexture
    @thicknessTexture.setter
    def thicknessTexture(self, thicknessTexture):
        if  thicknessTexture is None:
            thicknessTexture = None  # default
        assertValidSFNode(thicknessTexture)
        if not thicknessTexture is None and not isinstance(thicknessTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(thicknessTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__thicknessTexture = thicknessTexture
    @property # getter - - - - - - - - - -
    def attenuationDistance(self):
        """attenuationDistance - PhysicalMaterial nodes."""
        return self.__attenuationDistance
    @attenuationDistance.setter
    def attenuationDistance(self, attenuationDistance):
        if  attenuationDistance is None:
            attenuationDistance = 1000000.0 # default
        assertValidSFFloat(attenuationDistance)
        assertNonNegative('attenuationDistance', attenuationDistance)
        self.__attenuationDistance = attenuationDistance
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.IS or self.metadata

class VolumeScatterMaterialExtension(_X3DMaterialExtensionNode):
    """
    VolumeScatterMaterialExtension only works with X_ITE, hopefully other viewers ignore it.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'VolumeScatterMaterialExtension'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://create3000.github.io/x_ite/components/x-ite/volumescattermaterialextension/'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://create3000.github.io/x_ite/components/x-ite/volumescattermaterialextension/'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('scatterAnisotropy', 0.0, FieldType.SFFloat, AccessType.inputOutput, 'VolumeScatterMaterialExtension'),
        ('multiscatterColor', (0.0, 0.0, 0.0), FieldType.SFColor, AccessType.inputOutput, 'VolumeScatterMaterialExtension'),
        ('DEF', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('USE', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('IS', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('metadata', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('class_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('id_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('style_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode')]
    def __init__(self,
        scatterAnisotropy=0.0,
        multiscatterColor=(0.0, 0.0, 0.0),
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode Group __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata) # fields for _X3DNode only
        self.scatterAnisotropy = scatterAnisotropy
        self.multiscatterColor = multiscatterColor
        self.id_ = id_
        self.style_ = style_
    @property # getter - - - - - - - - - -
    def scatterAnisotropy(self):
        """The scatterAnisotropy defines ior for PhysicalMaterial nodes."""
        return self.__scatterAnisotropy
    @scatterAnisotropy.setter
    def scatterAnisotropy(self, scatterAnisotropy):
        if  scatterAnisotropy is None:
            scatterAnisotropy = 0.0 # default
        elif scatterAnisotropy < -1.0:
            scatterAnisotropy = -1.0
        elif scatterAnisotropy > 1.0:
            scatterAnisotropy = 1.0
        assertValidSFFloat(scatterAnisotropy)
        self.__scatterAnisotropy = scatterAnisotropy
    @property # getter - - - - - - - - - -
    def multiscatterColor(self):
        """Initial starting value for this node."""
        return self.__multiscatterColor
    @multiscatterColor.setter
    def multiscatterColor(self, multiscatterColor):
        if  multiscatterColor is None:
            multiscatterColor = (0.0, 0.0, 0.0)  # default
        assertValidSFColor(multiscatterColor)
        assertZeroToOne('multiscatterColor', multiscatterColor)
        self.__multiscatterColor = multiscatterColor
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.IS or self.metadata

class PhysicalMaterial_X3DOM(_X3DOneSidedMaterialNode):
    """
    PhysicalMaterial specifies surface rendering properties for associated geometry nodes.
    """
    # immutable constant functions have getter but no setter - - - - - - - - - -
    @classmethod
    def NAME(cls):
        """ Name of this X3D Node class. """
        return 'PhysicalMaterial'
    @classmethod
    def SPECIFICATION_URL(cls):
        """ Extensible 3D (X3D) Graphics International Standard governs X3D architecture for all file formats and programming languages. """
        return 'https://www.web3d.org/specifications/X3Dv4/ISO-IEC19775-1v4-IS/Part01/components/shape.html#PhysicalMaterial'
    @classmethod
    def TOOLTIP_URL(cls):
        """ X3D Tooltips provide authoring tips, hints and warnings for each node and field in X3D. """
        return 'https://www.web3d.org/x3d/tooltips/X3dTooltips.html#PhysicalMaterial'
    @classmethod
    def FIELD_DECLARATIONS(cls):
        """ Field declarations for this node: name, defaultValue, type, accessType, inheritedFrom """
        return [
        ('alphaCutoff', 0.5, FieldType.SFFloat, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('alphaMode', "OPAQUE", FieldType.SFString, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('ambientIntensity', 0.2, FieldType.SFFloat, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('baseColorFactor', (1, 1, 1, 1), FieldType.SFColorRGBA, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('baseColorTexture', None, FieldType.SFNode, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('diffuseColor', (0.8, 0.8, 0.8), FieldType.SFColor, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('diffuseFactor', (1, 1, 1, 1), FieldType.SFColorRGBA, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('emissiveColor', (0, 0, 0), FieldType.SFColor, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('emissiveFactor', (0, 0, 0), FieldType.SFColor, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('emissiveTexture', None, FieldType.SFNode, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('model', "roughnessMetallic", FieldType.SFString, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('specularColor', (0, 0, 0), FieldType.SFColor, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('specularFactor', (1, 1, 1), FieldType.SFColor, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('specularGlossinessTexture', None, FieldType.SFNode, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('shininess', 1, FieldType.SFFloat, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('roughnessFactor', 0.2, FieldType.SFFloat, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('metallicFactor', 0.0, FieldType.SFFloat, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('occlusionRoughnessMetallicTexture', None, FieldType.SFNode, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('normalScale', 1, FieldType.SFFloat, AccessType.inputOutput, 'X3DOneSidedMaterialNode'),
        ('normalTexture', None, FieldType.SFNode, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('transparency', 0, FieldType.SFFloat, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('unlit', False, FieldType.SFBool, AccessType.inputOutput, 'PhysicalMaterial_X3DOM'),
        ('DEF', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('USE', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('IS', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('metadata', None, FieldType.SFNode, AccessType.inputOutput, 'X3DNode'),
        ('class_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('id_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode'),
        ('style_', '', FieldType.SFString, AccessType.inputOutput, 'X3DNode')]
    def __init__(self,
        alphaCutoff=0.5,
        alphaMode="OPAQUE",
        ambientIntensity=0.2,
        baseColorFactor=(1, 1, 1, 1),
        baseColorTexture=None,
        diffuseColor=(1, 1, 1),
        diffuseFactor=(1, 1, 1, 1),
        emissiveColor=(0, 0, 0),
        emissiveFactor=(0, 0, 0),
        emissiveTexture=None,
        model="roughnessMetallic",
        specularColor=(0, 0, 0),
        specularFactor=(1, 1, 1),
        specularGlossinessTexture=None,
        shininess=1,
        roughnessFactor=0.2,
        metallicFactor=0.0,
        occlusionRoughnessMetallicTexture=None,
        normalScale=1,
        normalTexture=None,
        transparency=0,
        unlit=False,
        DEF='',
        USE='',
        IS=None,
        metadata=None,
        class_='',
        id_='',
        style_=''):
        # if _DEBUG: print('...DEBUG... in ConcreteNode PhysicalMaterial __init__ calling super.__init__(' + str(DEF) + ',' + str(USE) + ',' + str(class_) + ',' + str(id_) + ',' + str(style_) + ',' + str(metadata) + ',' + str(IS) + ')', flush=True)
        super().__init__(DEF, USE, class_, id_, style_, IS, metadata) # fields for _X3DNode only
        self.alphaCutoff = alphaCutoff
        self.alphaMode   = alphaMode
        self.ambientIntensity = ambientIntensity
        self.baseColorFactor = baseColorFactor
        self.baseColorTexture = baseColorTexture
        self.diffuseColor = diffuseColor
        self.diffuseFactor = diffuseFactor
        self.emissiveColor = emissiveColor
        self.emissiveFactor = emissiveFactor
        self.emissiveTexture = emissiveTexture
        self.model = model
        self.specularColor = specularColor
        self.specularFactor = specularFactor
        self.specularGlossinessTexture = specularGlossinessTexture
        self.shininess = shininess
        self.roughnessFactor = roughnessFactor
        self.metallicFactor = metallicFactor
        self.occlusionRoughnessMetallicTexture = occlusionRoughnessMetallicTexture
        self.normalScale = normalScale
        self.normalTexture = normalTexture
        self.transparency = transparency
        self.unlit = unlit
        self.id_ = id_
        self.style_ = style_
    @property # getter - - - - - - - - - -
    def alphaCutoff(self):
        return self.__alphaCutoff
    @alphaCutoff.setter
    def alphaCutoff(self, alphaCutoff):
        if  alphaCutoff is None:
            alphaCutoff = 0.5  # default
        assertValidSFFloat(alphaCutoff)
        assertZeroToOne('alphaCutoff', alphaCutoff)
        self.__alphaCutoff = alphaCutoff
    @property # getter - - - - - - - - - -
    def alphaMode(self):
        return self.__alphaMode
    @alphaMode.setter
    def alphaMode(self, alphaMode):
        if  alphaMode is None:
            alphaMode = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(alphaMode)
        self.__alphaMode = alphaMode
    @property # getter - - - - - - - - - -
    def ambientIntensity(self):
        return self.__ambientIntensity
    @ambientIntensity.setter
    def ambientIntensity(self, ambientIntensity):
        if  ambientIntensity is None:
            ambientIntensity = 0.2  # default
        assertValidSFFloat(ambientIntensity)
        assertZeroToOne('ambientIntensity', ambientIntensity)
        self.__ambientIntensity = ambientIntensity
    @property # getter - - - - - - - - - -
    def baseColorFactor(self):
        return self.__baseColorFactor
    @baseColorFactor.setter
    def baseColorFactor(self, baseColorFactor):
        if  baseColorFactor is None:
            baseColorFactor = (1, 1, 1)  # default
        assertValidSFColor(baseColorFactor)
        assertZeroToOne('baseColorFactor', baseColorFactor)
        self.__baseColorFactor = baseColorFactor
    @property # getter - - - - - - - - - -
    def baseColorTexture(self):
        return self.__baseColorTexture
    @baseColorTexture.setter
    def baseColorTexture(self, baseColorTexture):
        if  baseColorTexture is None:
            baseColorTexture = None  # default
        assertValidSFNode(baseColorTexture)
        if not baseColorTexture is None and not isinstance(baseColorTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(baseColorTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__baseColorTexture = baseColorTexture
    @property # getter - - - - - - - - - -
    def diffuseColor(self):
        return self.__diffuseColor
    @diffuseColor.setter
    def diffuseColor(self, diffuseColor):
        if  diffuseColor is None:
            diffuseColor = (1, 1, 1)  # default
        assertValidSFColor(diffuseColor)
        assertZeroToOne('diffuseColor', diffuseColor)
        self.__diffuseColor = diffuseColor
    @property # getter - - - - - - - - - -
    def diffuseColorFactor(self):
        return self.__diffuseColorFactor
    @diffuseColorFactor.setter
    def diffuseColorFactor(self, diffuseColorFactor):
        if  diffuseColorFactor is None:
            diffuseColorFactor = (1, 1, 1, 1)  # default
        assertValidSFColor(diffuseColorFactor)
        assertZeroToOne('diffuseColorFactor', diffuseColorFactor)
        self.__diffuseColorFactor = diffuseColorFactor
    @property # getter - - - - - - - - - -
    def emissiveColor(self):
        return self.__emissiveColor
    @emissiveColor.setter
    def emissiveColor(self, emissiveColor):
        if  emissiveColor is None:
            emissiveColor = (0, 0, 0)  # default
        assertValidSFColor(emissiveColor)
        assertZeroToOne('emissiveColor', emissiveColor)
        self.__emissiveColor = emissiveColor
    @property # getter - - - - - - - - - -
    def emissiveColorFactor(self):
        return self.__emissiveColorFactor
    @emissiveColorFactor.setter
    def emissiveColorFactor(self, emissiveColorFactor):
        if  emissiveColorFactor is None:
            emissiveColorFactor = (1, 1, 1)  # default
        assertValidSFColor(emissiveColorFactor)
        assertZeroToOne('emissiveColorFactor', emissiveColorFactor)
        self.__emissiveColorFactor = emissiveColorFactor
    @property # getter - - - - - - - - - -
    def emissiveColorTexture(self):
        return self.__emissiveColorTexture
    @emissiveColorTexture.setter
    def emissiveColorTexture(self, emissiveColorTexture):
        if  emissiveColorTexture is None:
            emissiveColorTexture = None  # default
        assertValidSFNode(emissiveColorTexture)
        if not emissiveColorTexture is None and not isinstance(emissiveColorTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(emissiveColorTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__emissiveColorTexture = emissiveColorTexture
    @property # getter - - - - - - - - - -
    def model(self):
        return self.__model
    @model.setter
    def model(self, model):
        if  model is None:
            model = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(model)
        self.__model = model
    @property # getter - - - - - - - - - -
    def specularColor(self):
        return self.__specularColor
    @specularColor.setter
    def specularColor(self, specularColor):
        if  specularColor is None:
            specularColor = (0, 0, 0)  # default
        assertValidSFColor(specularColor)
        assertZeroToOne('specularColor', specularColor)
        self.__specularColor = specularColor
    @property # getter - - - - - - - - - -
    def specularColorFactor(self):
        return self.__specularColorFactor
    @specularColorFactor.setter
    def specularColorFactor(self, specularColorFactor):
        if  specularColorFactor is None:
            specularColorFactor = (1, 1, 1)  # default
        assertValidSFColor(specularColorFactor)
        assertZeroToOne('specularColorFactor', specularColorFactor)
        self.__specularColorFactor = specularColorFactor
    @property # getter - - - - - - - - - -
    def specularGlossinessTexture(self):
        return self.__specularGlossinessTexture
    @specularGlossinessTexture.setter
    def specularGlossinessTexture(self, specularGlossinessTexture):
        if  specularGlossinessTexture is None:
            specularGlossinessTexture = None  # default
        assertValidSFNode(specularGlossinessTexture)
        if not specularGlossinessTexture is None and not isinstance(specularGlossinessTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(specularGlossinessTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__specularGlossinessTexture = specularGlossinessTexture
    @property # getter - - - - - - - - - -
    def shininess(self):
        return self.__alphaCutoff
    @shininess.setter
    def shininess(self, shininess):
        if  shininess is None:
            shininess = 1.0  # default
        assertValidSFFloat(shininess)
        assertZeroToOne('shininess', shininess)
        self.__shininess = shininess
    @property # getter - - - - - - - - - -
    def roughnessFactor(self):
        return self.__roughnessFactor
    @roughnessFactor.setter
    def roughnessFactor(self, roughnessFactor):
        if  roughnessFactor is None:
            roughnessFactor = 0.2  # default
        assertValidSFFloat(roughnessFactor)
        assertZeroToOne('roughnessFactor', roughnessFactor)
        self.__roughnessFactor = roughnessFactor
    @property # getter - - - - - - - - - -
    def metallicFactor(self):
        return self.__metallicFactor
    @metallicFactor.setter
    def metallicFactor(self, metallicFactor):
        if  metallicFactor is None:
            metallicFactor = 0.0  # default
        assertValidSFFloat(metallicFactor)
        assertZeroToOne('metallicFactor', metallicFactor)
        self.__metallicFactor = metallicFactor
    @property # getter - - - - - - - - - -
    def occlusionRoughnessMetallicTexture(self):
        return self.__occlusionRoughnessMetallicTexture
    @occlusionRoughnessMetallicTexture.setter
    def occlusionRoughnessMetallicTexture(self, occlusionRoughnessMetallicTexture):
        if  occlusionRoughnessMetallicTexture is None:
            occlusionRoughnessMetallicTexture = None  # default
        assertValidSFNode(occlusionRoughnessMetallicTexture)
        if not occlusionRoughnessMetallicTexture is None and not isinstance(occlusionRoughnessMetallicTexture,(_X3DSingleTextureNode,ProtoInstance)):
            # print(flush=True)
            raise X3DTypeError(str(occlusionRoughnessMetallicTexture) + ' does not match required node type (_X3DSingleTextureNode,ProtoInstance) and is invalid')
        self.__occlusionRoughnessMetallicTexture = occlusionRoughnessMetallicTexture
    @property # getter - - - - - - - - - -
    def normalScale(self):
        return self.__normalScale
    @normalScale.setter
    def normalScale(self, normalScale):
        if  normalScale is None:
            normalScale = 1  # default
        assertValidSFFloat(normalScale)
        assertNonNegative('normalScale', normalScale)
        self.__normalScale = normalScale
    @property # getter - - - - - - - - - -
    def normalTextureMapping(self):
        """The mapping label identifies which texture coordinates and transformations are used to compute texture effects from corresponding geometry on a given material."""
        return self.__normalTextureMapping
    @normalTextureMapping.setter
    def normalTextureMapping(self, normalTextureMapping):
        if  normalTextureMapping is None:
            normalTextureMapping = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(normalTextureMapping)
        self.__normalTextureMapping = normalTextureMapping
    @property # getter - - - - - - - - - -
    def transparency(self):
        """[0,1] how "clear" an object is: 1."""
        return self.__transparency
    @transparency.setter
    def transparency(self, transparency):
        if  transparency is None:
            transparency = 0  # default
        assertValidSFFloat(transparency)
        assertZeroToOne('transparency', transparency)
        self.__transparency = transparency
    @property # getter - - - - - - - - - -
    def unlit(self):
        return self.__unlit
    @unlit.setter
    def unlit(self, unlit):
        if  unlit is None:
            unlit = False  # default
        assertValidSFBool(unlit)
        self.__unlit = unlit
    @property # getter - - - - - - - - - -
    def id_(self):
        """ id_ attribute is a unique identifier for use within HTML pages. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__id_
    @id_.setter
    def id_(self, id_):
        if  id_ is None:
            id_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(id_)
        self.__id_ = id_
    @property # getter - - - - - - - - - -
    def style_(self):
        """ Space-separated list of classes, reserved for use by CSS cascading style_sheets. Appended underscore to field name to avoid naming collision with Python reserved word. """
        return self.__style_
    @style_.setter
    def style_(self, style_):
        if  style_ is None:
            style_ = SFString.DEFAULT_VALUE()
            # if _DEBUG: print('...DEBUG... set value to .DEFAULT_VALUE()=' + str(SFString.DEFAULT_VALUE()))
        assertValidSFString(style_)
        self.__style_ = style_
    # hasChild() function - - - - - - - - - -
    def hasChild(self):
        """ Whether or not this node has any child node or statement """
        return self.baseTexture or self.emissiveTexture or self.IS or self.metadata or self.metallicRoughnessTexture or self.normalTexture or self.occlusionTexture


def instantiateNodeFromString(x3dType, _cache={}):
    if not _cache:
        _cache.update({
        ####################################### A
        'AcousticProperties':(AcousticProperties(), {'Core':1, 'Lighting':4, 'Grouping':1, 'Rendering':1, 'Shape':4}),
        'Analyser':(Analyser(), {'Core':1, 'Sound':2, 'Time':1}),
        'Anchor':(Anchor(),{'Core':1, 'Grouping':1, 'Networking':2}),
        'AnisotropyMaterialExtension':(AnisotropyMaterialExtension(), {'X_ITE':1}), # X_ITE - glTF extension
        'Appearance':(Appearance(), {'Core':1, 'Lighting':4, 'Grouping':1, 'Rendering':1, 'Texturing':1, 'Shape':4}),
        'Arc2D':(Arc2D(), {'Core':1, 'Geometry2D':2, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'ArcClose2D':(ArcClose2D(), {'Core':1, 'Geometry2D':2, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'AudioClip':(AudioClip(), {'Core':1, 'Sound':1, 'Time':1}),
        'AudioDestination':(AudioDestination(), {'Core':1, 'Sound':2, 'Time':1}),
        ####################################### B
        'Background':(Background(), {'Core':1, 'Time':1, 'Grouping':1, 'EnvironmentalEffects':2}),
        'BallJoint':(BallJoint(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':2}),
        'Billboard':(Billboard(), {'Core':1, 'EnvironmentalSensor':2, 'Grouping':1, 'Navigation':2, 'Shape':1}),
        'BiquadFilter':(BiquadFilter(), {'Core':1, 'Sound':2, 'Time':1}),
        'BlendedVolumeStyle':(BlendedVolumeStyle(), {'Core':1, 'Grouping':1, 'VolumeRendering':3, 'Rendering':1, 'Shape':1}),
        'BooleanFilter':(BooleanFilter(), {'Core':1, 'Grouping':1, 'EventUtilities':1}),
        'BooleanSequencer':(BooleanSequencer(), {'Core':1, 'Grouping':1, 'EventUtilities':1}),
        'BooleanToggle':(BooleanToggle(), {'Core':1, 'Grouping':1, 'EventUtilities':1}),
        'BooleanTrigger':(BooleanTrigger(), {'Core':1, 'Grouping':1, 'EventUtilities':1}),
        'BoundaryEnhancementVolumeStyle':(BoundaryEnhancementVolumeStyle(), {'Core':1, 'Grouping':1, 'VolumeRendering':2, 'Rendering':1, 'Shape':1}),
        'BoundedPhysicsModel':(BoundedPhysicsModel(), {'Core':1, 'Grouping':1, 'ParticleSystems':2, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'Box':(Box(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'BufferAudioSource':(BufferAudioSource(), {'Core':1, 'Sound':2, 'Time':1}),
        ####################################### C
        'CADAssembly':(CADAssembly(), {'CADGeometry':2, 'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'CADFace':(CADFace(), {'CADGeometry':2, 'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'CADLayer':(CADLayer(), {'CADGeometry':2, 'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'CADPart':(CADPart(), {'CADGeometry':2, 'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'CartoonVolumeStyle':(CartoonVolumeStyle(), {'Core':1, 'Grouping':1, 'VolumeRendering':3, 'Rendering':1, 'Shape':1}),
        'CGEIndexedFaceSet':(CGEIndexedFaceSet(),      {'CastleEngine':1, 'Core':1, 'Geometry3D':3, 'Grouping':1, 'Rendering':5, 'Shape':1, 'Texturing':1}), # Castle Game Engine - character skeleton custom node
        'CGESkin':(CGESkin(),                          {'CastleEngine':1, 'Core':1, 'Geometry3D':3, 'Grouping':1, 'HAnim':1, 'Navigation':2, 'Rendering':1, 'Shape':1, 'Texturing':1}), # Castle Game Engine - character skeleton custom node
        'CGEIndexedTriangleSet':(CGEIndexedTriangleSet(), {'CastleEngine':1, 'Core':1, 'Grouping':1, 'Rendering':5}),
        'ChannelMerger':(ChannelMerger(), {'Core':1, 'Sound':2, 'Time':1}),
        'ChannelSelector':(ChannelSelector(), {'Core':1, 'Sound':2, 'Time':1}),
        'ChannelSplitter':(ChannelSplitter(), {'Core':1, 'Sound':2, 'Time':1}),
        'Circle2D':(Circle2D(), {'Core':1, 'Geometry2D':2, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'ClearcoatMaterialExtension':(ClearcoatMaterialExtension(), {'X_ITE':1}), # X_ITE - glTF extension
        'ClipPlane':(ClipPlane(), {'Core':1, 'Grouping':1, 'Rendering':5}),
        'CollidableOffset':(CollidableOffset(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':1}),
        'CollidableShape':(CollidableShape(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':1}),
        'Collision':(Collision(), {'Core':1, 'EnvironmentalSensor':2, 'Grouping':1, 'Navigation':2, 'Shape':1}),
        'CollisionCollection':(CollisionCollection(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':1}),
        'CollisionSensor':(CollisionSensor(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':2}),
        'CollisionSpace':(CollisionSpace(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':1}),
        'Color':(Color(), {'Core':1, 'Grouping':1, 'Rendering':1}),
        'ColorChaser':(ColorChaser(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'ColorDamper':(ColorDamper(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'ColorInterpolator':(ColorInterpolator(), {'Core':1, 'Grouping':1, 'Shape':1, 'Interpolation':2}),
        'ColorRGBA':(ColorRGBA(), {'Core':1, 'Grouping':1, 'Rendering':3}),
        'ComposedCubeMapTexture':(ComposedCubeMapTexture(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'CubeMapTexturing':1, 'Texturing':1}),
        'ComposedShader':(ComposedShader(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shaders':1, 'Shape':1}),
        'ComposedTexture3D':(ComposedTexture3D(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing3D':1, 'Texturing':1}),
        'ComposedVolumeStyle':(ComposedVolumeStyle(), {'Core':1, 'Grouping':1, 'VolumeRendering':3, 'Rendering':1, 'Shape':1}),
        'Cone':(Cone(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'ConeEmitter':(ConeEmitter(), {'Core':1, 'Grouping':1, 'ParticleSystems':1, 'Rendering':1, 'Shape':1}),
        'Contact':(Contact(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':2}),
        'Contour2D':(Contour2D(), {'Core':1, 'Grouping':1, 'Interpolation':1, 'NURBS':4, 'Shape':1, 'Texturing':1}),
        'ContourPolyline2D':(ContourPolyline2D(), {'Core':1, 'Grouping':1, 'Interpolation':1, 'NURBS':3, 'Shape':1, 'Texturing':1}),
        'Convolver':(Convolver(), {'Core':1, 'Sound':2, 'Time':1}),
        'Coordinate':(Coordinate(), {'Core':1, 'Grouping':1, 'Rendering':1}),
        'CoordinateChaser':(CoordinateChaser(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'CoordinateDamper':(CoordinateDamper(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'CoordinateDouble':(CoordinateDouble(), {'Core':1, 'Grouping':1, 'Rendering':1}),
        'CoordinateInterpolator':(CoordinateInterpolator(), {'Core':1, 'Grouping':1, 'Shape':1, 'Interpolation':1}),
        'CoordinateInterpolator2D':(CoordinateInterpolator2D(), {'Core':1, 'Grouping':1, 'Shape':1, 'Interpolation':3}),
        'Cylinder':(Cylinder(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'CylinderSensor':(CylinderSensor(), {'Core':1, 'Grouping':1, 'Shape':1, 'PointingDeviceSensor':1}),
        ####################################### D
        'Delay':(Delay(), {'Core':1, 'Sound':2, 'Time':1}),
        'DiffuseTransmissionMaterialExtension':(DiffuseTransmissionMaterialExtension(), {'X_ITE':1}), # X_ITE - glTF extension
        'DirectionalLight':(DirectionalLight(), {'Core':1, 'Lighting':2, 'Shape':2}),
        'DISEntityManager':(DISEntityManager(), {'Core':1, 'DIS':2, 'Geometry3D':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':3, 'PointingDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'DISEntityTypeMapping':(DISEntityTypeMapping(), {'Core':1, 'DIS':2, 'Geometry3D':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':3, 'PointingDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'Disk2D':(Disk2D(), {'Core':1, 'Geometry2D':2, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'DispersionMaterialExtension':(DispersionMaterialExtension(), {'X_ITE':1}), # X_ITE - glTF extension
        'DoubleAxisHingeJoint':(DoubleAxisHingeJoint(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':2}),
        'DynamicsCompressor':(DynamicsCompressor(), {'Core':1, 'Sound':2, 'Time':1}),
        ####################################### E
        'EaseInEaseOut':(EaseInEaseOut(), {'Core':1, 'Grouping':1, 'Shape':1, 'Interpolation':4}),
        'EdgeEnhancementVolumeStyle':(EdgeEnhancementVolumeStyle(), {'Core':1, 'Grouping':1, 'VolumeRendering':2, 'Rendering':1, 'Shape':1}),
        'ElevationGrid':(ElevationGrid(), {'Core':1, 'Geometry3D':4, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'EmissiveStrengthMaterialExtension':(EmissiveStrengthMaterialExtension(), {'X_ITE':1}), # X_ITE - glTF extension
        'EnvironmentLight':(EnvironmentLight(), {'Core':1, 'Lighting':3, 'Shape':2}), # X3D 4.1 specification
        'EspduTransform':(EspduTransform(), {'Core':1, 'DIS':1, 'Geometry3D':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':3, 'PointingDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'ExplosionEmitter':(ExplosionEmitter(), {'Core':1, 'Grouping':1, 'ParticleSystems':1, 'Rendering':1, 'Shape':1}),
        'Extrusion':(Extrusion(), {'Core':1, 'Geometry3D':4, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        ####################################### F
        'FillProperties':(FillProperties(), {'Core':1, 'Lighting':4, 'Rendering':1, 'Texturing':1, 'Shape':3}),
        'FloatVertexAttribute':(FloatVertexAttribute(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shaders':1, 'Shape':1}),
        'Fog':(Fog(), {'Core':1, 'Time':1, 'Grouping':1, 'EnvironmentalEffects':2}),
        'FogCoordinate':(FogCoordinate(), {'Core':1, 'Time':1, 'Grouping':1, 'EnvironmentalEffects':3}),
        'FontStyle':(FontStyle(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Text':1}),
        'ForcePhysicsModel':(ForcePhysicsModel(), {'Core':1, 'Grouping':1, 'ParticleSystems':1, 'Rendering':1, 'Shape':1}),
        ####################################### G
        'Gain':(Gain(), {'Core':1, 'Sound':2, 'Time':1}),
        'GaussianSplats':(GaussianSplats(), {'Core':1, 'GaussianSplats':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'GeneratedCubeMapTexture':(GeneratedCubeMapTexture(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'CubeMapTexturing':3, 'Texturing':1}),
        'GeoCoordinate':(GeoCoordinate(), {'Core':1, 'Geometry3D':1, 'Geospatial':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':1, 'PointDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'GeoElevationGrid':(GeoElevationGrid(), {'Core':1, 'Geometry3D':1, 'Geospatial':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':1, 'PointDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'GeoLocation':(GeoLocation(), {'Core':1, 'Geometry3D':1, 'Geospatial':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':1, 'PointDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'GeoLOD':(GeoLOD(), {'Core':1, 'Geometry3D':1, 'Geospatial':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':1, 'PointDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'GeoMetadata':(GeoMetadata(), {'Core':1, 'Geometry3D':1, 'Geospatial':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':1, 'PointDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'GeoOrigin':(GeoOrigin(), {'Core':1, 'Geometry3D':1, 'Geospatial':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':1, 'PointDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'GeoPositionInterpolator':(GeoPositionInterpolator(), {'Core':1, 'Geometry3D':1, 'Geospatial':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':1, 'PointDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'GeoProximitySensor':(GeoProximitySensor(), {'Core':1, 'Geometry3D':1, 'Geospatial':2, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':1, 'EnvironmentalDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'GeoTouchSensor':(GeoTouchSensor(), {'Core':1, 'Geometry3D':1, 'Geospatial':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':1, 'PointDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'GeoTransform':(GeoTransform(), {'Core':1, 'Geometry3D':1, 'Geospatial':2, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':1, 'EnvironmentalDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'GeoViewpoint':(GeoViewpoint(), {'Core':1, 'Geometry3D':1, 'Geospatial':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':1, 'PointDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'Group':(Group(), {'Core':1,'Grouping':1}),
        ####################################### H
        'HAnimDisplacer':(HAnimDisplacer(), {'Core':1, 'Geometry3D':2, 'Grouping':1, 'Shape':1, 'Texturing':1, 'Navigation':2, 'HAnim':3}),
        'HAnimHumanoid':(HAnimHumanoid(), {'Core':1, 'Geometry3D':2, 'Grouping':1, 'Shape':1, 'Texturing':1, 'Navigation':2, 'HAnim':3, 'Rendering':5}),
        'HAnimJoint':(HAnimJoint(), {'Core':1, 'Geometry3D':2, 'Grouping':1, 'Shape':1, 'Texturing':1, 'Navigation':2, 'HAnim':3}),
        'HAnimMotion':(HAnimMotion(), {'Core':1, 'Geometry3D':2, 'Grouping':1, 'Shape':1, 'Texturing':1, 'Navigation':2, 'HAnim':3}),
        'HAnimSegment':(HAnimSegment(), {'Core':1, 'Geometry3D':2, 'Grouping':1, 'Shape':1, 'Texturing':1, 'Navigation':2, 'HAnim':3}),
        'HAnimSite':(HAnimSite(), {'Core':1, 'Geometry3D':2, 'Grouping':1, 'Shape':1, 'Texturing':1, 'Navigation':2, 'HAnim':3}),
        ####################################### I
        'ImageCubeMapTexture':(ImageCubeMapTexture(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'CubeMapTexturing':2, 'Texturing':1}),
        'ImageTexture':(ImageTexture(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'ImageTexture3D':(ImageTexture3D(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing3D':2, 'Texturing':1}),
        'IndexedFaceSet':(IndexedFaceSet(), {'Core':1, 'Geometry3D':3, 'Grouping':1, 'Rendering':5, 'Shape':1}),
        'IndexedLineSet':(IndexedLineSet(), {'Core':1, 'Grouping':1, 'Rendering':2}),
        'IndexedQuadSet':(IndexedQuadSet(), {'CADGeometry':1, 'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'IndexedTriangleFanSet':(IndexedTriangleFanSet(), {'Core':1, 'Grouping':1, 'Rendering':3}),
        'IndexedTriangleSet':(IndexedTriangleSet(), {'Core':1, 'Grouping':1, 'Rendering':5}),
        'IndexedTriangleStripSet':(IndexedTriangleStripSet(), {'Core':1, 'Grouping':1, 'Rendering':3}),
        'Inline':(Inline(),{'Core':1, 'Grouping':1, 'Shape':2, 'Lighting':3, 'Networking':4}),
        'IntegerSequencer':(IntegerSequencer(), {'Core':1, 'Grouping':1, 'EventUtilities':1}),
        'IntegerTrigger':(IntegerTrigger(), {'Core':1, 'Grouping':1, 'EventUtilities':1}),
        'IORMaterialExtension':(IORMaterialExtension(), {'X_ITE':1}), # X_ITE - glTF extension
        'IridescenceMaterialExtension':(IridescenceMaterialExtension(), {'X_ITE':1}), # X_ITE - glTF extension
        'IsoSurfaceVolumeData':(IsoSurfaceVolumeData(), {'Core':1, 'Grouping':1, 'VolumeRendering':2, 'Rendering':1, 'Shape':1}),
        ####################################### K
        'KeySensor':(KeySensor(), {'Core':1, 'KeyDeviceSensor':1}),
        ####################################### L
        'Layer':(Layer(), {'Core':1, 'Grouping':1, 'Layering':1}),
        'LayerSet':(LayerSet(), {'Core':1, 'Grouping':1, 'Layering':1}),
        'Layout':(Layout(), {'Core':1, 'Grouping':1, 'Layering':1, 'Layout':2}),
        'LayoutGroup':(LayoutGroup(), {'Core':1, 'Grouping':1, 'Layering':1, 'Layout':1}),
        'LayoutLayer':(LayoutLayer(), {'Core':1, 'Grouping':1, 'Layering':1, 'Layout':1}),
        'LinePickSensor':(LinePickSensor(), {'Core':1, 'Grouping':1, 'Picking':1, 'Rendering':1, 'Shape':1}),
        'LineProperties':(LineProperties(), {'Core':1, 'Lighting':4, 'Rendering':1, 'Texturing':1, 'Shape':2}),
        'LineSet':(LineSet(), {'Core':1, 'Grouping':1, 'Rendering':2}),
        'ListenerPointSource':(ListenerPointSource(), {'Core':1, 'Sound':3, 'Time':1}),
        'LoadSensor':(LoadSensor(), {'Core':1, 'Grouping':1, 'Networking':3}),
        'LocalFog':(LocalFog(), {'Core':1, 'Time':1, 'Grouping':1, 'EnvironmentalEffects':3}),
        'LOD':(LOD(), {'Core':1, 'EnvironmentalSensor':2, 'Grouping':1, 'Navigation':2, 'Shape':1}),
        ####################################### M
        'Material':(Material(), {'Core':1, 'Lighting':4, 'Rendering':1, 'Texturing':1, 'Shape':2}),
        'Matrix3VertexAttribute':(Matrix3VertexAttribute(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shaders':1, 'Shape':1}),
        'Matrix4VertexAttribute':(Matrix4VertexAttribute(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shaders':1, 'Shape':1}),
        'MetadataBoolean':(MetadataBoolean(), {'Core':1}),
        'MetadataDouble':(MetadataDouble(), {'Core':1}),
        'MetadataFloat':(MetadataFloat(), {'Core':1}),
        'MetadataInteger':(MetadataInteger(), {'Core':1}),
        'MetadataSet':(MetadataSet(), {'Core':1}),
        'MetadataString':(MetadataString(), {'Core':1}),
        'MicrophoneSource':(MicrophoneSource(), {'Core':1, 'Sound':2, 'Time':1}),
        'MotorJoint':(MotorJoint(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':2}),
        'MovieTexture':(MovieTexture(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing':4}),
        'MultiTexture':(MultiTexture(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing':3}),
        'MultiTextureCoordinate':(MultiTextureCoordinate(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing':2}),
        'MultiTextureTransform':(MultiTextureTransform(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing':2}),
        ####################################### N
        'NavigationInfo':(NavigationInfo(), {'Core':1, 'EnvironmentalSensor':2, 'Grouping':1, 'Navigation':2, 'Shape':1}),
        'Normal':(Normal(), {'Core':1, 'Grouping':1, 'Rendering':2}),
        'NormalInterpolator':(NormalInterpolator(), {'Core':1, 'Grouping':1, 'Shape':1, 'Interpolation':2}),
        'NurbsCurve':(NurbsCurve(), {'Core':1, 'Grouping':1, 'Interpolation':1, 'NURBS':1, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'NurbsCurve2D':(NurbsCurve2D(), {'Core':1, 'Grouping':1, 'Interpolation':1, 'NURBS':3, 'Shape':1, 'Texturing':1}),
        'NurbsOrientationInterpolator':(NurbsOrientationInterpolator(), {'Core':1, 'Grouping':1, 'Interpolation':1, 'NURBS':1, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'NurbsPatchSurface':(NurbsPatchSurface(), {'Core':1, 'Grouping':1, 'Interpolation':1, 'NURBS':1, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'NurbsPositionInterpolator':(NurbsPositionInterpolator(), {'Core':1, 'Grouping':1, 'Interpolation':1, 'NURBS':1, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'NurbsSet':(NurbsSet(), {'Core':1, 'Grouping':1, 'Interpolation':1, 'NURBS':2, 'Shape':1, 'Texturing':1}),
        'NurbsSurfaceInterpolator':(NurbsSurfaceInterpolator(), {'Core':1, 'Grouping':1, 'Interpolation':1, 'NURBS':1, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'NurbsSweptSurface':(NurbsSweptSurface(), {'Core':1, 'Grouping':1, 'Interpolation':1, 'NURBS':3, 'Shape':1, 'Texturing':1}),
        'NurbsSwungSurface':(NurbsSwungSurface(), {'Core':1, 'Grouping':1, 'Interpolation':1, 'NURBS':3, 'Shape':1, 'Texturing':1}),
        'NurbsTextureCoordinate':(NurbsTextureCoordinate(), {'Core':1, 'Grouping':1, 'Interpolation':1, 'NURBS':1, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'NurbsTrimmedSurface':(NurbsTrimmedSurface(), {'Core':1, 'Grouping':1, 'Interpolation':1, 'NURBS':4, 'Shape':1, 'Texturing':1}),
        ####################################### O
        'OpacityMapVolumeStyle':(OpacityMapVolumeStyle(), {'Core':1, 'Grouping':1, 'VolumeRendering':2, 'Rendering':1, 'Shape':1}),
        'OrientationChaser':(OrientationChaser(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'OrientationDamper':(OrientationDamper(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'OrientationInterpolator':(OrientationInterpolator(), {'Core':1, 'Grouping':1, 'Shape':1, 'Interpolation':1}),
        'OrthoViewpoint':(OrthoViewpoint(), {'Core':1, 'EnvironmentalSensor':2, 'Grouping':1, 'Navigation':3, 'Shape':1}),
        'OscillatorSource':(OscillatorSource(), {'Core':1, 'Sound':2, 'Time':1}),
        ####################################### P
        'PackagedShader':(PackagedShader(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shaders':1, 'Shape':1}),
        'ParticleSystem':(ParticleSystem(), {'Core':1, 'Grouping':1, 'ParticleSystems':3, 'Rendering':1, 'Shape':1}),
        'PeriodicWave':(PeriodicWave(), {'Core':1, 'Sound':2, 'Time':1}),
        'PhysicalMaterial':(PhysicalMaterial(), {'Core':1, 'Lighting':4, 'Rendering':1, 'Texturing':1, 'Shape':2}),
        'PhysicalMaterialExt':(PhysicalMaterialExt(), {'Core':1, 'Lighting':4, 'Rendering':1, 'Texturing':1, 'Shape':2, 'X_ITE':1}), # Required for X_ITE - glTF extension export.
        'PhysicalMaterial_X3DOM':(PhysicalMaterial_X3DOM(), {'Core':1, 'Lighting':4, 'Rendering':1, 'Texturing':1, 'Shape':2}), # Required for basic X3DOM Texture Support
        'PickableGroup':(PickableGroup(), {'Core':1, 'Grouping':1, 'Picking':1, 'Rendering':1, 'Shape':1}),
        'PixelTexture':(PixelTexture(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'PixelTexture3D':(PixelTexture3D(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing3D':1, 'Texturing':1}),
        'PlaneSensor':(PlaneSensor(), {'Core':1, 'Grouping':1, 'Shape':1, 'PointingDeviceSensor':1}),
        'PointEmitter':(PointEmitter(), {'Core':1, 'Grouping':1, 'ParticleSystems':1, 'Rendering':1, 'Shape':1}),
        'PointLight':(PointLight(), {'Core':1, 'Lighting':3, 'Shape':2}),
        'PointPickSensor':(PointPickSensor(), {'Core':1, 'Grouping':1, 'Picking':1, 'Rendering':1, 'Shape':1}),
        'PointProperties':(PointProperties(), {'Core':1, 'Lighting':4, 'Rendering':1, 'Texturing':1, 'Shape':3}),
        'PointSet':(PointSet(), {'Core':1, 'Grouping':1, 'Rendering':2}),
        'Polyline2D':(Polyline2D(), {'Core':1, 'Geometry2D':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'PolylineEmitter':(PolylineEmitter(), {'Core':1, 'Grouping':1, 'ParticleSystems':1, 'Rendering':1, 'Shape':1}),
        'Polypoint2D':(Polypoint2D(), {'Core':1, 'Geometry2D':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'PositionChaser':(PositionChaser(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'PositionChaser2D':(PositionChaser2D(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'PositionDamper':(PositionDamper(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'PositionDamper2D':(PositionDamper2D(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'PositionInterpolator':(PositionInterpolator(), {'Core':1, 'Grouping':1, 'Shape':1, 'Interpolation':1}),
        'PositionInterpolator2D':(PositionInterpolator2D(), {'Core':1, 'Grouping':1, 'Shape':1, 'Interpolation':3}),
        'PrimitivePickSensor':(PrimitivePickSensor(), {'Core':1, 'Grouping':1, 'Picking':3, 'Rendering':1, 'Shape':1}),
        'ProgramShader':(ProgramShader(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shaders':1, 'Shape':1}),
        'ProjectionVolumeStyle':(ProjectionVolumeStyle(), {'Core':1, 'Grouping':1, 'VolumeRendering':2, 'Rendering':1, 'Shape':1}),
        'ProximitySensor':(ProximitySensor(), {'Core':1, 'Grouping':1, 'Navigation':1, 'Time':1, 'EnvironmentalSensor':2}),
        ####################################### Q
        'QuadSet':(QuadSet(), {'CADGeometry':1, 'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        ####################################### R
        'ReceiverPdu':(ReceiverPdu(), {'Core':1, 'DIS':1, 'Geometry3D':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':3, 'PointingDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'Rectangle2D':(Rectangle2D(), {'Core':1, 'Geometry2D':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'RigidBody':(RigidBody(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':2}),
        'RigidBodyCollection':(RigidBodyCollection(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':2}),
        'ROUTE':(ROUTE(), {'Core':1}),
        ####################################### S
        'ScalarChaser':(ScalarChaser(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'ScalarDamper':(ScalarDamper(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'ScalarInterpolator':(ScalarInterpolator(), {'Core':1, 'Grouping':1, 'Shape':1, 'Interpolation':1}),
        'ScreenFontStyle':(ScreenFontStyle(), {'Core':1, 'Grouping':1, 'Layering':1, 'Layout':2, 'Text':1}),
        'ScreenGroup':(ScreenGroup(), {'Core':1, 'Grouping':1, 'Layering':1, 'Layout':2, 'Text':1}),
        'Script':(Script(), {'Core':1, 'Scripting':1}),
        'SegmentedVolumeData':(SegmentedVolumeData(), {'Core':1, 'Grouping':1, 'VolumeRendering':2, 'Rendering':1, 'Shape':1}),
        'ShadedVolumeStyle':(ShadedVolumeStyle(), {'Core':1, 'Grouping':1, 'VolumeRendering':4, 'Rendering':1, 'Shape':1}),
        'ShaderPart':(ShaderPart(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shaders':1, 'Shape':1}),
        'ShaderProgram':(ShaderProgram(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shaders':1, 'Shape':1}),
        'Shape':(Shape(), {'Core':1, 'Rendering':1, 'Texturing':1, 'Shape':1}),
        'SheenMaterialExtension':(SheenMaterialExtension(), {'X_ITE':1}), # X_ITE - glTF extension
        'SignalPdu':(SignalPdu(), {'Core':1, 'DIS':1, 'Geometry3D':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':3, 'PointingDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'SilhouetteEnhancementVolumeStyle':(SilhouetteEnhancementVolumeStyle(), {'Core':1, 'Grouping':1, 'VolumeRendering':2, 'Rendering':1, 'Shape':1}),
        'SingleAxisHingeJoint':(SingleAxisHingeJoint(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':2}),
        'SliderJoint':(SliderJoint(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':2}),
        'Sound':(Sound(), {'Core':1, 'Sound':2, 'Time':1}),
        'SpatialSound':(SpatialSound(), {'Core':1, 'Sound':3, 'Time':1}),
        'SpecularMaterialExtension':(SpecularMaterialExtension(), {'X_ITE':1}), # X_ITE - glTF extension
        'Sphere':(Sphere(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'SphereSensor':(SphereSensor(), {'Core':1, 'Grouping':1, 'Shape':1, 'PointingDeviceSensor':1}),
        'Skin':(CGESkin(), {'CastleEngine':1, 'Core':1, 'Geometry3D':3, 'Grouping':1, 'HAnim':1, 'Navigation':2, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'SplinePositionInterpolator':(SplinePositionInterpolator(), {'Core':1, 'Grouping':1, 'Shape':1, 'Interpolation':4}),
        'SplinePositionInterpolator2D':(SplinePositionInterpolator2D(), {'Core':1, 'Grouping':1, 'Shape':1, 'Interpolation':4}),
        'SplineScalarInterpolator':(SplineScalarInterpolator(), {'Core':1, 'Grouping':1, 'Shape':1, 'Interpolation':4}),
        'SpotLight':(SpotLight(), {'Core':1, 'Lighting':3, 'Shape':2}),
        'SquadOrientationInterpolator':(SquadOrientationInterpolator(), {'Core':1, 'Grouping':1, 'Shape':1, 'Interpolation':5}),
        'StaticGroup':(StaticGroup(), {'Core':1,'Grouping':3}),
        'StreamAudioDestination':(StreamAudioDestination(), {'Core':1, 'Sound':2, 'Time':1}),
        'StreamAudioSource':(StreamAudioSource(), {'Core':1, 'Sound':2, 'Time':1}),
        'StringSensor':(StringSensor(), {'Core':1, 'KeyDeviceSensor':2}),
        'SurfaceEmitter':(SurfaceEmitter(), {'Core':1, 'Grouping':1, 'ParticleSystems':2, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'Switch':(Switch(), {'Core':1,'Grouping':2}),
        ####################################### T
        'Tangent':(Tangent(), {'Core':1, 'Grouping':1, 'Rendering':5}),
        'TexCoordChaser2D':(TexCoordChaser2D(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'TexCoordDamper2D':(TexCoordDamper2D(), {'Core':1, 'Grouping':1, 'Followers':1, 'Rendering':1, 'Shape':1}),
        'Text':(Text(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Text':1}),
        'TextureBackground':(TextureBackground(), {'Core':1, 'Time':1, 'Grouping':1, 'EnvironmentalEffects':3}),
        'TextureCoordinate':(TextureCoordinate(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'TextureCoordinate3D':(TextureCoordinate3D(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing3D':1, 'Texturing':1}),
        'TextureCoordinate4D':(TextureCoordinate4D(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing3D':1, 'Texturing':1}),
        'TextureCoordinateGenerator':(TextureCoordinateGenerator(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing':2}),
        'TextureProjector':(TextureProjector(), {'Core':1, 'Grouping':1, 'TextureProjection':1, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'TextureProjectorParallel':(TextureProjectorParallel(), {'Core':1, 'Grouping':1, 'TextureProjection':2, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'TextureProperties':(TextureProperties(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing':2}),
        'TextureTransform':(TextureTransform(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'TextureTransform3D':(TextureTransform3D(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing3D':1, 'Texturing':1}),
        'TextureTransformMatrix3D':(TextureTransformMatrix3D(), {'Core':1, 'Grouping':1, 'Rendering':1, 'Shape':1, 'Texturing3D':1, 'Texturing':1}),
        'TimeSensor':(TimeSensor(), {'Core':1,'Time':2}),
        'TimeTrigger':(TimeTrigger(), {'Core':1, 'Grouping':1, 'EventUtilities':1}),
        'ToneMappedVolumeStyle':(ToneMappedVolumeStyle(), {'Core':1, 'Grouping':1, 'VolumeRendering':2, 'Rendering':1, 'Shape':1}),
        'TouchSensor':(TouchSensor(), {'Core':1, 'Grouping':1, 'Shape':1, 'PointingDeviceSensor':1}),
        'Transform':(Transform(), {'Core':1,'Grouping':1}),
        'TransformSensor':(TransformSensor(), {'Core':1, 'Grouping':1, 'Navigation':1, 'Time':1, 'EnvironmentalSensor':3}),
        'TransmissionMaterialExtension':(TransmissionMaterialExtension(), {'X_ITE':1}), # X_ITE - glTF extension
        'TransmitterPdu':(TransmitterPdu(), {'Core':1, 'DIS':1, 'Geometry3D':1, 'Grouping':3, 'Interpolation':1, 'Navigation':1, 'Networking':3, 'PointingDeviceSensor':1, 'Rendering':1, 'Shape':1, 'Time':1}),
        'TriangleFanSet':(TriangleFanSet(), {'Core':1, 'Grouping':1, 'Rendering':3}),
        'TriangleSet':(TriangleSet(), {'Core':1, 'Grouping':1, 'Rendering':3}),
        'TriangleSet2D':(TriangleSet2D(), {'Core':1, 'Geometry2D':1, 'Grouping':1, 'Rendering':1, 'Shape':1}),
        'TriangleStripSet':(TriangleStripSet(), {'Core':1, 'Grouping':1, 'Rendering':3}),
        'TwoSidedMaterial':(TwoSidedMaterial(), {'Core':1, 'Lighting':4, 'Rendering':1, 'Texturing':1, 'Shape':3}),
        ####################################### U
        'UniversalJoint':(UniversalJoint(), {'Core':1, 'Geometry3D':1, 'Grouping':1, 'Shape':1, 'RigidBodyPhysics':2}),
        'UnlitMaterial':(UnlitMaterial(), {'Core':1, 'Rendering':1, 'Texturing':1, 'Shape':1}),
        ####################################### V
        'Viewpoint':(Viewpoint(), {'Core':1, 'Navigation':1}),
        'ViewpointGroup':(ViewpointGroup(), {'Core':1, 'EnvironmentalSensor':2, 'Grouping':1, 'Navigation':3, 'Shape':1}),
        'Viewport':(Viewport(), {'Core':1, 'Grouping':1, 'Layering':1}),
        'VisibilitySensor':(VisibilitySensor(), {'Core':1, 'Grouping':1, 'Navigation':1, 'Time':1, 'EnvironmentalSensor':2}),
        'VolumeData':(VolumeData(), {'Core':1, 'Grouping':1, 'VolumeRendering':1, 'Rendering':1, 'Shape':1}),
        'VolumeEmitter':(VolumeEmitter(), {'Core':1, 'Grouping':1, 'ParticleSystems':2, 'Rendering':1, 'Shape':1, 'Texturing':1}),
        'VolumeMaterialExtension':(VolumeMaterialExtension(), {'X_ITE':1}), # X_ITE - glTF extension
        'VolumePickSensor':(VolumePickSensor(), {'Core':1, 'Grouping':1, 'Picking':3, 'Rendering':1, 'Shape':1}),
        'VolumeScatterMaterialExtension':(VolumeScatterMaterialExtension(), {'X_ITE':1}), # X_ITE - glTF extension
        ####################################### W
        'WaveShaper':(WaveShaper(), {'Core':1, 'Sound':2, 'Time':1}),
        'WindPhysicsModel':(WindPhysicsModel(), {'Core':1, 'Grouping':1, 'ParticleSystems':1, 'Rendering':1, 'Shape':1}),
        'WorldInfo':(WorldInfo(), {'Core':1})
        })

    result = _cache.get(x3dType)
    if result is None:
        upstream_type = globals().get(x3dType)
        if (isinstance(upstream_type, type)
                and hasattr(upstream_type, 'FIELD_DECLARATIONS')):
            components = {
                'FontLibrary': {'Core': 1, 'Text': 1},
                'HAnimPose': {'Core': 1, 'HAnim': 3},
                'InlineGeometry': {'Core': 1, 'Networking': 4, 'Rendering': 1},
                'RenderedTexture': {'Core': 1, 'Texturing': 4},
            }
            return (upstream_type(), components.get(x3dType, {'Core': 1}))
        return (None, {'NotFound': 0})
    node_or_class, profile_dict = result
    if isinstance(node_or_class, type):
        return (node_or_class, profile_dict)
    return (type(node_or_class)(), profile_dict)
