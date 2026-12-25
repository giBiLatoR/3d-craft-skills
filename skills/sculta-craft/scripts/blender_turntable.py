"""
Headless Blender 5.2 Museum-Grade Diorama Still & 360-Degree Turntable Renderer for .glb Assets.
Automatically upgrades flat glTF material slots into scale-normalized procedural PBR shaders:
  - ShaderNodeAmbientOcclusion crevice darkening (makes every carved arch, pilaster, stair & crag pop!)
  - Limestone/Sandstone/Brick ashlar coursing + weathered warmth
  - Granite/Cliff stratified Voronoi rock + upward-slope moss blending (Normal.Z > 0.62)
  - Walnut/Wood rich directional grain + satin clearcoat
  - Slate shingles + subtle specular sheen
  - Refractive turquoise water + frothy waterfall mist/foam
  - Crisp directional architectural SUN key + soft sky fill + warm rim (`--backdrop light|dark`)

Usage (auto-relaunches inside BLENDER_BIN, default `blender`):
  python blender_turntable.py model.glb --still hero.png --backdrop light --samples 64
  python blender_turntable.py model.glb --turntable orbit.mp4 --backdrop dark --frames 90 --fps 24
"""
import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

def find_blender_bin() -> str:
    env = os.environ.get("BLENDER_BIN")
    if env:
        return env
    found = shutil.which("blender")
    if found:
        return found
    for base in (Path("C:/Program Files/Blender Foundation"), Path("/Applications/Blender.app/Contents/MacOS")):
        if base.exists():
            cands = sorted(base.glob("**/blender.exe" if os.name == "nt" else "Blender"), reverse=True)
            if cands:
                return str(cands[0])
    return "blender"


try:
    import bpy
except ImportError:
    sys.exit(subprocess.call([find_blender_bin(), "--background", "--python", __file__, "--", *sys.argv[1:]]))
from mathutils import Vector


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    ap = argparse.ArgumentParser(description="Headless Blender 5.2 Museum-Grade Diorama Still & 360 Turntable Renderer")
    ap.add_argument("glb", help="Input .glb path")
    ap.add_argument("--still", default="", help="Output 1920x1080 hero PNG path")
    ap.add_argument("--turntable", default="", help="Output 1280x720 360-deg turntable MP4 path")
    ap.add_argument("--plinth", action="store_true", help="Add an external dark walnut-and-brass display plinth under the model")
    ap.add_argument("--backdrop", choices=["light", "dark"], default="light", help="Studio backdrop: light (clean museum cyclorama) or dark (moody obsidian exhibition)")
    ap.add_argument("--samples", type=int, default=64, help="Cycles samples for --still (default 64)")
    ap.add_argument("--frames", type=int, default=90, help="Turntable frame count (default 90)")
    ap.add_argument("--fps", type=int, default=24, help="Turntable FPS (default 24)")
    ap.add_argument("--engine", choices=["eevee", "cycles"], default="eevee", help="Engine for --turntable video (eevee is ~10x faster)")
    ap.add_argument("--azimuth", type=float, default=38.0, help="Hero camera azimuth degrees around +Z from -Y (default 38)")
    ap.add_argument("--elevation", type=float, default=27.0, help="Hero camera elevation degrees (default 27)")
    return ap.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def compute_bounds(objs):
    pts = []
    for o in objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            pts.append(o.matrix_world @ Vector(c))
    if not pts:
        return Vector((0, 0, 0)), Vector((1, 1, 1))
    return (
        Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
        Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))),
    )


def mix_color_node(nt, blend_type="MULTIPLY", fac=0.65):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = blend_type
    m.inputs["Factor"].default_value = fac
    return m


def add_ao_multiply(nt, color_socket, radius, strength=0.68, dist_mult=0.045):
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.only_local = False
    ao.inputs["Distance"].default_value = max(0.01, radius * dist_mult)
    # Darken crevices strongly for miniature scale readability
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.12
    ramp.color_ramp.elements[0].color = (0.16, 0.14, 0.12, 1.0)
    ramp.color_ramp.elements[1].position = 0.88
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao.outputs["AO"], ramp.inputs["Fac"])

    mult = mix_color_node(nt, "MULTIPLY", strength)
    nt.links.new(color_socket, mult.inputs["A"])
    nt.links.new(ramp.outputs["Color"], mult.inputs["B"])
    return mult.outputs["Result"]


def enhance_materials(radius: float):
    # Scale-normalized frequency: works identically for 0.3m props AND 200m dioramas!
    inv_r = 1.0 / max(0.1, radius)
    bump_dist = max(0.001, radius * 0.004)

    for mat in bpy.data.materials:
        nt = mat.node_tree
        if nt is None:
            continue
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        name_l = mat.name.lower()
        orig_col = tuple(bsdf.inputs["Base Color"].default_value)

        # World-space coordinates ensure consistent texture scale across ALL parts & inst() copies!
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        wpos = geom.outputs["Position"]

        # 1. Glowing windows / lanterns / fire
        if any(k in name_l for k in ("glow", "lamp", "lantern", "flame", "emissive")):
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (1.0, 0.72, 0.34, 1.0)
                bsdf.inputs["Emission Strength"].default_value = 4.2
            bsdf.inputs["Roughness"].default_value = 0.18
            continue

        # 2. Dark window interior recesses (deep shadowed glass/interior)
        if any(k in name_l for k in ("interior", "backing", "dark_recess", "shadow")):
            bsdf.inputs["Base Color"].default_value = (0.04, 0.045, 0.055, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.85
            continue

        # 3. Clear glass
        if "glass" in name_l and "window_glow" not in name_l:
            bsdf.inputs["Roughness"].default_value = 0.04
            bsdf.inputs["IOR"].default_value = 1.52
            if "Transmission Weight" in bsdf.inputs:
                bsdf.inputs["Transmission Weight"].default_value = 0.90
            continue

        # 4. Water / Lagoon / Pool / Waterfalls
        if any(k in name_l for k in ("water", "river", "pool", "lagoon", "cascade", "fall", "foam", "mist")):
            ns = nt.nodes.new("ShaderNodeTexNoise")
            ns.inputs["Scale"].default_value = 48.0 * inv_r
            ns.inputs["Detail"].default_value = 8.0
            ns.inputs["Roughness"].default_value = 0.65
            nt.links.new(wpos, ns.inputs["Vector"])
            bump = nt.nodes.new("ShaderNodeBump")
            nt.links.new(ns.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

            if any(k in name_l for k in ("foam", "fall", "cascade", "mist")):
                bsdf.inputs["Base Color"].default_value = (0.86, 0.93, 0.96, 1.0)
                bsdf.inputs["Roughness"].default_value = 0.28
                bump.inputs["Strength"].default_value = 0.35
                bump.inputs["Distance"].default_value = bump_dist * 1.4
                if "Emission Strength" in bsdf.inputs:
                    bsdf.inputs["Emission Color"].default_value = (0.78, 0.90, 0.98, 1.0)
                    bsdf.inputs["Emission Strength"].default_value = 0.25
            else:
                # Deep turquoise-emerald lagoon with AO shoreline tint & wave ripples
                c_mix = mix_color_node(nt, "MIX", 0.45)
                c_mix.inputs["A"].default_value = (0.06, 0.24, 0.26, 1.0)
                c_mix.inputs["B"].default_value = (0.14, 0.44, 0.46, 1.0)
                nt.links.new(ns.outputs["Fac"], c_mix.inputs["Factor"])
                nt.links.new(add_ao_multiply(nt, c_mix.outputs["Result"], radius, 0.55, 0.05), bsdf.inputs["Base Color"])
                bsdf.inputs["Roughness"].default_value = 0.06
                bsdf.inputs["IOR"].default_value = 1.333
                if "Coat Weight" in bsdf.inputs:
                    bsdf.inputs["Coat Weight"].default_value = 0.95
                bump.inputs["Strength"].default_value = 0.18
                bump.inputs["Distance"].default_value = bump_dist * 0.7
            continue

        # 5. Walnut / Mahogany Plinth Wood Grain
        if any(k in name_l for k in ("walnut", "plinth", "wood", "mahogany", "timber", "bark")):
            wave = nt.nodes.new("ShaderNodeTexWave")
            wave.wave_type = "BANDS"
            wave.bands_direction = "DIAGONAL"
            wave.inputs["Scale"].default_value = 6.5 * inv_r
            wave.inputs["Distortion"].default_value = 6.5
            wave.inputs["Detail"].default_value = 6.0
            nt.links.new(wpos, wave.inputs["Vector"])

            c_mix = mix_color_node(nt, "MIX", 1.0)
            c_mix.inputs["A"].default_value = (orig_col[0] * 0.48, orig_col[1] * 0.44, orig_col[2] * 0.40, 1.0)
            c_mix.inputs["B"].default_value = (min(1.0, orig_col[0] * 1.15), min(1.0, orig_col[1] * 1.05), min(1.0, orig_col[2] * 0.95), 1.0)
            nt.links.new(wave.outputs["Fac"], c_mix.inputs["Factor"])
            nt.links.new(add_ao_multiply(nt, c_mix.outputs["Result"], radius, 0.55, 0.03), bsdf.inputs["Base Color"])

            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.14
            bump.inputs["Distance"].default_value = bump_dist * 0.5
            nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
            bsdf.inputs["Roughness"].default_value = 0.34 if "bark" not in name_l else 0.90
            if "Coat Weight" in bsdf.inputs and "bark" not in name_l:
                bsdf.inputs["Coat Weight"].default_value = 0.45
            continue

        # 6. Granite / Cliff / Rock / Crags — Domain-Warped Stratified FBM Granite + Upward-Slope Moss!
        if any(k in name_l for k in ("cliff", "rock", "granite", "crag", "boulder", "mountain")):
            # Domain-warp coordinates for natural layered geological rock strata (NO Voronoi giraffe grid!)
            mapping = nt.nodes.new("ShaderNodeMapping")
            mapping.inputs["Scale"].default_value = (1.0, 1.0, 2.4)
            nt.links.new(wpos, mapping.inputs["Vector"])

            ns_warp = nt.nodes.new("ShaderNodeTexNoise")
            ns_warp.inputs["Scale"].default_value = 4.5 * inv_r
            ns_warp.inputs["Detail"].default_value = 8.0
            ns_warp.inputs["Roughness"].default_value = 0.65
            nt.links.new(mapping.outputs["Vector"], ns_warp.inputs["Vector"])

            ns = nt.nodes.new("ShaderNodeTexNoise")
            ns.inputs["Scale"].default_value = 14.0 * inv_r
            ns.inputs["Detail"].default_value = 12.0
            ns.inputs["Roughness"].default_value = 0.72
            ns.inputs["Distortion"].default_value = 1.15
            nt.links.new(mapping.outputs["Vector"], ns.inputs["Vector"])

            ns_fine = nt.nodes.new("ShaderNodeTexNoise")
            ns_fine.inputs["Scale"].default_value = 42.0 * inv_r
            ns_fine.inputs["Detail"].default_value = 8.0
            ns_fine.inputs["Roughness"].default_value = 0.75
            nt.links.new(wpos, ns_fine.inputs["Vector"])

            # Natural warm-grey Alpine granite color gradient
            rock_col = mix_color_node(nt, "MIX", 0.5)
            rock_col.inputs["A"].default_value = (0.13, 0.125, 0.12, 1.0)
            rock_col.inputs["B"].default_value = (0.38, 0.36, 0.32, 1.0)
            nt.links.new(ns.outputs["Fac"], rock_col.inputs["Factor"])

            rock_strata = mix_color_node(nt, "MULTIPLY", 0.45)
            rock_strata.inputs["B"].default_value = (0.65, 0.63, 0.58, 1.0)
            nt.links.new(rock_col.outputs["Result"], rock_strata.inputs["A"])
            nt.links.new(ns_warp.outputs["Fac"], rock_strata.inputs["Factor"])

            # Upward-facing slope moss mask modulated by noise (natural grassy/mossy rock ledges)
            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            nt.links.new(geom.outputs["Normal"], sep.inputs["Vector"])
            moss_mr = nt.nodes.new("ShaderNodeMapRange")
            moss_mr.clamp = True
            moss_mr.inputs["From Min"].default_value = 0.56
            moss_mr.inputs["From Max"].default_value = 0.86
            nt.links.new(sep.outputs["Z"], moss_mr.inputs["Value"])

            moss_mod = nt.nodes.new("ShaderNodeMath")
            moss_mod.operation = "MULTIPLY"
            nt.links.new(moss_mr.outputs["Result"], moss_mod.inputs[0])
            nt.links.new(ns_warp.outputs["Fac"], moss_mod.inputs[1])

            moss_mix = mix_color_node(nt, "MIX", 0.5)
            moss_mix.inputs["B"].default_value = (0.16, 0.25, 0.10, 1.0)
            nt.links.new(rock_strata.outputs["Result"], moss_mix.inputs["A"])
            nt.links.new(moss_mod.outputs["Value"], moss_mix.inputs["Factor"])

            nt.links.new(add_ao_multiply(nt, moss_mix.outputs["Result"], radius, 0.82, 0.065), bsdf.inputs["Base Color"])

            b_add = nt.nodes.new("ShaderNodeMath")
            b_add.operation = "MULTIPLY_ADD"
            b_add.inputs[1].default_value = 0.65
            nt.links.new(ns.outputs["Fac"], b_add.inputs[0])
            nt.links.new(ns_fine.outputs["Fac"], b_add.inputs[2])
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.85
            bump.inputs["Distance"].default_value = bump_dist * 3.2
            nt.links.new(b_add.outputs["Value"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
            bsdf.inputs["Roughness"].default_value = 0.92
            continue

        # 7. Foliage / Cypress / Hedge / Shrub / Moss — Rich Multi-Tone Botanical Shading
        if any(k in name_l for k in ("cypress", "hedge", "shrub", "foliage", "leaf", "tree", "moss", "grass")):
            ns = nt.nodes.new("ShaderNodeTexNoise")
            ns.inputs["Scale"].default_value = 36.0 * inv_r
            ns.inputs["Detail"].default_value = 8.0
            nt.links.new(wpos, ns.inputs["Vector"])

            f_mix = mix_color_node(nt, "MIX", 0.5)
            f_mix.inputs["A"].default_value = (orig_col[0] * 0.55, orig_col[1] * 0.62, orig_col[2] * 0.52, 1.0)
            f_mix.inputs["B"].default_value = (min(1.0, orig_col[0] * 1.35), min(1.0, orig_col[1] * 1.28), min(1.0, orig_col[2] * 1.05), 1.0)
            nt.links.new(ns.outputs["Fac"], f_mix.inputs["Factor"])
            nt.links.new(add_ao_multiply(nt, f_mix.outputs["Result"], radius, 0.72, 0.04), bsdf.inputs["Base Color"])

            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.55
            bump.inputs["Distance"].default_value = bump_dist * 1.5
            nt.links.new(ns.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
            bsdf.inputs["Roughness"].default_value = 0.86
            continue

        # 8. Slate Roof Shingles
        if any(k in name_l for k in ("slate", "roof", "shingle", "tile")):
            ns = nt.nodes.new("ShaderNodeTexNoise")
            ns.inputs["Scale"].default_value = 30.0 * inv_r
            ns.inputs["Detail"].default_value = 6.0
            nt.links.new(wpos, ns.inputs["Vector"])

            s_mix = mix_color_node(nt, "MIX", 0.5)
            s_mix.inputs["A"].default_value = (orig_col[0] * 0.65, orig_col[1] * 0.68, orig_col[2] * 0.78, 1.0)
            s_mix.inputs["B"].default_value = (min(1.0, orig_col[0] * 1.25), min(1.0, orig_col[1] * 1.25), min(1.0, orig_col[2] * 1.25), 1.0)
            nt.links.new(ns.outputs["Fac"], s_mix.inputs["Factor"])
            nt.links.new(add_ao_multiply(nt, s_mix.outputs["Result"], radius, 0.65, 0.04), bsdf.inputs["Base Color"])

            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.28
            bump.inputs["Distance"].default_value = bump_dist * 0.8
            nt.links.new(ns.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
            bsdf.inputs["Roughness"].default_value = 0.44
            continue

        # 9. Metals (Gold ribs, Brass, Iron, Chrome)
        is_metal = bsdf.inputs["Metallic"].default_value > 0.5 or any(k in name_l for k in ("gold", "brass", "chrome", "steel", "iron", "copper"))
        if is_metal:
            ns = nt.nodes.new("ShaderNodeTexNoise")
            ns.inputs["Scale"].default_value = 50.0 * inv_r
            ns.inputs["Detail"].default_value = 5.0
            nt.links.new(wpos, ns.inputs["Vector"])
            mr = nt.nodes.new("ShaderNodeMapRange")
            base_r = bsdf.inputs["Roughness"].default_value
            mr.inputs["To Min"].default_value = max(0.08, base_r - 0.08)
            mr.inputs["To Max"].default_value = min(0.60, base_r + 0.08)
            nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
            nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.06
            bump.inputs["Distance"].default_value = bump_dist * 0.3
            nt.links.new(ns.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
            continue

        # 10. Architectural Stone / Masonry / Limestone / Courtyard — Weathered Ashlar Stone + AO Crevices!
        if any(k in name_l for k in ("stone", "masonry", "limestone", "sandstone", "brick", "concrete", "plaster", "bridge", "courtyard", "pave", "marble", "wall", "trim")):
            ns_macro = nt.nodes.new("ShaderNodeTexNoise")
            ns_macro.inputs["Scale"].default_value = 9.0 * inv_r
            ns_macro.inputs["Detail"].default_value = 8.0
            ns_macro.inputs["Roughness"].default_value = 0.68
            nt.links.new(wpos, ns_macro.inputs["Vector"])

            ns_fine = nt.nodes.new("ShaderNodeTexNoise")
            ns_fine.inputs["Scale"].default_value = 45.0 * inv_r
            ns_fine.inputs["Detail"].default_value = 6.0
            nt.links.new(wpos, ns_fine.inputs["Vector"])

            course = nt.nodes.new("ShaderNodeTexWave")
            course.wave_type = "BANDS"
            course.bands_direction = "Z"
            course.inputs["Scale"].default_value = 34.0 * inv_r
            course.inputs["Distortion"].default_value = 0.45
            nt.links.new(wpos, course.inputs["Vector"])

            c_var = mix_color_node(nt, "MIX", 0.5)
            c_var.inputs["A"].default_value = (orig_col[0] * 0.74, orig_col[1] * 0.71, orig_col[2] * 0.66, 1.0)
            c_var.inputs["B"].default_value = (min(1.0, orig_col[0] * 1.04), min(1.0, orig_col[1] * 1.02), min(1.0, orig_col[2] * 0.96), 1.0)
            nt.links.new(ns_macro.outputs["Fac"], c_var.inputs["Factor"])

            c_course = mix_color_node(nt, "MULTIPLY", 0.07)
            nt.links.new(c_var.outputs["Result"], c_course.inputs["A"])
            nt.links.new(course.outputs["Color"], c_course.inputs["B"])

            nt.links.new(add_ao_multiply(nt, c_course.outputs["Result"], radius, 0.76, 0.045), bsdf.inputs["Base Color"])

            b_mix = nt.nodes.new("ShaderNodeMath")
            b_mix.operation = "MULTIPLY_ADD"
            b_mix.inputs[1].default_value = 0.22
            nt.links.new(course.outputs["Fac"], b_mix.inputs[0])
            nt.links.new(ns_fine.outputs["Fac"], b_mix.inputs[2])
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.24
            bump.inputs["Distance"].default_value = bump_dist * 0.9
            nt.links.new(b_mix.outputs["Value"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

            base_r = max(0.55, bsdf.inputs["Roughness"].default_value)
            mr = nt.nodes.new("ShaderNodeMapRange")
            mr.inputs["To Min"].default_value = max(0.45, base_r - 0.12)
            mr.inputs["To Max"].default_value = min(0.95, base_r + 0.08)
            nt.links.new(ns_macro.outputs["Fac"], mr.inputs["Value"])
            nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
            continue

        # 11. Studio Props (Enamel, Lacquer, Porcelain, Rubber, Painted Panels, Plastic) — Clean PBR + AO Crevices!
        ns_micro = nt.nodes.new("ShaderNodeTexNoise")
        ns_micro.inputs["Scale"].default_value = 38.0 * inv_r
        ns_micro.inputs["Detail"].default_value = 6.0
        ns_micro.inputs["Roughness"].default_value = 0.55
        nt.links.new(wpos, ns_micro.inputs["Vector"])

        is_gloss = any(k in name_l for k in ("enamel", "paint", "lacquer", "porcelain", "ceramic", "cup", "gloss", "red", "white", "body"))
        is_rubber = any(k in name_l for k in ("rubber", "tire", "tyre", "grip", "cord", "cable", "bakelite", "matte", "tread"))

        base_node = nt.nodes.new("ShaderNodeRGB")
        base_node.outputs["Color"].default_value = orig_col
        nt.links.new(add_ao_multiply(nt, base_node.outputs["Color"], radius, 0.42, 0.04), bsdf.inputs["Base Color"])

        base_r = bsdf.inputs["Roughness"].default_value
        if is_gloss and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.85
            bsdf.inputs["Coat Roughness"].default_value = 0.06
            bump_str = 0.025
        elif is_rubber:
            base_r = max(0.70, base_r)
            bump_str = 0.14
        else:
            bump_str = 0.06

        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = max(0.05, base_r - 0.06)
        mr.inputs["To Max"].default_value = min(0.95, base_r + 0.06)
        nt.links.new(ns_micro.outputs["Fac"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_str
        bump.inputs["Distance"].default_value = bump_dist * 0.4
        nt.links.new(ns_micro.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def build_stage(bmin: Vector, bmax: Vector, add_plinth: bool, backdrop: str, azimuth_deg: float, elevation_deg: float):
    center = (bmin + bmax) * 0.5
    size = bmax - bmin
    radius = max(0.1, size.length * 0.5)
    floor_z = bmin.z

    if add_plinth:
        pw = max(size.x, size.y) * 1.08
        ph = max(size.z * 0.055, radius * 0.04)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(center.x, center.y, bmin.z - ph * 0.5))
        plinth = bpy.context.active_object
        plinth.name = "DisplayPlinth"
        plinth.scale = (pw, pw, ph)
        bpy.ops.object.transform_apply(scale=True)
        bev = plinth.modifiers.new("Bevel", "BEVEL")
        bev.width = ph * 0.24
        bev.segments = 3

        pmat = bpy.data.materials.new("DarkWalnutPlinth")
        bsdf = next(n for n in pmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (0.09, 0.052, 0.032, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.30
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.5
        plinth.data.materials.append(pmat)
        floor_z = bmin.z - ph

    # Studio backdrop floor
    bpy.ops.mesh.primitive_plane_add(size=radius * 32.0, location=(center.x, center.y, floor_z - radius * 0.0005))
    floor = bpy.context.active_object
    fmat = bpy.data.materials.new("StudioBackdrop")
    fbsdf = next(n for n in fmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    if backdrop == "light":
        fbsdf.inputs["Base Color"].default_value = (0.76, 0.77, 0.79, 1.0)
        fbsdf.inputs["Roughness"].default_value = 0.65
    else:
        fbsdf.inputs["Base Color"].default_value = (0.045, 0.055, 0.072, 1.0)
        fbsdf.inputs["Roughness"].default_value = 0.40
    floor.data.materials.append(fmat)

    # World background
    world = bpy.data.worlds.new("DioramaWorld")
    bpy.context.scene.world = world
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    if backdrop == "light":
        bg.inputs["Color"].default_value = (0.82, 0.85, 0.90, 1.0)
        bg.inputs["Strength"].default_value = 0.55
    else:
        bg.inputs["Color"].default_value = (0.09, 0.12, 0.17, 1.0)
        bg.inputs["Strength"].default_value = 0.65

    # Crisp Architectural SUN Key (real sharp-yet-soft shadows across arches, stairs & cliffs!)
    bpy.ops.object.light_add(type="SUN", location=(center.x + radius * 2.0, center.y - radius * 2.2, center.z + radius * 2.4))
    sun = bpy.context.active_object
    sun.name = "ArchitecturalSunKey"
    sun.data.energy = 3.8 if backdrop == "light" else 4.6
    sun.data.color = (1.0, 0.93, 0.80)
    sun.data.angle = math.radians(3.2)
    sun_dir = (center - Vector(sun.location)).normalized()
    sun.rotation_euler = sun_dir.to_track_quat("-Z", "Y").to_euler()

    # Soft cool opposite sky fill + warm back rim (area lights scaled gently so sun shadows stay rich!)
    def add_area(name, loc, energy, color, sx, sy):
        bpy.ops.object.light_add(type="AREA", location=loc)
        l = bpy.context.active_object
        l.name = name
        l.data.shape = "RECTANGLE"
        l.data.size = sx
        l.data.size_y = sy
        l.data.energy = energy
        l.data.color = color
        l.rotation_euler = (center - Vector(loc)).normalized().to_track_quat("-Z", "Y").to_euler()

    se = (radius / 0.3) ** 2
    add_area("CoolSkyFill", (center.x - radius * 2.8, center.y - radius * 1.2, center.z + radius * 1.4), 10.0 * se, (0.74, 0.86, 1.0), radius * 2.5, radius * 1.8)
    add_area("WarmBackRim", (center.x - radius * 1.2, center.y + radius * 2.8, center.z + radius * 1.9), 22.0 * se, (1.0, 0.88, 0.72), radius * 2.0, radius * 1.2)

    # Camera + Orbit Pivot for 360 Turntable
    pivot = bpy.data.objects.new("CameraPivot", None)
    pivot.location = Vector((center.x, center.y, center.z + size.z * 0.03))
    bpy.context.scene.collection.objects.link(pivot)

    cam_data = bpy.data.cameras.new("DioramaCam")
    cam_data.lens = 52.0
    cam_data.clip_start, cam_data.clip_end = radius * 0.01, radius * 120.0
    cam_obj = bpy.data.objects.new("DioramaCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    cam_obj.parent = pivot
    bpy.context.scene.camera = cam_obj

    dist = max(radius * 3.85, size.z * 3.25)
    az = math.radians(azimuth_deg)
    el = math.radians(elevation_deg)
    local_eye = Vector((
        dist * math.cos(el) * math.sin(az),
        -dist * math.cos(el) * math.cos(az),
        dist * math.sin(el),
    ))
    cam_obj.location = local_eye
    cam_obj.rotation_euler = (-local_eye).normalized().to_track_quat("-Z", "Y").to_euler()
    return pivot


def configure_color(scene, backdrop: str):
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = -0.15 if backdrop == "light" else 0.05


def main():
    args = parse_args()
    glb_in = Path(args.glb).resolve()
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(glb_in))
    imported = list(bpy.context.scene.objects)
    bmin, bmax = compute_bounds(imported)
    radius = max(0.1, (bmax - bmin).length * 0.5)
    enhance_materials(radius)
    pivot = build_stage(bmin, bmax, args.plinth, args.backdrop, args.azimuth, args.elevation)

    scene = bpy.context.scene
    configure_color(scene, args.backdrop)

    if args.still:
        still_out = Path(args.still).resolve()
        still_out.parent.mkdir(parents=True, exist_ok=True)
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = args.samples
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 8
        scene.render.resolution_x = 1920
        scene.render.resolution_y = 1080
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(still_out)
        bpy.ops.render.render(write_still=True)
        print(f"STILL_OK: {still_out}")

    if args.turntable:
        mp4_out = Path(args.turntable).resolve()
        mp4_out.parent.mkdir(parents=True, exist_ok=True)
        if args.engine == "eevee":
            scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
            if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
                scene.eevee.taa_render_samples = 32
        else:
            scene.render.engine = "CYCLES"
            scene.cycles.device = "CPU"
            scene.cycles.samples = min(24, args.samples)
            scene.cycles.use_denoising = True

        scene.render.resolution_x = 1280
        scene.render.resolution_y = 720
        scene.render.fps = args.fps
        scene.frame_start = 1
        scene.frame_end = args.frames
        scene.render.image_settings.file_format = "PNG"

        with tempfile.TemporaryDirectory() as td:
            for f in range(1, args.frames + 1):
                ang = (f - 1) / args.frames * math.tau
                pivot.rotation_euler = (0.0, 0.0, ang)
                scene.frame_set(f)
                scene.render.filepath = str(Path(td) / f"frame_{f:04d}.png")
                bpy.ops.render.render(write_still=True)

            ffmpeg = shutil.which("ffmpeg")
            if not ffmpeg:
                raise SystemExit("ffmpeg not found on PATH; cannot encode MP4")
            cmd = [
                ffmpeg, "-y", "-framerate", str(args.fps),
                "-i", str(Path(td) / "frame_%04d.png"),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-movflags", "+faststart",
                str(mp4_out),
            ]
            subprocess.run(cmd, check=True)
            print(f"TURNTABLE_OK: {mp4_out}")


if __name__ == "__main__":
    main()
