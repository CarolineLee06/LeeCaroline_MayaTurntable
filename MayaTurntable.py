import maya.cmds as cmds
import maya.OpenMayaUI as omui

from PySide2 import QtWidgets, QtCore
from shiboken2 import wrapInstance


def get_main_maya_window():
    pointer = omui.MQtUyil.mainWindow()
    return wrapInstance(int(pointer), QtWidgets.QWidget)


class TurntableGenerator:
    def __init__(self):

        self.frame_start = 1
        self.frame_end = 120
        self.video_lemgth = 5.0
        self.rotation_speed = 1
        self.rotation_amount = "Full"
        self.rotation_axis = "Y"
        self.direction = "Clockwise"
        self.smooth_spin = True

        self.video_name = "Turntable"
        self.save_video = False
        self.output_folder = ""

        self.selected_model = None
        self.model_center = None
        self.model_size = None

    def get_selected_model(self):
        selection = cmds.ls(selection=True, long=True)
        if not selection:
            cmds.warning("Please select a model first.")
            return None
        node = selection[0]
        if cmds.nodeType(node) == "mesh":
            parents = cmds.listRelatives(node, parents=True, fullPath=True)
            node = parents[0] if parents else None
        if not node or cmds.nodeType(node) != "transform":
            cmds.warning("Please select a model transform or mesh.")
            return None
        self.selected_model = node
        return self.selected_model

    def get_model_dimensions(self):
        model = self.get_selected_model()
        if not model:
            return None
        bounds = cmds.exactWorldBoundingBox(model)
        self.model_center = (
            (bounds[0] + bounds[3]) / 2.0,
            (bounds[1] + bounds[4]) / 2.0,
            (bounds[2] + bounds[5]) / 2.0
        )
        self.model_size = (
            (bounds[3] - bounds[0]),
            (bounds[4] - bounds[1]),
            (bounds[5] - bounds[2])
        )
        return self.model_center, self.model_size

    def validate_settings(self):
        # check settings before generating turn table
        if self.frame_end <= self.frame_start:
            cmds.warning("End frame value must be greater than start frame.")
            return False
        if self.video_length <= 0:
            cmds.warning("Video length must be greater than 0.")
            return False
        if self.rotation_speed <= 0:
            cmds.warning("Rotation speed must be greater than 0.")
            return False
        return True

    def calculate_rotation(self):
        if self.rotation_amount == "Half":
            return 180
        return 360

    def create_turntable(self):
        # Take settings and create Turntable
        if not self.validate_settings():
            return False
        result = self.get_model_dimensions()
        if not result:
            return False

        center, size = result
        print("turntable setup check")
        print("selected model:", self.selected_model)
        print("Model center:", center)
        print("Model dimensions:", size)
        print("Rotation amount:", self.calculate_rotation())
        print("week01 selection and measurement test passed. ")
        return True

# Week two TODO: Animation Function Layouts
    def create_rotation_group(self):
        # Create Pivot group around selected model
        pass

    def set_frame_range(self):
        # apply the selected start and end frames
        pass

    def animate_object(self):
        # key the selected models rotation group
        pass

    def smooth_out_spin(self):
        # set animation tangents
        pass

# Week Three: Camera, Video function and Lighting

    def create_camera(self):
        # create and position the camera
        pass

    def create_lighting(self):
        # create presentation lighting
        pass

    def set_render_settings(self):
        # prepare render settigns and sequence
        pass

    def save_turntable_video(self):
        # render and save turntable file out as MP4
        pass

# Week 04 scene organization and grouping
    def organize_scene(self):
        # organize generated features into named groups
        pass

    def generate_full_turntable(self):
        # Run and generate turntable
        pass


class TurntableGeneratorGUI(QtWidgets.QDialog):
    def __init__(self, parent=get_main_maya_window()):
        super(TurntableGeneratorGUI, self).__init__(parent)

        self.generator = TurntableGenerator()
        self.setWindowTitle("Maya Modeling Turntable")
        self.setMinimumWidth(360)
        self.setWindowFlags(
            self.windowFlags() ^ QtCore.Qt.WindowContextHelpButtonHint
        )

        self.create_widgets()
        self.create_layout()
        self.create_connections()
        self.toggle_save()
        self.update_model_info()

    def create_widgets(self):
        self.model_label = QtWidgets.Qlabel("No model selected")
        self.check_model_btn = QtWidgets.QPushButton("Check selected Model")
        self.start_spin = QtWidgets.QSpinBox()
        self.start_spin.setRange(1, 100000)
        self.start_spin.setValue(1)

        self.end_spin = QtWidgets.QSpinBox()
        self.end_spin.setRange(1, 100000)
        self.end_spin.setValue(1)

        self.length_spin = QtWidgets.QDoubleSpinBox()
        self.length_spin.setRange(0.1, 3600.0)
        self.length_spin.setValue(5.0)
        self.length_spin.setSuffix(" sec")

        self.speed_spin = QtWidgets.QSpinBox()
        self.speed_spin.setRange(1, 100)
        self.speed_spin.setValue(1)

        self.axis_menu = QtWidgets.QComboBox()
        self.axis_menu.addItems(["X", "Y", "Z"])

        self.amount_menu = QtWidgets.QComboBox()
        self.amount_menu.addItems(["Full", "Half"])

        self.direction_menu = QtWidgets.QComboBox()
        self.direction_menu.addItems(["Clockwise", "COunterclockwise"])

        self.smooth_cb = QtWidgets.QCheckBox(
            "Use constant speed (no ease-in/ease-out)"
        )
        self.smooth_cb.setChecked(True)

        self.video_name_field = QtWidgets.QLineEdit("Turntable")
        self.save_video_cb = QtWidgets.QCheckBox("Save turntable video")
        self.folder_field = QtWidgets.QLineEdit()
        self.folder_field.setPlaceholderText("Choose output folder")
        self.folder_btn = QtWidgets.QPushButton("Browse")

        self.create_btn = QtWidgets.QPushButton("Create turntable")
        self.save_btn = QtWidgets.QPushButton("Save video")
        self.save_btn.setEnabled(False)

        self.status_label = QtWidgets.QLabel("week One test")
        self.status_label.setWordWrap(True)

        
