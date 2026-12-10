"""Shared Blender 5.3 utilities, procedural materials, and 3D textbook UI helpers for ASTRION."""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix


# ASTRION PPT Color Palette (linear-friendly RGB)
PALETTE = {
    "navy_bg": (0.012, 0.025, 0.075, 1.0),
    "plaque_bg": (0.018, 0.042, 0.115, 1.0),
    "royal_blue": (0.04, 0.22, 0.85, 1.0),
    "sky_cyan": (0.06, 0.58, 0.92, 1.0),
    "teal": (0.02, 0.52, 0.45, 1.0),
    "amber": (0.95, 0.45, 0.04, 1.0),
    "gold": (1.0, 0.72, 0.12, 1.0),
    "white": (0.94, 0.96, 1.0, 1.0),
    "muted_text": (0.58, 0.68, 0.82, 1.0),
    "crimson": (0.85, 0.12, 0.08, 1.0),
}


def get_or_create_collection(name, parent=None):
    """Return a Blender collection by name, creating and linking it if needed."""
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_obj(obj, collection):
    """Link object exclusively to the target collection."""
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    collection.objects.link(obj)
    return obj


def set_smooth(obj):
    """Enable smooth shading on all mesh polygons."""
    if obj.type != "MESH":
        return
    for poly in obj.data.polygons:
        poly.use_smooth = True


def get_principled_bsdf(mat):
    """Look up Principled BSDF node by type (never localized name)."""
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def set_bsdf_input(bsdf, names, value):
    """Safely assign the first matching socket name on a BSDF node across Blender versions."""
    for name in names:
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value
            return


def make_emissive_mat(name, color, strength=3.0):
    """Create a pure emissive glowing material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    em = nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = color
    em.inputs["Strength"].default_value = strength
    links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_matte_or_metal_mat(name, color, roughness=0.45, metallic=0.0, emission_color=None, emission_strength=0.0):
    """Create a standard Principled BSDF material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = get_principled_bsdf(mat)
    set_bsdf_input(bsdf, ["Base Color"], color)
    set_bsdf_input(bsdf, ["Roughness"], roughness)
    set_bsdf_input(bsdf, ["Metallic"], metallic)
    if emission_color is not None and emission_strength > 0.0:
        set_bsdf_input(bsdf, ["Emission Color", "Emission"], emission_color)
        set_bsdf_input(bsdf, ["Emission Strength"], emission_strength)
    return mat


def make_translucent_mat(name, color, alpha=0.22, emission_strength=0.6):
    """Create a glowing translucent holographic / shadow-cone material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    mix = nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = alpha
    transp = nodes.new("ShaderNodeBsdfTransparent")
    em = nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = color
    em.inputs["Strength"].default_value = emission_strength
    links.new(transp.outputs["BSDF"], mix.inputs[1])
    links.new(em.outputs["Emission"], mix.inputs[2])
    links.new(mix.outputs["Shader"], out.inputs["Surface"])
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


def make_fresnel_atmosphere_mat(name, color, strength=2.4, power=3.2):
    """Create a limb-brightened atmospheric Fresnel glow shell material."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    mix = nodes.new("ShaderNodeMixShader")
    transp = nodes.new("ShaderNodeBsdfTransparent")
    em = nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = color
    em.inputs["Strength"].default_value = strength

    lw = nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    math_pow = nodes.new("ShaderNodeMath")
    math_pow.operation = "POWER"
    math_pow.inputs[1].default_value = power

    links.new(lw.outputs["Facing"], math_pow.inputs[0])
    links.new(math_pow.outputs["Value"], mix.inputs["Fac"])
    links.new(transp.outputs["BSDF"], mix.inputs[1])
    links.new(em.outputs["Emission"], mix.inputs[2])
    links.new(mix.outputs["Shader"], out.inputs["Surface"])
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


def make_procedural_planet_mat(name, col_a, col_b, col_c=None, scale=4.5, band_z=0.0, roughness=0.65, emission=0.08):
    """Create a rich procedural planet surface shader (supports rocky noise or gas-giant bands)."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = get_principled_bsdf(mat)
    set_bsdf_input(bsdf, ["Roughness"], roughness)

    tex = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0, 1.0, 1.0 + band_z * 6.0)

    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.58
    noise.inputs["Distortion"].default_value = 0.6 if band_z > 0 else 0.15

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.32
    ramp.color_ramp.elements[0].color = col_a
    ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[1].color = col_b
    if col_c is not None:
        elem = ramp.color_ramp.elements.new(0.84)
        elem.color = col_c

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18 if band_z == 0 else 0.03
    bump.inputs["Distance"].default_value = 0.05

    links.new(tex.outputs["Object"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    if emission > 0:
        set_bsdf_input(bsdf, ["Emission Color", "Emission"], col_b)
        set_bsdf_input(bsdf, ["Emission Strength"], emission)
    return mat


def make_sun_mat(name="Mat_Sun"):
    """Create boiling solar photosphere emission shader."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    em = nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 9.0

    tex = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 7.5
    noise.inputs["Detail"].default_value = 10.0
    noise.inputs["Distortion"].default_value = 1.1

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.95, 0.22, 0.02, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (1.0, 0.78, 0.18, 1.0)
    hot = ramp.color_ramp.elements.new(0.92)
    hot.color = (1.0, 0.96, 0.75, 1.0)

    links.new(tex.outputs["Object"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], em.inputs["Color"])
    links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def create_uv_sphere(col, name, radius, location=(0, 0, 0), segments=48, rings=24, mat=None):
    """Create a smooth UV sphere linked to collection."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    link_obj(obj, col)
    set_smooth(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def create_torus_ring(col, name, major_radius, minor_radius=0.03, location=(0, 0, 0), major_seg=96, minor_seg=12, mat=None):
    """Create a clean torus ring mesh via bmesh."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    for i in range(major_seg):
        theta = 2.0 * math.pi * i / major_seg
        cx = major_radius * math.cos(theta)
        cy = major_radius * math.sin(theta)
        for j in range(minor_seg):
            phi = 2.0 * math.pi * j / minor_seg
            r = major_radius + minor_radius * math.cos(phi)
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            z = minor_radius * math.sin(phi)
            bm.verts.new((x, y, z))
    bm.verts.ensure_lookup_table()
    for i in range(major_seg):
        i_next = (i + 1) % major_seg
        for j in range(minor_seg):
            j_next = (j + 1) % minor_seg
            v1 = bm.verts[i * minor_seg + j]
            v2 = bm.verts[i_next * minor_seg + j]
            v3 = bm.verts[i_next * minor_seg + j_next]
            v4 = bm.verts[i * minor_seg + j_next]
            bm.faces.new((v1, v2, v3, v4))
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    link_obj(obj, col)
    set_smooth(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def create_flat_annulus(col, name, inner_r, outer_r, location=(0, 0, 0), segments=96, mat=None):
    """Create a flat planetary ring / zone annulus."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    inner_verts = []
    outer_verts = []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        inner_verts.append(bm.verts.new((inner_r * ca, inner_r * sa, 0.0)))
        outer_verts.append(bm.verts.new((outer_r * ca, outer_r * sa, 0.0)))
    for i in range(segments):
        inext = (i + 1) % segments
        bm.faces.new((inner_verts[i], outer_verts[i], outer_verts[inext], inner_verts[inext]))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    link_obj(obj, col)
    set_smooth(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def create_cylinder(col, name, radius1, radius2, depth, location=(0, 0, 0), segments=32, mat=None):
    """Create a cylinder or frustum/cone via bmesh."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius1,
        radius2=radius2,
        depth=depth,
    )
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    link_obj(obj, col)
    set_smooth(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def create_arrow(col, name, start, end, shaft_radius=0.05, head_radius=0.14, head_len=0.35, mat=None):
    """Create a 3D physics vector arrow from start to end."""
    p0 = Vector(start)
    p1 = Vector(end)
    vec = p1 - p0
    total_len = vec.length
    if total_len < 1e-4:
        return None
    head_len = min(head_len, total_len * 0.45)
    shaft_len = total_len - head_len

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    if shaft_len > 1e-4:
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            segments=16,
            radius1=shaft_radius,
            radius2=shaft_radius,
            depth=shaft_len,
            matrix=Matrix.Translation((0, 0, shaft_len * 0.5)),
        )
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=16,
        radius1=head_radius,
        radius2=0.0,
        depth=head_len,
        matrix=Matrix.Translation((0, 0, shaft_len + head_len * 0.5)),
    )
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = p0
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = vec.normalized().to_track_quat("Z", "Y")
    link_obj(obj, col)
    set_smooth(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def create_text_label(col, name, text, location, size=0.6, mat=None, align_x="CENTER", rot=(math.pi / 2, 0.0, 0.0), extrude=0.015, parent=None):
    """Create a 3D textbook text object."""
    curve = bpy.data.curves.new(name=name + "_Curve", type="FONT")
    curve.body = text
    curve.size = size
    curve.align_x = align_x
    curve.align_y = "CENTER"
    curve.extrude = extrude
    curve.space_line = 1.18

    obj = bpy.data.objects.new(name, curve)
    obj.location = location
    obj.rotation_euler = rot
    link_obj(obj, col)
    if mat is not None:
        obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def create_box(col, name, size_xyz, location=(0, 0, 0), bevel=0.08, mat=None, parent=None):
    """Create a clean beveled box (for textbook cards, pedestals, scale bars)."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size_xyz, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    link_obj(obj, col)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
    set_smooth(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def create_textbook_plaque(
    col,
    name_prefix,
    location,
    chapter_tag,
    title,
    formula,
    body_lines,
    accent_mat,
    width=18.0,
    height=6.8,
    tilt_deg=8.0,
):
    """Build an ASTRION PPT-inspired 3D textbook card with accent strip, tag, title, formula, and notes."""
    root = bpy.data.objects.new(f"{name_prefix}_Root", None)
    root.location = location
    root.rotation_euler = (math.radians(-tilt_deg), 0.0, 0.0)
    link_obj(root, col)

    panel_mat = make_matte_or_metal_mat(f"{name_prefix}_PanelMat", PALETTE["plaque_bg"], roughness=0.35, metallic=0.15)
    tag_mat = make_emissive_mat(f"{name_prefix}_TagMat", PALETTE["sky_cyan"], strength=2.6)
    title_mat = make_emissive_mat(f"{name_prefix}_TitleMat", PALETTE["white"], strength=2.2)
    formula_mat = make_emissive_mat(f"{name_prefix}_FormulaMat", PALETTE["gold"], strength=2.4)
    body_mat = make_emissive_mat(f"{name_prefix}_BodyMat", PALETTE["muted_text"], strength=1.5)

    # Main dark navy card backing
    create_box(col, f"{name_prefix}_Card", (width, 0.35, height), (0, 0, 0), bevel=0.12, mat=panel_mat, parent=root)
    # Left colored accent stripe (matches PPT card style)
    create_box(
        col,
        f"{name_prefix}_Accent",
        (0.32, 0.42, height - 0.3),
        (-width * 0.5 + 0.25, -0.02, 0),
        bevel=0.05,
        mat=accent_mat,
        parent=root,
    )

    left_x = -width * 0.5 + 0.95
    y_front = -0.22

    create_text_label(
        col,
        f"{name_prefix}_Tag",
        chapter_tag,
        (left_x, y_front, height * 0.5 - 0.85),
        size=0.45,
        mat=tag_mat,
        align_x="LEFT",
        parent=root,
    )
    create_text_label(
        col,
        f"{name_prefix}_Title",
        title,
        (left_x, y_front, height * 0.5 - 1.75),
        size=0.82,
        mat=title_mat,
        align_x="LEFT",
        parent=root,
    )
    create_text_label(
        col,
        f"{name_prefix}_Formula",
        formula,
        (left_x, y_front, height * 0.5 - 2.95),
        size=0.56,
        mat=formula_mat,
        align_x="LEFT",
        parent=root,
    )
    body_text = "\n".join(body_lines)
    create_text_label(
        col,
        f"{name_prefix}_Body",
        body_text,
        (left_x, y_front, height * 0.5 - 4.45),
        size=0.42,
        mat=body_mat,
        align_x="LEFT",
        parent=root,
    )
    return root


def add_chapter_light(col, name, location, energy=2500.0, size=18.0, color=(0.88, 0.93, 1.0)):
    """Add a soft studio area light aimed downward/inward at a textbook station."""
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.energy = energy
    ldata.size = size
    ldata.color = color
    lobj = bpy.data.objects.new(name, ldata)
    lobj.location = location
    lobj.rotation_euler = (math.radians(32), 0.0, 0.0)
    link_obj(lobj, col)
    return lobj


def create_camera(col, name, location, target, lens=35.0):
    """Create a camera aimed cleanly at a target 3D point."""
    cdata = bpy.data.cameras.new(name=name)
    cdata.lens = lens
    cdata.clip_end = 2000.0
    cobj = bpy.data.objects.new(name, cdata)
    cobj.location = Vector(location)
    direction = Vector(target) - Vector(location)
    cobj.rotation_mode = "QUATERNION"
    cobj.rotation_quaternion = direction.to_track_quat("-Z", "Y")
    link_obj(cobj, col)
    return cobj
