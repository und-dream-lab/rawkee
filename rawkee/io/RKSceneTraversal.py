import sys
import os
import re
import json
import logging
from rawkee.io.RKx3d import *
from typing import Final

log = logging.getLogger(__name__)


encx: Final[int] = 0 # X3D  XML     Encoding (*.x3d )
encv: Final[int] = 1 # X3D  Classic Encoding (*.x3dv)
encj: Final[int] = 2 # X3D  JSON    Encoding (*.x3dj)
ench: Final[int] = 3 # X3D  HTML5   Encoding (*.html)
encw: Final[int] = 4 # VRML 97      Encoding (*.wrl )


class RKSceneTraversal():
    def __init__(self):
        
        self.tabs = 0
        self.iofile = None
        self.enc = encx
        
        self.decimalLimit  = 16
        self.decimalPlaces = 16

        self.profileType = "Core"
        self.x3dVersion  = "4.1"
        self.profDict    = {}
        self.compDict    = {}
        self.metatags    = []

        ###### Migrating ######
        self.ignoredNodes  = []
        self.haveBeenNodes = {}
        self.generatedX3D  = {}
        #######################

        # 36
        self.full           = {'Core':2,                'Time':2,                   'Networking':4,             'Grouping':3,
                            'Rendering':5,              'Shape':4,                  'Geometry3D':4,             'Geometry2D':2,
                            'Text':1,                   'Sound':3,                  'Lighting':3,               'Texturing':4,
                            'Interpolation':5,          'PointingDeviceSensor':1,   'KeyDeviceSensor':2,
                            'EnvironmentalSensor':3,    'Navigation':3,             'EnvironmentalEffects':4,   'Geospatial':2,
                            'HAnim':3,                  'NURBS':4,                  'DIS':2,                    'Scripting':1,
                            'EventUtilities':1,         'Shaders':1,                'CADGeometry':2,            'Texturing3D':2,
                            'CubeMapTexturing':3,       'Layering':1,               'Layout':2,                 'RigidBodyPhysics':2,
                            'Picking':3,                'Followers':1,              'ParticleSystems':3,        'VolumeRendering':4,
                            'TextureProjection':2,      'GaussianSplats':1}

        # 20
        self.immersive      = {'Core':2,                'Time':1,                   'Networking':3,             'Grouping':2,
                            'Rendering':3,              'Shape':2,                  'Geometry3D':4,             'Geometry2D':1,
                            'Text':1,                   'Sound':1,                  'Lighting':2,               'Texturing':3,
                            'Interpolation':2,          'PointingDeviceSensor':1,   'KeyDeviceSensor':2,
                            'EnvironmentalSensor':2,    'Navigation':2,             'EnvironmentalEffects':2,   'Scripting':1,
                            'EventUtilities':1}
        
        # 16
        self.interactive    = {'Core':1,                'Time':1,                   'Networking':2,             'Grouping':2,
                            'Rendering':3,              'Shape':1,                  'Geometry3D':3,             'Lighting':2,
                            'Texturing':2,              'Interpolation':2,          'PointingDeviceSensor':1,   'KeyDeviceSensor':1,
                            'EnvironmentalSensor':1,    'Navigation':1,             'EnvironmentalEffects':1,   'EventUtilities':1}

        # 14
        self.mp4Interactive = {'Core':1,                'Time':1,                   'Networking':2,             'Grouping':2,
                            'Rendering':1,              'Shape':1,                  'Geometry3D':2,             'Lighting':2,
                            'Texturing':1,              'Interpolation':2,          'PointingDeviceSensor':1,   
                            'EnvironmentalSensor':1,    'Navigation':1,             'EnvironmentalEffects':1}

        # 12
        self.interchange    = {'Core':1,                'Time':1,                   'Networking':1,             'Grouping':1,
                            'Rendering':3,              'Shape':1,                  'Geometry3D':2,             'Lighting':1,
                            'Texturing':2,              'Interpolation':2,          'Navigation':1,             'EnvironmentalEffects':1}
        
        # 10
        self.cadInterchange = {'Core':1,                'Networking':2,             'Grouping':1,               'Rendering':4,
                            'Shape':2,                  'Lighting':1,               'Texturing':2,              'Navigation':3,
                            'Shaders':1,                'CADGeometry':2}
        
        # 1
        self.core = {'Core':1}
                            
        self.profiles = {"Full":self.full, "Immersive":self.immersive, "Interactive":self.interactive, "MPG4Interactive":self.mp4Interactive, "Interchange":self.interchange, "CADInterchange":self.cadInterchange, "Core":self.core}

        
    # Function that writes to disk.
    def x3d2disk(self, x3dDoc, fullPath, exEncoding):
        with open(fullPath, "w") as exFile:
            self.startExport(x3dDoc, exFile, exEncoding)
        log.info('Saved: %s', fullPath)


    def startExport(self, x3dDoc, iofile, encoding):
        self.iofile = iofile
        if   encoding == "x3d":
            self.enc = encx
        elif encoding == "x3dv":
            self.enc = encv
        elif encoding == "x3dj" or encoding == "json":
            self.enc = encj
        elif encoding == "html":
            self.enc = ench
            
        self.writeHeader()
        scLen = len(x3dDoc.Scene.children)
        for idx in range(scLen):
            node = x3dDoc.Scene.children[idx]
            
            tMulti = False
            if encoding == "x3dj" or encoding == "json":
                tMulti = True
            if idx < (scLen - 1):
                self.processNode(node, tMulti, True, cField="children")
            else:
                self.processNode(node, tMulti, False, cField="children")
        self.writeFooter()

        self.profileType = "Core"
        self.x3dVersion  = "4.1"
        self.profDict.clear()
        self.compDict.clear()
        self.metatags.clear()


    def processNode(self, node, isMulti, addComma, cField=""):
        nType   = type(node).__name__
        
        sFieldsList = []
        mFieldsList  = []
        
        sNodeList  = []
        mNodeList   = []

        #compNode = self.instantiateNodeFromString(nType)
        compNode = instantiateNodeFromString(nType)[0]
        pastMeta = False
        nDict = vars(node)

        for key, value in nDict.items():
            if key == "rkWeightsData":
                print("Debug: " + node.DEF + ", " + key)
                
            #if nType == "field":
            #    print("Debug2: " + key)
                
            keyp = key.split('_')
            if len(keyp) < 4:
                continue
            if   keyp[1] == "X3DNode":
                if   keyp[3] == "DEF" and node.DEF != "":
                    sFieldsList.append("DEF")
                    
                elif keyp[3] == "USE" and node.USE:
                    sFieldsList.append("USE")
                    
                elif keyp[3] == "metadata": #and pastMeta == False:
                    pastMeta = True
                    
            elif keyp[1] == "ROUTE":
                if   keyp[3] == "fromField" and value != "":
                    sFieldsList.append("fromField")
                    
                elif keyp[3] == "toField"   and value != "":
                    sFieldsList.append("toField")
                
                elif keyp[3] == "fromNode"  and value != "":
                    sFieldsList.append("fromNode")
                
                elif keyp[3] == "toNode"    and value != "":
                    sFieldsList.append("toNode")
            
            #elif keyp[1] == "field":
            #    if   keyp[3] == "name" and value != "":
            #        sFieldsList.append("name")
            #        
            #    elif keyp[3] == "type" and value != "":
            #        sFieldsList.append("type")
            #        
            #    elif keyp[3] == "accessType" and value != "":
            #        sFieldsList.append("accessType")
            #        
            #    elif keyp[3] == "value" and value != "":
            #        sFieldsList.append("value")
            #        
            #    elif keyp[3] == "children" and value != None:
            #        mNodeList.append("children")
                    
            if pastMeta == False:# and keyp[3] == nType:
                continue
                
            #if keyp[3] == "metadata":
            #    print(compNode)
                
            # For some reason the '_Normal__vector' attribute doesn't show up as an instance of a list, eventhough it should.
            # So I added a one-off check for the vector attribute.
            if  isinstance(value, list): #or (keyp[1] == "Normal" and keyp[3] == "vector"):
                if len(value) > 0 and getattr(compNode,keyp[3]) != value:
                    if isinstance(value[0], (str, float, int, tuple, bool, type(None) ) ):
                        if value[0] != None:
                            mFieldsList.append(keyp[3])
                            #print('M Field: ' + keyp[3])
                    else:
                        mNodeList.append(keyp[3])

            else:
                # This is a fix for lighting nodes that have the 'global_' field.
                if keyp[3] == "global":
                    keyp[3] = "global_"
                if getattr(compNode,keyp[3]) != value:
                    if isinstance(value, (str, float, int, tuple, bool, type(None) ) ):
                        #if value != None:
                        sFieldsList.append(keyp[3])
                        #print('S Field: ' + keyp[3])
                    else:
                        #if getattr(compNode,keyp[3]) != value:
                        if keyp[3] != 'IS':
                            sNodeList.append(keyp[3])

        compNode = None

        # sourceCode is Python-only; exclude from normal field serialization
        if type(node).__name__ == 'Script':
            sFieldsList = [f for f in sFieldsList if f != 'sourceCode']

        self.processSortedNode(node.NAME(), node, sFieldsList, mFieldsList, sNodeList, mNodeList, isMulti, addComma, cField)


    def processSortedNode(self, nType, node, sFieldList, mFieldList, sNodeList, mNodeList, isMulti, addComma, cField):
        
        runUSE = False
        if hasattr(node, "USE"):
            if node.USE:  # None (set when DEF is non-empty) and '' are both falsy
                runUSE = True
        
        if runUSE == True:
        #if len(sFieldList) > 0 and sFieldList[0] == "USE":
            self.processUsed(nType, node, isMulti, addComma, cField)
        else:
            if   self.enc == encx:
                self.processNodeAsXML(    nType, node, True,  sFieldList, mFieldList, sNodeList, mNodeList, cField)
            elif self.enc == ench:
                self.processNodeAsHTML(   nType, node, True,  sFieldList, mFieldList, sNodeList, mNodeList, cField)
            elif self.enc == encv:
                self.processNodeAsClassic(nType, node, False, sFieldList, mFieldList, sNodeList, mNodeList, isMulti)
            elif self.enc == encj:
                self.processNodeAsJSON(   nType, node, False, sFieldList, mFieldList, sNodeList, mNodeList, isMulti, addComma)


    def processUsed(self, nType, node, isMulti, addComma, cField):
        mainline = ""
        if   self.enc == encx:
            mainline = "<" + nType + " USE='" + node.USE + "'"
            if cField != "":
                mainline += " containerField='" + cField + "'"
            mainline += "/>"
            
        elif self.enc == encv:
            mainline = "USE " + node.USE
            if isMulti == False:
                self.writeRemaining(mainline)
                return
            
        elif self.enc == encj:
            mainline = '{"' + nType + '":{"@USE":"' + node.USE + '"}}'
            if addComma == True:
                mainline += ","
            if isMulti == False:
                self.writeRemaining(mainline)
                return
            
        elif self.enc == ench:
            mainline = "<" + nType + " USE='" + node.USE + "'"
            if cField != "":
                mainline += " containerField='" + cField + "'"
            mainline += "></" + nType + ">"
            
        self.writeLine(mainline)


    def processROUTEAsClassic(self, node, sFieldList):
        self.writeLine("ROUTE " + getattr(node, sFieldList[1]) + "." + getattr(node, sFieldList[0]) + " TO " + getattr(node, sFieldList[3]) + "." + getattr(node, sFieldList[2]))


    @staticmethod
    def _udfHasValue(node):
        """True when a user-defined field carries an explicit default value."""
        if node.type in ('SFNode', 'MFNode'):
            return False
        value = node.value
        return value is not None and not (isinstance(value, (str, list, tuple)) and len(value) == 0)

    @staticmethod
    def _udfElement(value, upperBool, quoteStrings):
        """Lexical form of one SF value or tuple."""
        if isinstance(value, bool):
            return ('TRUE' if value else 'FALSE') if upperBool else ('true' if value else 'false')
        if isinstance(value, str):
            return '"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"' if quoteStrings else value
        if isinstance(value, (tuple, list)):
            return ' '.join(RKSceneTraversal._udfElement(v, upperBool, quoteStrings) for v in value)
        return str(value)

    def _udfValueText(self, node, style):
        """Serialize a user-defined field default per node.type; style is 'classic', 'xml' or 'json'."""
        fType, value = node.type, node.value
        upper = style == 'classic'
        if fType.startswith('MF'):
            items = list(value) if isinstance(value, (list, tuple)) else [value]
            if fType == 'MFString':
                text = ' '.join(self._udfElement(v, upper, True) for v in items)
            else:
                sep = ', ' if items and isinstance(items[0], (tuple, list)) else ' '
                text = sep.join(self._udfElement(v, upper, False) for v in items)
            return '[ ' + text + ' ]' if style == 'classic' else text
        return self._udfElement(value, upper, style == 'classic')

    @staticmethod
    def _classicQuotedString(value):
        """Return a Classic/X3D string literal with embedded escapes protected."""
        return '"' + str(value).replace('\\', '\\\\').replace('"', '\\"') + '"'

    def processFieldAsClassic(self, node, sFieldList, mFieldList, isMulti):
        fieldText = node.accessType + " " + node.type + " " + node.name
        if node.type == "SFNode":
            if len(node.children) > 0:
                self.writePrefix(fieldText)
                self.processNode(node.children[0], False, False)
            else:
                fieldText += " NULL"
                if isMulti:
                    self.writeLine(fieldText)
                else:
                    self.writeRemaining(fieldText)
        elif node.type == "MFNode":
            fieldText = fieldText + " ["
            self.writeLine(fieldText)
            if len(node.children) > 0:
                self.itabs()
                for child in node.children:
                    self.processNode(child, True, False)
                self.dtabs()
            self.writeLine("]")
            
        else:
            if self._udfHasValue(node):
                fieldText = fieldText + " " + self._udfValueText(node, 'classic')
            if isMulti == True:
                self.writeLine(fieldText)
            else:
                self.writeRemaining(fieldText)
        
        
    # This is only setup to handle Shader custom fields
    # TODO Change update Function to handle fields for Script, ExternProto, and Proto nodes
    def processNodeAsClassic(self, nType, node, showCF, sFieldList, mFieldList, sNodeList, mNodeList, isMulti):
        mainline = ""
        
        if nType == "ROUTE":
            self.processROUTEAsClassic(node, sFieldList)
            return
            
        if nType == "field":
            self.processFieldAsClassic(node, sFieldList, mFieldList, isMulti)
            return
            
        if isMulti == True:
            self.writeLine(     "DEF " + node.DEF + " " + nType + " {")
        else:
            self.writeRemaining("DEF " + node.DEF + " " + nType + " {")

        self.itabs()
        
        sflLen = len(sFieldList)
        mflLen = len(mFieldList)
        snlLen = len(sNodeList)
        mnlLen = len(mNodeList)
        scriptSrc = (getattr(node, 'sourceCode', '') or '') if nType == 'Script' else ''
        for fIdx in range(sflLen):
            tField = sFieldList[fIdx]

            if tField == "DEF":
                # Don't write out DEF as a node field
                continue
            # This is a fix for lighting nodes that have the 'global_' field.
            elif tField == "global_":
                tField = "global"
                
            value = getattr(node, sFieldList[fIdx])
            sValue = ""
            
            if isinstance(value, tuple):
                sValue = ' '.join([str(item) for item in value])
                sValue = sValue.strip()
                
            elif isinstance(value, bool):
                if value == True:
                    sValue = 'TRUE'
                else:
                    sValue = 'FALSE'
                    
            elif isinstance(value, str):
                sValue = self._classicQuotedString(value)
                if value == "":
                    # if the string has nothing in it, then don't export this field
                    continue
                
            else:
                sValue = str(value)
                
            pVal = tField + ' ' + sValue
            
            self.writeLine(pVal)
            
        for idx in range(mflLen):
            field = mFieldList[idx]
            
            values = getattr(node, field)
            sValue = ""
            if not values:
                continue
            if isinstance(values[0], tuple):
                sValue = ', '.join(' '.join(map(str, v)) for v in values)
                
            elif isinstance(values[0], bool):
                sValue = ', '.join('TRUE' if v else 'FALSE' for v in values)
                
            elif isinstance(values[0], str):
                strs = [self._classicQuotedString(v) for v in values]
                if nType == 'Script' and field == 'url' and scriptSrc:
                    strs.insert(0, self._classicInlineScript(scriptSrc))
                    scriptSrc = ''
                sValue = ', '.join(strs)
                
            else:
                sValue = ', '.join(map(str, values))
        
            pVal = field + ' [ ' + sValue + ' ]'
            
            self.writeLine(pVal)

        # Script with no external urls: emit the inline source as the only url entry
        if scriptSrc:
            self.writeLine('url [ ' + self._classicInlineScript(scriptSrc) + ' ]')
        
        for nIdx in range(snlLen):
            field = sNodeList[nIdx]
            tNode = getattr(node, field)
            sValue = field
            self.writePrefix(sValue)
            self.processNode(tNode, False, False)

        for nIdx in range(mnlLen):
            mField = mNodeList[nIdx]
            mList = getattr(node, mField)
            
            if mField != "field":
                vValue = mField + ' ['
                self.writeLine(vValue)
                self.itabs()
                        
            vLen = len(mList)
            for vIdx in range(vLen):
                mNode = mList[vIdx]
                self.processNode(mNode, True, False)
            if mField != "field":
                self.dtabs()
                self.writeLine(']')
        
        self.dtabs()
        self.writeLine("}")

    def _classicInlineScript(self, src):
        """Quoted Classic url entry for inline Script source; continuation lines are indented to match the block."""
        tabs = '\t' * self.tabs
        lines = src.split('\n')
        indented = lines[0] + (('\n' + tabs).join([''] + lines[1:]) if len(lines) > 1 else '')
        return self._classicQuotedString('ecmascript:' + indented)


    def processROUTEAsJSON(self, node, sFieldList, isMulti, addComma):# 
        if isMulti == True:
            self.writeLine(     '{ "ROUTE":')
        else:
            self.writeRemaining('{ "ROUTE":')
        self.itabs()
        self.writeLine('{')
        self.itabs()

        fromNode  = '"@' + sFieldList[1] + '": "' + getattr(node, sFieldList[1]) + '",'
        fromField = '"@' + sFieldList[0] + '": "' + getattr(node, sFieldList[0]) + '",'
        toNode    = '"@' + sFieldList[3] + '": "' + getattr(node, sFieldList[3]) + '",'
        toField   = '"@' + sFieldList[2] + '": "' + getattr(node, sFieldList[2]) + '"'
        self.writeLine(fromNode)
        self.writeLine(fromField)
        self.writeLine(toNode)
        self.writeLine(toField)

        self.dtabs()
        self.writeLine('}')
        self.dtabs()
        if addComma == True:
            self.writeLine('},')
        else:
            self.writeLine('}')


    # This is only setup to handle Shader custom fields
    # TODO Change update Function to handle fields for Script, ExternProto, and Proto nodes
    def processFieldAsJSON(self, node, sFieldList, mNodeList, isMulti, addComma):
        # Flat format: { "@name": ..., "@type": ..., "@accessType": ..., ["@value": ...,] ["-children": [...]] }
        if isMulti:
            self.writeLine(     '{')
        else:
            self.writeRemaining('{')
        self.itabs()
        fieldName  = '"@name": "' + node.name + '",'
        fieldType  = '"@type": "' + node.type + '",'
        has_sfnode_child    = node.type == 'SFNode' and bool(node.children)
        has_mfnode_children = node.type == 'MFNode' and bool(node.children)
        has_scalar_value    = self._udfHasValue(node)
        needs_comma = has_sfnode_child or has_mfnode_children or has_scalar_value
        fieldAType = '"@accessType": "' + node.accessType + ('",' if needs_comma else '"')
        self.writeLine(fieldName)
        self.writeLine(fieldType)
        self.writeLine(fieldAType)
        if node.type == 'SFNode':
            if has_sfnode_child:
                sValue = '"-children":'
                self.writePrefix(sValue)
                self.processNode(node.children[0], False, False)
        elif node.type == 'MFNode':
            if node.children:
                self.writeLine('"-children": [')
                self.itabs()
                for i, child in enumerate(node.children):
                    self.processNode(child, True, i < len(node.children) - 1)
                self.dtabs()
                self.writeLine(']')
        elif has_scalar_value:
            self.writeLine('"@value": ' + json.dumps(self._udfValueText(node, 'json')))
        self.dtabs()
        if addComma:
            self.writeLine('},')
        else:
            self.writeLine('}')
        
        
    def processNodeAsJSON(self, nType, node, showCF, sFieldList, mFieldList, sNodeList, mNodeList, isMulti, addComma):
        mainline = ''

        if nType == "ROUTE":
            self.processROUTEAsJSON(node, sFieldList, isMulti, addComma)
            return

        if nType == "field":
            self.processFieldAsJSON(node, sFieldList, mNodeList, isMulti, addComma)
            return

        if isMulti == True:
            self.writeLine(     '{ "' + nType + '":')
        else:
            self.writeRemaining('{ "' + nType + '":')
        self.itabs()
        self.writeLine('{')
        self.itabs()
        
        sflLen = len(sFieldList) # sflLen
        mflLen = len(mFieldList) # mflLen
        snlLen = len(sNodeList)  # snlLen
        mnlLen = len(mNodeList)  # mnlLen
        # Pre-compute so comma conditions below know whether @url follows
        script_src = (getattr(node, 'sourceCode', '') or '') if nType == 'Script' else ''
        for fIdx in range(sflLen):
            tField = sFieldList[fIdx]

            # This is a fix for lighting nodes that have the 'global_' field.
            if tField == "global_":
                tField = "global"

                
            value = getattr(node, sFieldList[fIdx])
            sValue = ""
            
            if isinstance(value, tuple):
                sValue = ', '.join([str(item) for item in value])
                sValue = sValue.strip()
                sValue = '[ ' + sValue + ' ]'
                
            elif isinstance(value, bool):
                if value == True:
                    sValue = 'true'
                else:
                    sValue = 'false'
                    
            elif isinstance(value, str):
                sValue = '"' + value + '"'
                if value == "":
                    # if the string has nothing in it, then don't export this field
                    continue
                
            else:
                sValue = str(value)
                
            pVal = '"@' + tField + '": ' + sValue
            
            if fIdx < (sflLen - 1) or mflLen > 0 or snlLen > 0 or mnlLen > 0 or script_src:
                pVal = pVal + ','

            self.writeLine(pVal)
            
        for idx in range(mflLen):
            field = mFieldList[idx]
            
            values = getattr(node, field)
            sValue = ""
            if not values:
                continue
            if isinstance(values[0], tuple):
                sValue = ', '.join(', '.join(map(str, v)) for v in values)
                
            elif isinstance(values[0], bool):
                sValue = ', '.join('true' if v else 'false' for v in values)
                
            elif isinstance(values[0], str):
                sValue = ', '.join('"' + v + '"' for v in values)
                
            else:
                sValue = ', '.join(map(str, values))
        
            pVal = '"@' + field + '": [ ' + sValue + ' ]'
            
            if idx < (mflLen - 1) or snlLen > 0 or mnlLen > 0 or script_src:
                pVal = pVal + ','
                
            self.writeLine(pVal)
        
        for nIdx in range(snlLen):
            field = sNodeList[nIdx]
                
            tNode = getattr(node, field)
            
            sValue = '"-' + field + '":'
            
            self.writePrefix(sValue)
            
            hasComma = False
            if nIdx < (snlLen - 1) or mnlLen > 0 or script_src:
                hasComma = True
                
            self.processNode(tNode, False, hasComma)

        for nIdx in range(mnlLen):
            mField = mNodeList[nIdx]
            mList = getattr(node, mField)

            # Script UDF field declarations use "field" key (spec), not "-field"
            json_key = 'field' if (nType == 'Script' and mField == 'field') else ('-' + mField)
            vValue = '"' + json_key + '": ['
            self.writeLine(vValue)
            self.itabs()
                        
            vLen = len(mList)
            for vIdx in range(vLen):
                mNode = mList[vIdx]
                hasComma = False
                if vIdx < (vLen - 1):
                    hasComma = True
                    
                self.processNode(mNode, True, hasComma)
            self.dtabs()
            self.writePrefix(']')
            
            if nIdx < (mnlLen - 1) or script_src:
                self.writeRemaining(',')
            else:
                self.writeRemaining('')
                
        
        # Emit Script sourceCode as #sourceCode line array (X3D JSON encoding spec)
        if script_src:
            self.writeLine('"#sourceCode": ' + json.dumps(script_src.split('\n')))

        self.dtabs()
        self.writeLine('}')
        self.dtabs()
        if addComma == True:
            self.writeLine('},')
        else:
            self.writeLine('}')


    def processROUTEAsXML(self, node, sFieldList):
        fromNode  = sFieldList[1] + "='" + getattr(node, sFieldList[1]) + "'"
        fromField = sFieldList[0] + "='" + getattr(node, sFieldList[0]) + "'"
        toNode    = sFieldList[3] + "='" + getattr(node, sFieldList[3]) + "'"
        toField   = sFieldList[2] + "='" + getattr(node, sFieldList[2]) + "'"

        mainline = "<ROUTE " + fromNode + " " + fromField + " " + toNode + " " + toField + "/>"
        self.writeLine(mainline)

        
    # This is only setup to handle Shader custom fields
    # TODO Change update Function to handle fields for Script, ExternProto, and Proto nodes
    def processFieldAsXML(self, node, sFieldList, mNodeList):
        fieldText = "<field name='" + node.name + "' type='" + node.type + "' accessType='" + node.accessType
        if node.type == "SFNode" or node.type == "MFNode":
            fieldText += "'>"
            self.writeLine(fieldText)
            self.itabs()
            for child in node.children:
                self.processNode(child, False, False)
            self.dtabs()
            self.writeLine("</field>")
            
        #elif node.type == "MFNode":
        #    fieldText += "'>"
        #    self.writeLine(fieldText)
        #    self.itabs()
        #    for child in node.children:
        #        self.processNode(child, True, False)
        #    self.dtabs()
        #    self.writeLine("</field>")
            
        else:
            if self._udfHasValue(node):
                valueText = self._udfValueText(node, 'xml')
                escaped = valueText.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace("'", '&apos;').replace('"', '&quot;').replace('\n', '&#10;').replace('\r', '&#13;').replace('\t', '&#9;')
                fieldText += "' value='" + escaped + "'/>"
            else:
                fieldText += "'/>"
            self.writeLine(fieldText)
        

    def processNodeAsXML( self, nType, node, showCF, sFieldList, mFieldList, sNodeList, mNodeList, cField):
        if nType == "ROUTE":
            self.processROUTEAsXML(node, sFieldList)
            return

        if nType == "field":
            self.processFieldAsXML(node, sFieldList, mNodeList)
            return

        cap = "/>"
        src = getattr(node, 'sourceCode', '') if nType == 'Script' else ''
        mainline = "<" + nType
        for field in sFieldList:
            tField = field

            # This is a fix for lighting nodes that have the 'global_' field.
            if tField == "global_":
                tField = "global"
                
            mainline = mainline + " " + tField + "='"
            
            value = getattr(node, field)
            sValue = ""
            
            if isinstance(value, tuple):
                sValue = " ".join([str(item) for item in value])
                sValue = sValue.strip()
                
            elif isinstance(value, bool):
                if value == True:
                    sValue = "true"
                else:
                    sValue = "false"
                    
            elif isinstance(value, str):
                sValue = value
                
            else:
                sValue = str(value)
            
            mainline = mainline + sValue + "'"
        
        # New Way of doing 'containerField' --- 8/23/2025
        if cField != "":
            mainline = mainline + " containerField='" + cField + "'"
        
        if len(sNodeList) > 0 or len(mNodeList) > 0 or src:
            cap = ">"

        if len(mFieldList) == 0:
            mainline += cap

        self.writeLine(mainline)
        self.itabs()

        mflLen = len(mFieldList)
        for idx in range(mflLen):
            fieldLine = mFieldList[idx] + "='"
            values = getattr(node, mFieldList[idx])
            sValue = ""
            if not values:
                continue
            if   isinstance(values[0], tuple):
                sValue = ', '.join(' '.join(map(str, v)) for v in values)

            elif isinstance(values[0], bool):
                sValue = ', '.join('true' if v else 'false' for v in values)

            elif isinstance(values[0], str):
                sValue = ', '.join('"' + v + '"' for v in values)

            else:
                sValue = ', '.join(map(str, values))

            fieldLine = fieldLine + sValue + "'"
            if idx == mflLen - 1:
                fieldLine += cap
            self.writeLine(fieldLine)

        for field in sNodeList:
            fNode = getattr(node, field)
            self.processNode(fNode, False, False, cField=field)

        for field in mNodeList:
            fList = getattr(node, field)
            for fNode in fList:
                self.processNode(fNode, True, False, cField=field)

        # Emit CDATA block for Script source code after UDF <field> children
        if src:
            tabs = '\t' * self.tabs
            self.iofile.write(f'{tabs}<![CDATA[\n')
            for line in src.replace(']]>', ']]]]><![CDATA[>').split('\n'):
                self.iofile.write(f'{tabs}{line}\n')
            self.iofile.write(f'{tabs}]]>\n')

        self.dtabs()
        if len(sNodeList) > 0 or len(mNodeList) > 0 or src:
            self.writeLine("</" + nType + ">")


    def processROUTEAsHTML(self, node, sFieldList):
        fromNode  = sFieldList[1] + "='" + getattr(node, sFieldList[1]) + "'"
        fromField = sFieldList[0] + "='" + getattr(node, sFieldList[0]) + "'"
        toNode    = sFieldList[3] + "='" + getattr(node, sFieldList[3]) + "'"
        toField   = sFieldList[2] + "='" + getattr(node, sFieldList[2]) + "'"

        mainline = "<ROUTE " + fromNode + " " + fromField + " " + toNode + " " + toField + "></ROUTE>"
        self.writeLine(mainline)
        
        
    # This is only setup to handle Shader custom fields
    # TODO Change update Function to handle fields for Script, ExternProto, and Proto nodes
    def processFieldAsHTML(self, node, sFieldList, mNodeList):
        fieldText = "<field name='" + node.name + "' type='" + node.type + "' accessType='" + node.accessType
        if node.type == "SFNode" or node.type == "MFNode":
            fieldText += "'>"
            self.writeLine(fieldText)
            self.itabs()
            for child in node.children:
                self.processNode(child, False, False)
            self.dtabs()
            self.writeLine("</field>")
            
        #elif node.type == "MFNode": # TODO Implement Later for Script, ExternProto, and Proto nodes
            #fieldText += "'>"
            #self.writeLine(fieldText)
            #self.itabs()

            #for field in mNodeList:
            #    fList = getattr(node, field)
            #    for fNode in fList:
            #        self.processNode(fNode, True, False, cField=field)
            #self.dtabs()
            #self.writeLine("</field>")
            #pass
            
        else:
            fieldText += " value='" + node.value + "'></field>"
            self.writeLine(fieldText)


    def processNodeAsHTML( self, nType, node, showCF, sFieldList, mFieldList, sNodeList, mNodeList, cField):
        if nType == "ROUTE":
            self.processROUTEAsHTML(node, sFieldList)
            return

        if nType == "field":
            self.processFieldAsHTML(node, sFieldList, mNodeList)
            return
            
        cap = ">"
        mainline = "<" + nType
        for field in sFieldList:
            tField = field
            
            # This is a fix for lighting nodes that have the 'global_' field.
            if tField == "global_":
                tField = "global"

            mainline = mainline + " " + tField + "='"
            
            value = getattr(node, field)
            sValue = ""
            
            if isinstance(value, tuple):
                sValue = " ".join([str(item) for item in value])
                sValue = sValue.strip()
                
            elif isinstance(value, bool):
                if value == True:
                    sValue = "true"
                else:
                    sValue = "false"
                    
            elif isinstance(value, str):
                sValue = value
                
            else:
                sValue = str(value)
            
            mainline = mainline + sValue + "'"
        
        # New Way of doing 'containerField' --- 8/23/2025
        if cField != "":
            mainline = mainline + " containerField='" + cField + "'"

        if len(mFieldList) == 0:
            mainline += cap
            
        self.writeLine(mainline)
        self.itabs()
        
        mflLen = len(mFieldList)
        for idx in range(mflLen):
            fieldLine = mFieldList[idx] + "='"
            values = getattr(node, mFieldList[idx])
            sValue = ""
            if not values:
                continue
            if   isinstance(values[0], tuple):
                sValue = ', '.join(' '.join(map(str, v)) for v in values)
                
            elif isinstance(values[0], bool):
                sValue = ', '.join('true' if v else 'false' for v in values)
                
            elif isinstance(values[0], str):
                sValue = ', '.join('"' + v + '"' for v in values)
                
            else:
                sValue = ', '.join(map(str, values))

            fieldLine = fieldLine + sValue + "'"
            if idx == mflLen - 1:
                fieldLine += cap
            self.writeLine(fieldLine)
            
        for field in sNodeList:
            fNode = getattr(node, field)
            self.processNode(fNode, False, False, cField=field)
            
        for field in mNodeList:
            fList = getattr(node, field)
            for fNode in fList:
                self.processNode(fNode, True, False, cField=field)
                
        self.dtabs()
        self.writeLine("</" + nType + ">")
                

    def writePrefix(self, prefix):
        newPrefix = prefix
        if self.decimalPlaces < self.decimalLimit:
            newPrefix = self.truncate_floats_in_string(prefix, self.decimalPlaces)
        myline = ''
        
        for t in range(self.tabs):
            myline += '\t'
        myline += newPrefix
        myline += ' '
        
        self.iofile.write(myline)

    def writeRemaining(self, outline):
        newOutline = outline
        if self.decimalPlaces < self.decimalLimit:
            newOutline = self.truncate_floats_in_string(outline, self.decimalPlaces)
        self.iofile.write(newOutline + "\n")

    def writeLine(self, outline):
        newOutline = outline
        if self.decimalPlaces < self.decimalLimit:
            newOutline = self.truncate_floats_in_string(outline, self.decimalPlaces)
        myline = ''
        
        for t in range(self.tabs):
            myline += '\t'
        myline += newOutline
        myline += '\n'
        
        self.iofile.write(myline)
    
    def writeHeader(self):
        if   self.enc == encx:
            self.writeLine('<?xml version="1.0" encoding="UTF-8"?>')
            self.writeLine('<!DOCTYPE X3D PUBLIC "ISO//Web3D//DTD X3D ' + self.x3dVersion +'//EN" "https://www.web3d.org/specifications/x3d-' + self.x3dVersion +'.dtd">')
            self.writeLine("<X3D profile='" + self.profileType + "' version='" + self.x3dVersion +"' xmlns:xsd='http://www.w3.org/2001/XMLSchema-instance' xsd:noNamespaceSchemaLocation='https://www.web3d.org/specifications/x3d-" + self.x3dVersion + ".xsd'>")
            self.itabs()
            self.writeLine("<head>")
            self.itabs()
            for key in self.profDict:
                value = self.profDict[key]
                self.writeLine("<component name='" + key + "' level='" + str(value) + "'/>")
            for meta in self.metatags:
                self.writeLine("<meta name='" + meta["name"] + "' content='" + meta["content"] + "'/>")
            self.dtabs()
            self.writeLine("</head>")
            self.writeLine("<Scene>")
            self.itabs()
                    
        elif self.enc == encv:
            self.writeLine('#X3D ' + self.x3dVersion + ' utf8')
            self.writeLine('PROFILE ' + self.profileType)
            if len(self.profDict) > 0:
                self.writeLine('')
                for key in self.profDict:
                    value = self.profDict[key]
                    self.writeLine('COMPONENT ' + key + ' : ' + str(value))
            if len(self.metatags) > 0:
                self.writeLine('')
                for meta in self.metatags:
                    self.writeLine('META "' + meta["name"] + '" "' + meta["content"] + '"')
            self.writeLine('')
            
        elif self.enc == encj:
            self.writeLine('{')
            self.itabs()
            self.writeLine('"X3D": {')
            self.itabs()
            self.writeLine('"encoding": "UTF-8",')
            self.writeLine('"@profile": "' + self.profileType + '",')
            self.writeLine('"@version": "' + self.x3dVersion + '",')
            self.writeLine('"@xsd:noNamespaceSchemaLocation": "https://www.web3d.org/specifications/x3d-' + self.x3dVersion + '.xsd",')
            self.writeLine('"JSON schema": "https://www.web3d.org/specifications/x3d-' + self.x3dVersion + '-JSONSchema.json",')
            
            pdLen = len(self.profDict)
            mtLen = len(self.metatags)
            
            if pdLen > 0 or mtLen > 0:
                self.writeLine('"head": {')
                self.itabs()
                if mtLen > 0:
                    self.writeLine('"meta": [')
                    self.itabs()
                    for m in range(mtLen):
                        meta = self.metatags[m]
                        self.writeLine('{')
                        self.itabs()
                        self.writeLine('"@name": "' + meta["name"] + '",')
                        self.writeLine('"@content": "' + meta["content"] + '"')
                        self.dtabs()
                        if m < mtLen - 1:
                            self.writeRemaining('},')
                        else:
                            self.writeRemaining('}')
                            
                    self.dtabs()    
                    if pdLen > 0:
                        self.writeRemaining('],')
                    else:
                        self.writeRemaining(']')
                        
                if pdLen > 0:
                    keys   = list(self.profDict.keys())
                    values = list(self.profDict.values())
                    self.writeLine('"component": [')
                    self.itabs()
                    for p in range(pdLen):
                        self.writeLine('{')
                        self.itabs()
                        self.writeLine('"@name": "' + keys[p] + '",')
                        self.writeLine('"@level": ' + str(values[p]))
                        self.dtabs()
                        if p < pdLen - 1:
                            self.writeLine('},')
                        else:
                            self.writeLine('}')
                    self.dtabs()
                    self.writeLine(']')
                    
                self.dtabs()
                self.writeLine('},')
            self.writeLine('"Scene": {')
            self.itabs()
            self.writeLine('"-children": [')
            self.itabs()
            
        elif self.enc == ench:
            self.writeLine("<!DOCTYPE html>")
            self.writeLine("<html>")
            self.itabs()
            self.writeLine("<head>")
            self.itabs()
            self.writeLine("<meta charset='utf-8'>")
            self.writeLine("<script type='text/javascript' src='https://www.x3dom.org/download/dev/x3dom-full.js'></script>")
            self.writeLine("<link rel='stylesheet' type='text/css' href='https://www.x3dom.org/download/x3dom.css'></link>")
            self.dtabs()
            self.writeLine("</head>")
            self.writeLine("<body style='background-color:gray;'>")
            self.itabs()
            self.writeLine("<div style='width: 600px; height: 600px;'>")
            self.itabs()
            self.writeLine("<X3D>")
            self.itabs()
            self.writeLine("<head>")
            self.itabs()
            for key in self.profDict:
                value = self.profDict[key]
                self.writeLine("<component name='" + key + "' level='" + str(value) + "'></component>")
            for meta in self.metatags:
                self.writeLine("<meta name='" + meta["name"] + "' content='" + meta["content"] + "'></meta>")
            self.dtabs()
            self.writeLine("</head>")
            self.writeLine("<Scene>")
            self.itabs()

    def writeFooter(self):
        if   self.enc == encx:
            self.dtabs()
            self.writeLine("</Scene>")
            self.dtabs()
            self.writeLine("</X3D>")
                    
        elif self.enc == encv:
            self.writeLine('')
            self.writeLine('#End of File')
            
        elif self.enc == encj:
            self.dtabs()
            self.writeLine(']')
            self.dtabs()
            self.writeLine('}')
            self.dtabs()
            self.writeLine('}')
            self.dtabs()
            self.writeLine('}')
            
        elif self.enc == ench:
            self.dtabs()
            self.writeLine("</Scene>")
            self.dtabs()
            self.writeLine("</X3D>")
            self.dtabs()
            self.writeLine("</div>")
            self.dtabs()
            self.writeLine("</body>")
            self.dtabs()
            self.writeLine("</html>")


    def itabs(self):
        self.tabs += 1


    def dtabs(self):
        if self.tabs > 0:
            self.tabs -= 1


    def setAsHasBeen(self, nodeName, x3dNode):
        self.haveBeenNodes[nodeName] = True
        self.generatedX3D[ nodeName] = x3dNode
        

    def getGeneratedX3D(self, namedDEF):
        foundNode = self.generatedX3D.get(namedDEF, None)
        return foundNode
    

    def getGeneratedX3DAsUsed(self, namedDEF):
        foundNode = self.generatedX3D.get(namedDEF, None)
        if foundNode:
            usedNode, x3dComps = instantiateNodeFromString(foundNode.NAME())
            usedNode.DEF = ''
            usedNode.USE = namedDEF
            return usedNode
        else:
            return None
    

    def checkIfHasBeen(self, nodeName):
        hasBeenExported = self.haveBeenNodes.get(nodeName, False)
            
        return hasBeenExported
    

    ######################################################################################################################
    #   Basic Node Functions
    def processBasicNodeAddition(self, x3dParentNode, x3dFieldName, x3dNodeType, nodeName=""):
        nodeTuple = instantiateNodeFromString(x3dNodeType)
        
        tNode    = nodeTuple[0]
        x3dComps = nodeTuple[1]

        if tNode:
            # Check to see if the node has previously been created with a DEF 
            # attribute.
            hasBeen = False
            
            if nodeName == "" or nodeName == None:
                tNode.DEF = ''
                tNode.USE = ''
            elif not nodeName:
                tNode.DEF = ''
                tNode.USE = ''
            else:
                hasBeen = self.checkIfHasBeen(nodeName) #checkIfHasBeen
            
                # If has been created already, assign the "nodeName" value to the 
                # X3D node's USE attribute and leave the DEF attribute as None.
                if hasBeen == True:
                    tNode.DEF = ''
                    tNode.USE = nodeName
            
                # However, if the node has not been previously created, set the 
                # X3D node's DEF attribute to the value of "nodeName", and then
                # record the node has having been created by calling the 
                # "setHasBeen()" method.
                else:
                    tNode.DEF = nodeName
                    tNode.USE = ""
                    self.setAsHasBeen(nodeName, tNode)
                
            # Now it is time to add the new node to the X3D Scene. First 
            # we must obtain the value of the X3D Field of the parent by 
            # calling "getattr". Doing so will return the field's value, 
            # which will either be a "list" (populated or empty) or a 
            # 'None' value.           
            nodeField = getattr(x3dParentNode, x3dFieldName)
            
            # Once this value has been obtained, we check to see if the
            # value is an 'instance' of the 'list' data type. If it is 
            # an instance of the list data type, then append the new 
            # X3D node to this list.
            if isinstance(nodeField, list):
                nodeField.append(tNode)
                
            # If the value is not an instance of list, then use the 
            # 'setattr' method to set the parent's field value to the 
            # value of the new X3D node.
            else:
                setattr(x3dParentNode, x3dFieldName, tNode)
                
            # Adjust the exported Profile and Components
            self.adjustProfileAndComponents(x3dComps)
                
            # Return a list containing the value of 'hasBeen', which lets
            # the calling section of code know whether the X3D node in question
            # had once before, already been added to the scene. This allows the 
            # section of the code that originally called this method to know 
            # whether other X3D field values should be added to this new node.
            # And then also return the new node so if it does need values 
            # assigned to it's other attributes, the section of the code that
            # called this metod can do so.
            #return [hasBeen, tNode]
            if hasBeen == True:
                return None
            else:
                return tNode
        
        else:
            #return[True, tNode]
            return None


    ####################################################################
    # Function that adds a node name to ignore to the "ignoreNodes" List
    ####################################################################
    def setIgnored(self, nodeName):
        self.ignoredNodes.append(nodeName)


    def findExisting(self, nodeDEF):
        rNode = self.generatedX3D.get(nodeDEF, None)
        return rNode        


    def scene2sai(self, x3dDoc, base_url=None):
        """Return a JS IIFE that rebuilds x3dDoc.Scene in X_ITE via SAI."""
        lines = [
            '(function () {',
            '  var c = document.querySelector(\'x3d-canvas\');',
            '  if (!c || !c.browser) return;',
            '  var b = c.browser;',
            '  var s = b.currentScene;',
        ]
        if base_url:
            lines.append(f'  b.baseURL = {json.dumps(base_url)};')
        lines += [
            '  var rn = []; for (var _i = 0; _i < s.rootNodes.length; _i++) rn.push(s.rootNodes[_i]);',
            '  b.endUpdate();',
            '  rn.forEach(function (n) { s.removeRootNode(n); });',
            '  var nodes = {};',
        ]
        counter = [0]
        routes  = []
        if x3dDoc and x3dDoc.Scene:
            for child in x3dDoc.Scene.children:
                if type(child).__name__ == 'ROUTE':
                    routes.append(child)
                else:
                    var = self._node2sai(child, lines, counter, base_url=base_url)
                    if var:
                        lines.append(f'  if ({var}) s.addRootNode({var});')
            for r in routes:
                fd = getattr(r, 'fromNode',  '') or ''
                ff = getattr(r, 'fromField', '') or ''
                td = getattr(r, 'toNode',    '') or ''
                tf = getattr(r, 'toField',   '') or ''
                if fd and ff and td and tf:
                    lines.append(
                        f'  if (nodes[{json.dumps(fd)}] && nodes[{json.dumps(td)}])'
                        f' s.addRoute(nodes[{json.dumps(fd)}], {json.dumps(ff)},'
                        f' nodes[{json.dumps(td)}], {json.dumps(tf)});'
                    )
        lines.append('  b.beginUpdate();')
        lines.append('  b.viewAll();')
        # Detect first Viewpoint DEF at Python time and bind it via set_bind
        vp_def = None
        _vp_names = {'Viewpoint', 'OrthoViewpoint', 'GeoViewpoint'}
        if x3dDoc and x3dDoc.Scene:
            for child in x3dDoc.Scene.children:
                if hasattr(child, 'NAME') and child.NAME() in _vp_names:
                    vp_def = getattr(child, 'DEF', None) or None
                    if vp_def:
                        break
        if vp_def:
            lines.append(
                f'  setTimeout(function () {{'
                f' try {{ s.getNamedNode({json.dumps(vp_def)}).set_bind = true; }}'
                f' catch(_e) {{}} }}, 0);'
            )
        lines.append('  console.log("RKI rootNodes=" + s.rootNodes.length);')
        lines.append('})();')
        return '\n'.join(lines)


    def _node2sai(self, node, lines, counter, base_url=None):
        """Recursively emit SAI JS to create node; returns the JS variable name."""
        nType   = type(node).__name__
        use_val = getattr(node, 'USE', None) or ''
        if use_val:
            return f'nodes[{json.dumps(use_val)}]'

        nodeTuple = instantiateNodeFromString(nType)
        if not nodeTuple or not nodeTuple[0]:
            return None
        compNode = nodeTuple[0]

        x3d_type = node.NAME()  # canonical X3D name X_ITE recognises (vs Python subclass name)
        var = f'n{counter[0]}'
        counter[0] += 1

        # Child nodes must be created before the parent's try block
        # Collect field/child data first, then emit
        block = []  # lines inside the try block for this node
        block.append(f'    {var} = s.createNode({json.dumps(x3d_type)});')

        def_val = getattr(node, 'DEF', None) or ''
        if def_val:
            block.append(f'    s.updateNamedNode({json.dumps(def_val)}, {var});')
            block.append(f'    nodes[{json.dumps(def_val)}] = {var};')

        pastMeta = False
        for key, value in vars(node).items():
            keyp = key.split('_')
            if len(keyp) < 4:
                continue
            if keyp[1] == 'X3DNode':
                if keyp[3] == 'metadata':
                    pastMeta = True
                continue
            if keyp[1] == 'ROUTE':
                continue
            if not pastMeta:
                continue

            py_fname = 'global_' if keyp[3] == 'global' else keyp[3]
            js_fname = 'global'  if keyp[3] == 'global' else keyp[3]

            # Script.field contains rkx.field statements, not X_ITE SAI nodes
            if x3d_type == 'Script' and py_fname in ('field', 'sourceCode'):
                continue

            try:
                default_val = getattr(compNode, py_fname)
            except AttributeError:
                continue

            if isinstance(value, list):
                if not value or value == default_val:
                    continue
                if isinstance(value[0], (str, float, int, tuple, bool)):
                    if value[0] is not None:
                        resolved = ([self._resolve_url(v, base_url) for v in value]
                                    if js_fname == 'url' and base_url and isinstance(value[0], str)
                                    else value)
                        block.append(f'    {var}.{js_fname} = {self._py2js(resolved)};')
                else:
                    # MFNode children — recurse into outer lines before parent's try block
                    child_vars = [self._node2sai(c, lines, counter, base_url=base_url) for c in value]
                    child_vars = [cv for cv in child_vars if cv]
                    if child_vars:
                        children_js = ', '.join(cv for cv in child_vars)
                        # Filter null children in case any failed to create
                        block.append(f'    {var}.{js_fname} = [{children_js}].filter(Boolean);')
            else:
                if value == default_val or value is None:
                    continue
                if isinstance(value, tuple):
                    args = ', '.join(repr(x) for x in value)
                    block.append(f'    {var}.{js_fname} = new {var}.{js_fname}.constructor({args});')
                elif isinstance(value, (str, float, int, bool)):
                    resolved = (self._resolve_url(value, base_url)
                                if js_fname == 'url' and isinstance(value, str) and base_url
                                else value)
                    block.append(f'    {var}.{js_fname} = {self._py2js(resolved)};')
                elif hasattr(value, 'NAME'):
                    # SFNode child — recurse into outer lines before parent's try block
                    cv = self._node2sai(value, lines, counter, base_url=base_url)
                    if cv:
                        block.append(f'    if ({cv}) {var}.{js_fname} = {cv};')

        lines.append(f'  var {var} = null;')
        lines.append(f'  try {{')
        lines.extend(block)
        lines.append(f'  }} catch (_e) {{ {var} = null; }}')

        return var


    def _resolve_url(self, url_str, base_url):
        """Resolve a relative URL against base_url; absolute URLs are returned unchanged."""
        if not base_url or not url_str:
            return url_str
        if url_str.startswith(('http://', 'https://', 'file://', 'data:', '/')):
            return url_str
        return base_url + url_str

    def _py2js(self, value):
        """Convert a Python X3D field value to a JavaScript literal."""
        if value is None:
            return 'null'
        if isinstance(value, bool):
            return 'true' if value else 'false'
        if isinstance(value, (int, float)):
            return repr(value)
        if isinstance(value, str):
            return json.dumps(value)
        if isinstance(value, tuple):
            return '[' + ', '.join(repr(x) for x in value) + ']'
        if isinstance(value, list):
            if not value:
                return '[]'
            first = value[0]
            if isinstance(first, tuple):
                # MF vector type — X_ITE expects a flat array, not nested arrays
                flat = [repr(x) for tup in value for x in tup]
                return '[' + ', '.join(flat) + ']'
            if isinstance(first, bool):
                return '[' + ', '.join('true' if v else 'false' for v in value) + ']'
            if isinstance(first, str):
                return '[' + ', '.join(json.dumps(v) for v in value) + ']'
            return '[' + ', '.join(repr(v) for v in value) + ']'
        return json.dumps(str(value))


    def getX3DObject(self):
        return X3D()

        
    def getSceneObject(self):
        return Scene()


    def collectProfileFromScene(self, x3dDoc):
        """Walk a pre-built X3D tree to populate profDict and profileType."""
        if x3dDoc is None or x3dDoc.Scene is None:
            return
        for node in x3dDoc.Scene.children:
            self._collectNodeComponents(node)
        compLen = len(self.profDict)
        if   compLen >= 36: self.evaluateForFull()
        elif compLen >= 20: self.evaluateForImmersive()
        elif compLen >= 16: self.evaluateForInteractive()
        elif compLen >= 14: self.evaluateForMP4Interactive()
        elif compLen >= 12: self.evaluateForInterchange()
        elif compLen >= 10: self.evaluateForCADInterchange()
        else:               self.evaluateForCore()
        self.setAdditionalComponents()


    def _collectNodeComponents(self, node):
        nType = type(node).__name__
        nodeTuple = instantiateNodeFromString(nType)
        if nodeTuple and nodeTuple[1]:
            self.adjustProfileAndComponents(nodeTuple[1])
        for value in vars(node).values():
            if isinstance(value, list):
                for item in value:
                    if hasattr(item, 'NAME'):
                        self._collectNodeComponents(item)
            elif hasattr(value, 'NAME'):
                self._collectNodeComponents(value)


    #######################################################
    # Function clears out the list of node names that have
    # either been used already or are to be ignored.
    def clearMemberLists(self):
        self.ignoredNodes.clear()
        self.haveBeenNodes.clear()
        self.generatedX3D.clear()


    #######################################################
    # This method checks the List that holds the names
    # of nodes that are to be ignored. It returns
    # a value of True if a match for a node name is found
    # in this List
    def checkIfIgnored(self, nodeName):
        hasBeen = False
        hbLength = len(self.ignoredNodes)
        i = 0

        while i < hbLength and hasBeen == False:
            if nodeName == self.ignoredNodes[i]:
                hasBeen = True
            i = i + 1
        
        return hasBeen


    def getRouteObject(self):
        return ROUTE()


    def getFieldObject(self):
        return field()


    # Component Evaulation
    def adjustProfileAndComponents(self, pcDict):
        
        for key in pcDict:
            pcVal = int(pcDict[key])
            pdVal = int(self.profDict.get(key, 0))
            
            if pcVal > pdVal:
                self.profDict[key] = pcVal

                
    def evaluateForCore(self):
        cnt = self.countComponents(1, self.core)
        self.profileType = "Core"

        #for key in self.profDict:
        #    self.compDict[key] = self.profDict[key]


    def evaluateForCADInterchange(self):
        cnt = self.countComponents(10, self.interchange)
                
        if cnt == 10:
            self.profileType = "CADInterchange"
        else:
            self.evaluateForCore()


    def evaluateForInterchange(self):
        cnt = self.countComponents(12, self.interchange)
                
        if cnt == 12:
            self.profileType = "Interchange"
        else:
            self.evaluateForCADInterchange()
        
        
    def evaluateForMP4Interactive(self):
        cnt = self.countComponents(14, self.mp4Interactive)
                
        if cnt == 14:
            self.profileType = "MPEG4Interactive"
        else:
            self.evaluateForInterchange()

        
    def evaluateForInteractive(self):
        cnt = self.countComponents(16, self.interactive)
                
        if cnt == 16:
            self.profileType = "Interactive"
        else:
            self.evaluateForMP4Interactive()
        
        
    def evaluateForImmersive(self):
        cnt = self.countComponents(20, self.immersive)
                
        if cnt == 20:
            self.profileType = "Immersive"
        else:
            self.evaluateForInteractive()
        

    def evaluateForFull(self):
        cnt = self.countComponents(36, self.full)
                
        if cnt == 36:
            self.profileType = "Full"
        else:
            self.evaluateForImmersive()
            
            
    def countComponents(self, limit, profile):
        cnt = 0
        
        for key in profile:
            fVal = profile[key]
            kVal = self.profDict.get(key, 0)
            
            if kVal >= fVal:
                cnt += 1
                if kVal > fVal:
                    self.compDict[key] = kVal
            else:
                self.compDict.clear()
                break

        return cnt


    def setAdditionalComponents(self):
        cProf = self.profiles[self.profileType]
        keepDict = {}
        for key in self.profDict:
            value = self.profDict[key]
            cValue = cProf.get(key, 0)
            if value > cValue:
                keepDict[key] = value
                
        self.profDict = keepDict


    def truncate_floats_in_string(self, text: str, decimals: int) -> str:
        """
        Replaces all float values in `text` with versions rounded to `decimals`
        decimal places. The result always has at least one decimal digit. Trailing
        zeros are stripped, but if all decimal digits are zero the result shows
        exactly one zero after the decimal point.

        Args:
            text:     The input string potentially containing float literals.
            decimals: Maximum number of decimal places (clamped to a minimum of 1).
        """
        decimals = max(1, decimals)
        
        return re.sub(r"-?\d+\.\d+", lambda match: self._replace_float(match, decimals), text)


    def _replace_float(self, match: re.Match, decimals: int) -> str:
        rounded = round(float(match.group()), decimals)
        formatted = f"{rounded:.{decimals}f}"
        stripped = formatted.rstrip("0")
        if stripped.endswith("."):
            stripped += "0"
        return stripped


    def setDecimalPlaces(self, value):
        if value < self.decimalLimit:
            self.decimalPlaces = value

