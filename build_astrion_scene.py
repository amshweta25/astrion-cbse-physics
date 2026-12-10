"""Build the complete ASTRION 3D Astrophysics Textbook .blend project."""

import os
import sys
import bpy

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from astrion_chapters import (
    build_chapter_1_solar_system,
    build_chapter_2_gravity_lab,
    build_chapter_3_eclipses,
    build_chapter_4_black_hole,
    build_chapter_5_planet_creator,
    build_overview_camera,
)


def setup_world_and_render():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.frame_start = 1
    scene.frame_end = 240
    scene.frame_current = 1
    scene.render.fps = 24
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080

    # Safe AgX check
    vt_items = [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items]
    if "AgX" in vt_items:
        scene.view_settings.view_transform = "AgX"

    # Deep Space Starfield World (rich dark navy so glowing diagrams pop cleanly)
    world = bpy.data.worlds.new("Astrion_Space_World")
    scene.world = world
    if hasattr(world, "use_nodes") and not world.use_nodes:
        world.use_nodes = True
    wnodes = world.node_tree.nodes
    wlinks = world.node_tree.links
    wnodes.clear()

    out = wnodes.new("ShaderNodeOutputWorld")
    bg = wnodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.0

    tex_coord = wnodes.new("ShaderNodeTexCoord")
    voronoi = wnodes.new("ShaderNodeTexVoronoi")
    voronoi.inputs["Scale"].default_value = 320.0
    voronoi.feature = "F1"

    ramp = wnodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (1.0, 0.98, 0.95, 1.0)
    ramp.color_ramp.elements[1].position = 0.032
    ramp.color_ramp.elements[1].color = (0.002, 0.005, 0.018, 1.0)

    noise = wnodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.2
    noise.inputs["Detail"].default_value = 4.0
    nebula_ramp = wnodes.new("ShaderNodeValToRGB")
    nebula_ramp.color_ramp.elements[0].position = 0.40
    nebula_ramp.color_ramp.elements[0].color = (0.003, 0.007, 0.022, 1.0)
    nebula_ramp.color_ramp.elements[1].position = 0.88
    nebula_ramp.color_ramp.elements[1].color = (0.010, 0.028, 0.072, 1.0)

    mix_col = wnodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.blend_type = "ADD"
    mix_col.inputs["Factor"].default_value = 0.85

    wlinks.new(tex_coord.outputs["Generated"], voronoi.inputs["Vector"])
    wlinks.new(voronoi.outputs["Distance"], ramp.inputs["Fac"])
    wlinks.new(tex_coord.outputs["Generated"], noise.inputs["Vector"])
    wlinks.new(noise.outputs["Fac"], nebula_ramp.inputs["Fac"])
    wlinks.new(nebula_ramp.outputs["Color"], mix_col.inputs[6])
    wlinks.new(ramp.outputs["Color"], mix_col.inputs[7])
    wlinks.new(mix_col.outputs[2], bg.inputs["Color"])
    wlinks.new(bg.outputs["Background"], out.inputs["Surface"])


def embed_ui_panel():
    panel_path = os.path.join(SCRIPT_DIR, "astrion_panel.py")
    if not os.path.exists(panel_path):
        return
    with open(panel_path, "r", encoding="utf-8") as f:
        code = f.read()
    txt = bpy.data.texts.new("astrion_panel.py")
    txt.from_string(code)
    txt.use_module = True


def render_previews(cams, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    prev_engine = scene.render.engine
    # Use Cycles CPU in headless sandbox environments where Metal GPU is unavailable
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.frame_set(45)
    for cam in cams:
        scene.camera = cam
        out_path = os.path.join(out_dir, f"{cam.name}.png")
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        print("Rendered preview:", out_path)
    scene.render.engine = prev_engine


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_world_and_render()

    cam1 = build_chapter_1_solar_system(cx=0.0)
    cam2 = build_chapter_2_gravity_lab(cx=120.0)
    cam3 = build_chapter_3_eclipses(cx=240.0)
    cam4 = build_chapter_4_black_hole(cx=360.0)
    cam5 = build_chapter_5_planet_creator(cx=480.0)
    cam0 = build_overview_camera()

    embed_ui_panel()

    bpy.context.scene.camera = cam1
    blend_path = os.path.join(SCRIPT_DIR, "astrion_physics_textbook.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print("Successfully built and saved:", blend_path)

    if "--render-dir" in sys.argv:
        idx = sys.argv.index("--render-dir")
        if idx + 1 < len(sys.argv):
            render_previews([cam0, cam1, cam2, cam3, cam4, cam5], sys.argv[idx + 1])


if __name__ == "__main__":
    main()
