"""Builders for the 5 educational astrophysics textbook chapters in ASTRION."""

import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix

from astrion_utils import (
    PALETTE,
    get_or_create_collection,
    link_obj,
    set_smooth,
    make_emissive_mat,
    make_matte_or_metal_mat,
    make_translucent_mat,
    make_fresnel_atmosphere_mat,
    make_procedural_planet_mat,
    make_sun_mat,
    create_uv_sphere,
    create_torus_ring,
    create_flat_annulus,
    create_cylinder,
    create_arrow,
    create_text_label,
    create_box,
    create_textbook_plaque,
    add_chapter_light,
    create_camera,
)


def _iter_fcurves(obj):
    """Iterate fcurves across Blender 4.x legacy actions and Blender 5.x slotted actions."""
    if not (obj.animation_data and obj.animation_data.action):
        return
    action = obj.animation_data.action
    if hasattr(action, "fcurves"):
        yield from action.fcurves
    elif hasattr(action, "layers"):
        for layer in action.layers:
            for strip in layer.strips:
                if hasattr(strip, "channelbags"):
                    for bag in strip.channelbags:
                        yield from bag.fcurves


def _animate_z_rotation(obj, revolutions, frame_start=1, frame_end=240):
    """Animate smooth continuous Z rotation over the timeline."""
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.keyframe_insert(data_path="rotation_euler", index=2, frame=frame_start)
    obj.rotation_euler[2] = 2.0 * math.pi * revolutions
    obj.keyframe_insert(data_path="rotation_euler", index=2, frame=frame_end)
    for fc in _iter_fcurves(obj):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def _create_planet_with_tilt_and_axis(col, name, radius, tilt_deg, mat, axis_mat, location=(0, 0, 0), parent=None):
    """Create a tilted planet body with a glowing polar axis pin."""
    tilt_pivot = bpy.data.objects.new(f"{name}_TiltPivot", None)
    tilt_pivot.location = location
    tilt_pivot.rotation_euler = (math.radians(tilt_deg), 0.0, 0.0)
    link_obj(tilt_pivot, col)
    if parent is not None:
        tilt_pivot.parent = parent

    sphere = create_uv_sphere(col, name, radius, (0, 0, 0), segments=48, rings=24, mat=mat)
    sphere.parent = tilt_pivot

    axis_rod = create_cylinder(
        col,
        f"{name}_AxisPin",
        radius * 0.035,
        radius * 0.035,
        radius * 2.85,
        (0, 0, 0),
        segments=12,
        mat=axis_mat,
    )
    axis_rod.parent = tilt_pivot
    return tilt_pivot, sphere


# ==============================================================================
# CHAPTER 1: SOLAR SYSTEM & KEPLER'S LAWS (Origin X = 0)
# ==============================================================================
def build_chapter_1_solar_system(cx=0.0):
    col = get_or_create_collection("01_Solar_System_Kepler")
    origin = Vector((cx, 0.0, 0.0))

    cam1 = create_camera(col, "Cam_01_Solar_System", origin + Vector((0.0, -56.0, 29.0)), origin + Vector((0.0, 4.0, 2.0)), lens=30.0)

    accent_blue = make_emissive_mat("Ch1_AccentBlue", PALETTE["royal_blue"], strength=2.6)
    orbit_mat = make_emissive_mat("Ch1_OrbitMat", (0.14, 0.45, 0.92, 1.0), strength=1.5)
    axis_mat = make_emissive_mat("Ch1_AxisMat", PALETTE["sky_cyan"], strength=2.0)
    label_mat = make_emissive_mat("Ch1_LabelMat", PALETTE["white"], strength=1.8)
    vel_mat = make_emissive_mat("Ch1_VelArrow", PALETTE["teal"], strength=2.8)
    grav_mat = make_emissive_mat("Ch1_GravArrow", PALETTE["amber"], strength=2.8)
    hz_mat = make_translucent_mat("Ch1_HabitableZone", (0.05, 0.85, 0.55, 1.0), alpha=0.18, emission_strength=0.9)

    # Sun + Corona + Light
    sun_mat = make_sun_mat("Ch1_SunMat")
    create_uv_sphere(col, "Ch1_Sun", 2.5, origin, segments=64, rings=32, mat=sun_mat)
    corona_mat = make_fresnel_atmosphere_mat("Ch1_SunCorona", (1.0, 0.48, 0.08, 1.0), strength=3.5, power=2.2)
    create_uv_sphere(col, "Ch1_SunCorona", 2.85, origin, segments=48, rings=24, mat=corona_mat)

    sun_light_data = bpy.data.lights.new("Ch1_SunLight", type="POINT")
    sun_light_data.energy = 14000.0
    sun_light_data.color = (1.0, 0.95, 0.88)
    sun_light = bpy.data.objects.new("Ch1_SunLight", sun_light_data)
    sun_light.location = origin + Vector((0, 0, 1.5))
    link_obj(sun_light, col)
    add_chapter_light(col, "Ch1_FillLight", origin + Vector((0, -24, 22)), energy=2800.0, size=24.0)

    # Habitable Zone Ring (around Earth orbit r=8.8)
    create_flat_annulus(col, "Ch1_Habitable_Zone", 7.8, 9.9, origin + Vector((0, 0, -0.04)), segments=96, mat=hz_mat)
    create_text_label(
        col,
        "Ch1_HZ_Label",
        "HABITABLE ZONE (0.95 - 1.37 AU)",
        origin + Vector((0.0, -8.85, 0.25)),
        size=0.45,
        mat=make_emissive_mat("Ch1_HZTextMat", (0.2, 0.95, 0.65, 1.0), strength=1.8),
        rot=(math.radians(65), 0, 0),
    )

    # Planet definitions: (name, orbit_r, radius, tilt_deg, revs_per_240f, mat, au_label, period_label, start_deg)
    planets_spec = [
        (
            "Mercury",
            4.3,
            0.26,
            0.03,
            4.0,
            make_procedural_planet_mat("Mat_Mercury", (0.28, 0.27, 0.26, 1.0), (0.52, 0.50, 0.48, 1.0), scale=9.0),
            "0.39 AU",
            "T=88d",
            25,
        ),
        (
            "Venus",
            6.1,
            0.44,
            177.4,
            2.0,
            make_procedural_planet_mat("Mat_Venus", (0.72, 0.46, 0.16, 1.0), (0.92, 0.76, 0.44, 1.0), scale=4.0, band_z=0.3),
            "0.72 AU",
            "T=225d",
            145,
        ),
        (
            "Earth",
            8.8,
            0.48,
            23.4,
            1.0,
            make_procedural_planet_mat(
                "Mat_Earth",
                (0.03, 0.18, 0.68, 1.0),
                (0.10, 0.46, 0.16, 1.0),
                col_c=(0.90, 0.94, 0.98, 1.0),
                scale=4.2,
            ),
            "1.00 AU",
            "T=365d",
            -45,
        ),
        (
            "Mars",
            11.4,
            0.34,
            25.2,
            1.0,
            make_procedural_planet_mat("Mat_Mars", (0.48, 0.12, 0.05, 1.0), (0.82, 0.30, 0.12, 1.0), scale=6.5),
            "1.52 AU",
            "T=687d",
            65,
        ),
        (
            "Jupiter",
            16.8,
            1.15,
            3.1,
            0.5,
            make_procedural_planet_mat(
                "Mat_Jupiter",
                (0.55, 0.30, 0.14, 1.0),
                (0.86, 0.68, 0.46, 1.0),
                col_c=(0.92, 0.86, 0.78, 1.0),
                scale=3.8,
                band_z=1.4,
            ),
            "5.20 AU",
            "T=11.9y",
            -120,
        ),
        (
            "Saturn",
            21.6,
            0.96,
            26.7,
            0.25,
            make_procedural_planet_mat(
                "Mat_Saturn",
                (0.65, 0.52, 0.28, 1.0),
                (0.90, 0.78, 0.52, 1.0),
                scale=3.5,
                band_z=1.1,
            ),
            "9.58 AU",
            "T=29.5y",
            35,
        ),
        (
            "Uranus",
            25.5,
            0.62,
            97.8,
            0.25,
            make_procedural_planet_mat("Mat_Uranus", (0.18, 0.58, 0.68, 1.0), (0.45, 0.85, 0.90, 1.0), scale=3.0, band_z=0.5),
            "19.2 AU",
            "T=84y",
            175,
        ),
        (
            "Neptune",
            29.0,
            0.60,
            28.3,
            0.25,
            make_procedural_planet_mat("Mat_Neptune", (0.04, 0.14, 0.62, 1.0), (0.16, 0.42, 0.95, 1.0), scale=4.2, band_z=0.8),
            "30.1 AU",
            "T=165y",
            -75,
        ),
    ]

    saturn_ring_mat = make_translucent_mat("Mat_SaturnRings", (0.85, 0.76, 0.58, 1.0), alpha=0.52, emission_strength=0.45)
    uranus_ring_mat = make_translucent_mat("Mat_UranusRings", (0.50, 0.85, 0.95, 1.0), alpha=0.35, emission_strength=0.5)
    moon_mat = make_procedural_planet_mat("Mat_Moon", (0.35, 0.35, 0.36, 1.0), (0.62, 0.62, 0.64, 1.0), scale=8.0)

    for pname, orbit_r, radius, tilt_deg, revs, pmat, au_txt, per_txt, start_deg in planets_spec:
        # Visible luminous orbit ring
        create_torus_ring(col, f"Ch1_Orbit_{pname}", orbit_r, 0.035, origin, major_seg=128, mat=orbit_mat)

        # Orbit pivot empty
        orbit_pivot = bpy.data.objects.new(f"Ch1_OrbitPivot_{pname}", None)
        orbit_pivot.location = origin
        link_obj(orbit_pivot, col)
        _animate_z_rotation(orbit_pivot, revs)
        # Offset start phase cleanly via a child phase empty
        phase_pivot = bpy.data.objects.new(f"Ch1_Phase_{pname}", None)
        phase_pivot.parent = orbit_pivot
        phase_pivot.rotation_euler = (0.0, 0.0, math.radians(start_deg))
        link_obj(phase_pivot, col)

        tilt_pivot, sphere = _create_planet_with_tilt_and_axis(
            col,
            f"Ch1_{pname}",
            radius,
            tilt_deg,
            pmat,
            axis_mat,
            location=(orbit_r, 0.0, 0.0),
            parent=phase_pivot,
        )

        # Label floating above planet, billboarded toward Cam_01 so always upright & legible
        lbl = create_text_label(
            col,
            f"Ch1_Label_{pname}",
            f"{pname.upper()} ({au_txt})",
            (orbit_r, 0.0, radius + 0.85),
            size=0.40,
            mat=label_mat,
            rot=(math.radians(65), 0, 0),
            parent=phase_pivot,
        )
        c_rot = lbl.constraints.new("COPY_ROTATION")
        c_rot.target = cam1

        # Special features
        if pname == "Earth":
            atmo_mat = make_fresnel_atmosphere_mat("Ch1_EarthAtmo", (0.2, 0.6, 1.0, 1.0), strength=2.2, power=3.0)
            atmo = create_uv_sphere(col, "Ch1_EarthAtmo", radius * 1.09, (0, 0, 0), segments=32, rings=16, mat=atmo_mat)
            atmo.parent = tilt_pivot

            moon_pivot = bpy.data.objects.new("Ch1_EarthMoonPivot", None)
            moon_pivot.location = (orbit_r, 0.0, 0.0)
            moon_pivot.parent = phase_pivot
            link_obj(moon_pivot, col)
            _animate_z_rotation(moon_pivot, 4.0)
            create_uv_sphere(col, "Ch1_EarthMoon", 0.13, (0.98, 0.0, 0.05), segments=24, rings=12, mat=moon_mat).parent = moon_pivot

            # Velocity & Gravity centripetal force vector callout on Earth!
            v_arr = create_arrow(col, "Ch1_Earth_VelocityVec", (orbit_r, 0.0, 0.0), (orbit_r, 2.2, 0.0), 0.045, 0.12, 0.3, mat=vel_mat)
            v_arr.parent = phase_pivot
            g_arr = create_arrow(col, "Ch1_Earth_GravityVec", (orbit_r, 0.0, 0.0), (orbit_r - 2.0, 0.0, 0.0), 0.045, 0.12, 0.3, mat=grav_mat)
            g_arr.parent = phase_pivot
            v_lbl = create_text_label(col, "Ch1_Vec_v", "v (Velocity)", (orbit_r, 2.75, 0.35), 0.34, vel_mat, rot=(math.radians(65), 0, 0), parent=phase_pivot)
            v_lbl.constraints.new("COPY_ROTATION").target = cam1
            g_lbl = create_text_label(col, "Ch1_Vec_Fg", "Fg (Gravity)", (orbit_r - 2.2, -0.45, 0.35), 0.34, grav_mat, rot=(math.radians(65), 0, 0), parent=phase_pivot)
            g_lbl.constraints.new("COPY_ROTATION").target = cam1

        elif pname == "Saturn":
            ring_outer = create_flat_annulus(col, "Ch1_SaturnRings", radius * 1.32, radius * 2.35, (0, 0, 0), segments=96, mat=saturn_ring_mat)
            ring_outer.parent = tilt_pivot
        elif pname == "Uranus":
            u_ring = create_flat_annulus(col, "Ch1_UranusRing", radius * 1.45, radius * 1.78, (0, 0, 0), segments=64, mat=uranus_ring_mat)
            u_ring.parent = tilt_pivot

    # Asteroid Belt between Mars (11.4) and Jupiter (16.8)
    rng = random.Random(42)
    ast_mat = make_matte_or_metal_mat("Ch1_AsteroidMat", (0.34, 0.32, 0.30, 1.0), roughness=0.85)
    ast_mesh = bpy.data.meshes.new("Ch1_AsteroidBelt_Mesh")
    bm = bmesh.new()
    for _ in range(130):
        ang = rng.uniform(0, 2.0 * math.pi)
        rad = rng.uniform(13.1, 14.7)
        z = rng.uniform(-0.32, 0.32)
        sz = rng.uniform(0.05, 0.14)
        pos = Vector((rad * math.cos(ang), rad * math.sin(ang), z))
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=sz, matrix=Matrix.Translation(pos))
    bm.to_mesh(ast_mesh)
    bm.free()
    ast_obj = bpy.data.objects.new("Ch1_AsteroidBelt", ast_mesh)
    ast_obj.location = origin
    link_obj(ast_obj, col)
    ast_obj.data.materials.append(ast_mat)
    _animate_z_rotation(ast_obj, 0.35)

    # Textbook Plaque
    create_textbook_plaque(
        col,
        "Ch1_Plaque",
        origin + Vector((0.0, 32.0, 10.5)),
        "CHAPTER 01  •  ORBITAL MECHANICS",
        "Solar System & Kepler's Laws",
        "T^2 = (4 * pi^2 / GM) * a^3    |    v = sqrt(GM / r)",
        [
            "• Inner planets orbit faster due to stronger solar gravitational pull.",
            "• Centripetal gravity (Fg) acts perpendicular to orbital velocity (v).",
            "• Habitable Zone (0.95–1.37 AU) supports liquid water on Earth.",
        ],
        accent_mat=accent_blue,
        width=28.0,
        height=7.6,
    )

    return cam1


# ==============================================================================
# CHAPTER 2: PLANET COMPARISON & GRAVITY LAB (X = 120)
# ==============================================================================
def build_chapter_2_gravity_lab(cx=120.0):
    col = get_or_create_collection("02_Gravity_Jump_Lab")
    origin = Vector((cx, 0.0, 0.0))

    accent_teal = make_emissive_mat("Ch2_AccentTeal", PALETTE["teal"], strength=2.6)
    platform_mat = make_matte_or_metal_mat("Ch2_Platform", (0.03, 0.06, 0.14, 1.0), roughness=0.4, metallic=0.25)
    ruler_mat = make_emissive_mat("Ch2_RulerMat", PALETTE["sky_cyan"], strength=1.8)
    white_mat = make_emissive_mat("Ch2_WhiteText", PALETTE["white"], strength=2.0)
    amber_mat = make_emissive_mat("Ch2_AmberMat", PALETTE["amber"], strength=2.8)
    glass_mat = make_translucent_mat("Ch2_GlassCol", (0.15, 0.55, 0.95, 1.0), alpha=0.14, emission_strength=0.45)
    grav_vec_mat = make_emissive_mat("Ch2_GravVec", PALETTE["crimson"], strength=2.5)

    add_chapter_light(col, "Ch2_KeyLight", origin + Vector((0.0, -18.0, 18.0)), energy=3200.0, size=22.0)
    add_chapter_light(col, "Ch2_RimLight", origin + Vector((0.0, 14.0, 16.0)), energy=1800.0, size=20.0, color=(0.55, 0.80, 1.0))

    # Base Lab Platform
    create_box(col, "Ch2_LabPlatform", (34.0, 20.0, 0.6), origin + Vector((0.0, 0.0, -0.3)), bevel=0.12, mat=platform_mat)

    # --- SECTION A (Front Row): Side-by-Side Planetary Radius Scale Comparison ---
    scale_y = -5.6
    # Metric ruler bar behind scale lineup
    create_box(col, "Ch2_ScaleBar", (29.0, 0.35, 0.25), origin + Vector((0.0, scale_y + 1.8, 0.12)), bevel=0.04, mat=ruler_mat)
    create_text_label(col, "Ch2_ScaleTitle", "PLANETARY RADIUS COMPARISON (Scaled to Earth = 0.45m)", origin + Vector((-13.5, scale_y - 3.6, 0.35)), 0.50, white_mat, align_x="LEFT", rot=(math.radians(52), 0, 0))

    # (name, visual_radius, ratio_str, x_offset, mat)
    scale_planets = [
        ("Mercury", 0.17, "0.38 R_E", -12.0, make_procedural_planet_mat("Ch2_Merc", (0.3, 0.29, 0.28, 1), (0.55, 0.53, 0.5, 1))),
        ("Mars", 0.24, "0.53 R_E", -9.8, make_procedural_planet_mat("Ch2_Mars", (0.5, 0.14, 0.05, 1), (0.82, 0.32, 0.14, 1))),
        ("Venus", 0.43, "0.95 R_E", -7.4, make_procedural_planet_mat("Ch2_Ven", (0.7, 0.48, 0.2, 1), (0.9, 0.76, 0.45, 1), band_z=0.3)),
        ("Earth", 0.45, "1.00 R_E", -4.8, make_procedural_planet_mat("Ch2_Ear", (0.04, 0.2, 0.7, 1), (0.12, 0.5, 0.18, 1), col_c=(0.9, 0.95, 1, 1))),
        ("Neptune", 1.15, "3.88 R_E", -1.2, make_procedural_planet_mat("Ch2_Nep", (0.05, 0.16, 0.65, 1), (0.18, 0.46, 0.96, 1), band_z=0.7)),
        ("Uranus", 1.20, "4.01 R_E", 2.4, make_procedural_planet_mat("Ch2_Ura", (0.2, 0.6, 0.7, 1), (0.48, 0.85, 0.92, 1), band_z=0.5)),
        ("Saturn", 2.25, "9.45 R_E", 7.2, make_procedural_planet_mat("Ch2_Sat", (0.65, 0.52, 0.28, 1), (0.9, 0.78, 0.52, 1), band_z=1.0)),
        ("Jupiter", 2.65, "11.2 R_E", 12.6, make_procedural_planet_mat("Ch2_Jup", (0.56, 0.32, 0.15, 1), (0.86, 0.68, 0.48, 1), col_c=(0.94, 0.88, 0.8, 1), band_z=1.3)),
    ]

    for name, r, ratio, x_off, mat in scale_planets:
        px = origin.x + x_off
        py = origin.y + scale_y
        create_uv_sphere(col, f"Ch2_Scale_{name}", r, (px, py, r + 0.05), segments=40, rings=20, mat=mat)
        if name == "Saturn":
            ring = create_flat_annulus(col, "Ch2_Scale_SaturnRing", r * 1.25, r * 1.85, (px, py, r + 0.05), mat=make_translucent_mat("Ch2_SatRing", (0.85, 0.76, 0.58, 1.0), alpha=0.45))
            ring.rotation_euler = (math.radians(18), 0, 0)
        create_text_label(col, f"Ch2_ScaleLbl_{name}", f"{name}\n{ratio}", (px, py - r - 0.55, 0.55), 0.36, white_mat, rot=(math.radians(60), 0, 0))

    # --- SECTION B (Back Row): Gravity & Jump Height Columns (m = 60 kg, v0 = 3.13 m/s -> Earth h = 0.50 m) ---
    # Visual vertical scale: 1 real meter of jump height = 2.15 Blender meters (so Moon 3.03m -> 6.51m tall!)
    jump_y = 4.4
    height_scale = 2.15
    # (planet, g_val, weight_N, jump_m, x_off, sphere_mat, arrow_len)
    jump_specs = [
        ("MOON", 1.62, 97, 3.03, -10.5, make_procedural_planet_mat("Ch2_JumpMoon", (0.35, 0.35, 0.38, 1), (0.65, 0.65, 0.68, 1)), 0.55),
        ("MARS", 3.72, 223, 1.32, -3.5, make_procedural_planet_mat("Ch2_JumpMars", (0.5, 0.14, 0.05, 1), (0.84, 0.32, 0.12, 1)), 1.05),
        ("EARTH", 9.81, 589, 0.50, 3.5, make_procedural_planet_mat("Ch2_JumpEarth", (0.04, 0.2, 0.7, 1), (0.12, 0.5, 0.18, 1)), 2.05),
        ("JUPITER", 24.79, 1487, 0.20, 10.5, make_procedural_planet_mat("Ch2_JumpJup", (0.56, 0.32, 0.15, 1), (0.86, 0.68, 0.48, 1), band_z=1.3), 3.45),
    ]

    for pname, g_val, weight_n, jump_m, x_off, pmat, vec_len in jump_specs:
        col_x = origin.x + x_off
        col_y = origin.y + jump_y
        col_h = 7.4
        base_z = 0.9

        # Base plinth + world mini globe
        create_box(col, f"Ch2_ColBase_{pname}", (3.4, 3.4, 0.5), (col_x, col_y, 0.25), bevel=0.06, mat=platform_mat)
        create_uv_sphere(col, f"Ch2_ColGlobe_{pname}", 0.55, (col_x - 1.05, col_y - 1.05, 0.95), segments=28, rings=14, mat=pmat)

        # Translucent test chamber cylinder
        create_cylinder(col, f"Ch2_Chamber_{pname}", 1.15, 1.15, col_h, (col_x, col_y, base_z + col_h * 0.5), segments=32, mat=glass_mat)

        # Tick marks at 1m, 2m, 3m
        for meter in (1, 2, 3):
            mz = base_z + meter * height_scale
            if mz < base_z + col_h:
                create_torus_ring(col, f"Ch2_Tick_{pname}_{meter}m", 1.17, 0.025, (col_x, col_y, mz), major_seg=48, mat=ruler_mat)
                create_text_label(col, f"Ch2_TickLbl_{pname}_{meter}m", f"{meter}m", (col_x + 1.45, col_y, mz), 0.34, ruler_mat, align_x="LEFT")

        # Max Jump Height Marker Ring
        max_z = base_z + jump_m * height_scale
        create_torus_ring(col, f"Ch2_MaxRing_{pname}", 1.24, 0.05, (col_x, col_y, max_z), major_seg=48, mat=amber_mat)

        # Animated Jumping Test Mass (60 kg probe)
        jumper = create_uv_sphere(col, f"Ch2_Jumper_{pname}", 0.34, (col_x, col_y, base_z + 0.34), segments=28, rings=16, mat=amber_mat)
        # Parabolic jump cycles over frames 1..240 (two bounces)
        peak_z = max_z
        start_z = base_z + 0.34
        for cycle_start, cycle_mid, cycle_end in [(1, 60, 120), (120, 180, 240)]:
            jumper.location = (col_x, col_y, start_z)
            jumper.keyframe_insert(data_path="location", index=2, frame=cycle_start)
            jumper.location = (col_x, col_y, peak_z)
            jumper.keyframe_insert(data_path="location", index=2, frame=cycle_mid)
            jumper.location = (col_x, col_y, start_z)
            jumper.keyframe_insert(data_path="location", index=2, frame=cycle_end)
        for fc in _iter_fcurves(jumper):
            for kp in fc.keyframe_points:
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"

        # Gravity Force Vector Arrow beside chamber (scaled proportionally to g)
        arr_top = base_z + 4.2
        create_arrow(col, f"Ch2_FgVec_{pname}", (col_x - 1.65, col_y, arr_top), (col_x - 1.65, col_y, arr_top - vec_len), 0.07, 0.18, 0.38, mat=grav_vec_mat)
        create_text_label(col, f"Ch2_FgLbl_{pname}", f"Fg={weight_n}N", (col_x - 1.75, col_y, arr_top + 0.4), 0.34, grav_vec_mat)

        # Column Header Readout
        create_text_label(
            col,
            f"Ch2_Readout_{pname}",
            f"{pname}\ng = {g_val:.2f} m/s^2\nJump = {jump_m:.2f} m",
            (col_x, col_y, base_z + col_h + 1.1),
            0.42,
            white_mat,
        )

    # Textbook Plaque
    create_textbook_plaque(
        col,
        "Ch2_Plaque",
        origin + Vector((0.0, 13.5, 13.6)),
        "CHAPTER 02  •  GRAVITY & SCALE LAB",
        "Weight, Free-Fall & Planetary Scale",
        "g = GM / R^2    |    W = m * g    |    h_max = v0^2 / (2g)",
        [
            "• Mass (60 kg) stays constant everywhere, while Weight (W = m*g) changes.",
            "• With identical takeoff velocity (v0 = 3.13 m/s), jump height h ~ 1/g.",
            "• Moon jump (3.03 m) is 6x Earth (0.50 m); Jupiter (0.20 m) is 2.5x lower.",
        ],
        accent_mat=accent_teal,
        width=26.0,
        height=7.0,
    )

    return create_camera(col, "Cam_02_Gravity_Lab", origin + Vector((0.0, -34.5, 14.5)), origin + Vector((0.0, 1.5, 6.4)), lens=31.0)


# ==============================================================================
# CHAPTER 3: SOLAR & LUNAR ECLIPSES (X = 240)
# ==============================================================================
def build_chapter_3_eclipses(cx=240.0):
    col = get_or_create_collection("03_Eclipse_Geometry")
    origin = Vector((cx, 0.0, 0.0))

    accent_amber = make_emissive_mat("Ch3_AccentAmber", PALETTE["amber"], strength=2.6)
    sun_mat = make_sun_mat("Ch3_SunMat")
    earth_mat = make_procedural_planet_mat("Ch3_EarthMat", (0.03, 0.2, 0.7, 1), (0.12, 0.48, 0.16, 1), col_c=(0.9, 0.95, 1, 1))
    moon_mat = make_procedural_planet_mat("Ch3_MoonMat", (0.35, 0.35, 0.37, 1), (0.65, 0.65, 0.68, 1), scale=8.0)
    blood_moon_mat = make_procedural_planet_mat("Ch3_BloodMoon", (0.42, 0.06, 0.02, 1), (0.85, 0.20, 0.05, 1), scale=7.0, emission=0.45)

    umbra_mat = make_translucent_mat("Ch3_UmbraCone", (0.04, 0.02, 0.12, 1.0), alpha=0.58, emission_strength=0.18)
    penumbra_mat = make_translucent_mat("Ch3_PenumbraCone", (0.35, 0.55, 0.95, 1.0), alpha=0.14, emission_strength=0.55)
    ray_mat = make_emissive_mat("Ch3_LightRay", PALETTE["gold"], strength=2.2)
    white_mat = make_emissive_mat("Ch3_TextWhite", PALETTE["white"], strength=2.0)
    cyan_mat = make_emissive_mat("Ch3_TextCyan", PALETTE["sky_cyan"], strength=2.0)

    add_chapter_light(col, "Ch3_KeyLight", origin + Vector((0.0, -22.0, 16.0)), energy=3200.0, size=22.0)

    # --- TIER 1 (Upper, Z = 7.5): SOLAR ECLIPSE (Sun -> Moon -> Earth) ---
    z_sol = 7.5
    sun_x = origin.x - 13.0
    moon_x = origin.x + 1.5
    earth_x = origin.x + 11.5

    create_uv_sphere(col, "Ch3_Solar_Sun", 2.4, (sun_x, 0.0, z_sol), segments=48, rings=24, mat=sun_mat)
    create_uv_sphere(col, "Ch3_Solar_Moon", 0.52, (moon_x, 0.0, z_sol), segments=32, rings=16, mat=moon_mat)
    create_uv_sphere(col, "Ch3_Solar_Earth", 1.35, (earth_x, 0.0, z_sol), segments=40, rings=20, mat=earth_mat)

    # Umbra Cone: converges from Moon (r=0.52 at x=moon_x) to Earth surface (r=0.08 at x=earth_x - 1.35)
    u_len = (earth_x - 1.25) - moon_x
    u_cone = create_cylinder(col, "Ch3_Solar_Umbra", 0.52, 0.08, u_len, (moon_x + u_len * 0.5, 0.0, z_sol), segments=48, mat=umbra_mat)
    u_cone.rotation_euler = (0.0, math.radians(90), 0.0)

    # Penumbra Cone: diverges from Moon (r=0.52) to Earth (r=1.55)
    p_len = (earth_x + 0.2) - moon_x
    p_cone = create_cylinder(col, "Ch3_Solar_Penumbra", 0.52, 1.55, p_len, (moon_x + p_len * 0.5, 0.0, z_sol), segments=48, mat=penumbra_mat)
    p_cone.rotation_euler = (0.0, math.radians(90), 0.0)

    # Tangent Optical Light Rays (Sun top/bottom -> Moon -> Earth)
    for sign in (1, -1):
        create_arrow(col, f"Ch3_SolRay_Top{sign}", (sun_x, 0.0, z_sol + sign * 2.3), (earth_x - 1.25, 0.0, z_sol + sign * 0.08), 0.03, 0.09, 0.25, mat=ray_mat)
        create_arrow(col, f"Ch3_SolRay_Cross{sign}", (sun_x, 0.0, z_sol - sign * 2.3), (earth_x, 0.0, z_sol + sign * 1.55), 0.025, 0.08, 0.22, mat=ray_mat)

    create_text_label(col, "Ch3_Solar_Title", "1. SOLAR ECLIPSE  (Sun -> Moon -> Earth)", (origin.x, -0.5, z_sol + 3.2), 0.58, white_mat)
    create_text_label(col, "Ch3_Solar_UmbraLbl", "UMBRA\n(Total Eclipse)", (moon_x + u_len * 0.52, -0.8, z_sol - 1.35), 0.38, cyan_mat)
    create_text_label(col, "Ch3_Solar_PenLbl", "PENUMBRA\n(Partial Eclipse)", (earth_x - 1.5, -1.2, z_sol + 1.85), 0.36, cyan_mat)

    # --- TIER 2 (Lower, Z = 1.6): LUNAR ECLIPSE (Sun -> Earth -> Moon) ---
    z_lun = 1.6
    e2_x = origin.x + 1.5
    m2_x = origin.x + 10.5

    create_uv_sphere(col, "Ch3_Lunar_Sun", 2.4, (sun_x, 0.0, z_lun), segments=48, rings=24, mat=sun_mat)
    create_uv_sphere(col, "Ch3_Lunar_Earth", 1.35, (e2_x, 0.0, z_lun), segments=40, rings=20, mat=earth_mat)
    moon_lun = create_uv_sphere(col, "Ch3_Lunar_BloodMoon", 0.48, (m2_x, 0.0, z_lun), segments=32, rings=16, mat=blood_moon_mat)

    # Earth's Umbra converging past Moon
    lu_len = 11.5
    lu_cone = create_cylinder(col, "Ch3_Lunar_Umbra", 1.35, 0.25, lu_len, (e2_x + lu_len * 0.5, 0.0, z_lun), segments=48, mat=umbra_mat)
    lu_cone.rotation_euler = (0.0, math.radians(90), 0.0)

    # Earth's Penumbra diverging past Moon
    lp_len = 11.5
    lp_cone = create_cylinder(col, "Ch3_Lunar_Penumbra", 1.35, 2.55, lp_len, (e2_x + lp_len * 0.5, 0.0, z_lun), segments=48, mat=penumbra_mat)
    lp_cone.rotation_euler = (0.0, math.radians(90), 0.0)

    # Inclined Lunar Orbit Ring (5.1 deg tilt visualization)
    orb_ring = create_torus_ring(col, "Ch3_Lunar_OrbitRing", 9.0, 0.04, (e2_x, 0.0, z_lun), major_seg=96, mat=cyan_mat)
    orb_ring.rotation_euler = (math.radians(5.1), 0.0, 0.0)

    # Animate Blood Moon subtle bobbing/traversal across totality zone
    moon_lun.location = (m2_x, -1.6, z_lun - 0.14)
    moon_lun.keyframe_insert(data_path="location", frame=1)
    moon_lun.location = (m2_x, 0.0, z_lun)
    moon_lun.keyframe_insert(data_path="location", frame=120)
    moon_lun.location = (m2_x, 1.6, z_lun + 0.14)
    moon_lun.keyframe_insert(data_path="location", frame=240)

    create_text_label(col, "Ch3_Lunar_Title", "2. LUNAR ECLIPSE  (Sun -> Earth -> Moon)", (origin.x, -0.5, z_lun - 2.55), 0.58, white_mat)
    create_text_label(col, "Ch3_BloodMoonLbl", "BLOOD MOON (Rayleigh Scattering in Umbra)", (m2_x + 0.3, -0.8, z_lun - 1.65), 0.36, accent_amber)
    create_text_label(col, "Ch3_TiltLbl", "5.1 deg Lunar Orbital Tilt", (e2_x + 4.5, -2.5, z_lun + 1.9), 0.35, cyan_mat)

    # Textbook Plaque
    create_textbook_plaque(
        col,
        "Ch3_Plaque",
        origin + Vector((0.0, 8.0, 15.8)),
        "CHAPTER 03  •  CELESTIAL GEOMETRY & OPTICS",
        "Solar & Lunar Eclipses",
        "Syzygy Alignment  |  Umbra (Total)  vs  Penumbra (Partial)",
        [
            "• Solar Eclipse: Moon casts a small Umbra onto Earth during New Moon.",
            "• Lunar Eclipse: Earth's Umbra engulfs the Full Moon; red light refracts in.",
            "• Moon's 5.1 deg orbital tilt prevents eclipses every single month.",
        ],
        accent_mat=accent_amber,
        width=26.0,
        height=6.8,
    )

    return create_camera(col, "Cam_03_Eclipses", origin + Vector((0.0, -34.5, 8.8)), origin + Vector((0.0, 0.0, 7.6)), lens=32.0)


# ==============================================================================
# CHAPTER 4: BLACK HOLE & SPACETIME CURVATURE (X = 360)
# ==============================================================================
def build_chapter_4_black_hole(cx=360.0):
    col = get_or_create_collection("04_Black_Hole_Spacetime")
    origin = Vector((cx, 0.0, 3.5))

    accent_blue = make_emissive_mat("Ch4_AccentBlue", PALETTE["sky_cyan"], strength=2.6)
    white_mat = make_emissive_mat("Ch4_White", PALETTE["white"], strength=2.0)
    cyan_mat = make_emissive_mat("Ch4_Cyan", PALETTE["sky_cyan"], strength=2.4)
    amber_mat = make_emissive_mat("Ch4_Amber", PALETTE["amber"], strength=2.4)

    add_chapter_light(col, "Ch4_KeyLight", origin + Vector((0.0, -18.0, 15.0)), energy=2400.0, size=20.0)

    # 1. Warped Spacetime Funnel Grid (64x64 procedural bmesh)
    grid_mesh = bpy.data.meshes.new("Ch4_SpacetimeGrid_Mesh")
    bm = bmesh.new()
    n_div = 60
    half_w = 13.5
    verts_grid = []
    for iy in range(n_div + 1):
        row = []
        y = -half_w + (2.0 * half_w * iy / n_div)
        for ix in range(n_div + 1):
            x = -half_w + (2.0 * half_w * ix / n_div)
            r = math.hypot(x, y)
            # Schwarzschild-like gravity well potential depression
            z = -8.2 / math.sqrt(r * r + 1.9) + 0.55
            v = bm.verts.new((x, y, z))
            row.append(v)
        verts_grid.append(row)

    for iy in range(n_div):
        for ix in range(n_div):
            bm.faces.new((
                verts_grid[iy][ix],
                verts_grid[iy][ix + 1],
                verts_grid[iy + 1][ix + 1],
                verts_grid[iy + 1][ix],
            ))
    bm.to_mesh(grid_mesh)
    bm.free()

    # Wireframe + Translucent Spacetime Material
    st_obj = bpy.data.objects.new("Ch4_Spacetime_Funnel", grid_mesh)
    st_obj.location = origin
    link_obj(st_obj, col)
    set_smooth(st_obj)

    # Orthogonal Coordinate Grid Shader (clean square Einsteinian lines, no diagonal triangles)
    st_mat = bpy.data.materials.new("Ch4_SpacetimeGridMat")
    st_mat.use_nodes = True
    nodes = st_mat.node_tree.nodes
    links = st_mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nodes.new("ShaderNodeMixShader")
    transp = nodes.new("ShaderNodeBsdfTransparent")
    em = nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.04, 0.58, 1.0, 1.0)
    em.inputs["Strength"].default_value = 2.6

    tex = nodes.new("ShaderNodeTexCoord")
    brick = nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 1.6
    brick.inputs["Mortar Size"].default_value = 0.045
    brick.inputs["Mortar Smooth"].default_value = 0.05
    brick.inputs["Brick Width"].default_value = 1.0
    brick.inputs["Row Height"].default_value = 1.0
    # Mortar = 1 (grid lines), Brick = 0 (transparent cells)
    brick.inputs["Color1"].default_value = (0.0, 0.0, 0.0, 1.0)
    brick.inputs["Color2"].default_value = (0.0, 0.0, 0.0, 1.0)
    brick.inputs["Mortar"].default_value = (1.0, 1.0, 1.0, 1.0)

    links.new(tex.outputs["Object"], brick.inputs["Vector"])
    links.new(brick.outputs["Fac"], mix_sh.inputs["Fac"])
    links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    links.new(em.outputs["Emission"], mix_sh.inputs[2])
    links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    if hasattr(st_mat, "blend_method"):
        st_mat.blend_method = "BLEND"
    st_obj.data.materials.append(st_mat)

    # 2. Event Horizon (Pure zero-reflection black hole)
    eh_mat = bpy.data.materials.new("Ch4_EventHorizonMat")
    eh_mat.use_nodes = True
    eh_nodes = eh_mat.node_tree.nodes
    eh_links = eh_mat.node_tree.links
    eh_nodes.clear()
    eh_out = eh_nodes.new("ShaderNodeOutputMaterial")
    eh_holdout = eh_nodes.new("ShaderNodeBsdfDiffuse")
    eh_holdout.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    eh_links.new(eh_holdout.outputs["BSDF"], eh_out.inputs["Surface"])

    bh_center = origin + Vector((0.0, 0.0, -0.35))
    create_uv_sphere(col, "Ch4_EventHorizon", 1.55, bh_center, segments=64, rings=32, mat=eh_mat)

    # 3. Photon Sphere (1.5 Rs glowing thin rim)
    ps_mat = make_emissive_mat("Ch4_PhotonSphere", (1.0, 0.85, 0.45, 1.0), strength=4.2)
    create_torus_ring(col, "Ch4_PhotonSphere_Eq", 2.15, 0.045, bh_center, major_seg=96, mat=ps_mat)
    lensing_ring = create_torus_ring(col, "Ch4_Einstein_Halo", 2.35, 0.055, bh_center, major_seg=96, mat=ps_mat)
    lensing_ring.rotation_euler = (math.radians(82), 0.0, 0.0)

    # 4. Swirling Accretion Disk (flat disk with turbulent spiral emission)
    disk_mat = bpy.data.materials.new("Ch4_AccretionDiskMat")
    disk_mat.use_nodes = True
    dn = disk_mat.node_tree.nodes
    dl = disk_mat.node_tree.links
    dn.clear()
    d_out = dn.new("ShaderNodeOutputMaterial")
    d_mix = dn.new("ShaderNodeMixShader")
    d_transp = dn.new("ShaderNodeBsdfTransparent")
    d_em = dn.new("ShaderNodeEmission")
    d_em.inputs["Strength"].default_value = 5.5

    tex = dn.new("ShaderNodeTexCoord")
    wave = dn.new("ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.rings_direction = "Z"
    wave.inputs["Scale"].default_value = 2.4
    wave.inputs["Distortion"].default_value = 5.5
    wave.inputs["Detail"].default_value = 6.0

    ramp = dn.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.15
    ramp.color_ramp.elements[0].color = (0.65, 0.08, 0.01, 1.0)
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = (1.0, 0.52, 0.06, 1.0)
    e_inner = ramp.color_ramp.elements.new(0.88)
    e_inner.color = (1.0, 0.94, 0.72, 1.0)

    alpha_ramp = dn.new("ShaderNodeValToRGB")
    alpha_ramp.color_ramp.elements[0].position = 0.12
    alpha_ramp.color_ramp.elements[0].color = (0.18, 0.18, 0.18, 1.0)
    alpha_ramp.color_ramp.elements[1].position = 0.78
    alpha_ramp.color_ramp.elements[1].color = (0.95, 0.95, 0.95, 1.0)

    dl.new(tex.outputs["Object"], wave.inputs["Vector"])
    dl.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    dl.new(wave.outputs["Fac"], alpha_ramp.inputs["Fac"])
    dl.new(ramp.outputs["Color"], d_em.inputs["Color"])
    dl.new(alpha_ramp.outputs["Color"], d_mix.inputs["Fac"])
    dl.new(d_transp.outputs["BSDF"], d_mix.inputs[1])
    dl.new(d_em.outputs["Emission"], d_mix.inputs[2])
    dl.new(d_mix.outputs["Shader"], d_out.inputs["Surface"])
    if hasattr(disk_mat, "blend_method"):
        disk_mat.blend_method = "BLEND"

    disk = create_flat_annulus(col, "Ch4_AccretionDisk", 2.4, 8.2, bh_center, segments=128, mat=disk_mat)
    disk.rotation_euler = (math.radians(6), 0.0, 0.0)
    _animate_z_rotation(disk, 2.0)

    # 5. Relativistic Polar Jets (+Z and -Z)
    jet_mat = make_translucent_mat("Ch4_RelativisticJet", (0.28, 0.65, 1.0, 1.0), alpha=0.28, emission_strength=3.2)
    create_cylinder(col, "Ch4_Jet_North", 0.16, 0.95, 5.2, bh_center + Vector((0, 0, 3.8)), segments=32, mat=jet_mat)
    create_cylinder(col, "Ch4_Jet_South", 0.95, 0.16, 5.2, bh_center + Vector((0, 0, -3.8)), segments=32, mat=jet_mat)

    # Callout Arrows & Labels
    create_arrow(col, "Ch4_Ptr_EH", bh_center + Vector((-4.8, -1.5, 2.2)), bh_center + Vector((-1.4, -0.4, 0.4)), 0.03, 0.09, 0.25, mat=white_mat)
    create_text_label(col, "Ch4_Lbl_EH", "EVENT HORIZON\n(Rs = 2GM/c^2)", bh_center + Vector((-5.2, -1.5, 2.6)), 0.42, white_mat, align_x="RIGHT")

    create_text_label(col, "Ch4_Lbl_Disk", "ACCRETION DISK\n(Superheated Plasma)", bh_center + Vector((6.8, -1.0, 1.8)), 0.42, amber_mat, align_x="LEFT")
    create_text_label(col, "Ch4_Lbl_Jet", "RELATIVISTIC JET", bh_center + Vector((0.8, 0.0, 5.8)), 0.40, cyan_mat, align_x="LEFT")
    create_text_label(col, "Ch4_Lbl_Grid", "SPACETIME CURVATURE WELL", origin + Vector((-8.5, -9.5, -0.8)), 0.42, cyan_mat, align_x="LEFT")

    # Textbook Plaque
    create_textbook_plaque(
        col,
        "Ch4_Plaque",
        origin + Vector((0.0, 14.5, 10.6)),
        "CHAPTER 04  •  GENERAL RELATIVITY",
        "Black Holes & Spacetime Curvature",
        "Rs = 2GM / c^2    |    r_photon = 1.5 * Rs",
        [
            "• Massive singularities curve the 4D spacetime manifold into a deep well.",
            "• Event Horizon (Rs): escape velocity equals speed of light (c).",
            "• Photon Sphere: unstable circular orbits where gravity bends light rays.",
        ],
        accent_mat=accent_blue,
        width=26.0,
        height=7.0,
    )

    return create_camera(col, "Cam_04_Black_Hole", origin + Vector((0.0, -30.5, 10.2)), origin + Vector((0.0, 1.0, 2.6)), lens=31.0)


# ==============================================================================
# CHAPTER 5: INTERACTIVE PLANET CREATOR & EXOPLANET RIG (X = 480)
# ==============================================================================
def build_chapter_5_planet_creator(cx=480.0):
    col = get_or_create_collection("05_Planet_Creator_Rig")
    origin = Vector((cx, 0.0, 0.0))

    accent_amber = make_emissive_mat("Ch5_AccentAmber", PALETTE["amber"], strength=2.6)
    cyan_mat = make_emissive_mat("Ch5_Cyan", PALETTE["sky_cyan"], strength=2.2)
    white_mat = make_emissive_mat("Ch5_White", PALETTE["white"], strength=2.0)
    plinth_mat = make_matte_or_metal_mat("Ch5_Plinth", (0.03, 0.06, 0.14, 1.0), roughness=0.35, metallic=0.3)

    add_chapter_light(col, "Ch5_KeyLight", origin + Vector((-6.0, -18.0, 15.0)), energy=3000.0, size=18.0)
    add_chapter_light(col, "Ch5_BackLight", origin + Vector((8.0, 12.0, 12.0)), energy=1800.0, size=16.0, color=(0.45, 0.78, 1.0))

    # --- Interactive Controller Empty with Custom RNA Properties ---
    ctrl = bpy.data.objects.new("Planet_Creator_Controller", None)
    ctrl.location = origin + Vector((-2.5, 0.0, 4.2))
    link_obj(ctrl, col)
    ctrl["planet_scale"] = 1.0
    ctrl["axial_tilt_deg"] = 23.5
    ctrl["atmosphere_density"] = 2.4
    ctrl["has_rings"] = 1
    ctrl["planet_density_rel"] = 1.0
    ctrl["planet_biome"] = "TERRESTRIAL"

    # Outer Holographic Gimbal Ring (stationary frame)
    gimbal_outer = create_torus_ring(col, "Ch5_Gimbal_Outer", 4.15, 0.045, ctrl.location, major_seg=96, mat=cyan_mat)
    gimbal_outer.rotation_euler = (math.radians(90), 0.0, 0.0)
    create_torus_ring(col, "Ch5_Gimbal_Equatorial", 4.45, 0.035, ctrl.location, major_seg=96, mat=make_emissive_mat("Ch5_GimbalBlue", PALETTE["royal_blue"], 1.8))

    # Tilt Pivot driven by ctrl["axial_tilt_deg"]
    tilt_pivot = bpy.data.objects.new("Ch5_Hero_TiltPivot", None)
    tilt_pivot.parent = ctrl
    link_obj(tilt_pivot, col)
    drv_tilt = tilt_pivot.driver_add("rotation_euler", 0).driver
    var_t = drv_tilt.variables.new()
    var_t.name = "tilt"
    var_t.targets[0].id = ctrl
    var_t.targets[0].data_path = '["axial_tilt_deg"]'
    drv_tilt.expression = "radians(tilt)"

    # Spin Pivot animated over 240 frames
    spin_pivot = bpy.data.objects.new("Ch5_Hero_SpinPivot", None)
    spin_pivot.parent = tilt_pivot
    link_obj(spin_pivot, col)
    _animate_z_rotation(spin_pivot, 2.0)

    # Scale driver helper
    def _bind_scale(target_obj):
        for idx in range(3):
            drv = target_obj.driver_add("scale", idx).driver
            v = drv.variables.new()
            v.name = "s"
            v.targets[0].id = ctrl
            v.targets[0].data_path = '["planet_scale"]'
            drv.expression = "max(0.35, min(2.0, s))"

    # Hero Planet Surface (Terrestrial default, customizable via N-Panel presets)
    hero_mat = make_procedural_planet_mat(
        "Ch5_HeroPlanetMat",
        (0.03, 0.22, 0.72, 1.0),
        (0.14, 0.52, 0.20, 1.0),
        col_c=(0.92, 0.96, 1.0, 1.0),
        scale=3.8,
    )
    hero_planet = create_uv_sphere(col, "Ch5_Hero_Planet", 2.35, (0, 0, 0), segments=64, rings=32, mat=hero_mat)
    hero_planet.parent = spin_pivot
    _bind_scale(hero_planet)

    # Atmosphere Fresnel Shell
    atmo_mat = make_fresnel_atmosphere_mat("Ch5_HeroAtmoMat", (0.18, 0.65, 1.0, 1.0), strength=2.4, power=2.8)
    hero_atmo = create_uv_sphere(col, "Ch5_Hero_Atmosphere", 2.55, (0, 0, 0), segments=48, rings=24, mat=atmo_mat)
    hero_atmo.parent = spin_pivot
    _bind_scale(hero_atmo)

    # Axis Pin
    axis_pin = create_cylinder(col, "Ch5_Hero_AxisPin", 0.04, 0.04, 6.2, (0, 0, 0), segments=16, mat=cyan_mat)
    axis_pin.parent = tilt_pivot

    # Toggleable Rings (visibility driven by ctrl["has_rings"])
    ring_mat = make_translucent_mat("Ch5_HeroRingMat", (0.55, 0.82, 1.0, 1.0), alpha=0.42, emission_strength=0.8)
    hero_rings = create_flat_annulus(col, "Ch5_Hero_Rings", 3.05, 4.15, (0, 0, 0), segments=96, mat=ring_mat)
    hero_rings.parent = tilt_pivot
    _bind_scale(hero_rings)
    drv_hide = hero_rings.driver_add("hide_viewport").driver
    vh = drv_hide.variables.new()
    vh.name = "r"
    vh.targets[0].id = ctrl
    vh.targets[0].data_path = '["has_rings"]'
    drv_hide.expression = "r < 0.5"
    drv_hide_ren = hero_rings.driver_add("hide_render").driver
    vr = drv_hide_ren.variables.new()
    vr.name = "r"
    vr.targets[0].id = ctrl
    vr.targets[0].data_path = '["has_rings"]'
    drv_hide_ren.expression = "r < 0.5"

    # Orbiting Exo-Moonlet
    moon_piv = bpy.data.objects.new("Ch5_Hero_MoonPivot", None)
    moon_piv.parent = tilt_pivot
    link_obj(moon_piv, col)
    _animate_z_rotation(moon_piv, 3.0)
    moon_m = make_procedural_planet_mat("Ch5_HeroMoonMat", (0.4, 0.4, 0.42, 1), (0.7, 0.7, 0.72, 1), scale=8.0)
    create_uv_sphere(col, "Ch5_Hero_Moon", 0.35, (4.8, 0.0, 0.0), segments=24, rings=12, mat=moon_m).parent = moon_piv

    create_text_label(col, "Ch5_HeroLabel", "CUSTOMIZABLE EXOPLANET RIG\n(Edit in N-Panel -> ASTRION)", ctrl.location + Vector((0.0, 0.0, -4.8)), 0.44, white_mat)

    # --- 3 Reference Archetype Exoplanets on Right-Side Pedestals ---
    archetypes = [
        (
            "Rocky_Terrestrial",
            "ROCKY TERRESTRIAL\n1.0 M_E  |  288 K  |  N2/O2",
            Vector((7.2, 2.2, 2.6)),
            make_procedural_planet_mat("Ch5_ArchTerr", (0.04, 0.24, 0.72, 1), (0.14, 0.5, 0.18, 1), col_c=(0.95, 0.98, 1, 1), scale=4.5),
        ),
        (
            "Lava_SuperEarth",
            "LAVA SUPER-EARTH\n3.2 M_E  |  1450 K  |  Silicate",
            Vector((7.2, 2.2, -0.6)),
            make_procedural_planet_mat("Ch5_ArchLava", (0.04, 0.015, 0.01, 1), (0.95, 0.22, 0.01, 1), col_c=(1.0, 0.82, 0.15, 1), scale=7.2, emission=0.85),
        ),
        (
            "Ice_World",
            "CRYOGENIC ICE WORLD\n1.8 M_E  |  95 K  |  CH4/H2O",
            Vector((7.2, 2.2, -3.8)),
            make_procedural_planet_mat("Ch5_ArchIce", (0.15, 0.48, 0.78, 1), (0.72, 0.92, 1.0, 1), scale=6.0, roughness=0.25, emission=0.2),
        ),
    ]
    for aname, albl, aloc, amat in archetypes:
        pos = origin + Vector((aloc.x, aloc.y, aloc.z + 3.8))
        create_uv_sphere(col, f"Ch5_{aname}", 1.05, pos, segments=36, rings=18, mat=amat)
        create_text_label(col, f"Ch5_Lbl_{aname}", albl, pos + Vector((1.55, 0.0, 0.0)), 0.36, white_mat, align_x="LEFT")

    # Textbook Plaque
    create_textbook_plaque(
        col,
        "Ch5_Plaque",
        origin + Vector((0.0, 10.5, 12.8)),
        "CHAPTER 05  •  PLANETARY DESIGN & ASTROPHYSICS",
        "Interactive Planet Creator",
        "g = (4/3)*pi*G*rho*R    |    v_esc = sqrt(2*g*R)",
        [
            "• Surface gravity scales linearly with radius (R) and bulk density (rho).",
            "• Higher escape velocity retains lighter atmospheric gases (H2, He).",
            "• Open View3D Sidebar (N) -> ASTRION to customize biome, tilt, & rings!",
        ],
        accent_mat=accent_amber,
        width=26.0,
        height=7.0,
    )

    return create_camera(col, "Cam_05_Planet_Creator", origin + Vector((1.5, -29.0, 7.2)), origin + Vector((1.5, 0.5, 5.4)), lens=32.0)


# ==============================================================================
# OVERVIEW ARCH & CAMERA
# ==============================================================================
def build_overview_camera():
    col = get_or_create_collection("00_Overview_And_UI")
    title_mat = make_emissive_mat("Astrion_HeroTitle", PALETTE["white"], strength=2.6)
    sub_mat = make_emissive_mat("Astrion_HeroSub", PALETTE["sky_cyan"], strength=2.0)

    # Grand floating title above Chapter 3 (center of the 0..480 exhibition line)
    create_text_label(
        col,
        "ASTRION_Hero_Title",
        "ASTRION  —  INTERACTIVE 3D ASTROPHYSICS TEXTBOOK",
        (240.0, 28.0, 42.0),
        size=6.2,
        mat=title_mat,
        extrude=0.14,
    )
    create_text_label(
        col,
        "ASTRION_Hero_Subtitle",
        "CH 01 SOLAR SYSTEM   •   CH 02 GRAVITY LAB   •   CH 03 ECLIPSES   •   CH 04 BLACK HOLE   •   CH 05 PLANET CREATOR",
        (240.0, 28.0, 33.5),
        size=2.6,
        mat=sub_mat,
        extrude=0.05,
    )
    return create_camera(col, "Cam_00_Overview", (240.0, -370.0, 115.0), (240.0, 5.0, 8.0), lens=22.0)
