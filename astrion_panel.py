"""Interactive Blender 3D Viewport N-Panel for the ASTRION 3D Astrophysics Textbook."""

import math
import bpy


CHAPTER_CAMERAS = [
    ("Cam_00_Overview", "Overview (All Chapters)", "WORLD"),
    ("Cam_01_Solar_System", "Ch 01: Solar System & Kepler", "PROP_ON"),
    ("Cam_02_Gravity_Lab", "Ch 02: Gravity & Jump Lab", "SORT_DESC"),
    ("Cam_03_Eclipses", "Ch 03: Solar & Lunar Eclipses", "LIGHT_SUN"),
    ("Cam_04_Black_Hole", "Ch 04: Black Hole Spacetime", "FORCE_VORTEX"),
    ("Cam_05_Planet_Creator", "Ch 05: Planet Creator Lab", "SPHERE"),
]

BIOME_PRESETS = {
    "TERRESTRIAL": {
        "col_a": (0.03, 0.22, 0.72, 1.0),
        "col_b": (0.14, 0.52, 0.20, 1.0),
        "col_c": (0.92, 0.96, 1.0, 1.0),
        "atmo": (0.18, 0.65, 1.0, 1.0),
        "emission": 0.08,
        "roughness": 0.60,
        "band_z": 0.0,
        "density": 1.0,
    },
    "LAVA": {
        "col_a": (0.06, 0.02, 0.02, 1.0),
        "col_b": (0.95, 0.25, 0.02, 1.0),
        "col_c": (1.0, 0.78, 0.14, 1.0),
        "atmo": (1.0, 0.32, 0.06, 1.0),
        "emission": 0.95,
        "roughness": 0.75,
        "band_z": 0.0,
        "density": 1.35,
    },
    "ICE": {
        "col_a": (0.15, 0.48, 0.78, 1.0),
        "col_b": (0.72, 0.92, 1.0, 1.0),
        "col_c": (0.95, 0.98, 1.0, 1.0),
        "atmo": (0.45, 0.92, 1.0, 1.0),
        "emission": 0.22,
        "roughness": 0.24,
        "band_z": 0.1,
        "density": 0.72,
    },
    "GAS_GIANT": {
        "col_a": (0.55, 0.30, 0.14, 1.0),
        "col_b": (0.86, 0.68, 0.46, 1.0),
        "col_c": (0.94, 0.88, 0.78, 1.0),
        "atmo": (0.95, 0.72, 0.40, 1.0),
        "emission": 0.12,
        "roughness": 0.45,
        "band_z": 1.4,
        "density": 0.24,
    },
}


class ASTRION_OT_select_chapter(bpy.types.Operator):
    """Switch active camera and snap 3D viewport to the selected textbook chapter."""

    bl_idname = "astrion.select_chapter"
    bl_label = "Go to Chapter"
    camera_name: bpy.props.StringProperty()

    def execute(self, context):
        cam = bpy.data.objects.get(self.camera_name)
        if cam is None:
            self.report({"WARNING"}, f"Camera {self.camera_name} not found")
            return {"CANCELLED"}
        context.scene.camera = cam
        for area in context.screen.areas:
            if area.type == "VIEW_3D":
                for space in area.spaces:
                    if space.type == "VIEW_3D":
                        space.region_3d.view_perspective = "CAMERA"
        return {"FINISHED"}


class ASTRION_OT_apply_biome(bpy.types.Operator):
    """Apply an astrophysics biome preset to the Chapter 5 Hero Exoplanet."""

    bl_idname = "astrion.apply_biome"
    bl_label = "Apply Planet Biome"
    biome: bpy.props.StringProperty()

    def execute(self, context):
        preset = BIOME_PRESETS.get(self.biome)
        ctrl = bpy.data.objects.get("Planet_Creator_Controller")
        if preset is None or ctrl is None:
            return {"CANCELLED"}

        ctrl["planet_biome"] = self.biome
        ctrl["planet_density_rel"] = preset["density"]

        pmat = bpy.data.materials.get("Ch5_HeroPlanetMat")
        if pmat and pmat.use_nodes:
            nodes = pmat.node_tree.nodes
            bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
            ramp = next((n for n in nodes if n.type == "VALTORGB"), None)
            mapping = next((n for n in nodes if n.type == "MAPPING"), None)
            if ramp and len(ramp.color_ramp.elements) >= 3:
                ramp.color_ramp.elements[0].color = preset["col_a"]
                ramp.color_ramp.elements[1].color = preset["col_b"]
                ramp.color_ramp.elements[2].color = preset["col_c"]
            if mapping:
                mapping.inputs["Scale"].default_value = (1.0, 1.0, 1.0 + preset["band_z"] * 6.0)
            if bsdf:
                if "Roughness" in bsdf.inputs:
                    bsdf.inputs["Roughness"].default_value = preset["roughness"]
                for ename in ("Emission Color", "Emission"):
                    if ename in bsdf.inputs:
                        bsdf.inputs[ename].default_value = preset["col_b"]
                if "Emission Strength" in bsdf.inputs:
                    bsdf.inputs["Emission Strength"].default_value = preset["emission"]

        amat = bpy.data.materials.get("Ch5_HeroAtmoMat")
        if amat and amat.use_nodes:
            em = next((n for n in amat.node_tree.nodes if n.type == "EMISSION"), None)
            if em:
                em.inputs["Color"].default_value = preset["atmo"]

        return {"FINISHED"}


class ASTRION_OT_toggle_play(bpy.types.Operator):
    """Toggle timeline animation playback."""

    bl_idname = "astrion.toggle_play"
    bl_label = "Play / Pause Physics Simulation"

    def execute(self, context):
        bpy.ops.screen.animation_play()
        return {"FINISHED"}


class VIEW3D_PT_astrion_textbook(bpy.types.Panel):
    """ASTRION Interactive 3D Astrophysics Textbook Panel."""

    bl_label = "ASTRION Physics Textbook"
    bl_idname = "VIEW3D_PT_astrion_textbook"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ASTRION"

    def draw(self, context):
        layout = self.layout

        box_nav = layout.box()
        box_nav.label(text="Textbook Chapters", icon="BOOKMARKS")
        for cam_name, label, icon in CHAPTER_CAMERAS:
            op = box_nav.operator("astrion.select_chapter", text=label, icon=icon)
            op.camera_name = cam_name

        box_sim = layout.box()
        box_sim.label(text="Orbital & Gravity Simulation", icon="TIME")
        box_sim.operator("astrion.toggle_play", text="Play / Pause Simulation", icon="PLAY")
        box_sim.prop(context.scene, "frame_current", text="Timeline Frame")

        ctrl = bpy.data.objects.get("Planet_Creator_Controller")
        if ctrl is not None:
            box_pc = layout.box()
            box_pc.label(text="Ch 05: Planet Creator Lab", icon="WORLD_DATA")
            box_pc.prop(ctrl, '["planet_scale"]', text="Radius (R_Earth)", slider=True)
            box_pc.prop(ctrl, '["axial_tilt_deg"]', text="Axial Tilt (deg)", slider=True)
            box_pc.prop(ctrl, '["has_rings"]', text="Planetary Rings (0/1)")
            box_pc.prop(ctrl, '["planet_density_rel"]', text="Density (rho_Earth)", slider=True)

            row = box_pc.row(align=True)
            for b_key, b_lbl in [
                ("TERRESTRIAL", "Rocky"),
                ("LAVA", "Lava"),
                ("ICE", "Ice"),
                ("GAS_GIANT", "Gas"),
            ]:
                op = row.operator("astrion.apply_biome", text=b_lbl)
                op.biome = b_key

            # Live Physics Calculations: g = rho_rel * R_rel * 9.81, v_esc = 11.186 * sqrt(rho_rel * R_rel^2)
            r_rel = max(0.35, float(ctrl.get("planet_scale", 1.0)))
            rho_rel = max(0.1, float(ctrl.get("planet_density_rel", 1.0)))
            g_surf = 9.81 * rho_rel * r_rel
            v_esc = 11.186 * math.sqrt(rho_rel * (r_rel ** 2))
            weight_60kg = 60.0 * g_surf

            readout = box_pc.box()
            readout.label(text=f"Biome: {ctrl.get('planet_biome', 'TERRESTRIAL')}", icon="INFO")
            readout.label(text=f"Surface g: {g_surf:.2f} m/s^2 ({g_surf / 9.81:.2f} g_E)")
            readout.label(text=f"Escape Vel: {v_esc:.2f} km/s")
            readout.label(text=f"60 kg Weight: {weight_60kg:.0f} N")


CLASSES = (
    ASTRION_OT_select_chapter,
    ASTRION_OT_apply_biome,
    ASTRION_OT_toggle_play,
    VIEW3D_PT_astrion_textbook,
)


def register():
    for cls in CLASSES:
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass


if __name__ == "__main__":
    register()
