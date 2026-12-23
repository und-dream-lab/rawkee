try:
    #Qt5
    from PySide2           import QtCore
    from PySide2           import QtWidgets
    from PySide2.QtWebEngineWidgets import *
    from PySide2           import QtGui
    from PySide2.QtGui     import *
    from PySide2.QtWidgets import QMenu
    from PySide2.QtWidgets import *
    from PySide2.QtWidgets import QGraphicsItem as rkgItem
    from PySide2.QtCore    import *
    from PySide2           import QtUiTools
    
    from shiboken2         import wrapInstance
    from shiboken2         import getCppPointer

except ImportError:
    #Qt6
    from PySide6           import QtCore
    from PySide6           import QtWidgets
    from PySide6.QtWebEngineWidgets import *
    from PySide6           import QtGui
    from PySide6.QtGui     import *
    from PySide6.QtWidgets import *
    from PySide6.QtWidgets import QGraphicsItem as rkgItem
    from PySide6.QtCore    import *
    from PySide6           import QtUiTools
    
    from shiboken6         import wrapInstance
    from shiboken6         import getCppPointer
    
import sys
import os
import re
import json

########################################
# Not sure why I imported this
########################################
# from functools import partial

#Python API 1.0 needed to access MQtUtil
import maya.OpenMayaUI as omui
import maya.cmds as cmds
import maya.mel  as mel

#Python API 2.0 needed to register command with API 2.0 plugin
import maya.api.OpenMaya as om
from   maya.api.OpenMaya import MFn as rkfn
import maya.api.OpenMayaAnim as omAnim

#Sticker App for applying Outliner icons
import rawkee4maya.maya.nodes.sticker    as stk
from rawkee4maya.maya.RKCharacterRigService import RKCharacterRigService
from rawkee4maya.maya.RKRigDetection import (
    advanced_skeleton_rig_root,
    find_advanced_skeleton_main,
)

from maya.app.general.mayaMixin import MayaQWidgetDockableMixin


def _find_advanced_skeleton_script(script_paths):
    """Find AdvancedSkeleton.mel without opening the Advanced Skeleton UI."""
    candidates = []
    for script_path in script_paths:
        script_path = os.path.expandvars(os.path.expanduser(script_path.strip('" ')))
        if not script_path or not os.path.isdir(script_path):
            continue
        direct = os.path.join(script_path, "AdvancedSkeleton.mel")
        if os.path.isfile(direct):
            candidates.append(direct)
        try:
            for entry in os.scandir(script_path):
                if not entry.is_dir() or "AdvancedSkeleton" not in entry.name:
                    continue
                nested = os.path.join(entry.path, "AdvancedSkeleton.mel")
                if os.path.isfile(nested):
                    candidates.append(nested)
        except OSError:
            pass
    return candidates[0] if candidates else None


def _find_advanced_skeleton_from_shelves(script_paths):
    """Recover an absolute Advanced Skeleton path from Maya shelf commands."""
    shelf_dirs = []
    for script_path in script_paths:
        normalized = os.path.normpath(script_path.strip('" '))
        path_name = os.path.basename(normalized).lower()
        if path_name == "shelves":
            shelf_dir = normalized
        elif path_name == "scripts":
            shelf_dir = os.path.join(os.path.dirname(normalized), "shelves")
        elif path_name == "prefs":
            shelf_dir = os.path.join(normalized, "shelves")
        else:
            continue
        shelf_key = os.path.normcase(shelf_dir)
        if shelf_key not in [os.path.normcase(path) for path in shelf_dirs]:
            shelf_dirs.append(shelf_dir)

    for shelf_dir in shelf_dirs:
        if not os.path.isdir(shelf_dir):
            continue
        for name in os.listdir(shelf_dir):
            if not name.endswith(".mel"):
                continue
            try:
                with open(os.path.join(shelf_dir, name), encoding="utf-8") as shelf:
                    text = shelf.read()
            except (OSError, UnicodeError):
                continue
            matches = re.findall(
                r'source\s+\\?"([^"]*AdvancedSkeleton\.mel)\\?"',
                text,
                re.IGNORECASE,
            )
            for candidate in matches:
                candidate = candidate.replace("/", os.sep).replace("\\", os.sep)
                if os.path.isfile(candidate):
                    return candidate
    return None


def _ensure_advanced_skeleton_loaded():
    """Source Advanced Skeleton only when its expected MEL API is unavailable."""
    if mel.eval("exists asCreateGameEngineRootMotion"):
        return True
    script_paths = mel.eval("getenv MAYA_SCRIPT_PATH").split(os.pathsep)
    script_path = _find_advanced_skeleton_script(script_paths)
    if script_path is None:
        script_path = _find_advanced_skeleton_from_shelves(script_paths)
    source_attempts = []
    if script_path is not None:
        source_attempts.append(
            script_path.replace("\\", "/").replace('"', '\\"')
        )
    # Advanced Skeleton shelf buttons traditionally use this relative path.
    # Source it directly without invoking AdvancedSkeleton, which opens the UI.
    source_attempts.append("AdvancedSkeletonFiles/../AdvancedSkeleton.mel")
    for candidate in source_attempts:
        try:
            mel.eval('source "{}"'.format(candidate))
        except RuntimeError:
            continue
        if mel.eval("exists asCreateGameEngineRootMotion"):
            return True
    return False


def _find_advanced_skeleton_selector(script_paths=None):
    """Return the absolute biped selector path for the installed AS rig."""
    if script_paths is None:
        script_paths = mel.eval(
            "getenv MAYA_SCRIPT_PATH"
        ).split(os.pathsep)
    advanced_skeleton = _find_advanced_skeleton_script(script_paths)
    if advanced_skeleton is None:
        advanced_skeleton = _find_advanced_skeleton_from_shelves(script_paths)
    roots = []
    if advanced_skeleton is not None:
        roots.append(os.path.dirname(advanced_skeleton))
    roots.extend(
        os.path.expandvars(os.path.expanduser(path.strip('" ')))
        for path in script_paths
        if path
    )
    for root in roots:
        for relative in (
            ("AdvancedSkeletonFiles", "Selector", "biped.mel"),
            ("Selector", "biped.mel"),
        ):
            candidate = os.path.join(root, *relative)
            if os.path.isfile(candidate):
                return candidate
    return None


def _source_advanced_skeleton_biped_selector():
    selector = _find_advanced_skeleton_selector()
    if selector is None:
        raise RuntimeError(
            "Unable to locate AdvancedSkeletonFiles/Selector/biped.mel. "
            "Check the Advanced Skeleton installation and MAYA_SCRIPT_PATH."
        )
    mel.eval('source "{}"'.format(
        selector.replace("\\", "/").replace('"', '\\"')
    ))


class RKCharacterEditor(MayaQWidgetDockableMixin, QWidget):
    
    OBJECT_NAME = "RKCharacterEditor"
    
    @classmethod
    def character_editor_control_name(cls):
        return "{0}WorkspaceControl".format(cls.OBJECT_NAME)
        
    @classmethod
    def workspace_ui_script(cls):
        return "from rawkee4maya.maya.RKCharacterEditor import RKCharacterEditor\nrkCEWidget = RKCharacterEditor()"
        
    @classmethod
    def workplace_close_command(cls):
        return "self.cleanUpOnEditorClose()"

    
    def __init__(self):
        super().__init__()
        
        self.setObjectName(self.OBJECT_NAME)
        self.setWindowTitle("RawKee PE - X3D Character and Animation Editor")
        self.setMinimumSize(800,400)
        
        self.add_to_character_editor_workspace_control()
        
        self.hanimSkeletonPanel = None
        self.advancedSkeletonPanel = None
        self.genericSkeletonPanel = None
        self.artPanel = None
        self.animationPanel = None 
        self.hanimPosePanel = None
        self.testPanel = None
        self.unifiedRigPanel = None
        self.rigService = RKCharacterRigService()
        self.advancedSkeletonAvailable = False
        
        self.uiPaths = os.path.abspath(__file__)
        self.uiPaths = os.path.dirname(self.uiPaths)
        self.uiPaths += "/auxilary/"

        self.hanimPath     = self.uiPaths + "RKCharacterEditorHAnimSkeletonPanel.ui"
        self.advancedPath  = self.uiPaths + "RKCharacterEditorAdvancedSkeletonPanel.ui"
        self.genericPath   = self.uiPaths + "RKCharacterEditorGenericSkeletonPanel.ui"
        self.artPath       = self.uiPaths + "RKCharacterEditor_aRT_Panel.ui"
        self.animationPath = self.uiPaths + "RKCharacterEditorAnimationPanel.ui"
        self.hanimPosePath = self.uiPaths + "RKHAnimPosePanel.ui"
        self.testPath      = self.uiPaths + "RKQSSTestPanel.ui"
        
        self.haNameText = "Eric"
        self.haLOAValue = 0
        
        self.rotOrderValue = 0
        
        self.hanimCS  = None
        self.haNameEd = None
        self.haLOA    = None
        #self.rotCBGN  = None
        self.rotCBHA  = None
        self.rotCBAS  = None
        
        self.estIPose  = None
        self.estAPose  = None
        self.estTPose  = None

        self.saveIPose = None
        self.saveAPose = None
        self.saveTPose = None

        self.gtIPose   = None
        self.gtTPose   = None
        self.gtAPose   = None
        self.asPose    = None
        self.haDefPose = None

        self.genButton = None
        self.ipoButton = None
        self.cpbButton = None
        self.trwButton = None
        
        self.loadHuman = None
        self.hmnSelect = None
        self.apTree    = None
        self.cgTree    = None
        self.newTName  = None
        self.addRKAP   = None
        self.delRKAP   = None
        self.newNType  = None
        
        self.pMenu     = None
        self.trAction  = None
        self.roAction  = None
        self.scAction  = None

        self.allAction = None
        self.troAction = None
        
        self.rmtrAction = None
        self.rmroAction = None

        self.rmscAction = None

        self.rmAllAction = None
        self.rmrtoAction = None
        
        self.hamTransAct   = None
        self.rmHamTransAct = None
        
        self.hamRotsAct    = None
        self.rmHamRotsAct  = None
        
        self.allTrsRotsAct   = None
        self.allRotsAct      = None
        self.rmAllTrsRotsAct = None
        self.rmAllRotsAct    = None
        
        self.setHAnimButton   = None
        self.setCGESkinButton = None
        self.sDupIPose  = None
        #self.transToDup = None
        
        self.sAnimPack   = None
        
        self.CBIDs       = None
        
        self.sourceRoot    = ""
        self.duplicateRoot = ""
        
        self.create_actions()

        self.create_widgets()
        
        self.create_layout()
        
        self.create_connections()
        

    def cleanUpOnEditorClose(self):
        print("cleanup")

    def inspectUnifiedRig(self):
        try:
            self.rigReportView.setPlainText(
                self.rigService.inspect_text()
            )
        except (LookupError, ValueError) as error:
            self.rigReportView.setPlainText("RawKee rig error: {}".format(
                error
            ))
        self.refreshNamedPoseList()

    def refreshNamedPoseList(self):
        self.namedPoseList.clear()
        try:
            poses = self.rigService.list_named_poses()
        except (LookupError, RuntimeError, ValueError):
            return
        for pose in poses:
            label = pose["name"]
            if pose["is_export_pose"]:
                label += "  (export pose)"
            item = QtWidgets.QListWidgetItem(label)
            item.setData(QtCore.Qt.UserRole, pose["source_id"])
            self.namedPoseList.addItem(item)

    def selectedNamedPoseId(self):
        item = self.namedPoseList.currentItem()
        if item is None:
            raise LookupError("Select a pose in the list first.")
        return item.data(QtCore.Qt.UserRole)

    def addNamedPose(self):
        try:
            pose = self.rigService.add_named_pose(self.namedPoseName.text())
            self.rigReportView.setPlainText(
                "Saved pose '{}' ({} control values).".format(
                    pose["name"], len(pose["values"])
                )
            )
        except (LookupError, RuntimeError, ValueError, NotImplementedError) as error:
            self.rigReportView.setPlainText("RawKee pose error: {}".format(
                error
            ))
        self.refreshNamedPoseList()

    def applyNamedPose(self):
        try:
            pose = self.rigService.apply_named_pose(
                self.selectedNamedPoseId()
            )
            self.rigReportView.setPlainText(
                "Applied pose '{}'.".format(pose["name"])
            )
        except (LookupError, RuntimeError, ValueError, NotImplementedError) as error:
            self.rigReportView.setPlainText("RawKee pose error: {}".format(
                error
            ))

    def deleteNamedPose(self):
        try:
            source_id = self.selectedNamedPoseId()
            answer = cmds.confirmDialog(
                title="Delete Pose",
                message="Delete the pose '{}'?".format(source_id),
                button=["Delete", "Cancel"],
                defaultButton="Cancel",
                cancelButton="Cancel",
                dismissString="Cancel",
            )
            if answer != "Delete":
                return
            self.rigService.delete_named_pose(source_id)
            self.rigReportView.setPlainText(
                "Deleted pose '{}'.".format(source_id)
            )
        except (LookupError, RuntimeError, ValueError, NotImplementedError) as error:
            self.rigReportView.setPlainText("RawKee pose error: {}".format(
                error
            ))
        self.refreshNamedPoseList()

    def captureUnifiedExportPose(self):
        try:
            pose = self.rigService.capture_pose(
                self.rigPoseName.text().strip()
            )
            self.rigReportView.setPlainText(
                json.dumps(pose, indent=2, sort_keys=True)
            )
        except (LookupError, RuntimeError, ValueError, NotImplementedError) as error:
            self.rigReportView.setPlainText("RawKee pose error: {}".format(
                error
            ))

    def updateUnifiedConversionOptions(self):
        is_hanim = self.rigExportType.currentText() == "HAnimHumanoid"
        self.rigSkeletalConfig.setEnabled(is_hanim)

    def convertUnifiedExportCharacter(self):
        try:
            self.rigService.inspect()
            result = self.rigService.convert(
                self.rigExportType.currentText(),
                self.rigSkeletalConfig.currentText(),
            )
            self.rigReportView.setPlainText(
                "Created RawKee character scenegraph under existing scene:\n\n"
                + json.dumps(result, indent=2, sort_keys=True)
            )
            self.refreshNamedPoseList()
        except Exception as error:
            self.rigReportView.setPlainText(
                "RawKee conversion error: {}".format(error)
            )

    def applyUnifiedExportPose(self):
        try:
            pose = self.rigService.apply_export_pose()
            self.rigReportView.setPlainText(
                json.dumps(pose, indent=2, sort_keys=True)
            )
        except (LookupError, RuntimeError, ValueError, NotImplementedError) as error:
            self.rigReportView.setPlainText("RawKee pose error: {}".format(
                error
            ))


    def add_to_character_editor_workspace_control(self):
        character_editor_workspace_control = omui.MQtUtil.findControl(self.character_editor_control_name())
        if character_editor_workspace_control:
            character_editor_workspace_control_ptr = int(character_editor_workspace_control)
            character_editor_widget_ptr = int(getCppPointer(self)[0])
            
            omui.MQtUtil.addWidgetToMayaLayout(character_editor_widget_ptr, character_editor_workspace_control_ptr)


    def create_actions(self):
        cgTree        = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        
        self.trAction = QAction("Capture Translate Animation", cgTree)
        self.roAction = QAction("Capture Rotate Animation", cgTree)
        self.scAction = QAction("Capture Scale Animation", cgTree)

        self.allAction = QAction("Capture T/R/S Animation", cgTree)
        self.troAction = QAction("Capture T/R Animation", cgTree)
        
        self.rmtrAction = QAction("Release Translate Animation", cgTree)
        self.rmroAction = QAction("Release Rotate Animation", cgTree)

        self.rmscAction = QAction("Release Scale Animation", cgTree)

        self.rmAllAction = QAction("Release T/R/S Animation", cgTree)
        self.rmrtoAction = QAction("Release T/R Animation", cgTree)
        
        self.sAnimPack = QAction("Select an Animation Package", cgTree)
        
        self.allRotsAct      = QAction("Capture Root Translate and All Joints Rotate Animations")
        self.allTrsRotsAct   = QAction("Capture All Translate and All Joints Rotate Animations" )
        self.hamTransAct     = QAction("Capture Translate Animation - Selected Joints")
        self.hamRotsAct      = QAction("Capture Rotate Animation - Selected Joints")
        

        self.rmAllTrsRotsAct = QAction("Release All Translate and All Joints Rotate Animations")
        self.rmAllRotsAct    = QAction("Release Root Translate and All Joints Rotate Animations")
        self.rmHamTransAct   = QAction("Release Translate Animation - Selected Joints")
        self.rmHamRotsAct    = QAction("Release Rotate Animation - Selected Joints")
        
    def create_widgets(self):
        ##############################################
        # Creating a Tabbed Panel Widget to hold it all
        self.tab_widget = QTabWidget()


    def create_layout(self):
        loader = QtUiTools.QUiLoader()
        #self.testfile = QtCore.QFile(testPath)
        #self.testfile.open(QtCore.QFile.ReadOnly)


        
        # Character Animation Tools
        if not self.animationPanel:
            animGUIFile = QtCore.QFile(self.animationPath)
            animGUIFile.open(QtCore.QFile.ReadOnly)
            self.animationPanel = loader.load(animGUIFile)
        self.tab_widget.addTab(self.animationPanel, "Character Animation Setup for X3D Export")

        # Custom Poses
        if not self.hanimPosePanel:
            hanimPoseGUIFile = QtCore.QFile(self.hanimPosePath)
            hanimPoseGUIFile.open(QtCore.QFile.ReadOnly)
            self.hanimPosePanel = loader.load(hanimPoseGUIFile)
        self.tab_widget.addTab(self.hanimPosePanel, "Custom Poses")

        self.unifiedRigPanel = QtWidgets.QWidget()
        unified_layout = QtWidgets.QVBoxLayout(self.unifiedRigPanel)
        action_layout = QtWidgets.QHBoxLayout()
        self.refreshRigButton = QtWidgets.QPushButton("Inspect Selected Rig")
        self.captureRigPoseButton = QtWidgets.QPushButton(
            "Capture Export Pose"
        )
        self.applyRigPoseButton = QtWidgets.QPushButton("Apply Export Pose")
        self.rigPoseName = QtWidgets.QLineEdit("rk_export_pose")
        action_layout.addWidget(self.refreshRigButton)
        action_layout.addWidget(self.rigPoseName)
        action_layout.addWidget(self.captureRigPoseButton)
        action_layout.addWidget(self.applyRigPoseButton)
        self.namedPoseName = QtWidgets.QLineEdit("pose_1")
        self.addNamedPoseButton = QtWidgets.QPushButton("Add Pose")
        self.addNamedPoseButton.setToolTip(
            "Save the current values of the rig controls as a new pose."
        )
        self.namedPoseList = QtWidgets.QListWidget()
        self.namedPoseList.setToolTip(
            "Poses of the inspected character. Double-click to apply."
        )
        self.namedPoseList.setMaximumHeight(110)
        self.applyNamedPoseButton = QtWidgets.QPushButton(
            "Apply Selected Pose"
        )
        self.deleteNamedPoseButton = QtWidgets.QPushButton(
            "Delete Selected Pose"
        )
        pose_add_layout = QtWidgets.QHBoxLayout()
        pose_add_layout.addWidget(QtWidgets.QLabel("Poses"))
        pose_add_layout.addWidget(self.namedPoseName)
        pose_add_layout.addWidget(self.addNamedPoseButton)
        pose_edit_layout = QtWidgets.QHBoxLayout()
        pose_edit_layout.addWidget(self.applyNamedPoseButton)
        pose_edit_layout.addWidget(self.deleteNamedPoseButton)
        conversion_layout = QtWidgets.QHBoxLayout()
        self.rigExportType = QtWidgets.QComboBox()
        self.rigExportType.addItems(("HAnimHumanoid", "CGESkin"))
        self.rigSkeletalConfig = QtWidgets.QComboBox()
        self.rigSkeletalConfig.addItems(("RAWKEE", "BASIC"))
        self.convertRigButton = QtWidgets.QPushButton(
            "Create RawKee Character"
        )
        conversion_layout.addWidget(QtWidgets.QLabel("Export Type"))
        conversion_layout.addWidget(self.rigExportType)
        conversion_layout.addWidget(QtWidgets.QLabel("Skeleton"))
        conversion_layout.addWidget(self.rigSkeletalConfig)
        conversion_layout.addWidget(self.convertRigButton)
        self.rigReportView = QtWidgets.QPlainTextEdit()
        self.rigReportView.setReadOnly(True)
        instruction = QtWidgets.QLabel(
            "Select the source rig or deformation root, then click Inspect. "
            "Conversion creates one RawKee character Transform, duplicates "
            "the deformation skeleton beneath it, parents the existing rig "
            "and geometry beneath it, and retargets the existing meshes."
        )
        instruction.setWordWrap(True)
        unified_layout.addLayout(action_layout)
        unified_layout.addLayout(pose_add_layout)
        unified_layout.addWidget(self.namedPoseList)
        unified_layout.addLayout(pose_edit_layout)
        unified_layout.addLayout(conversion_layout)
        unified_layout.addWidget(instruction)
        unified_layout.addWidget(self.rigReportView)
        self.tab_widget.addTab(self.unifiedRigPanel, "Unified Rig")
        
        # Create Standard HAnim Skeleton
        if not self.hanimSkeletonPanel:
            hanimGUIFile = QtCore.QFile(self.hanimPath)
            hanimGUIFile.open(QtCore.QFile.ReadOnly)
            self.hanimSkeletonPanel = loader.load(hanimGUIFile)
        self.tab_widget.addTab(self.hanimSkeletonPanel, "X3D/HAnim Skeleton Creator")

        # Generic Skeleton Functions
        if not self.genericSkeletonPanel:
            genericGUIFile = QtCore.QFile(self.genericPath)
            genericGUIFile.open(QtCore.QFile.ReadOnly)
            self.genericSkeletonPanel = loader.load(genericGUIFile)
        self.tab_widget.addTab(self.genericSkeletonPanel, "Configure mGear Character for HAnim X3D Export")

        # antCGI Rigging Toolkit
        try:
            from aRT import aRTUI
            print("aRT was found")
            #Old
            #self.tab_widget.addTab(self.artPanel, "aRT Rigging and Animation Toolkit")
            
            #New
            if not self.artPanel:
                artGUIFile = QtCore.QFile(self.artPath)
                #artGUIFile.open(QtCore.QFile.ReadOnly)
                #self.artPanel = loader.load(artGUIFile)
            #self.tab_widget.addTab(self.artPanel, "aRT Rigging and Animation Toolkit")
            
        except:
            print("aRT not found")
            
        # Advanced Skeleton Functions
        if _ensure_advanced_skeleton_loaded():
            if not self.advancedSkeletonPanel:
                advGUIFile = QtCore.QFile(self.advancedPath)
                advGUIFile.open(QtCore.QFile.ReadOnly)
                self.advancedSkeletonPanel = loader.load(advGUIFile)

                self.tab_widget.addTab(self.advancedSkeletonPanel, "Advanced Skeleton Functions")
            self.advancedSkeletonAvailable = self.advancedSkeletonPanel is not None
        else:
            print(
                "RawKee: Advanced Skeleton integration unavailable; "
                "asCreateGameEngineRootMotion() was not found. "
                "The standard Character and Animation Editor remains available."
            )
        
        # QSS Testing Tab
        #if not self.testPanel:
        #    testFile = QtCore.QFile(self.testPath)
        #    testFile.open(QtCore.QFile.ReadOnly)
        #    self.testPanel = loader.load(testFile)
        #self.tab_widget.addTab(self.testPanel, "QSS Test Panel")
        
        ######################################################
        # Top Level Layout                                   #
        main_layout = QtWidgets.QHBoxLayout(self)            #
        main_layout.addWidget(self.tab_widget)
        
        # Character Animation Setup Panel - Tab
        self.loadHuman = self.findChild(QtWidgets.QPushButton, 'loadHumanoidButton')
        self.hmnSelect = self.findChild(QtWidgets.QLineEdit,   'humanoidSelected'  )
        
        # Attempt to load Selected Root joint
        self.loadSelectedHumanoid()
        
        self.newTName  = self.findChild(QtWidgets.QLineEdit,   'newTimerName'      )
        self.apTree    = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes')
        self.apTree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.cgTree  = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        self.cgTree.header().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        self.apTree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.addRKAP   = self.findChild(QtWidgets.QPushButton, 'addRKAnimPack')
        self.delRKAP   = self.findChild(QtWidgets.QPushButton, 'delRKAnimPack')
        self.newNType  = self.findChild(QtWidgets.QComboBox,   'newNodeType'  )
        
        self.pMenu = QtWidgets.QMenu(self.cgTree)

        
        self.populateAnimationPackages()

        # HAnim Compliant Skeleton - Tab
        self.hanimCS  = self.findChild(QtWidgets.QPushButton, 'createHAnimSkeleton')
        self.haNameEd = self.findChild(QtWidgets.QLineEdit,   'haNameEdit'         )
        self.haLOA    = self.findChild(QtWidgets.QComboBox,   'loaComboBox'        )
        self.rotCBAS  = self.findChild(QtWidgets.QComboBox,   'rotOrderComboBoxAS' )
        #self.rotCBGN  = self.findChild(QtWidgets.QComboBox,   'rotOrderComboBoxGN' )
        self.rotCBHA  = self.findChild(QtWidgets.QComboBox,   'rotOrderComboBoxHA' )
        
        # Generic Skeleton - Tab
        self.setHAnimButton   = self.findChild(QtWidgets.QPushButton, 'setAsHAnim')
        self.setCGESkinButton = self.findChild(QtWidgets.QPushButton, 'setAsCGESkin')
        #self.cDupIPose  = self.findChild(QtWidgets.QPushButton, 'setDuplicateIPose')
        #self.transToDup = self.findChild(QtWidgets.QPushButton, 'transferToDuplicate')
        
        # Advanced Skeleton - Tab
        if self.advancedSkeletonAvailable:
            self.estIPose  = self.findChild(QtWidgets.QPushButton, 'estIPose')
            self.estAPose  = self.findChild(QtWidgets.QPushButton, 'estAPose')
            self.estTPose  = self.findChild(QtWidgets.QPushButton, 'estTPose')

            self.saveIPose  = self.findChild(QtWidgets.QPushButton, 'saveIPose')
            self.saveAPose  = self.findChild(QtWidgets.QPushButton, 'saveAPose')
            self.saveTPose  = self.findChild(QtWidgets.QPushButton, 'saveTPose')

            self.gtIPose   = self.findChild(QtWidgets.QPushButton, 'gtIPose'   )
            self.gtTPose   = self.findChild(QtWidgets.QPushButton, 'gtTPose'   )
            self.gtAPose   = self.findChild(QtWidgets.QPushButton, 'gtAPose'   )
            self.asPose    = self.findChild(QtWidgets.QPushButton, 'asPose'    )
            self.haDefPose = self.findChild(QtWidgets.QPushButton, 'haDefPose' )

            self.genButton = self.findChild(QtWidgets.QPushButton, 'genButton'         )
            self.ipoButton = self.findChild(QtWidgets.QPushButton, 'iposeButton'       )
            self.cpbButton = self.findChild(QtWidgets.QPushButton, 'defPoseButton'     )
            self.trwButton = self.findChild(QtWidgets.QPushButton, 'transferSkinButton')


    def create_connections(self):
        self.refreshRigButton.clicked.connect(self.inspectUnifiedRig)
        self.captureRigPoseButton.clicked.connect(
            self.captureUnifiedExportPose
        )
        self.applyRigPoseButton.clicked.connect(self.applyUnifiedExportPose)
        self.addNamedPoseButton.clicked.connect(self.addNamedPose)
        self.applyNamedPoseButton.clicked.connect(self.applyNamedPose)
        self.deleteNamedPoseButton.clicked.connect(self.deleteNamedPose)
        self.namedPoseList.itemDoubleClicked.connect(
            lambda item: self.applyNamedPose()
        )
        self.convertRigButton.clicked.connect(
            #self.buildHAnimHumanoidFromSkeleton
            self.convertUnifiedExportCharacter
        )
        self.rigExportType.currentTextChanged.connect(
            self.updateUnifiedConversionOptions
        )
        self.updateUnifiedConversionOptions()

        # Context menu
        cgTree        = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        cgTree.setContextMenuPolicy(Qt.CustomContextMenu)
        cgTree.customContextMenuRequested.connect(self.showContextMenu)
        
        ##############
        self.hamTransAct.triggered.connect(self.captureTranslateForHAnimMotion)
        
        ##############
        self.rmHamTransAct.triggered.connect(self.releaseTranslateForHAnimMotion)
        
        self.allRotsAct.triggered.connect(self.captureTrsAndAllRotsForHAnimMotion)
        self.allTrsRotsAct.triggered.connect(self.captureAllTrsRotsForHAnimMotion)
        self.hamRotsAct.triggered.connect(self.captureRotateForHAnimMotion)
        
        self.rmAllRotsAct.triggered.connect(self.releaseTrsAndAllRotsForHAnimMotion)
        self.rmAllTrsRotsAct.triggered.connect(self.releaseTrsAndAllRotsForHAnimMotion)
        self.rmHamRotsAct.triggered.connect(self.releaseRotateForHAnimMotion)
        
        self.trAction.triggered.connect(lambda: self.captureTranslateGeneral(True))
        self.roAction.triggered.connect(lambda: self.captureRotateGeneral(True))
        self.scAction.triggered.connect(lambda: self.captureScaleGeneral(True))
        self.troAction.triggered.connect(lambda: self.captureTRGeneral(True))
        self.allAction.triggered.connect(lambda: self.captureAllGeneral(True))
        
        self.rmtrAction.triggered.connect(lambda: self.releaseTranslateGeneral(True))
        self.rmroAction.triggered.connect(lambda: self.releaseRotateGeneral(True))
        self.rmscAction.triggered.connect(lambda: self.releaseScaleGeneral(True))
        self.rmrtoAction.triggered.connect(lambda: self.releaseTRGeneral(True))
        self.rmAllAction.triggered.connect(lambda: self.releaseAllGeneral(True))
        
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes')
        aPackTree.itemSelectionChanged.connect(self.populateCharacterGraph)


        # Character Animation Setup Panel - Tab
        self.loadHuman.clicked.connect(self.loadSelectedHumanoid)
        self.addRKAP.clicked.connect(self.addAnimationTimingPackage)
        self.delRKAP.clicked.connect(self.delAnimationTimingPackage)
#        self.newNType  = self.findChild(QtWidgets.QComboBox,   'newNodetype'  )

        # HAnim Compliant Skeleton - Tab
        self.hanimCS.clicked.connect(self.createHAnimCompliantSkeleton)
        self.haLOA.currentIndexChanged.connect(self.setHaLOAValue)
        self.haNameEd.textEdited.connect(self.setHaNameText)
        
        # HAnim Joint Rotation Order
        if self.rotCBAS is not None:
            self.rotCBAS.currentIndexChanged.connect(self.setRotOrderValue)
        #self.rotCBGN.currentIndexChanged.connect(self.setRotOrderValue)
        self.rotCBHA.currentIndexChanged.connect(self.setRotOrderValue)
        
        # Generic Skeleton - Tab
        self.setHAnimButton.clicked.connect(self.buildHAnimHumanoidFromSkeleton)
        self.setCGESkinButton.clicked.connect(self.buildCGESkinFromSkeleton)
        
        # Advanced Skeleton - Tab
        if self.advancedSkeletonAvailable:
            self.estIPose.clicked.connect(cmds.rkEstimateIPoseForASGS)
            self.estAPose.clicked.connect(cmds.rkEstimateAPoseForASGS)
            self.estTPose.clicked.connect(cmds.rkEstimateTPoseForASGS)
            
            self.saveIPose.clicked.connect(cmds.rkSaveIPoseForASGS)
            self.saveAPose.clicked.connect(cmds.rkSaveAPoseForASGS)
            self.saveTPose.clicked.connect(cmds.rkSaveTPoseForASGS)
            
            self.gtIPose.clicked.connect(cmds.rkLoadIPoseForASGS)
            self.gtAPose.clicked.connect(cmds.rkLoadAPoseForASGS)
            self.gtTPose.clicked.connect(cmds.rkLoadTPoseForASGS)
            
            self.asPose.clicked.connect(cmds.rkSetASPoseForASGS)
            self.haDefPose.clicked.connect(cmds.rkLoadDefPoseForHAnim)
            
            self.genButton.clicked.connect(self.asGenerateHAnimCompliantSkeleton)#cmds.rkAdvancedSkeleton)
            self.ipoButton.clicked.connect(cmds.rkLoadIPoseForASGS)
            self.cpbButton.clicked.connect(cmds.rkDefPoseForASGS  )
            self.trwButton.clicked.connect(cmds.rkTransferSkinASGS)

    #################################################
    # Advnaced Skeleton Set Duplicate Skeleton
    #################################################
    def asGenerateHAnimCompliantSkeleton(self):
        selected = cmds.ls(selection=True, long=True) or []
        if not selected:
            raise RuntimeError("Select the Advanced Skeleton rig root.")
        rig_root = advanced_skeleton_rig_root(
            find_advanced_skeleton_main(selected)
        )
        cmds.rkAdvancedSkeleton()
        containers = cmds.ls(selection=True, long=True) or []
        if not containers:
            raise RuntimeError(
                "rkAdvancedSkeleton did not leave an HAnim container selected."
            )
        container = containers[0]
        cmds.parent(rig_root, container)
        rotOrder = self.rotOrderValue
        self.changeSkeletonRotOrder("GameSkeletonRoot_M", rotOrder)
        

    def removeNonJointNodes(self, jnode):
        all_descendants = cmds.listRelatives(jnode, ad=True, fullPath=True) or []
        to_delete = [node for node in all_descendants if cmds.nodeType(node) != 'joint']

        revDev = cmds.listRelatives(jnode, ad=True) or []
        allJoints = [node for node in revDev if cmds.nodeType(node) == 'joint']
        allJoints.append(jnode)
        
        if to_delete:
            cmds.delete(to_delete)
            
        for j in allJoints:
            try:
                cmds.setAttr(j + '.liw', 0)
            except:
                pass


    def addHAnimConstraints(self, sLeader, nFollower):
        cmds.parentConstraint(sLeader, nFollower, mo=True, w=1)
        sChildren = cmds.listRelatives(sLeader,   children=True, type="joint", f=True)
        if sChildren:
            nChildren = cmds.listRelatives(nFollower, children=True, type="joint", f=True)
            if nChildren:
                for i in range(len(sChildren)):
                    self.addHAnimConstraints(sChildren[i], nChildren[i])


    ###########################################################
    # Build Castle Engine Skin Container from Existing Skeleton
    ###########################################################
    def buildCGESkinFromSkeleton(self):
        cmds.rkMGearSkelToCGESkin()


    ###########################################################
    # Build HAnimHumanoid Container From Existing Skeleton
    ###########################################################
    def buildHAnimHumanoidFromSkeleton(self):
        cmds.rkMGearSkelToHAnim()
        

    def flipTranslateToPMO(self, nodeName):
        x = cmds.getAttr(nodeName + ".translateX")
        y = cmds.getAttr(nodeName + ".translateY")
        z = cmds.getAttr(nodeName + ".translateZ")
        
        opm = cmds.getAttr(nodeName + ".offsetParentMatrix")
        #print(opm)
        #print(opm[0])
        #print(f"Type: {type(res)}")
        #print(f"Content: {res}")
        
        if opm:
            opm[12] = opm[12] + x
            opm[13] = opm[13] + y
            opm[14] = opm[14] + z
            cmds.setAttr(nodeName + ".offsetParentMatrix", opm, type="matrix")
    
            cmds.setAttr(nodeName + ".translateX", 0.0)
            cmds.setAttr(nodeName + ".translateY", 0.0)
            cmds.setAttr(nodeName + ".translateZ", 0.0)

        
    def constraintRemover(self, dagNode, constraints):
        for i in range(dagNode.childCount()):
            cNode = om.MFnDagNode(dagNode.child(i))
            if cNode.typeName == "joint":
                self.constraintRemover(cNode, constraints)
            elif cNode.typeName == "parentConstraint":
                constraints.append(cNode.name())


    def bindSkinToSpecificInfluencers(self, skin, jointPaths):
        bindList = om.MSelectionList()
        for path in jointPaths:
            bindList.add(path)
        bindList.add(self.duplicateRoot)
        bindList.add(skin.name())
        om.MGlobal.setActiveSelectionList(bindList)
        
        cmds.skinCluster(tsb=True)
        

    # Deprecated
    def getAllInfluencesForSkinCluster(self, sc, idPaths):
        ancSel = om.MSelectionList()
        ancSel.add(self.duplicateRoot)
        dupRootPath = ancSel.getDagPath(0)
        dPaths = sc.influenceObjects()
        #for i in range(len(dPaths)):
        #    print("Joint DPath: " + dPaths[i].fullPathName() + ", Index: " + str(i))
        dupPaths = []

        # Find the appropriate Parent Constraint for the Influence Object
        dupSel = om.MSelectionList()
        for path in dPaths:
            joint = om.MFnDagNode(path)
            mIter = om.MItDependencyGraph(joint.object(), rkfn.kParentConstraint, om.MItDependencyGraph.kDownstream, om.MItDependencyGraph.kBreadthFirst, om.MItDependencyGraph.kNodeLevel)
            while not mIter.isDone():
                pcNode = om.MFnDagNode(mIter.currentNode())
                if dupRootPath.fullPathName() in pcNode.fullPathName():
                    dupSel.add(pcNode.fullPathName().removesuffix("|" + pcNode.name()))
                    
                mIter.next()
        
        print("SC: " + sc.name() + ", Infs: " + str(dupSel.length()))
        
        for i in range(dupSel.length()):
            tNode = om.MFnDependencyNode(dupSel.getDependNode(i))
            print("    Inf Node: " + tNode.name() + ", Type: " + tNode.typeName + ", index: " + str(i+1))
            dupPaths.append(dupSel.getDagPath(i))
        
        idPaths.append(dupPaths)                        


    # Context Menu Stuff
    #################################################
    #
    #################################################
    def showContextMenu(self, pos):
        self.cgTree = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        self.apTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'     )
        
        selList = []
        selList = self.apTree.selectedItems()
        
        self.pMenu.clear()
        
        if len(selList) > 0:
            nType = selList[0].text(0)
            print("Menu Option - " + nType)
            if nType == "HAnimMotion":
                self.pMenu.addAction(self.allRotsAct)
                self.pMenu.addAction(self.allTrsRotsAct)
                self.pMenu.addSeparator()
                self.pMenu.addAction(self.hamTransAct)
                self.pMenu.addAction(self.hamRotsAct)
                self.pMenu.addSeparator()
                self.pMenu.addSeparator()
                self.pMenu.addAction(self.rmAllRotsAct)
                self.pMenu.addAction(self.rmAllTrsRotsAct)
                self.pMenu.addSeparator()
                self.pMenu.addAction(self.rmHamTransAct)
                self.pMenu.addAction(self.rmHamRotsAct)
            else:
                #self.pMenu.addSection("Capture Animation")
                self.pMenu.addAction(self.trAction)
                self.pMenu.addAction(self.roAction)
                self.pMenu.addSeparator()
                self.pMenu.addAction(self.scAction)
                self.pMenu.addSeparator()
                self.pMenu.addAction(self.allAction)
                self.pMenu.addAction(self.troAction)
                self.pMenu.addSeparator()
                #self.pMenu.addSection("Remove Animation")
                self.pMenu.addAction(self.rmtrAction)
                self.pMenu.addAction(self.rmroAction)
                self.pMenu.addSeparator()
                self.pMenu.addAction(self.rmscAction)
                self.pMenu.addSeparator()
                self.pMenu.addAction(self.rmAllAction)
                self.pMenu.addAction(self.rmrtoAction)
        else:
            self.pMenu.addAction(self.sAnimPack)
            
        
        self.pMenu.exec(self.cgTree.viewport().mapToGlobal(pos))


    # Character Animation Setup Panel - Tab
    ##############################################################################################
    # Delete the selected timing node - aka rkAnimPack (TimeSensor, HAnimMotion, AudioClip, 
    # or MovieTexture)
    ##############################################################################################
    def delAnimationTimingPackage(self):
        apTree    = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes')
        selItems  = apTree.selectedItems()
        
        tNode = ""
        if len(selItems) > 0:
            for item in selItems:
                tNode = item.text(1)
                
            if cmds.objExists(tNode):
                selList = om.MSelectionList()
                selList.add(tNode)
                apNode = selList.getDependNode(0)
                
                eNames = []
                mIter = om.MItDependencyGraph(apNode, rkfn.kExpression, om.MItDependencyGraph.kDownstream, om.MItDependencyGraph.kBreadthFirst, om.MItDependencyGraph.kNodeLevel)
                while not mIter.isDone():
                    eNode = om.MFnDependencyNode(mIter.currentNode())
                    eNames.append(eNode.name())
                    
                    mIter.next()
                    
                for eName in eNames:
                    if cmds.objExists(eName):
                        cmds.delete(eName)
                
                apType = cmds.getAttr(tNode + ".mimickedType")
                if apType != 0 or apType != 2:
                    rels = cmds.listRelatives(tNode, p=True)
                    if rels is not None:
                        isHumanoid = False
                        x3dType = ""
                        try:
                            x3dType = cmds.getAttr(rels[0] + ".x3dGroupType")
                            isHumanoid = True
                        except:
                            isHumanoid = False
                        
                        if isHumanoid == False:
                            tNode = rels[0]

                cmds.delete(tNode)
                
        self.populateAnimationPackages()

        
    ##############################################################################################
    # Add a new timing node - aka rkAnimPack (TimeSensor, HAnimMotion, AudioClip, or MovieTexture)
    ##############################################################################################
    def addAnimationTimingPackage(self):
        human     = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        newNType  = self.findChild(QtWidgets.QComboBox, 'newNodeType'     )
        newTName  = self.findChild(QtWidgets.QLineEdit, 'newTimerName'    )
        
        hName = human.text()
        tName = newTName.text()
        hBool = cmds.objExists(hName)
        if hBool == True and tName != "":

            x3dType = ""
            try:
                x3dType = cmds.getAttr(hName + ".x3dGroupType")
            except:
                pass

            atSet = newNType.currentIndex() + 1
            if x3dType == "HAnimHumanoid":
                aName = cmds.createNode("rkAnimPack", n=tName, p=hName)
                self.updateAnimPackAttributes( aName, "mimickedType", atSet)
                self.populateAnimationPackages()
            elif atSet == 1 or atSet == 3 or atSet == 4:
                aName = cmds.createNode("rkAnimPack", n=tName)
                self.updateAnimPackAttributes( aName, "mimickedType", atSet)
                self.populateAnimationPackages()
            else:
                print("No HAnimMotion support for non-HAnimHumanoid characters. X3D Type: " + x3dType + "HName: " + hName)
            
    ##########################################################################
    ## Functions reproducng the functions found in AErkAnimPackTemplate.mel ##
    ##########################################################################
    # List of functions:                                                     #
    #       rkAnimPack_AddAudioClipAttrs                                     #
    #       rkAnimPack_AddHAnimMotionAttrs                                   #
    #       rkAnimPack_AddMovieTextureAttrs                                  #
    #       rkAnimPack_AddTimeSensorAttrs                                    #
    #                                                                        #
    #       rkAnimPack_ClearConnectedFile                                    #
    #                                                                        #
    #       rkAnimPack_SubAudioClipAttrs                                     #
    #       rkAnimPack_SubHAnimMotionAttrs                                   #
    #       rkAnimPack_SubMovieTextureAttrs                                  #
    #       rkAnimPack_SubTimeSensorAttrs                                    #
    #                                                                        #
    #       updateAnimPackAttributes                                         #
    ##########################################################################
    def rkAnimPack_AddAudioClipAttrs(self, node):
        mel.eval('addAttr -ln "autoRefresh" -sn "aRefresh" -hasMinValue true -minValue 0.0 -storable true -at "float" ' + node + ';')

        mel.eval('addAttr -ln "autoRefreshTimeLimit" -sn "arTimeLimit" -hasMinValue true -minValue 0.0 -storable true -at "float" ' + node + ';')
        mel.eval('setAttr ' + node + '.autoRefreshTimeLimit 3600.0;')

        mel.eval('addAttr -ln "gain" -sn "gn" -storable true -at "float" ' + node + ';')
        mel.eval('setAttr ' + node + '.gain 1.0;')

        mel.eval('addAttr -ln "load" -sn "ld" -storable true -at bool ' + node + ';')
        mel.eval('setAttr ' + node + '.load true;')
        
        mel.eval('addAttr -ln "pauseTime" -sn "paTime" -storable true -at "float" ' + node + ';')
        mel.eval('addAttr -ln "pitch" -sn "ptch" -hasMinValue true -minValue 0.0 -storable true -at "float" ' + node + ';')
        
        mel.eval('setAttr ' + node + '.pitch 1.0;')

        mel.eval('addAttr -ln "resumeTime" -sn "reTime" -storable true -at "float" ' + node + ';')
        mel.eval('addAttr -ln "startTime" -sn "staTime" -storable true -at "float" ' + node + ';')
        mel.eval('addAttr -ln "stopTime" -sn "staoTime" -storable true -at "float" ' + node + ';')
        
        
    def rkAnimPack_AddHAnimMotionAttrs(self, node):
        mel.eval('addAttr -ln "channels" -sn "chnls" -storable true -dt "string" ' + node + ';')

        mel.eval('addAttr -ln "endFrame" -sn "dFrame" -hasMinValue true -minValue 0 -storable true -at long ' + node + ';')

        mel.eval('addAttr -ln "frameDuration" -sn "frDuration" -hasMinValue true -minValue 0.0 -storable true -at "float" ' + node + ';')
        mel.eval('setAttr ' + node + '.frameDuration 0.1;')

        mel.eval('addAttr -ln "frameIncrement" -sn "frInc" -storable true -at long ' + node + ';')
        mel.eval('setAttr ' + node + '.frameIncrement 1;')

        mel.eval('addAttr -ln "frameIndex" -sn "frIdx" -hasMinValue true -minValue 0 -storable true -at long ' + node + ';')
        mel.eval('addAttr -ln "joints" -sn "jnts" -storable true -dt "string" ' + node + ';')
        mel.eval('addAttr -ln "levelOfArticulation" -sn "loa" -hasMinValue true -minValue -1 -hasMaxValue true -maxValue 4 -storable true -at long ' + node + ';')
        mel.eval('setAttr ' + node + '.levelOfArticulation -1;')

        mel.eval('addAttr -ln "name" -sn "ne" -storable true -at bool ' + node + ';')
        mel.eval('addAttr -ln "startFrame" -sn "staFrame" -hasMinValue true -minValue 0 -storable true -at long ' + node + ';')

    def rkAnimPack_AddMovieTextureAttrs(self, node):
        mel.eval('addAttr -ln "autoRefresh" -sn "aRefresh" -hasMinValue true -minValue 0.0 -storable true -at "float" ' + node + ';')

        mel.eval('addAttr -ln "autoRefreshTimeLimit" -sn "arTimeLimit" -hasMinValue true -minValue 0.0 -storable true -at "float" ' + node + ';')
        mel.eval('setAttr ' + node + '.autoRefreshTimeLimit 3600.0;')

        mel.eval('addAttr -ln "gain" -sn "gn" -storable true -at "float" ' + node + ';')
        mel.eval('setAttr ' + node + '.gain 1.0;')

        mel.eval('addAttr -ln "load" -sn "ld" -storable true -at bool ' + node + ';')
        mel.eval('setAttr ' + node + '.load true;')

        mel.eval('addAttr -ln "pauseTime" -sn "paTime" -storable true -at "float" ' + node + ';')
        mel.eval('addAttr -ln "speed" -sn "spd" -storable true -at "float" ' + node + ';')
        mel.eval('setAttr ' + node + '.speed 1.0;')

        mel.eval('addAttr -ln "resumeTime" -sn "reTime" -storable true -at "float" ' + node + ';')
        mel.eval('addAttr -ln "startTime" -sn "staTime" -storable true -at "float" ' + node + ';')
        mel.eval('addAttr -ln "stopTime" -sn "stoTime" -storable true -at "float" ' + node + ';')
        
    def rkAnimPack_AddTimeSensorAttrs(self, node):
        mel.eval('addAttr -ln "cycleInterval" -sn "cInt" -hasMinValue true -minValue 0.0 -storable true -at "float" ' + node + ';')
        mel.eval('setAttr ' + node + '.cycleInterval 1.0;')

        mel.eval('addAttr -ln "pauseTime" -sn "paTime" -storable true -at "float" ' + node + ';')
        mel.eval('addAttr -ln "resumeTime" -sn "reTime" -storable true -at "float" ' + node + ';')
        mel.eval('addAttr -ln "startTime" -sn "staTime" -storable true -at "float" ' + node + ';')
        mel.eval('addAttr -ln "stopTime" -sn "stoTime" -storable true -at "float" ' + node + ';')

    def rkAnimPack_ClearConnectedFile(self, nodeAttr, nType):
        conList = cmds.listConnections(nodeAttr, d=False, s=True)

        for cons in conList:
            if nType == "AudioClip":
                cmds.disconnectAttr(cons + ".filename", nodeAttr)
                cmds.setAttr(nodeAttr, "", type="string")
            elif nType == "MovieTexture":
                cmds.disconnectAttr(cons + ".fileTextureName", nodeAttr)
                cmds.setAttr(nodeAttr, "", type="string")


    def rkAnimPack_SubAudioClipAttrs(self, node, mtu):
        aRefresh = cmds.getAttr (node + ".autoRefresh")
        arLimit  = cmds.getAttr (node + ".autoRefreshTimeLimit")
        rkGain   = cmds.getAttr (node + ".gain")
        rkLoad   = cmds.getAttr (node + ".load")
        rkPTime  = cmds.getAttr (node + ".pauseTime")
        rkRTime  = cmds.getAttr (node + ".resumeTime")
        rkStaTi  = cmds.getAttr (node + ".startTime")
        rkStoTi  = cmds.getAttr (node + ".stopTime")
        
        cmds.deleteAttr (node + ".autoRefresh")
        cmds.deleteAttr (node + ".autoRefreshTimeLimit")
        cmds.deleteAttr (node + ".gain")
        cmds.deleteAttr (node + ".load")
        cmds.deleteAttr (node + ".pitch")
        cmds.deleteAttr (node + ".pauseTime")
        cmds.deleteAttr (node + ".resumeTime")
        cmds.deleteAttr (node + ".startTime")
        cmds.deleteAttr (node + ".stopTime")
    
        self.rkAnimPack_ClearConnectedFile(node + ".connectedFile", "AudioClip")

        if mtu == 2:
            self.rkAnimPack_AddHAnimMotionAttrs (node)
        elif mtu == 3:
            self.rkAnimPack_AddMovieTextureAttrs(node)
            cmds.setAttr (node + ".autoRefresh", aRefresh)
            cmds.setAttr (node + ".autoRefreshTimeLimit", arLimit)
            cmds.setAttr (node + ".gain", rkGain)
            cmds.setAttr (node + ".load", rkLoad)
            cmds.setAttr (node + ".pauseTime", rkPTime)
            cmds.setAttr (node + ".resumeTime", rkRTime)
            cmds.setAttr (node + ".startTime", rkStaTi)
            cmds.setAttr (node + ".stopTime", rkStoTi)
        elif mtu == 4:
            self.rkAnimPack_AddTimeSensorAttrs  (node)

            cmds.setAttr (node + ".pauseTime", rkPTime)
            cmds.setAttr (node + ".resumeTime", rkRTime)
            cmds.setAttr (node + ".startTime", rkStaTi)
            cmds.setAttr (node + ".stopTime", rkStoTi)
        
    def rkAnimPack_SubHAnimMotionAttrs(self, node, mtu):
        cmds.deleteAttr (node + ".channels")
        cmds.deleteAttr (node + ".endFrame")
        cmds.deleteAttr (node + ".frameDuration")
        cmds.deleteAttr (node + ".frameIncrement")
        cmds.deleteAttr (node + ".frameIndex")
        cmds.deleteAttr (node + ".joints")
        cmds.deleteAttr (node + ".levelOfArticulation")
        cmds.deleteAttr (node + ".name")
        cmds.deleteAttr (node + ".startFrame")

        if mtu == 1:
            self.rkAnimPack_AddAudioClipAttrs(node)
        elif mtu == 3:
            self.rkAnimPack_AddMovieTextureAttrs(node)
        elif mtu == 4:
            self.rkAnimPack_AddTimeSensorAttrs(node)
        
    def rkAnimPack_SubMovieTextureAttrs(self, node, mtu):
        aRefresh = cmds.getAttr (node + ".autoRefresh")
        arLimit  = cmds.getAttr (node + ".autoRefreshTimeLimit")
        rkGain   = cmds.getAttr (node + ".gain")
        rkLoad   = cmds.getAttr (node + ".load")
        rkPTime  = cmds.getAttr (node + ".pauseTime")
        rkRTime  = cmds.getAttr (node + ".resumeTime")
        rkStaTi  = cmds.getAttr (node + ".startTime")
        rkStoTi  = cmds.getAttr (node + ".stopTime")
        
        cmds.deleteAttr (node + ".autoRefresh")
        cmds.deleteAttr (node + ".autoRefreshTimeLimit")
        cmds.deleteAttr (node + ".gain")
        cmds.deleteAttr (node + ".load")
        cmds.deleteAttr (node + ".speed")
        cmds.deleteAttr (node + ".pauseTime")
        cmds.deleteAttr (node + ".resumeTime")
        cmds.deleteAttr (node + ".startTime")
        cmds.deleteAttr (node + ".stopTime")
        
        self.rkAnimPack_ClearConnectedFile(node + ".connectedFile", "MovieTexture")
        
        if mtu == 1:
            self.rkAnimPack_AddAudioClipAttrs(node)
            cmds.setAttr (node + ".autoRefresh", aRefresh)
            cmds.setAttr (node + ".autoRefreshTimeLimit", arLimit)
            cmds.setAttr (node + ".gain", rkGain)
            cmds.setAttr (node + ".load", rkLoad)
            cmds.setAttr (node + ".pauseTime", rkPTime)
            cmds.setAttr (node + ".resumeTime", rkRTime)
            cmds.setAttr (node + ".startTime", rkStaTi)
            cmds.setAttr (node + ".stopTime", rkStoTi)
        elif mtu == 2:
            self.rkAnimPack_AddHAnimMotionAttrs  (node)
        elif mtu == 4:
            self.rkAnimPack_AddTimeSensorAttrs  (node)

            cmds.setAttr (node + ".pauseTime", rkPTime)
            cmds.setAttr (node + ".resumeTime", rkRTime)
            cmds.setAttr (node + ".startTime", rkStaTi)
            cmds.setAttr (node + ".stopTime", rkStoTi)
        
    def rkAnimPack_SubTimeSensorAttrs(self, node, mtu):
        rkPTime  = cmds.getAttr (node + ".pauseTime")
        rkRTime  = cmds.getAttr (node + ".resumeTime")
        rkStaTi  = cmds.getAttr (node + ".startTime")
        rkStoTi  = cmds.getAttr (node + ".stopTime")
        
        cmds.deleteAttr (node + ".cycleInterval")
        cmds.deleteAttr (node + ".pauseTime")
        cmds.deleteAttr (node + ".resumeTime")
        cmds.deleteAttr (node + ".startTime")
        cmds.deleteAttr (node + ".stopTime")

        if mtu == 2:
            self.rkAnimPack_AddHAnimMotionAttrs(node)
        elif mtu == 3:
            self.rkAnimPack_AddMovieTextureAttrs(node)
            cmds.setAttr (node + ".pauseTime", rkPTime)
            cmds.setAttr (node + ".resumeTime", rkRTime)
            cmds.setAttr (node + ".startTime", rkStaTi)
            cmds.setAttr (node + ".stopTime", rkStoTi)
        elif mtu == 4:
            self.rkAnimPack_AddTimeSensorAttrs  (node)

            cmds.setAttr (node + ".pauseTime", rkPTime)
            cmds.setAttr (node + ".resumeTime", rkRTime)
            cmds.setAttr (node + ".startTime", rkStaTi)
            cmds.setAttr (node + ".stopTime", rkStoTi)


    def updateAnimPackAttributes(self, node, attr, newIdx):
        humanoid = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')

        oVal = cmds.getAttr(node + "." + attr)
        
        mtu = newIdx
        
        cmds.setAttr(node + "." + attr, mtu)
        
        if oVal == 0:
            if  mtu == 1:
                self.rkAnimPack_AddAudioClipAttrs(node)
                
            elif mtu == 2:
                self.rkAnimPack_AddHAnimMotionAttrs(node)
                loaValue = cmds.getAttr(humanoid.text() + ".LOA")
                cmds.setAttr(node + ".loa", loaValue)
                
            elif mtu == 3:
                self.rkAnimPack_AddMovieTextureAttrs(node)

            elif mtu == 4:
                self.rkAnimPack_AddTimeSensorAttrs(node)

        elif oVal == 1:
            self.rkAnimPack_SubAudioClipAttrs(node, mtu)
            
        elif oVal == 2:
            self.rkAnimPack_SubHAnimMotionAttrs(node, mtu)
            
        elif oVal == 3:
            self.rkAnimPack_SubMovieTextureAttrs(node, mtu)
            
        elif oVal == 4:
            self.rkAnimPack_SubTimeSensorAttrs(node, mtu)
            
        cmds.setAttr(node + ".timelineStopFrame", 10)
        
    ########################################################################
    ########################################################################
    ########################################################################

    ########################################
    # Old pre-CGESkin version
    # Load Animation information about the selected HAnimHumanoid
    ########################################
    """
    def loadSelectedHumanoid(self):
        selNodes = cmds.ls(sl=True)
        
        humName = ""
        for nds in selNodes:
            if humName == "":
                ntype = cmds.nodeType(nds)
                if ntype == "transform":
                    x3dType = ""
                    try:
                        x3dType = cmds.getAttr(nds + ".x3dGroupType")
                    except:
                        pass
                    if x3dType == "HAnimHumanoid":
                        humName = nds
        if humName == "":
            self.hmnSelect = self.findChild(QtWidgets.QLineEdit,   'humanoidSelected'  )
            hmnBool = cmds.objExists(self.hmnSelect.text())
            
            if hmnBool == False:
                self.hmnSelect.setText("ERROR: Select HAnimHumanoid")
        else:
            self.hmnSelect = self.findChild(QtWidgets.QLineEdit,   'humanoidSelected'  )
            self.hmnSelect.setText(humName)
            
        self.populateAnimationPackages()
    """

    
    #############################################################
    # Version with both HAnimHumanoid and CGESkin Support
    # Load Animation information about the selected HAnimHumanoid
    #############################################################
    def loadSelectedHumanoid(self):
        humName = ""
        isSearchingForRoot = True
        selNodes = cmds.ls(sl=True)

        if len(selNodes) > 0:
            nType = cmds.nodeType(selNodes[0])
            if nType == "transform":
                x3dType = ""
                try:
                    x3dType = cmds.getAttr(selNodes[0] + ".x3dGroupType")
                except:
                    print("x3dGroupType not found")

                if x3dType == "HAnimHumanoid":
                    humName = selNodes[0]

            elif nType == "joint":
                currentCharNode = selNodes[0]
                
                while isSearchingForRoot == True:
                    rels = cmds.listRelatives(currentCharNode, p=True)
                    
                    if rels is not None:
                        rType = cmds.nodeType(rels[0])
                        if rType == "joint":
                            currentCharNode = rels[0]
                            
                        elif rType == "transform":
                            isSearchingForRoot = False
                            x3dType = ""
                            try:
                                x3dType = cmds.getAttr(rels[0] + ".x3dGroupType")
                            except:
                                print("x3dGroupType not found")

                            if x3dType == "HAnimHumanoid":
                                currentCharNode = rels[0]

                            humName = currentCharNode
                            cmds.select(currentCharNode)
                            
                        else:
                            isSearchingForRoot = False
                            humName = currentCharNode
                            cmds.select(currentCharNode)
                    else:
                        isSearchingForRoot = False
                        humName = currentCharNode
                        cmds.select(currentCharNode)
                
        if humName == "":
            self.hmnSelect = self.findChild(QtWidgets.QLineEdit,   'humanoidSelected'  )
            hmnBool = cmds.objExists(self.hmnSelect.text())
            
            if hmnBool == False:
                self.hmnSelect.setText("ERROR: Select HAnimHumanoid")
        else:
            self.hmnSelect = self.findChild(QtWidgets.QLineEdit,   'humanoidSelected'  )
            self.hmnSelect.setText(humName)
            
        self.populateAnimationPackages()

    
    #############################################
    # Populate the Character Graph QTreeWidget
    #############################################
    def populateCharacterGraph(self):
        # Grab the the QLineEdit widget that contains the name of the selected
        # humanoid.
        ldhLine = self.findChild(QtWidgets.QLineEdit,   'humanoidSelected')
        topName = ldhLine.text()

        topType = cmds.nodeType(topName)
        if topType == "joint":
            jList = om.MSelectionList()
            jList.add(topName)
            jNode = om.MFnDagNode(jList.getDagPath(0))
            
            pObj = jNode.parent(0)
            if pObj is not None:
                pNode = om.MFnDagNode(pObj)
                if pNode.typeName == "transform":
                    ldhLine.setText(pNode.name())
                    self.populateCharacterGraph()
                    return

        # Grab the QTreeWidget that will list all of the timing nodes
        # aka - rkAnimPack nodes (as TimeSensor, AudioClip, Movie, HAnimMotion)
        apTree  = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes')
        
        # Grab the QTreeWidget that will list all of descendents of the
        # HAnimHumanoid node except for any child timing nodes, 
        # aka - rkAnimPack nodes (as TimeSensor, AudioClip, Movie, HAnimMotion)
        cgTree  = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        cgTree.clear()
        
        selItems = apTree.selectedItems()
        
        animName = ""
        for item in selItems:
            animName = item.text(1)

        humName = ldhLine.text()
        interps = self.listAnimationType(humName)
        hItem = QtWidgets.QTreeWidgetItem(["[" + interps + "] " + humName])
        cgTree.addTopLevelItem(hItem)
        hItem.setExpanded(True)
        
        self.traverseCharacterGraph(hItem, humName, animName)
        
    def traverseCharacterGraph(self, pItem, pName, animName):
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        jChildren = cmds.listRelatives(pName, children=True)
        
        if jChildren != None:
            for jChild in jChildren:
                nodeType = cmds.nodeType(jChild)
                if nodeType == "joint":
                    interps = self.listAnimationType(jChild)
                    jItem = QtWidgets.QTreeWidgetItem(["[" + interps + "] " + jChild])
                    pItem.addChild(jItem)
                    jItem.setExpanded(True)
            
                    self.traverseCharacterGraph(jItem, jChild, animName)
        
        
    #############################################
    # Populate the Animation Packages QTreeWidget
    #############################################
    def populateAnimationPackages(self):
        # Grab the QTreeWidget that will list all of the timing nodes
        # aka - rkAnimPack nodes (as TimeSensor, AudioClip, Movie, HAnimMotion)
        apTree  = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes')
        apTree.clear()
        
        # Grab the the QLineEdit widget that contains the name of the selected
        # humanoid.
        ldhLine = self.findChild(QtWidgets.QLineEdit,   'humanoidSelected')

        humName = ""
        testName = ldhLine.text()
        humExist = cmds.objExists(testName)
        if humExist == True:
            try:
                x3dType = cmds.getAttr(testName + ".x3dGroupType")
                if x3dType == "HAnimHumanoid":
                    humName = testName
            except Exception as e:
                ntype = cmds.nodeType(testName)
                if ntype == "transform" or ntype == "joint":
                    humName = testName
                else:
                    print(f"Exception Type: {type(e).__name__}")
                    print(f"Exception Message: {e}")                            

        # List all rkAnimPack nodes
        apNodes = cmds.ls(type='rkAnimPack')
        
        # Populate the QTreeWidget with the list.
        for apn in apNodes:
            x3dType  = cmds.getAttr(apn + '.mimickedType')
            maskHAnimMotion = False
            
            typeText = "Not Designated"
            if  x3dType == 1:
                typeText = "AudioClip"
            elif x3dType == 2:
                typeText = "HAnimMotion"
                if humName != "":
                    findMe = False
                    children = cmds.listRelatives(humName, c=True)
                    for child in children:
                        if apn == child:
                            findMe = True
                    if findMe == False:
                        maskHAnimMotion = True
                else:
                    maskHAnimMotion = True
            elif x3dType == 3:
                typeText = "MovieTexture"
            elif x3dType == 4:
                typeText = "TimeSensor"
         
            if maskHAnimMotion == False:
                nodeItem = QtWidgets.QTreeWidgetItem(apTree)
                nodeItem.setText(0, typeText)
                nodeItem.setText(1, apn     )
        
        if humName != "":
            self.populateCharacterGraph()
        else:
            cgTree  = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
            cgTree.clear()
            
    

    # HAnim Compliant Skeleton - Tab Functions
    def setHaNameText(self, text):
        if text != "":
            self.haNameText = text
        #if text == "":
        #    self.haNameEd.setText(self.haNameText)
        #else:
        #    self.haNameText = text


    def setHaLOAValue(self, index):
        self.haLOAValue = index
        
    def setRotOrderValue(self, index):
        self.rotOrderValue = index

    def createHAnimCompliantSkeleton(self):
        isMore = False
        
        haNodeName = self.haNameText
        loaValue   = self.haLOAValue
        
        if loaValue == 0:
            mayaNodeName = cmds.createNode('transform', n=haNodeName)
        
            cmds.select(mayaNodeName)
            cmds.addAttr(longName='x3dGroupType', dataType='string', keyable=False)
            cmds.setAttr(mayaNodeName + '.x3dGroupType', "HAnimHumanoid", type='string', lock=True)
            cmds.addAttr(longName='hanimName', dataType='string')
            cmds.setAttr(mayaNodeName + '.hanimName', mayaNodeName.rsplit("|", 1)[-1], type='string')

            cmds.addAttr(longName='levelOfArticulation', shortName='LOA', attributeType='long', keyable=False, defaultValue=-1, minValue=-1, maxValue=4)
            cmds.setAttr(mayaNodeName + '.LOA', 0)
            
            cmds.addAttr(longName="skeletalConfiguration", dataType="string")
            cmds.setAttr(mayaNodeName + ".skeletalConfiguration", "BASIC", type="string")

            # This uses the 'sticker' script to update the Maya node's image in the Outliner. 
            # This just gives it a visual queue to the content author that this Maya 'transform'
            # node is not a typical transform node and will be exported as an HAnimNode.
            try:
                stk.put(mayaNodeName, "x3dHAnimHumanoid.png")
            except Exception as e:
                print(f"Exception Type: {type(e).__name__}")
                print(f"Exception Message: {e}")                            
                print("Oops... Node Sticker Didn't work.")
            
            nodeExists = True
            mainName = "hanim_humanoid_root"
            suffix   = 0
            compName = mainName
            while nodeExists == True:
                nodeExists = cmds.objExists(compName)
                if nodeExists == True:
                    compName = mainName + "_" + str(suffix)
                    suffix += 1
                    
            mayaJointName = cmds.createNode('joint', n=compName, p=mayaNodeName)
            
            #centerValue = [0, 30.530001,-0.707600] * 0.0254
            pivot = [0.0, 0.902462, -0.01797304]

            cmds.setAttr(mayaJointName + '.offsetParentMatrix', 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, pivot[0], pivot[1], pivot[2], 1.0, type='matrix')
            cmds.setAttr(mayaJointName + '.rotateOrder', self.rotOrderValue)
            
        elif loaValue == 1 or loaValue == 2 or loaValue == 3 or loaValue == 4:
            isMore = True

        if isMore == True:
            melPath = self.uiPaths.replace('\\', '/').replace('\\', '/')
            melCmd  = 'file -import -type "mayaBinary" -ignoreVersion -ra true '
            melCmd += '-mergeNamespacesOnClash false -namespace ' + haNodeName + ' '
            melCmd += '-options "v=0;" -pr -importFrameRate false -importTimeRange "keep" '
            melCmd += '"' + melPath + 'hanimLOA' + str(loaValue) + '_HumanoidFullSkeleton.mb";'
            print("Importing: " + melCmd)
            result = mel.eval(melCmd)
            
            tSelect = cmds.ls(haNodeName + "*:hanim_LOA" + str(loaValue))
            #humanoid = haNodeName + ":" + "hanim_LOA" + str(loaValue)
            
            print("The tSelect: " + tSelect[len(tSelect)-1])
            rootJoint = self.findRootJoint(tSelect[len(tSelect)-1])
            print("Root Joint: " + rootJoint)
            self.changeSkeletonRotOrder(rootJoint, self.rotOrderValue)
            
            stk.reveal()


    def captureTranslateGeneral(self, updateQTree=True):
        print("capTraGen: " + str(updateQTree))
        # The 'fromNode' is the RawKee 'rkAnimPack' node
        # The 'toNode' is the Maya 'joint' node
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'      )
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        humanoid  = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        humanBool = cmds.objExists(humanoid.text())
        
        if humanBool == True:
            x3dType = ""
            try:
                x3dType = cmds.getAttr(humanoid.text() + ".x3dGroupType")
            except:
                ntype = cmds.nodeType(humanoid.text())
                if ntype == "transform":
                    x3dType = "Transform"
                elif ntype == "joint":
                    x3dType = "HAnimJoint"# humName = testName
                
            if x3dType == "HAnimHumanoid" or x3dType == "Transform" or x3dType == "HAnimJoint":
                selPacks = aPackTree.selectedItems()
                
                if len(selPacks) > 0:
                    if selPacks[0].text(0) == "AudioClip" or selPacks[0].text(0) == "MovieTexture" or selPacks[0].text(0) == "TimeSensor":
                        fromNode = selPacks[0].text(1)
                        
                        if cmds.objExists(fromNode):
                            selSGNodes = cgTree.selectedItems()
                            
                            for sgNode in selSGNodes:
                                conFound = False
                                
                                nodes = cmds.listConnections(sgNode.text(0).split("] ")[1] + ".translate", d=True, et=True, type="expression")
                                if nodes != None:
                                    for node in nodes:

                                        rkAnPks = cmds.listConnections(node, s=True, et=True, sh=True, type="rkAnimPack")
                                        if rkAnPks != None:
                                            for pack in rkAnPks:
                                                if pack == fromNode:
                                                    conFound = True
                                    
                                if conFound == False:
                                    toNode = sgNode.text(0).split("] ")[1]
                                    melCmd  = "string $msg;"
                                    melCmd += "$msg=" + fromNode + ".message;"

                                    interpolator = "PositionInterpolator"
                                    attribute    = "translate"

                                    expName = cmds.createNode('expression')
                                    cmds.addAttr(expName, longName='receivedData', at='double3')
                                    cmds.addAttr(expName, longName='receivedDataX', shortName='rdx',  at='doubleLinear', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='receivedDataY', shortName='rdy',  at='doubleLinear', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='receivedDataZ', shortName='rdz',  at='doubleLinear', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='x3dInterpolatorType', shortName='x3dIT', dataType='string')
                                    cmds.setAttr(expName + '.x3dInterpolatorType', interpolator, type='string', lock=True)
                                    print("To Node:" + toNode)
                                    cmds.connectAttr(toNode + '.' + attribute, expName + '.receivedData')

                                    cmds.setAttr( expName + '.expression', melCmd, type='string')
                                    
                                    self.addWatcher(fromNode, toNode)
        if updateQTree == True:
            self.populateCharacterGraph()
        else:
            print("Translate: Didn't run populateCharacterGraph()")


    def captureRotateGeneral(self, updateQTree=True):
        print("capRotGen: " + str(updateQTree))
        # The 'fromNode' is the RawKee 'rkAnimPack' node
        # The 'toNode' is the Maya 'joint' node
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'      )
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        humanoid  = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        humanBool = cmds.objExists(humanoid.text())
        
        if humanBool == True:
            x3dType = ""
            try:
                x3dType = cmds.getAttr(humanoid.text() + ".x3dGroupType")
            except:
                ntype = cmds.nodeType(humanoid.text())
                if ntype == "transform":
                    x3dType = "Transform"
                elif ntype == "joint":
                    x3dType = "HAnimJoint"# humName = testName
                
            if x3dType == "HAnimHumanoid" or x3dType == "Transform" or x3dType == "HAnimJoint":
                selPacks = aPackTree.selectedItems()
                
                if len(selPacks) > 0:
                    if selPacks[0].text(0) == "AudioClip" or selPacks[0].text(0) == "MovieTexture" or selPacks[0].text(0) == "TimeSensor":
                        fromNode = selPacks[0].text(1)
                        
                        if cmds.objExists(fromNode):
                            selSGNodes = cgTree.selectedItems()
                            
                            for sgNode in selSGNodes:
                                conFound = False
                                
                                nodes = cmds.listConnections(sgNode.text(0).split("] ")[1] + ".rotate", d=True, et=True, type="expression")
                                if nodes != None:
                                    for node in nodes:

                                        rkAnPks = cmds.listConnections(node, s=True, et=True, sh=True, type="rkAnimPack")
                                        if rkAnPks != None:
                                            for pack in rkAnPks:
                                                if pack == fromNode:
                                                    conFound = True
                                    
                                if conFound == False:
                                    toNode = sgNode.text(0).split("] ")[1]
                                    melCmd  = "string $msg;"
                                    melCmd += "$msg=" + fromNode + ".message;"

                                    interpolator = "OrientationInterpolator"
                                    attribute    = "rotate"

                                    expName = cmds.createNode('expression')
                                    cmds.addAttr(expName, longName='receivedData', at='double3')
                                    cmds.addAttr(expName, longName='receivedDataX', shortName='rdx',  at='doubleAngle', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='receivedDataY', shortName='rdy',  at='doubleAngle', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='receivedDataZ', shortName='rdz',  at='doubleAngle', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='x3dInterpolatorType', shortName='x3dIT', dataType='string')
                                    cmds.setAttr(expName + '.x3dInterpolatorType', interpolator, type='string', lock=True)
                                    cmds.connectAttr(toNode + '.rotate', expName + '.receivedData')

                                    cmds.setAttr( expName + '.expression', melCmd, type='string')

                                    self.addWatcher(fromNode, toNode)

        if updateQTree == True:
            self.populateCharacterGraph()
        else:
            print("Rotate: Didn't run populateCharacterGraph()")


    def captureScaleGeneral(self, updateQTree=True):
        print("capScaGen: " + str(updateQTree))
        # The 'fromNode' is the RawKee 'rkAnimPack' node
        # The 'toNode' is the Maya 'joint' node
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'      )
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        humanoid  = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        humanBool = cmds.objExists(humanoid.text())
        
        if humanBool == True:
            x3dType = ""
            try:
                x3dType = cmds.getAttr(humanoid.text() + ".x3dGroupType")
            except:
                ntype = cmds.nodeType(humanoid.text())
                if ntype == "transform":
                    x3dType = "Transform"
                elif ntype == "joint":
                    x3dType = "HAnimJoint"# humName = testName
                
            if x3dType == "HAnimHumanoid" or x3dType == "Transform" or x3dType == "HAnimJoint":
                selPacks = aPackTree.selectedItems()
                
                if len(selPacks) > 0:
                    if selPacks[0].text(0) == "AudioClip" or selPacks[0].text(0) == "MovieTexture" or selPacks[0].text(0) == "TimeSensor":
                        fromNode = selPacks[0].text(1)
                        
                        if cmds.objExists(fromNode):
                            selSGNodes = cgTree.selectedItems()
                            
                            for sgNode in selSGNodes:
                                conFound = False
                                
                                nodes = cmds.listConnections(sgNode.text(0).split("] ")[1] + ".scale", d=True, et=True, type="expression")
                                if nodes != None:
                                    for node in nodes:

                                        rkAnPks = cmds.listConnections(node, s=True, et=True, sh=True, type="rkAnimPack")
                                        if rkAnPks != None:
                                            for pack in rkAnPks:
                                                if pack == fromNode:
                                                    conFound = True
                                    
                                if conFound == False:
                                    toNode = sgNode.text(0).split("] ")[1]
                                    melCmd  = "string $msg;"
                                    melCmd += "$msg=" + fromNode + ".message;"

                                    interpolator = "PositionInterpolator"
                                    attribute    = "scale"

                                    expName = cmds.createNode('expression')
                                    cmds.addAttr(expName, longName='receivedData', at='double3')
                                    cmds.addAttr(expName, longName='receivedDataX', shortName='rdx',  at='double', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='receivedDataY', shortName='rdy',  at='double', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='receivedDataZ', shortName='rdz',  at='double', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='x3dInterpolatorType', shortName='x3dIT', dataType='string')
                                    cmds.setAttr(expName + '.x3dInterpolatorType', interpolator, type='string', lock=True)
                                    cmds.connectAttr(toNode + '.scale', expName + '.receivedData')

                                    cmds.setAttr( expName + '.expression', melCmd, type='string')
                                    
                                    self.addWatcher(fromNode, toNode)
                                    
        if updateQTree == True:
            self.populateCharacterGraph()
        else:
            print("Scale: Didn't run populateCharacterGraph()")
        
        
    def releaseTranslateGeneral(self, updateQTree=True):
        print("reTraGen: " + str(updateQTree))
        # The 'fromNode' is the RawKee 'rkAnimPack' node
        # The 'toNode' is the Maya 'joint' node
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'      )
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        humanoid  = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        humanBool = cmds.objExists(humanoid.text())
        
        if humanBool == True:
            x3dType = ""
            try:
                x3dType = cmds.getAttr(humanoid.text() + ".x3dGroupType")
            except:
                ntype = cmds.nodeType(humanoid.text())
                if ntype == "transform":
                    x3dType = "Transform"
                elif ntype == "joint":
                    x3dType = "HAnimJoint"# humName = testName
                
            if x3dType == "HAnimHumanoid" or x3dType == "Transform" or x3dType == "HAnimJoint":
                selPacks = aPackTree.selectedItems()
                
                if len(selPacks) > 0:
                    if selPacks[0].text(0) == "AudioClip" or selPacks[0].text(0) == "MovieTexture" or selPacks[0].text(0) == "TimeSensor":
                        fromNode = selPacks[0].text(1)
                        
                        if cmds.objExists(fromNode):
                            
                            selSGNodes = cgTree.selectedItems()
                            
                            for sgNode in selSGNodes:
                                expName = ""

                                expNodes = cmds.listConnections(sgNode.text(0).split("] ")[1] + ".translate", d=True, et=True, type="expression")
                                if expNodes != None:
                                    for expNode in expNodes:
                                        rkAnPks = cmds.listConnections(expNode, s=True, et=True, sh=True, type="rkAnimPack")
                                        if rkAnPks != None:
                                            for pack in rkAnPks:
                                                if pack == fromNode:
                                                    expName = expNode

                                if expName != "":
                                    cmds.delete(expName)
        if updateQTree == True:
            self.populateCharacterGraph()


    def releaseRotateGeneral(self, updateQTree=True):
        print("reRotGen: " + str(updateQTree))
        # The 'fromNode' is the RawKee 'rkAnimPack' node
        # The 'toNode' is the Maya 'joint' node
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'      )
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        humanoid  = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        humanBool = cmds.objExists(humanoid.text())
        
        if humanBool == True:
            x3dType = ""
            try:
                x3dType = cmds.getAttr(humanoid.text() + ".x3dGroupType")
            except:
                ntype = cmds.nodeType(humanoid.text())
                if ntype == "transform":
                    x3dType = "Transform"
                elif ntype == "joint":
                    x3dType = "HAnimJoint"# humName = testName
                
            if x3dType == "HAnimHumanoid" or x3dType == "Transform" or x3dType == "HAnimJoint":
                selPacks = aPackTree.selectedItems()
                
                if len(selPacks) > 0:
                    if selPacks[0].text(0) == "AudioClip" or selPacks[0].text(0) == "MovieTexture" or selPacks[0].text(0) == "TimeSensor":
                        fromNode = selPacks[0].text(1)
                        
                        if cmds.objExists(fromNode):
                            
                            selSGNodes = cgTree.selectedItems()
                            
                            for sgNode in selSGNodes:
                                expName = ""

                                expNodes = cmds.listConnections(sgNode.text(0).split("] ")[1] + ".rotate", d=True, et=True, type="expression")
                                if expNodes != None:
                                    for expNode in expNodes:
                                        rkAnPks = cmds.listConnections(expNode, s=True, et=True, sh=True, type="rkAnimPack")
                                        if rkAnPks != None:
                                            for pack in rkAnPks:
                                                if pack == fromNode:
                                                    expName = expNode

                                if expName != "":
                                    cmds.delete(expName)
        if updateQTree == True:
            self.populateCharacterGraph()


    def releaseScaleGeneral(self, updateQTree=True):
        print("reScaGen: " + str(updateQTree))
        # The 'fromNode' is the RawKee 'rkAnimPack' node
        # The 'toNode' is the Maya 'joint' node
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'      )
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        humanoid  = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        humanBool = cmds.objExists(humanoid.text())
        
        if humanBool == True:
            x3dType = ""
            try:
                x3dType = cmds.getAttr(humanoid.text() + ".x3dGroupType")
            except:
                ntype = cmds.nodeType(humanoid.text())
                if ntype == "transform":
                    x3dType = "Transform"
                elif ntype == "joint":
                    x3dType = "HAnimJoint"# humName = testName
                
            if x3dType == "HAnimHumanoid" or x3dType == "Transform" or x3dType == "HAnimJoint":
                selPacks = aPackTree.selectedItems()
                
                if len(selPacks) > 0:
                    if selPacks[0].text(0) == "AudioClip" or selPacks[0].text(0) == "MovieTexture" or selPacks[0].text(0) == "TimeSensor":
                        fromNode = selPacks[0].text(1)
                        
                        if cmds.objExists(fromNode):
                            
                            selSGNodes = cgTree.selectedItems()
                            
                            for sgNode in selSGNodes:
                                expName = ""

                                expNodes = cmds.listConnections(sgNode.text(0).split("] ")[1] + ".scale", d=True, et=True, type="expression")
                                if expNodes != None:
                                    for expNode in expNodes:
                                        rkAnPks = cmds.listConnections(expNode, s=True, et=True, sh=True, type="rkAnimPack")
                                        if rkAnPks != None:
                                            for pack in rkAnPks:
                                                if pack == fromNode:
                                                    expName = expNode

                                if expName != "":
                                    cmds.delete(expName)
        if updateQTree == True:
            self.populateCharacterGraph()
        
    def captureTRGeneral(self, updateQTree=True):
        print("TRGen: " + str(updateQTree))
        self.captureTranslateGeneral(False)
        self.captureRotateGeneral(updateQTree)
        
    def captureAllGeneral(self, updateQTree=True):
        print("AllGen: " + str(updateQTree))
        self.captureTRGeneral(False)
        self.captureScaleGeneral(updateQTree)
        
    def releaseTRGeneral(self, updateQTree=True):
        print("reTRGen: " + str(updateQTree))
        self.releaseTranslateGeneral(False)
        self.releaseRotateGeneral(updateQTree)
        
    def releaseAllGeneral(self, updateQTree=True):
        print("reAllGen: " + str(updateQTree))
        self.releaseTRGeneral(False)
        self.releaseScaleGeneral(updateQTree)


    def captureTranslateForHAnimMotion(self):
        # The 'fromNode' is the RawKee 'rkAnimPack' node
        # The 'toNode' is the Maya 'joint' node
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'      )
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        humanoid  = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        humanBool = cmds.objExists(humanoid.text())
        
        if humanBool == True:
            x3dType = ""
            try:
                x3dType = cmds.getAttr(humanoid.text() + ".x3dGroupType")
            except:
                ntype = cmds.nodeType(humanoid.text())
                if ntype == "transform":
                    x3dType = "Transform"
                elif ntype == "joint":
                    x3dType = "HAnimJoint"# humName = testName
                
            if x3dType == "HAnimHumanoid" or x3dType == "Transform" or x3dType == "HAnimJoint":
                selPacks = aPackTree.selectedItems()
                
                if len(selPacks) > 0:
                    if selPacks[0].text(0) == "HAnimMotion":
                        fromNode = selPacks[0].text(1)
                        
                        if cmds.objExists(fromNode):
                            selSGNodes = cgTree.selectedItems()
                            
                            for j in selSGNodes:
#                            skChildren = cmds.listRelatives(humanoid.text(), ad=True, type='joint')
#                            if skChildren != None:
#                                for j in skChildren:
    
                                if j.text(0).split("] ")[1] == humanoid.text():
                                    continue
                                    
                                conFound = False
                                
                                nodes = cmds.listConnections(j.text(0).split("] ")[1] + ".translate", d=True, et=True, type="expression")
                                if nodes != None:
                                    for node in nodes:

                                        rkAnPks = cmds.listConnections(node, s=True, et=True, sh=True, type="rkAnimPack")
                                        if rkAnPks != None:
                                            for pack in rkAnPks:
                                                if pack == fromNode:
                                                    conFound = True
                                    
                                if conFound == False:
                                    toNode = j.text(0).split("] ")[1]
                                    melCmd  = "string $msg;"

                                    interpolator = "HAnimMotion"
                                    attribute    = "translate"
                                    melCmd += "$msg=" + fromNode + ".message;"

                                    expName = cmds.createNode('expression')
                                    cmds.addAttr(expName, longName='receivedData', at='double3')
                                    cmds.addAttr(expName, longName='receivedDataX', shortName='rdx',  at='doubleLinear', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='receivedDataY', shortName='rdy',  at='doubleLinear', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='receivedDataZ', shortName='rdz',  at='doubleLinear', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='x3dInterpolatorType', shortName='x3dIT', dataType='string')
                                    cmds.setAttr(expName + '.x3dInterpolatorType', interpolator, type='string', lock=True)
                                    cmds.connectAttr(toNode + '.' + attribute, expName + '.receivedData')

                                    cmds.setAttr( expName + '.expression', melCmd, type='string')
                                    
                                    self.addWatcher(fromNode, toNode)

        self.populateCharacterGraph()


    def captureRotateForHAnimMotion(self):
        # The 'fromNode' is the RawKee 'rkAnimPack' node
        # The 'toNode' is the Maya 'joint' node
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'      )
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        humanoid  = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        humanBool = cmds.objExists(humanoid.text())
        
        if humanBool == True:
            x3dType = ""
            try:
                x3dType = cmds.getAttr(humanoid.text() + ".x3dGroupType")
            except:
                ntype = cmds.nodeType(humanoid.text())
                if ntype == "transform":
                    x3dType = "Transform"
                elif ntype == "joint":
                    x3dType = "HAnimJoint"# humName = testName
                
            if x3dType == "HAnimHumanoid" or x3dType == "Transform" or x3dType == "HAnimJoint":
                selPacks = aPackTree.selectedItems()
                
                if len(selPacks) > 0:
                    if selPacks[0].text(0) == "HAnimMotion":
                        fromNode = selPacks[0].text(1)
                        
                        if cmds.objExists(fromNode):
                            selSGNodes = cgTree.selectedItems()
                            
                            for j in selSGNodes:
#                            skChildren = cmds.listRelatives(humanoid.text(), ad=True, type='joint')
#                            if skChildren != None:
#                                for j in skChildren:
                                if j.text(0).split("] ")[1] == humanoid.text():
                                    continue
                                    
                                conFound = False
                                
                                nodes = cmds.listConnections(j.text(0).split("] ")[1] + ".rotate", d=True, et=True, type="expression")
                                if nodes != None:
                                    for node in nodes:

                                        rkAnPks = cmds.listConnections(node, s=True, et=True, sh=True, type="rkAnimPack")
                                        if rkAnPks != None:
                                            for pack in rkAnPks:
                                                if pack == fromNode:
                                                    conFound = True
                                    
                                if conFound == False:
                                    toNode = j.text(0).split("] ")[1]
                                    melCmd  = "string $msg;"

                                    interpolator = "HAnimMotion"
                                    attribute    = "rotate"
                                    melCmd += "$msg=" + fromNode + ".message;"

                                    expName = cmds.createNode('expression')
                                    cmds.addAttr(expName, longName='receivedData', at='double3')
                                    cmds.addAttr(expName, longName='receivedDataX', shortName='rdx',  at='doubleAngle', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='receivedDataY', shortName='rdy',  at='doubleAngle', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='receivedDataZ', shortName='rdz',  at='doubleAngle', k=True, p='receivedData')
                                    cmds.addAttr(expName, longName='x3dInterpolatorType', shortName='x3dIT', dataType='string')
                                    cmds.setAttr(expName + '.x3dInterpolatorType', interpolator, type='string', lock=True)
                                    cmds.connectAttr(toNode + '.rotate', expName + '.receivedData')

                                    cmds.setAttr( expName + '.expression', melCmd, type='string')

                                    self.addWatcher(fromNode, toNode)

        self.populateCharacterGraph()


    def findRootJoint(self, node):
        nodeType = cmds.nodeType(node)
        if nodeType == "joint":
            return node
        else:
            jChildren = cmds.listRelatives(node, children=True)
            if jChildren != None:
                for jChild in jChildren:
                    name = self.findRootJoint(jChild)
                    if name != "":
                        return name
        
        return ""
        
    def changeSkeletonRotOrder(self, jointName, rotOrder):
        cmds.setAttr(jointName + ".rotateOrder", rotOrder)
        children = cmds.listRelatives(jointName, children=True, f=True)
        if children:
            for child in children:
                slist = om.MSelectionList()
                slist.add(child)
                dagNode = om.MFnDagNode(slist.getDependNode(0))
                if dagNode.typeName == "joint":
                    self.changeSkeletonRotOrder(child, rotOrder)


    def captureAllTrsRotsForHAnimMotion(self):
        # The 'fromNode' is the RawKee 'rkAnimPack' node
        # The 'toNode' is the Maya 'joint' node
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'      )
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        humanoid  = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        humanBool = cmds.objExists(humanoid.text())
        
        if humanBool == True:
            x3dType = ""
            try:
                x3dType = cmds.getAttr(humanoid.text() + ".x3dGroupType")
            except:
                ntype = cmds.nodeType(humanoid.text())
                if ntype == "transform":
                    x3dType = "Transform"
                elif ntype == "joint":
                    x3dType = "HAnimJoint"# humName = testName
                
            if x3dType == "HAnimHumanoid" or x3dType == "Transform" or x3dType == "HAnimJoint":
                selPacks = aPackTree.selectedItems()
                
                if len(selPacks) > 0:
                    if selPacks[0].text(0) == "HAnimMotion":
                        fromNode = selPacks[0].text(1)
                        
                        if cmds.objExists(fromNode):
                            skChildren = cmds.listRelatives(humanoid.text(), ad=True, type='joint')
                            if skChildren != None:

                                ### Add Translate for Root Joint Node
                                for l in skChildren:
                                    conFound = False
                                    
                                    nodes = cmds.listConnections(l + ".translate", d=True, et=True, type="expression")
                                    if nodes != None:
                                        for node in nodes:
                                            
                                            rkAnPks = cmds.listConnections(node, s=True, et=True, sh=True, type="rkAnimPack")
                                            if rkAnPks != None:
                                                for pack in rkAnPks:
                                                    if pack == fromNode:
                                                        conFound = True
                                        
                                    if conFound == False:
                                        toNode = l
                                        melCmd  = "string $msg;"

                                        interpolator = "HAnimMotion"
                                        attribute    = "translate"
                                        melCmd += "$msg=" + fromNode + ".message;"

                                        expName = cmds.createNode('expression')
                                        cmds.addAttr(expName, longName='receivedData', at='double3')
                                        cmds.addAttr(expName, longName='receivedDataX', shortName='rdx',  at='double', k=True, p='receivedData')
                                        cmds.addAttr(expName, longName='receivedDataY', shortName='rdy',  at='double', k=True, p='receivedData')
                                        cmds.addAttr(expName, longName='receivedDataZ', shortName='rdz',  at='double', k=True, p='receivedData')
                                        cmds.addAttr(expName, longName='x3dInterpolatorType', shortName='x3dIT', dataType='string')
                                        cmds.setAttr(expName + '.x3dInterpolatorType', interpolator, type='string', lock=True)
                                        cmds.connectAttr(toNode + '.translate', expName + '.receivedData')

                                        cmds.setAttr( expName + '.expression', melCmd, type='string')
                                        
                                        self.addWatcher(fromNode, toNode)

                                ### Add Rotate for all Joint Nodes                               
                                for k in skChildren:
                                    conFound = False
                                    
                                    nodes = cmds.listConnections(k + ".rotate", d=True, et=True, type="expression")
                                    if nodes != None:
                                        for node in nodes:

                                            rkAnPks = cmds.listConnections(node, s=True, et=True, sh=True, type="rkAnimPack")
                                            if rkAnPks != None:
                                                for pack in rkAnPks:
                                                    if pack == fromNode:
                                                        conFound = True
                                        
                                    if conFound == False:
                                        toNode = k
                                        melCmd  = "string $msg;"

                                        interpolator = "HAnimMotion"
                                        attribute    = "rotate"
                                        melCmd += "$msg=" + fromNode + ".message;"

                                        expName = cmds.createNode('expression')
                                        cmds.addAttr(expName, longName='receivedData', at='double3')
                                        cmds.addAttr(expName, longName='receivedDataX', shortName='rdx',  at='doubleAngle', k=True, p='receivedData')
                                        cmds.addAttr(expName, longName='receivedDataY', shortName='rdy',  at='doubleAngle', k=True, p='receivedData')
                                        cmds.addAttr(expName, longName='receivedDataZ', shortName='rdz',  at='doubleAngle', k=True, p='receivedData')
                                        cmds.addAttr(expName, longName='x3dInterpolatorType', shortName='x3dIT', dataType='string')
                                        cmds.setAttr(expName + '.x3dInterpolatorType', interpolator, type='string', lock=True)
                                        cmds.connectAttr(toNode + '.rotate', expName + '.receivedData')

                                        cmds.setAttr( expName + '.expression', melCmd, type='string')

                                        self.addWatcher(fromNode, toNode)

        self.populateCharacterGraph()
        
        
    def captureTrsAndAllRotsForHAnimMotion(self):
        # The 'fromNode' is the RawKee 'rkAnimPack' node
        # The 'toNode' is the Maya 'joint' node
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'      )
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        humanoid  = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        humanBool = cmds.objExists(humanoid.text())
        
        if humanBool == True:
            x3dType = ""
            try:
                x3dType = cmds.getAttr(humanoid.text() + ".x3dGroupType")
            except:
                ntype = cmds.nodeType(humanoid.text())
                if ntype == "transform":
                    x3dType = "Transform"
                elif ntype == "joint":
                    x3dType = "HAnimJoint"# humName = testName
                
            if x3dType == "HAnimHumanoid" or x3dType == "Transform" or x3dType == "HAnimJoint":
                selPacks = aPackTree.selectedItems()
                
                if len(selPacks) > 0:
                    if selPacks[0].text(0) == "HAnimMotion":
                        fromNode = selPacks[0].text(1)
                        
                        if cmds.objExists(fromNode):
                            skChildren = cmds.listRelatives(humanoid.text(), ad=True, type='joint')
                            if skChildren != None:

                                ### Add Translate for Root Joint Node
                                joint = self.findRootJoint(humanoid.text())
                                if joint != "":
                                    conFound = False
                                    
                                    nodes = cmds.listConnections(joint + ".translate", d=True, et=True, type="expression")
                                    if nodes != None:
                                        for node in nodes:
                                            rkAnPks = cmds.listConnections(node, s=True, et=True, sh=True, type="rkAnimPack")
                                            if rkAnPks != None:
                                                for pack in rkAnPks:
                                                    if pack == fromNode:
                                                        conFound = True
                                        
                                    if conFound == False:
                                        toNode = joint
                                        melCmd  = "string $msg;"

                                        interpolator = "HAnimMotion"
                                        attribute    = "translate"
                                        melCmd += "$msg=" + fromNode + ".message;"

                                        expName = cmds.createNode('expression')
                                        cmds.addAttr(expName, longName='receivedData', at='double3')
                                        cmds.addAttr(expName, longName='receivedDataX', shortName='rdx',  at='double', k=True, p='receivedData')
                                        cmds.addAttr(expName, longName='receivedDataY', shortName='rdy',  at='double', k=True, p='receivedData')
                                        cmds.addAttr(expName, longName='receivedDataZ', shortName='rdz',  at='double', k=True, p='receivedData')
                                        cmds.addAttr(expName, longName='x3dInterpolatorType', shortName='x3dIT', dataType='string')
                                        cmds.setAttr(expName + '.x3dInterpolatorType', interpolator, type='string', lock=True)
                                        cmds.connectAttr(toNode + '.translate', expName + '.receivedData')

                                        cmds.setAttr( expName + '.expression', melCmd, type='string')
                                        
                                        self.addWatcher(fromNode, toNode)

                                ### Add Rotate for all Joint Nodes                               
                                for k in skChildren:
                                    conFound = False
                                    
                                    nodes = cmds.listConnections(k + ".rotate", d=True, et=True, type="expression")
                                    if nodes != None:
                                        for node in nodes:

                                            rkAnPks = cmds.listConnections(node, s=True, et=True, sh=True, type="rkAnimPack")
                                            if rkAnPks != None:
                                                for pack in rkAnPks:
                                                    if pack == fromNode:
                                                        conFound = True
                                        
                                    if conFound == False:
                                        toNode = k
                                        melCmd  = "string $msg;"

                                        interpolator = "HAnimMotion"
                                        attribute    = "rotate"
                                        melCmd += "$msg=" + fromNode + ".message;"

                                        expName = cmds.createNode('expression')
                                        cmds.addAttr(expName, longName='receivedData', at='double3')
                                        cmds.addAttr(expName, longName='receivedDataX', shortName='rdx',  at='doubleAngle', k=True, p='receivedData')
                                        cmds.addAttr(expName, longName='receivedDataY', shortName='rdy',  at='doubleAngle', k=True, p='receivedData')
                                        cmds.addAttr(expName, longName='receivedDataZ', shortName='rdz',  at='doubleAngle', k=True, p='receivedData')
                                        cmds.addAttr(expName, longName='x3dInterpolatorType', shortName='x3dIT', dataType='string')
                                        cmds.setAttr(expName + '.x3dInterpolatorType', interpolator, type='string', lock=True)
                                        cmds.connectAttr(toNode + '.rotate', expName + '.receivedData')

                                        cmds.setAttr( expName + '.expression', melCmd, type='string')

                                        self.addWatcher(fromNode, toNode)

        self.populateCharacterGraph()


    def releaseTranslateForHAnimMotion(self):
        # The 'fromNode' is the RawKee 'rkAnimPack' node
        # The 'toNode' is the Maya 'joint' node
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'      )
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        humanoid  = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        humanBool = cmds.objExists(humanoid.text())
        
        if humanBool == True:
            x3dType = ""
            try:
                x3dType = cmds.getAttr(humanoid.text() + ".x3dGroupType")
            except:
                ntype = cmds.nodeType(humanoid.text())
                if ntype == "transform":
                    x3dType = "Transform"
                elif ntype == "joint":
                    x3dType = "HAnimJoint"# humName = testName
                
            if x3dType == "HAnimHumanoid" or x3dType == "Transform" or x3dType == "HAnimJoint":
                selPacks = aPackTree.selectedItems()
                
                if len(selPacks) > 0:
                    if selPacks[0].text(0) == "HAnimMotion":
                        fromNode = selPacks[0].text(1)
                        
                        if cmds.objExists(fromNode):
                            selSGNodes = cgTree.selectedItems()
                            
                            for j in selSGNodes:

                                if j.text(0).split("] ")[1] == humanoid.text():
                                    continue
                                    
                            #skChildren = cmds.listRelatives(humanoid.text(), ad=True, type='joint')
                            #if skChildren != None:

                            #    for j in skChildren:
                                expName = ""

                                expNodes = cmds.listConnections(j.text(0).split("] ")[1] + ".translate", d=True, et=True, type="expression")
                                if expNodes != None:

                                    for expNode in expNodes:
                                        
                                        rkAnPks = cmds.listConnections(expNode, s=True, et=True, sh=True, type="rkAnimPack")
                                        if rkAnPks != None:

                                            for pack in rkAnPks:

                                                if pack == fromNode:
                                                    expName = expNode

                                if expName != "":
                                    cmds.delete(expName)
                                    
        self.populateCharacterGraph()


    def releaseRotateForHAnimMotion(self):
        # The 'fromNode' is the RawKee 'rkAnimPack' node
        # The 'toNode' is the Maya 'joint' node
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'      )
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        humanoid  = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        humanBool = cmds.objExists(humanoid.text())
        
        if humanBool == True:
            x3dType = ""
            try:
                x3dType = cmds.getAttr(humanoid.text() + ".x3dGroupType")
            except:
                ntype = cmds.nodeType(humanoid.text())
                if ntype == "transform":
                    x3dType = "Transform"
                elif ntype == "joint":
                    x3dType = "HAnimJoint"# humName = testName
                
            if x3dType == "HAnimHumanoid" or x3dType == "Transform" or x3dType == "HAnimJoint":
                selPacks = aPackTree.selectedItems()
                
                if len(selPacks) > 0:
                    if selPacks[0].text(0) == "HAnimMotion":
                        fromNode = selPacks[0].text(1)
                        
                        if cmds.objExists(fromNode):
                            selSGNodes = cgTree.selectedItems()
                            
                            for j in selSGNodes:

                                if j.text(0).split("] ")[1] == humanoid.text():
                                    continue
                                    
                            #skChildren = cmds.listRelatives(humanoid.text(), ad=True, type='joint')
                            #if skChildren != None:

                            #    for j in skChildren:
                                expName = ""

                                expNodes = cmds.listConnections(j.text(0).split("] ")[1] + ".rotate", d=True, et=True, type="expression")
                                if expNodes != None:

                                    for expNode in expNodes:
                                        
                                        rkAnPks = cmds.listConnections(expNode, s=True, et=True, sh=True, type="rkAnimPack")
                                        if rkAnPks != None:

                                            for pack in rkAnPks:

                                                if pack == fromNode:
                                                    expName = expNode

                                if expName != "":
                                    cmds.delete(expName)
                                    
        self.populateCharacterGraph()
        
                                        
    def releaseTrsAndAllRotsForHAnimMotion(self):
        # The 'fromNode' is the RawKee 'rkAnimPack' node
        # The 'toNode' is the Maya 'joint' node
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes'      )
        cgTree    = self.findChild(QtWidgets.QTreeWidget, 'characterTree')
        humanoid  = self.findChild(QtWidgets.QLineEdit, 'humanoidSelected')
        humanBool = cmds.objExists(humanoid.text())
        
        if humanBool == True:
            x3dType = ""
            try:
                x3dType = cmds.getAttr(humanoid.text() + ".x3dGroupType")
            except:
                ntype = cmds.nodeType(humanoid.text())
                if ntype == "transform":
                    x3dType = "Transform"
                elif ntype == "joint":
                    x3dType = "HAnimJoint"# humName = testName
                
            if x3dType == "HAnimHumanoid" or x3dType == "Transform" or x3dType == "HAnimJoint":
                selPacks = aPackTree.selectedItems()
                
                if len(selPacks) > 0:
                    if selPacks[0].text(0) == "HAnimMotion":
                        fromNode = selPacks[0].text(1)
                        
                        if cmds.objExists(fromNode):
                            skChildren = cmds.listRelatives(humanoid.text(), ad=True, type='joint')
                            if skChildren != None:
                                
                                ### Add Translate for Root Joint Node
                                for j in skChildren:
                                    expName = ""

                                    expNodes = cmds.listConnections(j + ".translate", d=True, et=True, type="expression")
                                    if expNodes != None:

                                        for expNode in expNodes:
                                            
                                            rkAnPks = cmds.listConnections(expNode, s=True, et=True, sh=True, type="rkAnimPack")
                                            if rkAnPks != None:

                                                for pack in rkAnPks:

                                                    if pack == fromNode:
                                                        expName = expNode

                                    if expName != "":
                                        cmds.delete(expName)
                                        
                                
                                for k in skChildren:
                                    expName = ""

                                    expNodes = cmds.listConnections(k + ".rotate", d=True, et=True, type="expression")
                                    if expNodes != None:

                                        for expNode in expNodes:
                                            
                                            rkAnPks = cmds.listConnections(expNode, s=True, et=True, sh=True, type="rkAnimPack")
                                            if rkAnPks != None:

                                                for pack in rkAnPks:

                                                    if pack == fromNode:
                                                        expName = expNode

                                    if expName != "":
                                        cmds.delete(expName)
                                    
        self.populateCharacterGraph()


    def listAnimationType(self, animatedNode):
        animText = " NONE"
        aPackTree = self.findChild(QtWidgets.QTreeWidget, 'x3dNodes')
        selPacks = aPackTree.selectedItems()
        
        timingName = ""
        
        if len(selPacks) > 0:
            timingName = selPacks[0].text(1)
        else:
            return "  NA "
            
        #nTypeIdx = cmds.getAttr(timingName + ".mimickedType")
        
        relExpNodes = []
        expNodes = cmds.listConnections(animatedNode, d=True, et=True, type="expression")
        if expNodes != None:
            for expNode in expNodes:
                rkAnPks = cmds.listConnections(expNode, s=True, et=True, sh=True, type="rkAnimPack")
                if rkAnPks != None:
                    for pack in rkAnPks:
                        if pack == timingName:
                            relExpNodes.append(expNode)
        
        tStr = ["-", "/", "-", "/", "-"]
        for expNode in relExpNodes:
            interp = cmds.getAttr(expNode + ".x3dInterpolatorType")
            if interp == "HAnimMotion":
                connections = cmds.listConnections(expNode, p=True, s=True, et=True, sh=True)
                
                for i in range(len(connections)):
                    cons = connections[i].split('.')
                    if cons[1] != "message":
                        if cons[1] == "translate":
                            tStr[0] = "T"
                        elif cons[1] == "rotate":
                            tStr[2] = "R"
#                return "HAnMo"
            elif interp == "PositionInterpolator":
                connections = cmds.listConnections(expNode, p=True, s=True, et=True, sh=True)
                
                for i in range(len(connections)):
                    cons = connections[i].split('.')
                    if cons[1] != "message":
                        if cons[1] == "translate":
                            tStr[0] = "T"
                        elif cons[1] == "scale":
                            tStr[4] = "S"
                    
            elif interp == "OrientationInterpolator":
                tStr[2] = "R"
        
        if len(relExpNodes) > 0:
            animText = tStr[0] + tStr[1] + tStr[2] + tStr[3] + tStr[4]
        
        return animText
        
    def addWatcher(self, fromNode, toNode):
        selList = om.MSelectionList()
        selList.add(fromNode)
        selList.add(toNode)
        fromObj = selList.getDependNode(0)
        toObj   = selList.getDependNode(1)

        fromID = om.MNodeMessage.addNodeAboutToDeleteCallback(fromObj, self.deleteRouteExpression)
        #fDelID = om.MNodeMessage.addNodeDestroyedCallback(    fromObj, self.nodeDeletedUpdateGUI, clientData="stuff" )
        self.CBIDs.append(fromID)
        #self.CBIDs.append(fDelID)
        #cmds.addAttr(fromNode, longName='rkMessageId', at='double', defaultValue=fromID)

        toID   = om.MNodeMessage.addNodeAboutToDeleteCallback(  toObj, self.deleteRouteExpression)
        #tDelID = om.MNodeMessage.addNodeDestroyedCallback(      toObj, self.nodeDeletedUpdateGUI, clientData="stuff" )
        self.CBIDs.append(toID)
        #self.CBIDs.append(tDelID)
        #cmds.addAttr(toNode, longName='rkMessageId', at='double', defaultValue=toID)
                
    def deleteRouteExpression(self, nodeObj, dgMod, clientData):
        mIter = om.MItDependencyGraph(nodeObj, rkfn.kExpression, om.MItDependencyGraph.kDownstream, om.MItDependencyGraph.kBreadthFirst, om.MItDependencyGraph.kNodeLevel)
        while not mIter.isDone():
            dgMod.deleteNode(mIter.currentNode())
            
            mIter.next()

        dgMod.doIt()
    
    def nodeDeletedUpdateGUI(self, node, clientData):
        try:
            self.populateAnimationPackages()
        except:
            pass
            
        #myID = cmds.getAttr(nodeObj.name() + ".rkMessageId")
        #om.MMessage.removeCallback(myID)


    def resetToBindPose(self, rootJoint):
        if cmds.objExists(rootJoint):
            cmds.select(rootJoint, hi=True, replace=True)
            cmds.dagPose(load=True, bindPose=True)


    def setBindPose(self, rootJoint):
        if cmds.objExists(rootJoint):
            cmds.select(rootJoint, hi=True, replace=True)
            cmds.dagPose(save=True, bindPose=True)
