"""Build and export CBSE Class 6–12 animated 3D Physics Simulations from Blender to GLB."""

import math
import os
import random
import bpy
import bmesh
from mathutils import Vector, Matrix

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(SCRIPT_DIR, "web", "assets", "models")
PREVIEWS_DIR = os.path.join(SCRIPT_DIR, "web", "assets", "previews")


def get_col(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def link(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def smooth(obj):
    if obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True


def bsdf_node(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def set_bsdf(bsdf, names, val):
    for n in names:
        if n in bsdf.inputs:
            bsdf.inputs[n].default_value = val
            return


def make_pbr_mat(name, color, roughness=0.45, metallic=0.1, emission_color=None, emission_strength=0.0, alpha=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = bsdf_node(mat)
    set_bsdf(b, ["Base Color"], color)
    set_bsdf(b, ["Roughness"], roughness)
    set_bsdf(b, ["Metallic"], metallic)
    if emission_color is not None and emission_strength > 0:
        set_bsdf(b, ["Emission Color", "Emission"], emission_color)
        set_bsdf(b, ["Emission Strength"], emission_strength)
    if alpha < 1.0:
        set_bsdf(b, ["Alpha"], alpha)
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
    return mat


def make_vertex_color_mat(name, roughness=0.55, metallic=0.05, emission_strength=0.08):
    """glTF-native material driven by mesh vertex color attribute 'Col'."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    b = bsdf_node(mat)
    set_bsdf(b, ["Roughness"], roughness)
    set_bsdf(b, ["Metallic"], metallic)
    vc = nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    links.new(vc.outputs["Color"], b.inputs["Base Color"])
    if emission_strength > 0:
        for ename in ("Emission Color", "Emission"):
            if ename in b.inputs:
                links.new(vc.outputs["Color"], b.inputs[ename])
        set_bsdf(b, ["Emission Strength"], emission_strength)
    return mat


def paint_planet_vertices(mesh, col_a, col_b, col_c=None, band_freq=0.0, seed=1):
    """Bake procedural noise/bands into vertex colors so glTF exports richly textured planets cleanly."""
    color_attr = mesh.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    rng = random.Random(seed)
    phase1 = rng.uniform(0, 6.28)
    phase2 = rng.uniform(0, 6.28)
    for poly in mesh.polygons:
        for loop_idx in poly.loop_indices:
            v = mesh.vertices[mesh.loops[loop_idx].vertex_index].co
            vn = v.normalized()
            if band_freq > 0:
                t = 0.5 + 0.5 * math.sin(vn.z * band_freq + 0.45 * math.sin(vn.x * 4.0 + phase1))
            else:
                n = (
                    math.sin(vn.x * 3.7 + phase1) * math.cos(vn.y * 3.5 + phase2)
                    + 0.5 * math.sin(vn.z * 6.3 + vn.x * 4.1)
                )
                t = max(0.0, min(1.0, 0.5 + 0.38 * n))
            if col_c is not None and abs(vn.z) > 0.82:
                c = col_c
            else:
                c = tuple(col_a[i] * (1.0 - t) + col_b[i] * t for i in range(4))
            color_attr.data[loop_idx].color = c


def add_uv_sphere(col, name, radius, loc=(0, 0, 0), seg=40, rings=20, mat=None, parent=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=radius)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    link(obj, col)
    smooth(obj)
    if mat:
        obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


def add_cylinder(col, name, r1, r2, depth, loc=(0, 0, 0), seg=32, mat=None, parent=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r1, radius2=r2, depth=depth)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    link(obj, col)
    smooth(obj)
    if mat:
        obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


def add_torus(col, name, major_r, minor_r=0.03, loc=(0, 0, 0), major_seg=80, minor_seg=10, mat=None, parent=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    for i in range(major_seg):
        th = 2.0 * math.pi * i / major_seg
        for j in range(minor_seg):
            ph = 2.0 * math.pi * j / minor_seg
            r = major_r + minor_r * math.cos(ph)
            bm.verts.new((r * math.cos(th), r * math.sin(th), minor_r * math.sin(ph)))
    bm.verts.ensure_lookup_table()
    for i in range(major_seg):
        inext = (i + 1) % major_seg
        for j in range(minor_seg):
            jnext = (j + 1) % minor_seg
            v1 = bm.verts[i * minor_seg + j]
            v2 = bm.verts[inext * minor_seg + j]
            v3 = bm.verts[inext * minor_seg + jnext]
            v4 = bm.verts[i * minor_seg + jnext]
            bm.faces.new((v1, v2, v3, v4))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    link(obj, col)
    smooth(obj)
    if mat:
        obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


def add_annulus(col, name, inner_r, outer_r, loc=(0, 0, 0), seg=80, mat=None, parent=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    iv, ov = [], []
    for i in range(seg):
        a = 2.0 * math.pi * i / seg
        ca, sa = math.cos(a), math.sin(a)
        iv.append(bm.verts.new((inner_r * ca, inner_r * sa, 0.0)))
        ov.append(bm.verts.new((outer_r * ca, outer_r * sa, 0.0)))
    for i in range(seg):
        inext = (i + 1) % seg
        bm.faces.new((iv[i], ov[i], ov[inext], iv[inext]))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    link(obj, col)
    smooth(obj)
    if mat:
        obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


def add_box(col, name, size_xyz, loc=(0, 0, 0), mat=None, parent=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size_xyz, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    link(obj, col)
    if mat:
        obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


def add_tube_segment(col, name, p0, p1, radius=0.04, mat=None, parent=None):
    v0, v1 = Vector(p0), Vector(p1)
    vec = v1 - v0
    length = vec.length
    if length < 1e-4:
        return None
    obj = add_cylinder(col, name, radius, radius, length, (v0 + v1) * 0.5, seg=12, mat=mat, parent=parent)
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = vec.normalized().to_track_quat("Z", "Y")
    return obj


def add_arrow(col, name, p0, p1, sr=0.05, hr=0.14, hl=0.35, mat=None, parent=None):
    v0, v1 = Vector(p0), Vector(p1)
    vec = v1 - v0
    tlen = vec.length
    hl = min(hl, tlen * 0.45)
    slen = tlen - hl
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    if slen > 1e-4:
        bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=sr, radius2=sr, depth=slen, matrix=Matrix.Translation((0, 0, slen * 0.5)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=hr, radius2=0.0, depth=hl, matrix=Matrix.Translation((0, 0, slen + hl * 0.5)))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = v0
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = vec.normalized().to_track_quat("Z", "Y")
    link(obj, col)
    smooth(obj)
    if mat:
        obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


def iter_fcurves(obj):
    if not (obj.animation_data and obj.animation_data.action):
        return
    act = obj.animation_data.action
    if hasattr(act, "fcurves"):
        yield from act.fcurves
    elif hasattr(act, "layers"):
        for layer in act.layers:
            for strip in layer.strips:
                if hasattr(strip, "channelbags"):
                    for bag in strip.channelbags:
                        yield from bag.fcurves


def animate_z_spin(obj, revs, f_start=1, f_end=120):
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.keyframe_insert(data_path="rotation_euler", index=2, frame=f_start)
    obj.rotation_euler[2] = 2.0 * math.pi * revs
    obj.keyframe_insert(data_path="rotation_euler", index=2, frame=f_end)
    for fc in iter_fcurves(obj):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


# ==============================================================================
# CLASS 6: LIGHT, SHADOWS & ECLIPSES
# ==============================================================================
def build_c6_shadows():
    col = get_col("CBSE_06_Shadows")
    sun_m = make_pbr_mat("C6_Sun", (1.0, 0.78, 0.2, 1), emission_color=(1.0, 0.7, 0.15, 1), emission_strength=3.5)
    earth_m = make_vertex_color_mat("C6_Earth")
    moon_m = make_pbr_mat("C6_Moon", (0.55, 0.56, 0.60, 1), roughness=0.75)
    umbra_m = make_pbr_mat("C6_Umbra", (0.04, 0.03, 0.14, 1), emission_color=(0.08, 0.06, 0.25, 1), emission_strength=0.4, alpha=0.58)
    pen_m = make_pbr_mat("C6_Penumbra", (0.28, 0.56, 0.96, 1), emission_color=(0.25, 0.52, 0.96, 1), emission_strength=0.7, alpha=0.22)
    ray_m = make_pbr_mat("C6_Ray", (1.0, 0.85, 0.25, 1), emission_color=(1.0, 0.85, 0.25, 1), emission_strength=2.2)
    bench_m = make_pbr_mat("C6_Bench", (0.06, 0.10, 0.20, 1), roughness=0.4, metallic=0.3)

    add_box(col, "C6_OpticalBench", (16.0, 3.6, 0.35), (0, 0, -2.2), mat=bench_m)
    add_uv_sphere(col, "C6_Sun", 1.55, (-6.2, 0, 0.4), mat=sun_m)
    earth = add_uv_sphere(col, "C6_Earth", 1.05, (6.2, 0, 0.4), mat=earth_m)
    paint_planet_vertices(earth.data, (0.04, 0.24, 0.76, 1), (0.12, 0.56, 0.22, 1), (0.94, 0.97, 1, 1), seed=6)

    moon_pivot = bpy.data.objects.new("C6_MoonPivot", None)
    moon_pivot.location = (0.8, 0, 0.4)
    link(moon_pivot, col)
    add_uv_sphere(col, "C6_Moon", 0.44, (0, 0, 0), mat=moon_m, parent=moon_pivot)

    # Subtle oscillation across optical axis to demonstrate shadow sweep
    for f, yv in [(1, -0.55), (60, 0.55), (120, -0.55)]:
        moon_pivot.location = (0.8, yv, 0.4)
        moon_pivot.keyframe_insert(data_path="location", index=1, frame=f)

    u_cone = add_cylinder(col, "C6_UmbraCone", 0.44, 0.08, 4.4, (3.0, 0, 0.4), mat=umbra_m)
    u_cone.rotation_euler = (0, math.radians(90), 0)
    p_cone = add_cylinder(col, "C6_PenumbraCone", 0.44, 1.25, 5.4, (3.5, 0, 0.4), mat=pen_m)
    p_cone.rotation_euler = (0, math.radians(90), 0)

    for s in (1, -1):
        add_arrow(col, f"C6_RayOuter_{s}", (-6.2, 0, 0.4 + s * 1.5), (5.2, 0, 0.4 + s * 0.08), 0.025, 0.07, 0.2, mat=ray_m)
        add_arrow(col, f"C6_RayCross_{s}", (-6.2, 0, 0.4 - s * 1.5), (6.0, 0, 0.4 + s * 1.25), 0.02, 0.06, 0.18, mat=ray_m)
    return col


# ==============================================================================
# CLASS 7: MOTION & TIME (SIMPLE PENDULUM)
# ==============================================================================
def build_c7_pendulum():
    col = get_col("CBSE_07_Pendulum")
    frame_m = make_pbr_mat("C7_Frame", (0.14, 0.22, 0.36, 1), roughness=0.35, metallic=0.6)
    brass_m = make_pbr_mat("C7_Brass", (0.95, 0.65, 0.15, 1), roughness=0.22, metallic=0.88)
    rod_m = make_pbr_mat("C7_Rod", (0.78, 0.85, 0.95, 1), roughness=0.25, metallic=0.8)
    arc_m = make_pbr_mat("C7_Arc", (0.10, 0.72, 0.98, 1), emission_color=(0.10, 0.72, 0.98, 1), emission_strength=1.8)
    eq_m = make_pbr_mat("C7_Equilibrium", (0.15, 0.88, 0.55, 1), emission_color=(0.15, 0.88, 0.55, 1), emission_strength=1.5)

    add_box(col, "C7_Base", (6.2, 3.0, 0.35), (0, 0, -2.6), mat=frame_m)
    add_box(col, "C7_PillarL", (0.25, 0.25, 5.4), (-2.6, 0, 0.1), mat=frame_m)
    add_box(col, "C7_PillarR", (0.25, 0.25, 5.4), (2.6, 0, 0.1), mat=frame_m)
    add_box(col, "C7_TopBar", (5.6, 0.35, 0.28), (0, 0, 2.8), mat=frame_m)

    # Equilibrium reference line
    add_tube_segment(col, "C7_EqLine", (0, -0.35, 2.7), (0, -0.35, -2.2), 0.02, mat=eq_m)

    # Protractor swing arc at bottom
    arc = add_torus(col, "C7_SwingArc", 4.1, 0.03, (0, 0, 2.7), major_seg=72, mat=arc_m)
    arc.rotation_euler = (math.radians(90), 0, 0)

    # Animated Pendulum Pivot
    piv = bpy.data.objects.new("C7_PendulumPivot", None)
    piv.location = (0, 0, 2.7)
    link(piv, col)
    add_uv_sphere(col, "C7_PivotPin", 0.16, (0, 0, 0), mat=brass_m, parent=piv)
    add_tube_segment(col, "C7_String", (0, 0, 0), (0, 0, -4.1), 0.035, mat=rod_m, parent=piv)
    add_uv_sphere(col, "C7_Bob", 0.45, (0, 0, -4.1), mat=brass_m, parent=piv)

    # Smooth harmonic swing (2 full oscillations over 120 frames)
    for f in range(1, 122, 6):
        ang = math.radians(28.0) * math.cos(2.0 * math.pi * 2.0 * (f - 1) / 120.0)
        piv.rotation_euler = (0.0, ang, 0.0)
        piv.keyframe_insert(data_path="rotation_euler", index=1, frame=f)
    return col


# ==============================================================================
# CLASS 8: SOLAR SYSTEM & ORBITS
# ==============================================================================
def build_c8_solar_system():
    col = get_col("CBSE_08_SolarSystem")
    sun_m = make_pbr_mat("C8_Sun", (1.0, 0.72, 0.12, 1), emission_color=(1.0, 0.65, 0.10, 1), emission_strength=4.5)
    orb_m = make_pbr_mat("C8_Orbit", (0.15, 0.55, 0.98, 1), emission_color=(0.15, 0.55, 0.98, 1), emission_strength=1.4)
    hz_m = make_pbr_mat("C8_HZ", (0.05, 0.85, 0.52, 1), emission_color=(0.05, 0.85, 0.52, 1), emission_strength=0.9, alpha=0.22)
    ring_m = make_pbr_mat("C8_SatRing", (0.85, 0.76, 0.56, 1), alpha=0.58)

    add_uv_sphere(col, "C8_Sun", 1.35, (0, 0, 0), seg=48, rings=24, mat=sun_m)
    add_annulus(col, "C8_HabitableZone", 4.1, 5.2, (0, 0, -0.02), mat=hz_m)

    specs = [
        ("Mercury", 2.3, 0.18, 4.0, (0.35, 0.34, 0.33, 1), (0.58, 0.56, 0.54, 1), None, 0, 20),
        ("Venus", 3.3, 0.28, 2.0, (0.76, 0.48, 0.16, 1), (0.94, 0.78, 0.45, 1), None, 6, 130),
        ("Earth", 4.6, 0.32, 1.0, (0.04, 0.22, 0.74, 1), (0.12, 0.52, 0.18, 1), (0.92, 0.96, 1, 1), 0, -40),
        ("Mars", 5.9, 0.23, 1.0, (0.52, 0.14, 0.05, 1), (0.84, 0.32, 0.12, 1), None, 0, 75),
        ("Jupiter", 8.2, 0.72, 0.5, (0.58, 0.32, 0.15, 1), (0.88, 0.70, 0.48, 1), None, 14, -120),
        ("Saturn", 10.6, 0.60, 0.5, (0.68, 0.55, 0.30, 1), (0.92, 0.80, 0.54, 1), None, 12, 35),
        ("Uranus", 12.6, 0.40, 0.25, (0.18, 0.60, 0.72, 1), (0.48, 0.88, 0.94, 1), None, 6, 165),
        ("Neptune", 14.3, 0.38, 0.25, (0.04, 0.16, 0.68, 1), (0.18, 0.46, 0.96, 1), None, 8, -75),
    ]
    for idx, (nm, ar, r, revs, ca, cb, cc, bf, sdeg) in enumerate(specs):
        add_torus(col, f"C8_Orbit_{nm}", ar, 0.024, mat=orb_m)
        piv = bpy.data.objects.new(f"C8_Piv_{nm}", None)
        link(piv, col)
        animate_z_spin(piv, revs, 1, 120)
        ph = bpy.data.objects.new(f"C8_Phase_{nm}", None)
        ph.parent = piv
        ph.rotation_euler = (0, 0, math.radians(sdeg))
        link(ph, col)
        pmat = make_vertex_color_mat(f"C8_Mat_{nm}")
        pl = add_uv_sphere(col, f"C8_{nm}", r, (ar, 0, 0), mat=pmat, parent=ph)
        paint_planet_vertices(pl.data, ca, cb, cc, band_freq=bf, seed=idx + 10)
        if nm == "Saturn":
            sr = add_annulus(col, "C8_SaturnRings", r * 1.32, r * 2.25, (ar, 0, 0), mat=ring_m, parent=ph)
            sr.rotation_euler = (math.radians(24), 0, 0)
        elif nm == "Earth":
            mp = bpy.data.objects.new("C8_MoonPiv", None)
            mp.location = (ar, 0, 0)
            mp.parent = ph
            link(mp, col)
            animate_z_spin(mp, 4.0, 1, 120)
            add_uv_sphere(col, "C8_Moon", 0.09, (0.65, 0, 0), mat=make_pbr_mat("C8_MoonM", (0.65, 0.65, 0.68, 1)), parent=mp)
    return col


# ==============================================================================
# CLASS 9: GRAVITATION — MASS, WEIGHT & FREE-FALL JUMP LAB
# ==============================================================================
def build_c9_gravity_lab():
    col = get_col("CBSE_09_GravityLab")
    plat_m = make_pbr_mat("C9_Plat", (0.05, 0.09, 0.18, 1), roughness=0.4, metallic=0.25)
    glass_m = make_pbr_mat("C9_Glass", (0.14, 0.56, 0.96, 1), emission_color=(0.14, 0.56, 0.96, 1), emission_strength=0.45, alpha=0.16)
    tick_m = make_pbr_mat("C9_Tick", (0.10, 0.72, 0.98, 1), emission_color=(0.10, 0.72, 0.98, 1), emission_strength=1.8)
    gold_m = make_pbr_mat("C9_Gold", (0.98, 0.55, 0.08, 1), emission_color=(0.98, 0.55, 0.08, 1), emission_strength=2.0)
    vec_m = make_pbr_mat("C9_Vec", (0.92, 0.16, 0.12, 1), emission_color=(0.92, 0.16, 0.12, 1), emission_strength=2.0)

    add_box(col, "C9_Platform", (16.5, 5.2, 0.4), (0, 0, -0.2), mat=plat_m)
    worlds = [
        ("Moon", 3.03, -5.4, 0.55, (0.4, 0.4, 0.42, 1), (0.68, 0.68, 0.70, 1)),
        ("Mars", 1.32, -1.8, 1.05, (0.52, 0.14, 0.05, 1), (0.85, 0.34, 0.12, 1)),
        ("Earth", 0.50, 1.8, 2.05, (0.04, 0.22, 0.74, 1), (0.12, 0.52, 0.18, 1)),
        ("Jupiter", 0.20, 5.4, 3.35, (0.58, 0.32, 0.15, 1), (0.88, 0.70, 0.48, 1)),
    ]
    h_scale = 2.05
    for idx, (wnm, jm, xoff, vlen, ca, cb) in enumerate(worlds):
        add_box(col, f"C9_Pad_{wnm}", (2.6, 2.6, 0.25), (xoff, 0, 0.12), mat=plat_m)
        wmat = make_vertex_color_mat(f"C9_Mat_{wnm}")
        gl = add_uv_sphere(col, f"C9_Globe_{wnm}", 0.42, (xoff - 0.8, -0.8, 0.65), mat=wmat)
        paint_planet_vertices(gl.data, ca, cb, band_freq=10 if wnm == "Jupiter" else 0, seed=idx + 20)

        ch_h = 6.8
        add_cylinder(col, f"C9_Tube_{wnm}", 0.9, 0.9, ch_h, (xoff, 0, 0.3 + ch_h * 0.5), mat=glass_m)
        for m in (1, 2, 3):
            add_torus(col, f"C9_Tick_{wnm}_{m}m", 0.92, 0.02, (xoff, 0, 0.3 + m * h_scale), mat=tick_m)

        max_z = 0.3 + jm * h_scale
        add_torus(col, f"C9_Peak_{wnm}", 0.97, 0.04, (xoff, 0, max_z), mat=gold_m)
        jumper = add_uv_sphere(col, f"C9_Jumper_{wnm}", 0.28, (xoff, 0, 0.58), mat=gold_m)
        for f, zval in [(1, 0.58), (30, max_z), (60, 0.58), (90, max_z), (120, 0.58)]:
            jumper.location = (xoff, 0, zval)
            jumper.keyframe_insert(data_path="location", index=2, frame=f)

        add_arrow(col, f"C9_Fg_{wnm}", (xoff - 1.25, 0, 4.0), (xoff - 1.25, 0, 4.0 - vlen), 0.055, 0.14, 0.3, mat=vec_m)
    return col


# ==============================================================================
# CLASS 10: LIGHT — CONVEX LENS REFRACTION & PRISM DISPERSION
# ==============================================================================
def build_c10_optics():
    col = get_col("CBSE_10_Optics")
    bench_m = make_pbr_mat("C10_Bench", (0.05, 0.09, 0.18, 1), roughness=0.4, metallic=0.25)
    lens_m = make_pbr_mat("C10_GlassLens", (0.35, 0.80, 1.0, 1), roughness=0.08, emission_color=(0.25, 0.7, 1.0, 1), emission_strength=0.4, alpha=0.42)
    axis_m = make_pbr_mat("C10_Axis", (0.55, 0.68, 0.88, 1), emission_color=(0.55, 0.68, 0.88, 1), emission_strength=1.1)
    ray_white = make_pbr_mat("C10_RayW", (1.0, 0.96, 0.85, 1), emission_color=(1.0, 0.96, 0.85, 1), emission_strength=2.2)
    focal_m = make_pbr_mat("C10_Focal", (1.0, 0.62, 0.08, 1), emission_color=(1.0, 0.62, 0.08, 1), emission_strength=2.4)

    add_box(col, "C10_OpticalBench", (15.0, 5.5, 0.35), (0, 0, -2.0), mat=bench_m)

    # Top tier: Convex Lens convergence (1/f = 1/v - 1/u)
    z_lens = 1.3
    add_tube_segment(col, "C10_PrincipalAxis", (-6.5, -1.0, z_lens), (6.5, -1.0, z_lens), 0.025, mat=axis_m)
    lens = add_uv_sphere(col, "C10_ConvexLens", 1.8, (0, -1.0, z_lens), mat=lens_m)
    lens.scale = (0.28, 1.0, 1.0)
    add_uv_sphere(col, "C10_FocalPoint", 0.14, (3.8, -1.0, z_lens), mat=focal_m)
    add_uv_sphere(col, "C10_FocalPointLeft", 0.12, (-3.8, -1.0, z_lens), mat=focal_m)

    for dz in (-1.1, -0.55, 0.55, 1.1):
        add_arrow(col, f"C10_InRay_{dz}", (-6.2, -1.0, z_lens + dz), (-0.35, -1.0, z_lens + dz), 0.03, 0.08, 0.2, mat=ray_white)
        add_arrow(col, f"C10_OutRay_{dz}", (0.35, -1.0, z_lens + dz), (5.5, -1.0, z_lens - dz * 0.45), 0.03, 0.08, 0.2, mat=focal_m)

    # Front tier: Triangular Glass Prism VIBGYOR Dispersion
    prism_mesh = bpy.data.meshes.new("C10_PrismMesh")
    bm = bmesh.new()
    h_p = 1.6
    r_p = 1.1
    pts = [(r_p * math.cos(math.radians(a)), r_p * math.sin(math.radians(a))) for a in (90, 210, 330)]
    bot = [bm.verts.new((x, 1.5 + y, -1.7)) for x, y in pts]
    top = [bm.verts.new((x, 1.5 + y, -1.7 + h_p)) for x, y in pts]
    bm.faces.new(bot[::-1])
    bm.faces.new(top)
    for i in range(3):
        inext = (i + 1) % 3
        bm.faces.new((bot[i], bot[inext], top[inext], top[i]))
    bm.to_mesh(prism_mesh)
    bm.free()
    prism = bpy.data.objects.new("C10_GlassPrism", prism_mesh)
    link(prism, col)
    prism.data.materials.append(lens_m)

    add_arrow(col, "C10_PrismIn", (-5.5, 1.5, -1.1), (-0.5, 1.5, -0.9), 0.04, 0.1, 0.25, mat=ray_white)
    vibgyor = [
        ("R", (1.0, 0.1, 0.08, 1), 0.25),
        ("O", (1.0, 0.45, 0.05, 1), 0.05),
        ("Y", (1.0, 0.9, 0.08, 1), -0.15),
        ("G", (0.12, 0.9, 0.25, 1), -0.35),
        ("B", (0.1, 0.45, 1.0, 1), -0.55),
        ("V", (0.58, 0.12, 0.95, 1), -0.75),
    ]
    for cname, cval, dz in vibgyor:
        rmat = make_pbr_mat(f"C10_Spec_{cname}", cval, emission_color=cval, emission_strength=2.5)
        add_arrow(col, f"C10_SpecRay_{cname}", (0.5, 1.5, -0.9), (5.8, 1.5, -1.1 + dz), 0.025, 0.07, 0.18, mat=rmat)

    # Animated light pulse sphere traveling through focal point
    pulse = add_uv_sphere(col, "C10_LightPulse", 0.16, (-6.2, -1.0, z_lens + 0.55), mat=ray_white)
    for f, pos in [(1, (-6.2, -1.0, z_lens + 0.55)), (60, (0.0, -1.0, z_lens + 0.55)), (95, (3.8, -1.0, z_lens)), (120, (5.5, -1.0, z_lens - 0.25))]:
        pulse.location = pos
        pulse.keyframe_insert(data_path="location", frame=f)
    return col


# ==============================================================================
# CLASS 11: MOTION IN A PLANE — PROJECTILE TRAJECTORY
# ==============================================================================
def build_c11_projectile():
    col = get_col("CBSE_11_Projectile")
    ground_m = make_pbr_mat("C11_Ground", (0.05, 0.10, 0.20, 1), roughness=0.45, metallic=0.2)
    canon_m = make_pbr_mat("C11_Launcher", (0.25, 0.35, 0.52, 1), roughness=0.3, metallic=0.75)
    arc45_m = make_pbr_mat("C11_Arc45", (0.10, 0.78, 1.0, 1), emission_color=(0.10, 0.78, 1.0, 1), emission_strength=2.0)
    arc30_m = make_pbr_mat("C11_Arc30", (0.18, 0.85, 0.55, 1), emission_color=(0.18, 0.85, 0.55, 1), emission_strength=1.3)
    ball_m = make_pbr_mat("C11_ProjBall", (1.0, 0.55, 0.08, 1), emission_color=(1.0, 0.55, 0.08, 1), emission_strength=2.6)

    add_box(col, "C11_Field", (16.0, 5.0, 0.35), (0, 0, -0.18), mat=ground_m)
    barrel = add_cylinder(col, "C11_Launcher", 0.24, 0.20, 1.3, (-5.8, 0, 0.45), mat=canon_m)
    barrel.rotation_euler = (0, math.radians(45), 0)

    # Compare 45 deg (max range) and 30 deg / 60 deg arcs
    def build_arc(name, angle_deg, v0, mat, r_tube=0.04):
        g = 9.81
        th = math.radians(angle_deg)
        vx, vz = v0 * math.cos(th), v0 * math.sin(th)
        t_total = 2.0 * vz / g
        pts = []
        steps = 28
        for i in range(steps + 1):
            t = t_total * i / steps
            x = -5.6 + vx * t
            z = vz * t - 0.5 * g * t * t
            pts.append((x, 0, max(0.05, z)))
        for i in range(steps):
            add_tube_segment(col, f"{name}_seg{i}", pts[i], pts[i + 1], r_tube, mat=mat)
        return pts

    pts45 = build_arc("C11_Arc45", 45.0, 10.6, arc45_m, 0.05)
    build_arc("C11_Arc30", 30.0, 10.6, arc30_m, 0.025)
    build_arc("C11_Arc60", 60.0, 10.6, arc30_m, 0.025)

    ball = add_uv_sphere(col, "C11_Projectile", 0.28, pts45[0], mat=ball_m)
    for i, pt in enumerate(pts45):
        fr = 1 + int(119 * i / (len(pts45) - 1))
        ball.location = pt
        ball.keyframe_insert(data_path="location", frame=fr)
    return col


# ==============================================================================
# CLASS 12A: ATOMS — BOHR HYDROGEN MODEL
# ==============================================================================
def build_c12_bohr_atom():
    col = get_col("CBSE_12_BohrAtom")
    p_m = make_pbr_mat("C12_Proton", (0.95, 0.18, 0.14, 1), emission_color=(0.95, 0.18, 0.14, 1), emission_strength=1.8)
    n_m = make_pbr_mat("C12_Neutron", (0.20, 0.52, 0.98, 1), emission_color=(0.20, 0.52, 0.98, 1), emission_strength=1.4)
    orb_m = make_pbr_mat("C12_Shell", (0.14, 0.72, 0.98, 1), emission_color=(0.14, 0.72, 0.98, 1), emission_strength=1.5)
    elec_m = make_pbr_mat("C12_Electron", (1.0, 0.82, 0.15, 1), emission_color=(1.0, 0.82, 0.15, 1), emission_strength=3.0)
    phot_m = make_pbr_mat("C12_Photon", (0.15, 0.98, 0.65, 1), emission_color=(0.15, 0.98, 0.65, 1), emission_strength=3.2)

    # Nucleus cluster
    nuc_offsets = [(0, 0, 0), (0.28, 0.15, 0.1), (-0.25, -0.15, 0.12), (0.1, -0.26, -0.14), (-0.15, 0.25, -0.12)]
    for i, off in enumerate(nuc_offsets):
        add_uv_sphere(col, f"C12_Nucleon_{i}", 0.26, off, mat=p_m if i % 2 == 0 else n_m)

    shells = [(1.6, 3.0, 0), (3.0, 2.0, 12), (4.8, 1.0, -14)]
    for n_idx, (rad, revs, tilt) in enumerate(shells, start=1):
        shell = add_torus(col, f"C12_Orbit_n{n_idx}", rad, 0.032, mat=orb_m)
        shell.rotation_euler = (math.radians(tilt), 0, 0)
        epiv = bpy.data.objects.new(f"C12_EPiv_n{n_idx}", None)
        epiv.rotation_euler = (math.radians(tilt), 0, 0)
        link(epiv, col)
        animate_z_spin(epiv, revs, 1, 120)
        add_uv_sphere(col, f"C12_Electron_n{n_idx}", 0.22, (rad, 0, 0), mat=elec_m, parent=epiv)

    # Emitted photon packet moving outward
    photon = add_uv_sphere(col, "C12_EmittedPhoton", 0.20, (3.0, 0, 0.8), mat=phot_m)
    for f, x in [(1, 2.2), (60, 5.8), (120, 2.2)]:
        photon.location = (x, 0, 0.6 + 0.3 * math.sin(x * 2.5))
        photon.keyframe_insert(data_path="location", frame=f)
    return col


# ==============================================================================
# CLASS 12B: BLACK HOLE & RELATIVISTIC SPACETIME CURVATURE
# ==============================================================================
def build_c12_black_hole():
    col = get_col("CBSE_12_BlackHole")
    grid_m = make_pbr_mat("C12_Grid", (0.08, 0.65, 1.0, 1), emission_color=(0.08, 0.65, 1.0, 1), emission_strength=2.0)
    eh_m = make_pbr_mat("C12_EH", (0.0, 0.0, 0.0, 1), roughness=1.0, metallic=0.0)
    ps_m = make_pbr_mat("C12_PhotonSphere", (1.0, 0.85, 0.42, 1), emission_color=(1.0, 0.85, 0.42, 1), emission_strength=3.5)
    disk_m = make_vertex_color_mat("C12_AccDisk", emission_strength=2.4)
    jet_m = make_pbr_mat("C12_Jet", (0.28, 0.68, 1.0, 1), emission_color=(0.28, 0.68, 1.0, 1), emission_strength=2.5, alpha=0.32)

    # True 3D wireframe bars curved into Schwarzschild potential well (100% glTF-exportable!)
    grid_mesh = bpy.data.meshes.new("C12_SpacetimeGridBars")
    bm = bmesh.new()
    half_w = 8.0
    n_lines = 15
    n_segs = 32
    bar_r = 0.024

    def well_z(x, y):
        r = math.hypot(x, y)
        return -5.2 / math.sqrt(r * r + 1.4) + 0.4

    def add_curved_line(pts):
        for i in range(len(pts) - 1):
            p0, p1 = Vector(pts[i]), Vector(pts[i + 1])
            vec = p1 - p0
            if vec.length < 1e-4:
                continue
            mid = (p0 + p1) * 0.5
            quat = vec.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
            mat_t = Matrix.Translation(mid) @ quat
            bmesh.ops.create_cone(bm, cap_ends=False, segments=4, radius1=bar_r, radius2=bar_r, depth=vec.length, matrix=mat_t)

    for i in range(n_lines):
        coord = -half_w + 2.0 * half_w * i / (n_lines - 1)
        pts_x = [(coord, -half_w + 2.0 * half_w * s / n_segs, well_z(coord, -half_w + 2.0 * half_w * s / n_segs)) for s in range(n_segs + 1)]
        pts_y = [(-half_w + 2.0 * half_w * s / n_segs, coord, well_z(-half_w + 2.0 * half_w * s / n_segs, coord)) for s in range(n_segs + 1)]
        add_curved_line(pts_x)
        add_curved_line(pts_y)

    bm.to_mesh(grid_mesh)
    bm.free()
    grid_obj = bpy.data.objects.new("C12_SpacetimeGrid", grid_mesh)
    link(grid_obj, col)
    grid_obj.data.materials.append(grid_m)

    add_uv_sphere(col, "C12_EventHorizon", 1.15, (0, 0, -0.2), seg=48, rings=24, mat=eh_m)
    add_torus(col, "C12_PhotonSphere", 1.65, 0.038, (0, 0, -0.2), mat=ps_m)
    halo = add_torus(col, "C12_EinsteinHalo", 1.80, 0.042, (0, 0, -0.2), mat=ps_m)
    halo.rotation_euler = (math.radians(84), 0, 0)

    # Accretion disk with vertex colors (white-hot inner -> orange-red outer)
    disk = add_annulus(col, "C12_AccretionDisk", 1.85, 5.2, (0, 0, -0.2), seg=96, mat=disk_m)
    ca = disk.data.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    for poly in disk.data.polygons:
        for li in poly.loop_indices:
            co = disk.data.vertices[disk.data.loops[li].vertex_index].co
            r = math.hypot(co.x, co.y)
            t = max(0.0, min(1.0, (r - 1.85) / (5.2 - 1.85)))
            ang = math.atan2(co.y, co.x)
            swirl = 0.12 * math.sin(ang * 4.0 + r * 3.0)
            t = max(0.0, min(1.0, t + swirl))
            col_inner = (1.0, 0.94, 0.72, 1.0)
            col_outer = (0.95, 0.24, 0.02, 1.0)
            ca.data[li].color = tuple(col_inner[k] * (1.0 - t) + col_outer[k] * t for k in range(4))
    animate_z_spin(disk, 2.0, 1, 120)

    add_cylinder(col, "C12_JetNorth", 0.14, 0.75, 4.2, (0, 0, 2.8), mat=jet_m)
    add_cylinder(col, "C12_JetSouth", 0.75, 0.14, 4.2, (0, 0, -3.2), mat=jet_m)
    return col


def export_collection_glb(col, filename):
    os.makedirs(MODELS_DIR, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in col.objects:
        obj.select_set(True)
    out_path = os.path.join(MODELS_DIR, filename)
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        use_selection=True,
        export_animations=True,
        export_materials="EXPORT",
        export_apply=True,
        export_yup=True,
    )
    print("Exported GLB:", out_path)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 120
    scene.render.fps = 24

    builders = [
        (build_c6_shadows, "cbse_06_shadows_eclipse.glb"),
        (build_c7_pendulum, "cbse_07_pendulum_motion.glb"),
        (build_c8_solar_system, "cbse_08_solar_system.glb"),
        (build_c9_gravity_lab, "cbse_09_gravity_lab.glb"),
        (build_c10_optics, "cbse_10_optics_lens_prism.glb"),
        (build_c11_projectile, "cbse_11_projectile_motion.glb"),
        (build_c12_bohr_atom, "cbse_12_bohr_atom.glb"),
        (build_c12_black_hole, "cbse_12_black_hole.glb"),
    ]
    for fn, glb_name in builders:
        col = fn()
        export_collection_glb(col, glb_name)

    blend_path = os.path.join(SCRIPT_DIR, "cbse_physics_simulations.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print("Saved CBSE Blender source file:", blend_path)


if __name__ == "__main__":
    main()
