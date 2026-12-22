"""
Headless Blender 5.2 Photoreal Cycles Studio Renderer for Sculta / Three.js .glb Assets.
Runs on CPU + OpenImageDenoise so it NEVER fights a running local LLM for VRAM!

Usage (relaunches itself inside BLENDER_BIN, default `blender`):
  python blender_studio_render.py <input.glb> <output.png> [samples=72]
"""
import math
import os
import subprocess
import sys
from pathlib import Path

try:
    import bpy
except ImportError:
    sys.exit(subprocess.call([os.environ.get("BLENDER_BIN", "blender"), "--background", "--python", __file__, "--", *sys.argv[1:]]))
from mathutils import Vector


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    if len(argv) < 2:
        raise SystemExit("Usage: python blender_studio_render.py <in.glb> <out.png> [samples]")
    glb_in = Path(argv[0]).resolve()
    png_out = Path(argv[1]).resolve()
    samples = int(argv[2]) if len(argv) >= 3 else 72
    return glb_in, png_out, samples


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def enhance_materials_procedurally():
    """Add real procedural micro-bump, roughness variation, and refractive glass to imported GLB materials."""
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            mat.use_nodes = True
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue

        name_l = mat.name.lower()
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Detail"].default_value = 8.0
        noise.inputs["Roughness"].default_value = 0.6
        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

        # Optical glass / refractive materials
        if "glass" in name_l or "lens" in name_l:
            bsdf.inputs["Roughness"].default_value = 0.03
            bsdf.inputs["IOR"].default_value = 1.52
            if "Transmission Weight" in bsdf.inputs:
                bsdf.inputs["Transmission Weight"].default_value = 0.94
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = 1.0
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = 0.8
            continue

        # Emissive flames / lamps
        if "flame" in name_l or "lamp" in name_l or "glow" in name_l:
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = 8.0
            continue

        # Procedural micro-surface bump + roughness breakup so nothing looks like sterile CG plastic
        is_metal = bsdf.inputs["Metallic"].default_value > 0.5 or any(
            k in name_l for k in ("chrome", "brass", "steel", "ti", "alu", "metal", "iron")
        )
        is_painted = any(k in name_l for k in ("enamel", "red", "rosso", "porcelain", "paint"))

        noise.inputs["Scale"].default_value = 45.0 if is_metal else 30.0
        bump = nt.nodes.new("ShaderNodeBump")
        if is_metal:
            bump.inputs["Strength"].default_value = 0.04 if "chrome" in name_l or "polished" in name_l else 0.10
            bump.inputs["Distance"].default_value = 0.002
        elif is_painted:
            bump.inputs["Strength"].default_value = 0.025
            bump.inputs["Distance"].default_value = 0.001
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = 0.85
                bsdf.inputs["Coat Roughness"].default_value = 0.06
        else:
            bump.inputs["Strength"].default_value = 0.14
            bump.inputs["Distance"].default_value = 0.003

        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        # Subtle roughness variation around the base roughness
        base_r = bsdf.inputs["Roughness"].default_value
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.25
        mr.inputs["From Max"].default_value = 0.75
        mr.inputs["To Min"].default_value = max(0.03, base_r - 0.08)
        mr.inputs["To Max"].default_value = min(0.95, base_r + 0.10)
        nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])


def compute_bounds(objs):
    pts = []
    for obj in objs:
        if obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            pts.append(obj.matrix_world @ Vector(corner))
    if not pts:
        return Vector((0, 0, 0)), Vector((1, 1, 1))
    bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return bmin, bmax


def build_studio(bmin: Vector, bmax: Vector):
    center = (bmin + bmax) * 0.5
    size = bmax - bmin
    radius = max(0.05, size.length * 0.5)

    # Dark slate studio tabletop / floor right at bmin.z with subtle roughness texture
    bpy.ops.mesh.primitive_plane_add(size=radius * 24.0, location=(center.x, center.y, bmin.z))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    fmat = bpy.data.materials.new("StudioSlate")
    fmat.use_nodes = True
    nt = fmat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.045, 0.050, 0.058, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.38
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.6
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 18.0
    ns.inputs["Detail"].default_value = 6.0
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = 0.24
    mr.inputs["To Max"].default_value = 0.48
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.05
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(ns.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    floor.data.materials.append(fmat)

    # Soft studio gradient world (subtle warm/cool ambient so chrome & brass gleam!)
    world = bpy.data.worlds.new("StudioWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    bg = next(n for n in wnt.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.06, 0.07, 0.085, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    def add_softbox(name, loc, energy, color, sz_x, sz_y):
        bpy.ops.object.light_add(type="AREA", location=loc)
        l = bpy.context.active_object
        l.name = name
        l.data.shape = "RECTANGLE"
        l.data.size = sz_x
        l.data.size_y = sz_y
        l.data.energy = energy
        l.data.color = color
        direction = (center - Vector(loc)).normalized()
        l.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return l

    scale_e = (radius / 0.3) ** 2
    # Warm hero key softbox (front-right-high)
    add_softbox("KeyLight", (center.x + radius * 2.2, center.y - radius * 2.4, center.z + radius * 1.9), 42.0 * scale_e, (1.0, 0.94, 0.86), radius * 1.6, radius * 1.2)
    # Cool fill softbox (front-left)
    add_softbox("FillLight", (center.x - radius * 2.6, center.y - radius * 1.4, center.z + radius * 1.1), 16.0 * scale_e, (0.78, 0.88, 1.0), radius * 2.2, radius * 1.4)
    # Crisp rim/backlight (rear-left-high to pop silhouettes and glass edges)
    add_softbox("RimLight", (center.x - radius * 1.4, center.y + radius * 2.6, center.z + radius * 2.1), 36.0 * scale_e, (0.95, 0.97, 1.0), radius * 2.0, radius * 0.9)
    # Overhead specular strip (makes chrome/enamel shoulders catch sleek reflections)
    add_softbox("TopStrip", (center.x, center.y - radius * 0.2, center.z + radius * 3.0), 18.0 * scale_e, (1.0, 0.99, 0.97), radius * 2.6, radius * 0.7)

    # Camera framed at dramatic 3/4 hero angle with subtle DOF
    cam_data = bpy.data.cameras.new("HeroCam")
    cam_data.lens = 50.0
    cam_data.clip_start, cam_data.clip_end = radius * 0.01, radius * 100.0  # any model scale
    cam_obj = bpy.data.objects.new("HeroCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    dist = max(radius * 3.6, size.z * 2.65)
    cam_loc = Vector((center.x + dist * 0.62, center.y - dist * 0.78, center.z + dist * 0.24))
    cam_obj.location = cam_loc
    target = Vector((center.x, center.y, center.z + size.z * 0.02))
    cam_obj.rotation_euler = (target - cam_loc).normalized().to_track_quat("-Z", "Y").to_euler()
    cam_data.dof.use_dof = True
    cam_data.dof.focus_distance = (target - cam_loc).length
    cam_data.dof.aperture_fstop = 5.6


def main():
    glb_in, png_out, samples = parse_args()
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(glb_in))

    # Apply smooth auto-shading cleanly without losing crisp edges
    imported = list(bpy.context.scene.objects)
    enhance_materials_procedurally()
    bmin, bmax = compute_bounds(imported)
    build_studio(bmin, bmax)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 8
    scene.cycles.transparent_max_bounces = 8

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # AgX filmic photoreal color management
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = 0.15

    png_out.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(png_out)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED_OK: {png_out}")


if __name__ == "__main__":
    main()
