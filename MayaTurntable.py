import maya.cmds as cmds
import maya.OpenMayaUI as omui
import math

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

    def _fps(self):
        unit = cmds.currentUnit(query=True, time=True)
        rates = {
            "game": 15.0, "film": 24.0, "pal": 25.0, "ntsc": 30.0,
            "show": 48.0, "palf": 50.0, "ntscf": 60.0,
        }
        if unit in rates:
            return rates[unit]
        if unit.endswith("fps"):
            number = unit[:-3]
            try:
                return float(number)
            except ValueError:
                return 24.0
        return 24.0

    def _frame_count_for_length(self):
        return max(1, int(round(self.video_length * self._fps())))

    def _ensure_measurements(self):
        if not self.selected_models:
            return self.get_model_dimensions()
        if not all(cmds.objExists(n) for n in self.selected_models):
            return self.get_model_dimensions()
        boxes = [
            cmds.exactWorldBoundingBox(node)
            for node in self.selected_models
        ]
        bounds = [
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            min(b[2] for b in boxes),
            max(b[3] for b in boxes),
            max(b[4] for b in boxes),
            max(b[5] for b in boxes),
        ]
        self.model_center = tuple(
            (bounds[i] + bounds[i + 3]) / 2.0
            for i in range(3)
        )
        self.model_bounds = tuple(bounds)
        self.model_size = tuple(bounds[i + 3] - bounds[i] for i in range(3))
        return self.model_center, self.model_size

    def create_rotation_group(self):
        measured = self.get_model_dimensions()
        if not measured or not self.model_bounds:
            return None
        center, _ = measured
        group = cmds.group(empty=True, name="TT_Animation_Pivot#")
        cmds.xForm(group, worldSpace=True, translation=center)
        for model in list(self.selected_models):
            if cmds.objExists(model):
                cmds.parent(model, group)
        self.create_display_platform(group)
        self.rotation_group = group
        self.generated_nodes.append(group)
        return group

    def create_display_platform(self, parent_group):
        if not self.model_bounds:
            return None

        min_x, min_y, min_z, max_x, max_y, max_z = self.model_bounds
        center_x = (min_x + max_x) / 2.0
        center_z = (min_z + max_z) / 2.0
        width = max(max_x - min_x, max_z - min_z, 1.0)
        radius = width * 0.72
        gap = max(width * 0.008, 0.025)
        tiers = [
            (radius * 0.84, max(radius * 0.025, 0.035)),
            (radius * 0.94, max(radius * 0.035, 0.045)),
            (radius, max(radius * 0.055, 0.06)),
        ]

        material = cmds.shadingNode(
            "lambert", asShader=True, name="TT_Platform_Material#"
        )
        shading_group = cmds.sets(
            renderable=True, noSurfaceShader=True,
            empty=True, name="TT_Platform_ShadingGroup#",
        )
        cmds.connectAttr(
            material + ".outColor", shading_group + ".surfaceShader",
            force=True,
        )
        cmds.setAttr(material + ".color", 0.055, 0.065, 0.08,
                     type="double3")

        platforms = []
        tier_top = min_y - gap
        for index, (tier_radius, tier_height) in enumerate(tiers):
            tier_center_y = tier_top - tier_height / 2.0
            platform, _ = cmds.polyCylinder(
                name="TT_Display_Platform_Tier{}#".format(index + 1),
                radius=tier_radius, height=tier_height,
                subdivisionsAxis=96, subdivisionsHeight=1,
                subdivisionsCaps=2, axis=(0, 1, 0),
            )
            cmds.xform(
                platform, worldSpace=True,
                translation=(center_x, tier_center_y, center_z),
            )
            cmds.sets(platform, edit=True, forceElement=shading_group)
            cmds.parent(platform, parent_group)
            platforms.append(platform)
            tier_top = tier_center_y - tier_height / 2.0 - gap

        self.platform_transform = platforms[0]
        self.generated_nodes.extend(platforms + [material, shading_group])
        return platforms[0]

    def set_frame_range(self):
        cmds.playbackOptions(
            minTime=self.frame_start, maxTime=self.frame_end,
            animationStartTime=self.frame_start,
            animationEndTime=self.frame_end,
        )
        cmds.currentTime(self.frame_start, edit=True)

    def animate_object(self):
        if not self.rotation_group or not cmds.objExists(self.rotation_group):
            cmds.warning("Create the rotation group before animating.")
            return False
        attribute = "Rotate" + self.rotation_axis
        start_value = cmds.getAttr(self.rotation_group + "." + attribute)
        end_value = start_value + self.calculate_rotation()
        cmds.cutKey(self.rotation_group, attribute=attribute, clear=True)
        cmds.setKeyframe(
            self.rotation_group, attribute=attribute,
            time=self.frame_start, value=start_value,
        )
        cmds.setKeyframe(
            self.rotation_group, attribute=attribute,
            time=self.frame_end, value=end_value,
        )
        self.set_frame_range()
        if self.smooth_spin:
            self.smooth_out_spin()
        else:
            cmds.keyTangent(
                self.rotation_group, attribute=attribute,
                edit=True, inTangentType="auto", outTangentType="auto",
            )
        return True

    def smooth_out_spin(self):
        if self.rotation_group and cmds.objExists(self.rotation_group):
            cmds.keyTangent(
                self.rotation_group, edit=True,
                inTangentType="linear", outTangentType="linear",
            )

    def create_camera(self):
        measured = self._ensure_measurements()
        if not measured:
            return None
        center, size = measured
        platform_radius = max(size[0], size[2], 1.0) * 0.72
        platform_depth = max(platform_radius * 0.055, 0.06) + 0.11
        horizontal_radius = max(
            platform_radius,
            ((size[0] / 2.0) ** 2 + (size[2] / 2.0) ** 2) ** 0.5,
        )
        vertical_radius = size[1] / 2.0 + platform_depth
        framing_radius = (
            horizontal_radius ** 2 + vertical_radius ** 2
        ) ** 0.5
        camera, shape = cmds.camera(name="TT_Presentation_Camera#")
        cmds.setAttr(shape + ".focalLength", 35.0)
        vertical_aperture = (
            cmds.getAttr(shape + ".verticalFilmAperture") * 25.4
        )
        horizontal_aperture = (
            cmds.getAttr(shape + ".horizontalFilmAperture") * 25.4
        )
        focal_length = cmds.getAttr(shape + ".focalLength")
        vertical_fov = 2.0 * math.atan(
            vertical_aperture / (2.0 * focal_length)
        )
        horizontal_fov = 2.0 * math.atan(
            horizontal_aperture / (2.0 * focal_length)
        )
        limiting_fov = min(vertical_fov, horizontal_fov)
        distance = framing_radius / max(
            math.sin(limiting_fov / 2.0), 0.01
        ) * 1.20
        direction_length = (2.0 + 0.42 ** 2) ** 0.5
        direction = (
            1.0 / direction_length,
            0.42 / direction_length,
            1.0 / direction_length,
        )
        position = (
            center[0] + direction[0] * distance,
            center[1] + direction[1] * distance,
            center[2] + direction[2] * distance,
        )
        target = (
            center[0], center[1] - platform_depth * 0.35, center[2]
        )
        cmds.xform(camera, worldSpace=True, translation=position)
        self._aim_at_point(camera, target)

        cmds.setAttr(shape + ".nearClipPlane", max(distance * 0.001, 0.01))
        cmds.setAttr(shape + ".farClipPlane", max(distance * 20.0, 1000.0))
        self.camera_transform = camera
        self.camera_shape = shape
        self.generated_nodes.extend([camera, shape])
        return camera

    def create_softbox_lighting(self, name, position, target, intensity, size):
        light_transform = cmds.createNode("transform", name=name)
        light_shape = cmds.createNode(
            "areaLight", name="TT_AreaLightShape#",
            parent=light_transform,
        )
        cmds.xform(
            light_transform, worldSpace=True, translation=position
        )
        cmds.xform(
            light_transform, worldSpace=True, scale=(size, size, size)
        )
        self._aim_at_point(light_transform, target)
        cmds.setAttr(light_shape + ".intensity", intensity)
        self.generated_nodes.extend([light_transform, light_shape])
        return light_transform

    def _create_studio_floor(self, center, size, radius):
        if self.model_bounds:
            min_x, bottom, min_z, max_x, max_y, max_z = self.model_bounds
            center = ((min_x + max_x) / 2.0, center[1],
                      (min_z + max_z) / 2.0)
            width = max(max_x - min_x, max_z - min_z, 1.0)
        else:
            bottom = center[1] - (size[1] / 2.0)
            width = max(size[0], size[2], 1.0)
        platform_radius = width * 0.72
        gap = max(width * 0.008, 0.025)
        tier_heights = (
            max(platform_radius * 0.025, 0.035),
            max(platform_radius * 0.035, 0.045),
            max(platform_radius * 0.055, 0.06),
        )
        stack_depth = sum(tier_heights) + gap * 3.0
        floor_y = bottom - stack_depth - max(radius * 0.02, 0.03)
        floor_size = max(
            radius * 10.0, max(size[0], size[2], 1.0) * 5.0
        )
        floor, _ = cmds.polyPlane(
            name="TT_Studio_Floor#",
            width=floor_size,
            height=floor_size,
            subdivisionsX=1,
            subdivisionsY=1,
            axis=(0, 1, 0),
        )
        cmds.xform(
            floor, worldSpace=True,
            translation=(center[0], floor_y, center[2]),
        )

        material = cmds.shadingNode(
            "lambert", asShader=True, name="TT_Floor_Material#"
        )
        shading_group = cmds.sets(
            renderable=True, noSurfaceShader=True,
            empty=True, name="TT_Floor_ShadingGroup#",
        )
        cmds.connectAttr(
            material + ".outColor",
            shading_group + ".surfaceShader",
            force=True,
        )
        cmds.setAttr(material + ".color", 0.008, 0.008, 0.012,
                     type="double3")
        cmds.sets(floor, edit=True, forceElement=shading_group)

        self.floor_transform = floor
        self.generated_nodes.extend([floor, material, shading_group])
        return floor

    def create_lighting(self):
        measured = self._ensure_measurements()
        if not measured:
            return []

        center, size = measured
        radius = max(max(size), 1.0)
        distance = radius * 2.8
        light_size = radius * 0.8

        key = self._create_softbox_light(
            "TT_Key_Softbox#",
            (center[0] + distance, center[1] + distance,
             center[2] + distance),
            center, 1.8, light_size,
        )
        fill = self._create_softbox_light(
            "TT_Fill_Softbox#",
            (center[0] - distance, center[1] + distance * 0.45,
             center[2] + distance * 0.7),
            center, 0.8, light_size * 1.2,
        )
        rim = self._create_softbox_light(
            "TT_Rim_Softbox#",
            (center[0], center[1] + distance,
             center[2] - distance),
            center, 1.5, light_size * 0.75,
        )
        floor = self._create_studio_floor(center, size, radius)
        return [key, fill, rim, floor]

    def set_render_settings(self):
        self.set_frame_range()
        has_width = cmds.attributeQuery(
            "width", node="defaultResolution", exists=True
        )
        if has_width:
            cmds.setAttr("defaultResolution.width", 1920)
            cmds.setAttr("defaultResolution.height", 1080)
            cmds.setAttr("defaultResolution.deviceAspectRatio", 16.0 / 9.0)
        cmds.setAttr("defaultRenderGlobals.startFrame", self.frame_start)
        cmds.setAttr("defaultRenderGlobals.endFrame", self.frame_end)
        cmds.setAttr("defaultRenderGlobals.animation", 1)
        cmds.setAttr("defaultRenderGlobals.putFrameBeforeExt", 1)
        return True

    def render_png_sequence(self):
        if not self.output_folder:
            raise RuntimeError("Choose an output for folder before rendering")
        if not self.camera_shape or not cmds.objExists(self.camera_shape):
            raise RuntimeError("Create turntable camera before rendering")
        self.set_render_settings()
        base = _safe_name(self.video_name)
        folder = self.output_folder.rstrip("/\\")
        prefix = folder + "/" + base
        cmds.setAttr(
            "defaultRenderGlobals.imageFilePrefix", prefix, type="string"
        )
        cmds.setAttr("defaultRenderGlobals.extensionPadding", 4)
        enum_values = cmds.attributeQuery(
            "imageFormat", node="defaultRenderGlobals", listEnum=True
        ) or []
        if enum_values:
            formats = enum_values[0].split(":")
            png_index = next(
                (i for i, name in enumerate(formats)
                 if name.lower() == "png"), None
            )
            if png_index is not None:
                cmds.setAttr(
                    "defaultRenderGlobals.imageFormat", png_index
                )

        cmds.currentTime(self.frame_start, edit=True)
        rendered = []
        for frame in range(self.frame_start, self.frame_end + 1):
            cmds.currentTime(frame, edit=True)
            result = cmds.render(
                camera=self.camera_shape, x=1920, y=1080
            )
            rendered.append(result)
        self.last_output = prefix
        return prefix

    def save_turntable_video(self):
        if not self.output_folder:
            raise RuntimeError("Choose an output folder before saving.")
        base = _safe_name(self.video_name)
        folder = self.output_folder.rstrip("/\\\\")
        movie_path = folder + "/" + base + ".mov"

        self.set_render_settings()
        cmds.currentTime(self.frame_start, edit=True)
        panels = cmds.getPanel(type="modelPanel") or []
        for panel in panels:
            try:
                cmds.modelEditor(
                    panel, edit=True, camera=self.camera_transform
                )
            except Exception:
                pass
        try:
            result = cmds.playblast(
                startTime=self.frame_start,
                endTime=self.frame_end,
                format="qt",
                filename=movie_path,
                compression="H.264",
                quality=100,
                percent=100,
                widthHeight=(1920, 1080),
                viewer=False,
                forceOverwrite=True,
                offScreen=True,
                showOrnaments=False,
                clearCache=True,
                sequenceTime=False,
                framePadding=4,
            )
            self.last_output = result or movie_path
            return self.last_output
        except Exception as exc:
            raise RuntimeError(
                "Maya could not create an H.264 QuickTime movie. "
                "Check the codecs available in Maya, or export a PNG "
                "image sequence instead. Details: {}".format(exc)
            )

    def organize_scene(self):
        if not self.rotation_group or not cmds.ongExists(self.rotation_group):
            return False
        root = cmds.group(empty=True, name="Turntable_Setup#")
        animation_group = cmds.group(empty=True, name="TT_Animation_Grp#")
        camera_group = cmds.group(empty=True, name="TT_Camera_Grp#")
        lighting_group = cmds.group(empty=True, name="TT_Lighting_Grp#")
        stage_group = cmds.group(empty=True, name="TT_Stage_Grp#")
        cmds.parent(self.rotation_group, animation_group)
        if self.camera_transform and cmds.objExists(self.camera_transform):
            cmds.parent(self.camera_transform, camera_group)
        for node in list(self.generated_nodes):
            if not cmds.objExists(node) or node == self.rotation_group:
                continue
            if cmds.nodeType(node) == "transform":
                shapes = cmds.listRelatives(
                    node, shapes=True, fullPath=True
                ) or []
                light_types = (
                    "directionalLight", "pointLight",
                    "spotLight", "areaLight",
                )
                is_light = any(
                    cmds.nodeType(shape) in light_types
                    for shape in shapes
                )
                if is_light:
                    try:
                        cmds.parent(node, lighting_group)
                    except Exception:
                        pass
        if self.floor_transform and cmds.objExists(self.floor_transform):
            cmds.parent(self.floor_transform, stage_group)

        cmds.parent(
            animation_group, camera_group, lighting_group,
            stage_group, root,
        )
        self.generated_root = root
        self.generated_nodes.append(root)
        return root

    def generate_full_turntable(self):
        if not self.validate_settings():
            return False
        if not self.get_model_dimensions():
            return False
        original_selection = list(self.selected_models)
        try:
            self.rotation_group = None
            self.camera_transform = None
            self.camera_shape = None
            self.generated_nodes = []
            self.stage_group = None
            self.floor_transform = None
            self.platform_transform = None
            if not self.create_rotation_group():
                return False
            if not self.animate_object():
                return False
            if not self.create_camera():
                return False
            self.create_lighting()
            self.set_render_settings()
            self.organize_scene()
            node_to_select = self.generated_root or self.rotation_group
            cmds.select(node_to_select, replace=True)
            return True
        except Exception as error:
            cmds.warning("Turntable generation failed: " + str(error))
            try:
                cmds.select(original_selection, replace=True)
            except Exception:
                pass
            return False


class TurntableGeneratorGUI(QtWidgets.QDialog):

    def __init__(self, parent=None):
        if parent is None:
            parent = get_main_maya_window()
        super(TurntableGeneratorGUI, self).__init__(parent)

        self.generator = TurntableGenerator()
        self.setWindowTitle("Maya Modeling Turntable Tool")
        self.setMinimumWidth(390)
        self.setWindowFlags(
            (self.windowFlags() & ~QtCore.Qt.WindowContextHelpButtonHint)
            | QtCore.Qt.WindowStaysOnTopHint
        )

        self.create_widgets()
        self.create_layout()
        self.create_connections()
        self.toggle_save()
        self.update_model_info()

    def create_widgets(self):
        self.model_label = QtWidgets.QLabel("No model checked yet")
        self.model_label.setWordWrap(True)
        self.check_model_btn = QtWidgets.QPushButton("Check Selected Model")

        self.start_spin = QtWidgets.QSpinBox()
        self.start_spin.setRange(0, 100000)
        self.start_spin.setValue(1)

        self.end_spin = QtWidgets.QSpinBox()
        self.end_spin.setRange(1, 100000)
        self.end_spin.setValue(120)

        self.length_spin = QtWidgets.QDoubleSpinBox()
        self.length_spin.setRange(0.1, 3600.0)
        self.length_spin.setDecimals(2)
        self.length_spin.setValue(5.0)
        self.length_spin.setSuffix(" sec")

        self.speed_spin = QtWidgets.QSpinBox()
        self.speed_spin.setRange(1, 100)
        self.speed_spin.setValue(1)
        self.speed_spin.setToolTip(
            "Rotation multiplier. 1 is one full or half turn."
        )

        self.axis_menu = QtWidgets.QComboBox()
        self.axis_menu.addItems(["X", "Y", "Z"])
        self.axis_menu.setCurrentIndex(1)
        self.axis_menu.setToolTip(
            "Y is Maya's usual up axis and keeps a character upright."
        )
        self.amount_menu = QtWidgets.QComboBox()
        self.amount_menu.addItems(["Full", "Half"])
        self.direction_menu = QtWidgets.QComboBox()
        self.direction_menu.addItems(["Clockwise", "Counterclockwise"])

        self.smooth_cb = QtWidgets.QCheckBox(
            "Use constant speed (no ease-in/ease-out)"
        )
        self.smooth_cb.setChecked(True)

        self.video_name_field = QtWidgets.QLineEdit("Turntable")
        self.save_video_cb = QtWidgets.QCheckBox("Enable video export")
        self.folder_field = QtWidgets.QLineEdit()
        self.folder_field.setPlaceholderText("Choose output folder...")
        self.folder_btn = QtWidgets.QPushButton("Browse")

        self.create_btn = QtWidgets.QPushButton("Create Turntable")
        self.save_btn = QtWidgets.QPushButton("Save Video")
        self.render_btn = QtWidgets.QPushButton("Render PNG Sequence")
        self.save_btn.setEnabled(False)
        self.render_btn.setEnabled(False)

        self.status_label = QtWidgets.QLabel(
            "Select a mesh object, check it, then create your turntable."
        )
        self.status_label.setWordWrap(True)

    def create_layout(self):
        main_layout = QtWidgets.QVBoxLayout(self)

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
        main_layout.addWidget(self.render_btn)
        main_layout.addWidget(self.status_label)

    def create_connections(self):
        self.check_model_btn.clicked.connect(self.update_model_info)
        self.create_btn.clicked.connect(self.create_turntable)
        self.save_btn.clicked.connect(self.save_video)
        self.render_btn.clicked.connect(self.render_sequence)
        self.save_video_cb.stateChanged.connect(self.toggle_save)
        self.folder_btn.clicked.connect(self.choose_folder)

        for widget in (
            self.start_spin, self.end_spin, self.length_spin, self.speed_spin
        ):
            widget.valueChanged.connect(self.update_parameters)
        for widget in (
            self.axis_menu, self.amount_menu, self.direction_menu
        ):
            widget.currentTextChanged.connect(self.update_parameters)
        self.smooth_cb.stateChanged.connect(self.update_parameters)
        self.video_name_field.textChanged.connect(self.update_parameters)
        self.folder_field.textChanged.connect(self.update_parameters)
        self.save_video_cb.stateChanged.connect(self.update_parameters)

    def update_parameters(self, *args):
        g = self.generator
        g.frame_start = self.start_spin.value()
        g.frame_end = self.end_spin.value()
        g.video_length = self.length_spin.value()
        g.rotation_speed = self.speed_spin.value()
        g.rotation_axis = self.axis_menu.currentText()
        g.rotation_amount = self.amount_menu.currentText()
        g.direction = self.direction_menu.currentText()
        g.smooth_spin = self.smooth_cb.isChecked()
        g.video_name = self.video_name_field.text()
        g.output_folder = self.folder_field.text()
        g.save_video = self.save_video_cb.isChecked()

    def update_model_info(self):
        self.update_parameters()
        result = self.generator.get_model_dimensions()
        if not result:
            self.model_label.setText("No valid mesh selected.")
            return
        center, size = result
        names = ", ".join(self.generator.selected_models)
        self.model_label.setText(
            "Model(s): {}\nSize: {}\nCenter: {}".format(
                names,
                tuple(round(v, 2) for v in size),
                tuple(round(v, 2) for v in center),
            )
        )
        self.status_label.setText(
            "Model selection and measurements are ready."
        )

    def create_turntable(self):
        self.update_parameters()
        self.create_btn.setEnabled(False)
        QtWidgets.QApplication.processEvents()
        try:
            success = self.generator.generate_full_turntable()
            if success:
                self.status_label.setText(
                    "Studio turntable created: animation, camera, "
                    "softbox lighting, display platform, and floor "
                    "are ready."
                )
                self.save_btn.setEnabled(self.save_video_cb.isChecked())
                self.render_btn.setEnabled(True)
            else:
                self.status_label.setText(
                    "Could not create the turntable. "
                    "Check the Maya Script Editor for details."
                )
        finally:
            self.create_btn.setEnabled(True)

    def render_sequence(self):
        self.update_parameters()
        try:
            output = self.generator.render_png_sequence()
            self.status_label.setText(
                "PNG render sequence saved with prefix: {}".format(output)
            )
            QtWidgets.QMessageBox.information(
                self, "Render Complete",
                "PNG frames were rendered to:\n{}".format(output),
            )
        except Exception as exc:
            self.status_label.setText("Render failed: {}".format(exc))
            QtWidgets.QMessageBox.critical(self, "Render Failed", str(exc))

    def toggle_save(self, *args):
        enabled = self.save_video_cb.isChecked()
        self.folder_field.setEnabled(True)
        self.folder_btn.setEnabled(True)
        has_turntable = self.generator.generated_root is not None
        self.save_btn.setEnabled(enabled and has_turntable)

    def choose_folder(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(
            self, "Choose Turntable Output Folder",
            self.folder_field.text(),
        )
        if folder:
            self.folder_field.setText(folder)

    def save_video(self):
        self.update_parameters()
        root = self.generator.generated_root
        if not root or not cmds.objExists(root):
            QtWidgets.QMessageBox.warning(
                self, "Turntable Required",
                "Create the turntable before exporting a video.",
            )
            return
        try:
            output = self.generator.save_turntable_video()
            self.status_label.setText(
                "Video export complete: {}".format(output)
            )
            QtWidgets.QMessageBox.information(
                self,
                "Export Complete",
                "Turntable saved to:\n{}".format(output),
            )
        except Exception as exc:
            self.status_label.setText("Video export failed: {}".format(exc))
            QtWidgets.QMessageBox.critical(
                self, "Video Export Failed", str(exc)
            )


turntable_window = None


def show_turntable_generator():
    global turntable_window
    if turntable_window is not None:
        turntable_window.close()
        turntable_window.deleteLater()
    turntable_window = TurntableGeneratorGUI()
    turntable_window.show()
    turntable_window.raise_()
    turntable_window.activateWindow()
    return turntable_window
