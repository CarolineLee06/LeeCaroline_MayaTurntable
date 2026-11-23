import maya.cmds as cmds
import maya.OpenMayaUI as omui

from PySide2 import QtWidgets, QtCore
from shiboken2 import wrapInstance


def get_main_maya_window():
    pointer = omui.MQtUyil.mainWindow()
    if not pointer:
        return None
    return wrapInstance(int(pointer), QtWidgets.QWidget)


def _safe_name(value):
    safe_chars = "abcdefghijklmnopqrstuvwxyz"
    safe_chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-"
    result = ""
    for character in value.strip():
        if character in safe_chars:
            result += character
        else:
            result += "_"
    return result.strip("._") or "Turntable"


def _unique_name(base):
    if not cmds.objExists(base):
        return cmds.createNode("transform", name=base)
    return cmds.createNode("transform", name=base + "#")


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
        self.selected_models = []
        self.model_center = None
        self.model_size = None
        self.model_bounds = None

        self.rotation_group = None
        self.camera_transform = None
        self.camera_shape = None
        self.generated_root = None
        self.generated_nodes = []
        self.stage_group = None
        self.floor_transform = None
        self.platform_transform = None
        self.last_output = None

    def _resolve_transform(self, node):
        if not cmds.objExists(node):
            return None
        node_type = cmds.nodeType(node)
        if node_type == "mesh":
            parents = cmds.listRelatives(
                node, parent=True, fullPath=True
            ) or []
            return parents[0] if parents else None
        if node_type == "transform":
            shapes = cmds.listRelatives(
                node, shapes=True, noIntermediate=True, fullPath=True
            ) or []
            if any(cmds.nodeType(shape) == "mesh" for shape in shapes):
                return node
        return None

    def get_selected_model(self):
        selection = cmds.ls(selection=True, long=True, objectsOnly=True) or []
        transforms = []
        for node in selection:
            transform = self._resolve_transform(node)
            if transform and transform not in transforms:
                transforms.append(transform)
        filtered = []
        for node in transforms:
            has_selected_parent = any(
                node.startswith(parent + "|")
                for parent in transforms
                if parent != node
            )
            if not has_selected_parent:
                filtered.append(node)
        if not filtered:
            cmds.warning("Please select one or more polygon mesh objects.")
            return None
        self.selected_models = filtered
        self.selected_model = filtered[0]
        return self.selected_model

    def get_model_dimensions(self):
        if not self.get_selected_model():
            return None
        boxes = [
            cmds.exactWorldBoundingBox(node)
            for node in self.selected_models
        ]
        bounds = [
            min(box[0] for box in boxes),
            min(box[1] for box in boxes),
            min(box[2] for box in boxes),
            max(box[3] for box in boxes),
            max(box[4] for box in boxes),
            max(box[5] for box in boxes),
        ]
        self.model_center = (
            (bounds[0] + bounds[3]) / 2.0,
            (bounds[1] + bounds[4]) / 2.0,
            (bounds[2] + bounds[5]) / 2.0,
        )
        self.model_bounds = tuple(bounds)
        self.model_size = (
            bounds[3] - bounds[0],
            bounds[4] - bounds[1],
            bounds[5] - bounds[2],
        )
        return self.model_center, self.model_size

    def validate_settings(self):
        if self.frame_end <= self.frame_start:
            cmds.warning("End frame value must be greater than start frame.")
            return False
        if self.video_length <= 0:
            cmds.warning("Video length must be greater than 0.")
            return False
        if self.rotation_speed <= 0:
            cmds.warning("Rotation speed must be greater than 0.")
            return False
        if self.rotation_axis not in ("X", "Y", "Z"):
            cmds.warning("Rotation axis must be X, Y, or Z.")
            return False
        if self.rotation_amount not in ("Full", "Half"):
            cmds.warning("Rotation amount must be Full or Half.")
            return False
        return True

    def calculate_rotation(self):
        degrees = 180.0 if self.rotation_amount == "Half" else 360.0
        degrees *= max(1, int(self.rotation_speed))
        return degrees * (1.0 if self.direction == "Clockwise" else -1.0)

    def _aim_at_point(self, transform, point):
        locator = cmds.spaceLocator(name="TT_Temporary_Aim#")[0]
        cmds.xform(locator, worldSpace=True, translation=point)
        constraint = cmds.aimConstraint(
            locator, transform, aimVector=(0, 0, -1),
            upVector=(0, 1, 0), worldUpType="scene",
        )[0]
        cmds.delete(constraint, locator)

    def create_turntable(self):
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

    def create_layout(self):
        main_layout = QtWidgets.QGroupBox("Selected model")

        model_box = QtWidgets.QGroupBox("Selected Model")
        model_layout = QtWidgets.QVBoxLayout(model_box)
        model_layout.addWidget(self.model_label)
        model_layout.addWidget(self.check_model_btn)

        frame_box = QtWidgets.QGroupBox("Frame Range and Length")
        frame_layout = QtWidgets.QFormLayout(frame_box)
        frame_layout.addRow("Start Frame:", self.start_spin)
        frame_layout.addRow("End Frame:", self.end_spin)
        frame_layout.addRow("Video Length:", self.length_spin)

        rotation_box = QtWidgets.QGroupBox("Rotation Settings")
        rotation_layout = QtWidgets.QFormLayout(rotation_box)
        rotation_layout.addRow("Rotation Speed:", self.speed_spin)
        rotation_layout.addRow("Rotation Axis:", self.axis_menu)
        rotation_layout.addRow("Rotation Amount:", self.amount_menu)
        rotation_layout.addRow("Direction:", self.direction_menu)
        rotation_layout.addRow(self.smooth_cb)

        output_box = QtWidgets.QGroupBox("Video Output")
        output_layout = QtWidgets.QGridLayout(output_box)
        output_layout.addWidget(self.video_name_field, 0, 0, 1, 2)
        output_layout.addWidget(self.save_video_cb, 1, 0, 1, 2)
        output_layout.addWidget(self.folder_field, 2, 0)
        output_layout.addWidget(self.folder_btn, 2, 1)

        main_layout.addWidget(model_box)
        main_layout.addWidget(frame_box)
        main_layout.addWidget(rotation_box)
        main_layout.addWidget(output_box)
        main_layout.addWidget(self.create_btn)
        main_layout.addWidget(self.save_btn)
        main_layout.addWidget(self.status_label)

    def create_connections(self):
        """Connect GUI buttons and fields to their functions."""
        self.check_model_btn.clicked.connect(self.update_model_info)
        self.create_btn.clicked.connect(self.create_turntable)
        self.save_btn.clicked.connect(self.save_video)
        self.save_video_cb.stateChanged.connect(self.toggle_save)
        self.folder_btn.clicked.connect(self.choose_folder)

        self.start_spin.valueChanged.connect(self.update_parameters)
        self.end_spin.valueChanged.connect(self.update_parameters)
        self.length_spin.valueChanged.connect(self.update_parameters)
        self.speed_spin.valueChanged.connect(self.update_parameters)
        self.axis_menu.currentTextChanged.connect(self.update_parameters)
        self.amount_menu.currentTextChanged.connect(self.update_parameters)
        self.direction_menu.currentTextChanged.connect(self.update_parameters)
        self.smooth_cb.stateChanged.connect(self.update_parameters)
        self.video_name_field.textChanged.connect(self.update_parameters)
        self.folder_field.textChanged.connect(self.update_parameters)

    def update_parameters(self):
        """Copy GUI values into the generator settings."""
        self.generator.frame_start = self.start_spin.value()
        self.generator.frame_end = self.end_spin.value()
        self.generator.video_length = self.length_spin.value()
        self.generator.rotation_speed = self.speed_spin.value()
        self.generator.rotation_axis = self.axis_menu.currentText()
        self.generator.rotation_amount = self.amount_menu.currentText()
        self.generator.direction = self.direction_menu.currentText()
        self.generator.smooth_spin = self.smooth_cb.isChecked()
        self.generator.video_name = self.video_name_field.text()
        self.generator.output_folder = self.folder_field.text()
        self.generator.save_video = self.save_video_cb.isChecked()

    def update_model_info(self):
        """Check selection and show the model's dimensions."""
        self.update_parameters()
        result = self.generator.get_model_dimensions()

        if not result:
            self.model_label.setText("No valid model selected.")
            return

        center, size = result
        self.model_label.setText(
            "Model: " + self.generator.selected_model +
            "\nSize: " + str(tuple(round(value, 2) for value in size)) +
            "\nCenter: " + str(tuple(round(value, 2) for value in center))
        )
        self.status_label.setText("Model selected and measured successfully.")

    def create_turntable(self):
        """Run the Week 01 selection and measurement test."""
        self.update_parameters()
        result = self.generator.create_turntable()

        if result:
            self.status_label.setText(
                "Week 01 test passed. Model is ready for Week 02 animation."
            )
        else:
            self.status_label.setText(
                "Check the Maya selection and settings, then try again."
            )

    def toggle_save(self):
        """Enable video output fields when save is checked."""
        enabled = self.save_video_cb.isChecked()
        self.folder_field.setEnabled(enabled)
        self.folder_btn.setEnabled(enabled)
        self.save_btn.setEnabled(enabled)

    def choose_folder(self):
        """Let the artist choose a future video output folder."""
        folder = QtWidgets.QFileDialog.getExistingDirectory(
            self, "Choose Turntable Output Folder"
        )
        if folder:
            self.folder_field.setText(folder)

    def save_video(self):
        """Week 03: call the video rendering and saving function."""
        # TODO: Connect this button after render output is implemented.
        self.status_label.setText(
            "Video saving will be implemented in Week 03.")

    def show_turntable_generator():
        """Open the GUI inside Maya and replace any previous instance."""
        global turntable_window

        if "turntable_window" in globals():
            turntable_window.close()
            turntable_window.deleteLater()

        turntable_window = TurntableGeneratorGUI()
        turntable_window.show()
        return turntable_window
