#!/usr/bin/env python3
"""
Three.js Anti-Blob, Texturing, Fluid/Refraction & Rigging/Animation Gate + Stateless Fresh Blind Reviewer.

Runs verify_3js.mjs in real GPU-accelerated Chrome, stitches:
  - preview_quad.png (2x2 labeled multi-angle sheet)
  - preview_anim.png (3-frame animation filmstrip: t=0.0s, 0.85s, 1.7s)
Computes deterministic pixel motion delta across frames + checks texture coverage,
colorSpace, IBL environment, triangle density, fluids/refraction, rigging/bones, and console errors.
Optionally calls a stateless Fresh Blind Reviewer (any OpenAI-compatible vision model) with the stitched
PNGs, <scene_dir>/ref_sheet.jpg when present, and telemetry.
"""

import argparse
import base64
import json
import math
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat


def mean_pixel_diff_pct(p1: Path, p2: Path) -> float:
    im1 = Image.open(p1).convert("RGB")
    im2 = Image.open(p2).convert("RGB")
    if im1.size != im2.size:
        im2 = im2.resize(im1.size)
    diff = ImageChops.difference(im1, im2)
    stat = ImageStat.Stat(diff)
    return round((sum(stat.mean) / 3.0) / 255.0 * 100.0, 3)


def stitch_quad(paths: list[Path], out_png: Path) -> bool:
    valid = [p for p in paths if p.exists()]
    if not valid:
        return False
    labels = ["HERO 3/4", "SIDE VIEW", "REAR 3/4", "DETAIL CLOSE-UP"]
    cell_w, cell_h = 640, 360
    sheet = Image.new("RGB", (cell_w * 2, cell_h * 2), (18, 20, 24))
    for i in range(4):
        src = valid[i] if i < len(valid) else valid[0]
        im = Image.open(src).convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        draw = ImageDraw.Draw(im)
        draw.rectangle([8, 8, 148, 30], fill=(16, 20, 26))
        draw.text((14, 13), labels[i], fill=(240, 244, 248))
        x = (i % 2) * cell_w
        y = (i // 2) * cell_h
        sheet.paste(im, (x, y))
    sheet.save(out_png)
    return True


def stitch_anim(paths: list[Path], out_png: Path) -> bool:
    valid = [p for p in paths if p.exists()]
    if not valid:
        return False
    labels = ["T = 0.00s", "T = 0.85s", "T = 1.70s"]
    cell_w, cell_h = 512, 288
    sheet = Image.new("RGB", (cell_w * 3, cell_h), (18, 20, 24))
    for i in range(3):
        src = valid[i] if i < len(valid) else valid[-1]
        im = Image.open(src).convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        draw = ImageDraw.Draw(im)
        draw.rectangle([8, 8, 108, 30], fill=(16, 20, 26))
        draw.text((14, 13), labels[i], fill=(240, 244, 248))
        sheet.paste(im, (i * cell_w, 0))
    sheet.save(out_png)
    return True


def call_blind_reviewer(endpoint: str, model: str, brief: str, mode: str, quad_png: Path, anim_png: Path, telemetry: dict, ref_img: Path | None = None) -> dict:
    def b64_img(p: Path) -> str:
        mime = "image/jpeg" if p.suffix.lower() in (".jpg", ".jpeg") else "image/png"
        return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")

    mode_focus = {
        "fluid": "Focus heavily on (1) SOFT DIFFUSED LIGHTING (atmospheric haze, soft shadows, water bounce light, smooth Fresnel volumetric beams — NO harsh plastic glare or hard solid light cones), (2) TRUE BUOYANCY & OBJECT INTERACTION (does the boat genuinely float ABOVE the waves with dry interior and positive freeboard rather than sinking/clipping? Is the mooring rope physically anchored to BOTH the bow cleat and the dock bollard? Do rocks/hull have natural wet tide-lines and wave-hugging shoreline foam?), (3) optical water refraction/caustics, and (4) rich procedural textures on every surface.",
        "rig": "Focus heavily on (1) SOFT DIFFUSED STUDIO LIGHTING & INTERACTION (broad soft penumbra shadows, subtle rim wrap, warm bounce light from held lantern visibly illuminating nearby armour plates & cobblestones, zero washed-out flat grey or dead pitch-black shadows), (2) believable articulated 2-bone IK posture with boots planted cleanly on the plinth and footstep/gear mechanical coupling, ZERO floating/disconnected limbs, and (3) sculpted double-wall armour + rich procedural PBR textures on every surface.",
        "raytrace": "Focus heavily on REAL-TIME RAY TRACING / GLOBAL ILLUMINATION FIDELITY: (1) soft area-light penumbra shadows and smooth noise-free or well-converged lighting, (2) unmistakable multi-bounce GLOBAL ILLUMINATION color bleeding between walls/floor/objects, (3) crisp Fresnel dielectric glass refraction/caustics and sharp/glossy mirror reflections showing real reflected scene geometry, (4) rich procedural surface detail (wood/marble/tile/brushed metal — zero flat matte clay), and (5) smooth motion across the 3 animation frames.",
        "general": "Focus heavily on soft diffused lighting & atmospheric bounce, physical contact/interaction between objects (zero clipping or floating), detailed non-blob geometry, rich procedural PBR textures on every object, and smooth motion across the 3 frames.",
    }.get(mode, "")

    ref_block = ""
    images_desc = (
        "IMAGES:\n"
        "1. 2x2 Multi-Angle Sheet (Hero 3/4, Side, Rear 3/4, Macro Face/Detail Close-Up).\n"
        "2. 3-Frame Animation Filmstrip (T=0.00s, T=0.85s, T=1.70s).\n\n"
    )
    if ref_img and ref_img.exists():
        ref_block = (
            "REAL-WORLD VISUAL REFERENCE COMPARISON (MANDATORY!):\n"
            "IMAGE 1 shows REAL PHOTOGRAPHS of the target subject. Compare IMAGE 2 (especially DETAIL CLOSE-UP) DIRECTLY against IMAGE 1!\n"
            "Audit ruthlessly: (a) FACE & MACRO DETAILS — do the eye spacing, recessed sockets, natural eyelids, integrated snout/nose, mouth, and ear shape match IMAGE 1, OR do they look like pasted-on googly eyes, a stick-on unibrow bar, donut ears, or a blank face? "
            "(b) FUR / COAT / SURFACE DETAIL — does it look like realistic layered fur/scales/stone/wood at macro close-up like IMAGE 1, OR smooth clay/plastic? "
            "(c) PROPORTIONS & POSTURE — does the silhouette match IMAGE 1? If the face or macro details look cartoonish, pasted-on, or blank compared to IMAGE 1, CAP geometry_silhouette_score <= 4 (REVISE)!\n\n"
        )
        images_desc = (
            "IMAGES:\n"
            "1. REAL REFERENCE PHOTO SHEET (ground-truth anatomy, face, fur/material, proportions).\n"
            "2. 2x2 Multi-Angle Render Sheet (Hero 3/4, Side, Rear 3/4, Macro Face/Detail Close-Up).\n"
            "3. 3-Frame Animation Filmstrip (T=0.00s, T=0.85s, T=1.70s).\n\n"
        )

    content = [
        {
            "type": "text",
            "text": (
                "You are an exacting real-time 3D graphics & technical art director (Three.js / WebGL).\n"
                "You have NEVER seen the code. Judge ONLY the rendered sheets, reference photo (if provided), and numeric telemetry.\n"
                f"{mode_focus}\n\n"
                f"{ref_block}"
                "CALIBRATED 1-10 SCORING RUBRIC (STRICT REAL-WORLD RESEMBLANCE — TRIANGLES ALONE DO NOT EARN HIGH SCORES!):\n"
                "  1-4: Broken/blank render, crude primitive boxes/spheres/sausages, BLANK FACELESS OR PASTED-ON CARTOON FACE (bug eyes, glued cylinder unibrow bar, donut ears, missing nostrils/mouth), flat untextured plastic, black unlit metals, floating limbs, or frozen animation.\n"
                "  5:   Primitive toy construction — CAP geometry_silhouette_score <= 5 (auto REVISE) if creature torso reads as a uniform sausage/football, limbs are straight pegs missing joints/hocks, foliage uses cone spikes or lollipop spheres, or rocks show flat-shaded triangular origami facets.\n"
                "  6-7: Recognizable real-world silhouette and textures, with 1-2 noticeable craftsmanship, anatomy, shading, or environment gaps.\n"
                "  8-9: Showcase Three.js craft — unmistakable real-world anatomical resemblance (fused organic musculature, integrated sculpted face matching reference photo, authentic markings/fur/scales/dials), rich procedural PBR on every surface, convincing water/refraction/raytracing or smooth articulated motion across frames, crisp diffused lighting/atmosphere.\n\n"
                f"ORIGINAL BRIEF: {brief}\n\n"
                f"NUMERIC SCENE TELEMETRY:\n{json.dumps(telemetry, indent=2)}\n\n"
                f"{images_desc}"
                "Respond ONLY with valid JSON:\n"
                "{\n"
                '  "geometry_silhouette_score": 1-10,\n'
                '  "texturing_material_score": 1-10,\n'
                '  "animation_fluid_rig_score": 1-10,\n'
                '  "lighting_atmosphere_score": 1-10,\n'
                '  "resembles_real_subject": true|false,\n'
                '  "anatomy_landmark_audit": "brief check of face, eyes, ears, snout, fur/texture, and silhouette vs reference photo",\n'
                '  "looks_like_untextured_blob": true|false,\n'
                '  "top_defects": [\n'
                '    {"rank": 1, "severity": "critical|major|minor", "zone": "...", "defect": "...", "exact_threejs_fix": "..."}\n'
                "  ],\n"
                '  "verdict": "PASS|REVISE"\n'
                "}\n"
                "Set verdict=PASS ONLY if ALL four scores >= 8, resembles_real_subject is true, looks_like_untextured_blob is false, and ZERO critical/major defects remain."
            ),
        },
    ]
    if ref_img and ref_img.exists():
        content.append({"type": "image_url", "image_url": {"url": b64_img(ref_img)}})
    content.extend([
        {"type": "image_url", "image_url": {"url": b64_img(quad_png)}},
        {"type": "image_url", "image_url": {"url": b64_img(anim_png)}},
    ])
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": content}],
        "temperature": 1.0,
        "top_p": 0.95,
        "max_tokens": 4096,
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    msg = body["choices"][0]["message"].get("content") or ""
    m = re.search(r"\{[\s\S]*\}", msg)
    if m:
        try:
            return {"ok": True, "review": json.loads(m.group(0)), "raw": msg}
        except json.JSONDecodeError:
            pass
    return {"ok": False, "raw": msg}


def main():
    ap = argparse.ArgumentParser(description="Three.js Anti-Blob, Texturing, Fluid & Rigging Gate")
    ap.add_argument("scene_dir", help="Directory containing index.html")
    ap.add_argument("--mode", choices=["general", "fluid", "rig", "raytrace"], default="general")
    ap.add_argument("--brief", default="")
    ap.add_argument("--ref", default="", help="Optional reference photo path (auto-detects <scene_dir>/ref_sheet.jpg if omitted)")
    ap.add_argument("--review", action="store_true")
    ap.add_argument("--endpoint", default=os.environ.get("CRAFT_VISION_ENDPOINT", "http://127.0.0.1:8080/v1/chat/completions"))
    ap.add_argument("--model", default=os.environ.get("CRAFT_VISION_MODEL", "local-vlm"))
    ap.add_argument("--min-tris", type=int, default=12000)
    ap.add_argument("--min-tex-coverage", type=float, default=0.75)
    ap.add_argument("--min-motion-pct", type=float, default=0.15)
    args = ap.parse_args()

    scene_dir = Path(args.scene_dir).resolve()
    verify_js = Path(__file__).resolve().parent / "verify_3js.mjs"
    raw_file = scene_dir / "audit_raw.json"
    raw_file.unlink(missing_ok=True)  # never grade a previous run

    proc = subprocess.run(
        ["node", str(verify_js), str(scene_dir), str(scene_dir), args.mode],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
    )
    if not raw_file.exists():
        print(json.dumps({"ok": False, "error": "verify_3js.mjs failed", "stderr": proc.stderr[:1500], "stdout": proc.stdout[:1000]}, indent=2))
        sys.exit(1)

    raw = json.loads(raw_file.read_text(encoding="utf-8"))
    audit = raw.get("audit") or {}
    quad_png = scene_dir / "preview_quad.png"
    anim_png = scene_dir / "preview_anim.png"

    quad_paths = [Path(p) for p in raw.get("quadPaths") or []]
    anim_paths = [Path(p) for p in raw.get("animPaths") or []]
    stitch_quad(quad_paths, quad_png)
    stitch_anim(anim_paths, anim_png)

    motion_01 = mean_pixel_diff_pct(anim_paths[0], anim_paths[1]) if len(anim_paths) >= 2 else 0.0
    motion_12 = mean_pixel_diff_pct(anim_paths[1], anim_paths[2]) if len(anim_paths) >= 3 else 0.0
    motion_max = max(motion_01, motion_12)

    failures = []
    warnings = []

    if raw.get("consoleErrors"):
        failures.append(f"CONSOLE_ERRORS ({len(raw['consoleErrors'])}): {raw['consoleErrors'][:3]}")
    if raw.get("pageErrors"):
        failures.append(f"PAGE_ERRORS ({len(raw['pageErrors'])}): {raw['pageErrors'][:3]}")
    if not audit.get("ok"):
        failures.append(f"AUDIT_HOOK_MISSING: {audit.get('error', 'window.__SCENE_AUDIT missing')}")
    elif args.mode == "raytrace":
        if audit.get("shaderMeshCount", 0) < 1:
            failures.append("NO_RAYTRACE_SHADER: raytrace mode requires a GLSL ShaderMaterial/RawShaderMaterial ray-tracing or path-tracing pass!")
        if motion_max < args.min_motion_pct:
            failures.append(f"FROZEN_ANIMATION: pixel motion diff between frames is {motion_max}% (< {args.min_motion_pct}%) — ensure setTime(t) moves camera/lights/objects and re-renders!")
    else:
        if not audit.get("hasEnvironmentIBL"):
            failures.append("NO_IBL_ENVIRONMENT: scene.environment is null (metals/glass/water will look dark or flat — add PMREMGenerator studio/sky IBL!)")
        if not audit.get("hasSoftShadows") or not audit.get("hasHemisphereOrFill"):
            failures.append("NO_SOFT_DIFFUSED_LIGHTING: enable PCFSoftShadowMap with a shadow-casting key light + HemisphereLight/fill bounce for diffused lighting!")
        if audit.get("invalidBlendingCount", 0) > 0:
            failures.append(f"INVALID_BLENDING_MODE: {audit['invalidBlendingCount']} material(s) have undefined blending (check THREE.AdditiveBlending spelling!)")
        if not audit.get("hasAtmosphereFog"):
            warnings.append("NO_ATMOSPHERE_FOG: add subtle FogExp2 to diffuse distant horizons and add depth.")
        if audit.get("nanTransformCount", 0) > 0:
            failures.append(f"NAN_TRANSFORMS: {audit['nanTransformCount']} meshes have NaN world matrix!")
        if audit.get("badColorSpace"):
            failures.append(f"BAD_COLOR_SPACE: {audit['badColorSpace']}")
        if audit.get("instancedCulled"):
            warnings.append(f"INSTANCED_FRUSTUM_CULLED: set frustumCulled=false on {audit['instancedCulled']}")
        if audit.get("totalTris", 0) < args.min_tris:
            failures.append(f"LOW_TRIANGLE_DENSITY: {audit.get('totalTris', 0)} < {args.min_tris} (use Lathe/Extrude/Tube/displaced high-seg geometry!)")
        tex_cov = audit.get("textureCoverageRatio", 0.0)
        if tex_cov < args.min_tex_coverage:
            failures.append(
                f"INSUFFICIENT_TEXTURING: only {tex_cov:.0%} of opaque meshes have textures (need >= {args.min_tex_coverage:.0%}); "
                f"untextured samples: {audit.get('untexturedSamples', [])[:8]}"
            )
        if audit.get("normalOrBumpCount", 0) < 2:
            failures.append("MISSING_NORMAL_BUMP_MAPS: add procedural Sobel normalMap/bumpMap + roughnessMap to hero materials!")
        if motion_max < args.min_motion_pct:
            failures.append(f"FROZEN_ANIMATION: pixel motion diff between frames is {motion_max}% (< {args.min_motion_pct}%) — verify setTime(t) updates animation/waves/rig!")
        if args.mode == "fluid":
            if audit.get("refractiveMeshCount", 0) < 1:
                failures.append("NO_REFRACTIVE_WATER_OR_GLASS: fluid mode requires MeshPhysicalMaterial with transmission > 0 & ior > 1.0!")
            fa = raw.get("fluidAudit") or {}
            if fa.get("hasMetricsHook"):
                fb = fa.get("minFreeboardClearance")
                if fb is not None and fb < 0.06:
                    failures.append(f"BOAT_SINKING: minimum boat gunwale clearance above local wave crest is {fb}m (< 0.06m) — use 4-point hull buoyancy & raise freeboard!")
                rg = fa.get("maxRopeEndpointGap")
                if rg is not None and rg > 0.2:
                    failures.append(f"DETACHED_ROPE: mooring rope endpoint gap is {rg}m (> 0.2m) — anchor rope endpoints using bowCleat.getWorldPosition() and dockBollard.getWorldPosition()!")
        if args.mode == "rig":
            if audit.get("boneCount", 0) < 10:
                failures.append(f"TOO_FEW_BONES: {audit.get('boneCount', 0)} < 10 (use full THREE.Bone hierarchy!)")
            if audit.get("skinnedMeshCount", 0) < 1:
                failures.append("NO_SKINNED_MESH: rig mode requires at least 1 real THREE.SkinnedMesh bound to Skeleton!")
            ra = raw.get("rigAudit") or {}
            if ra.get("movingBoneCount", 0) < 4:
                failures.append(f"RIG_INSUFFICIENT_MOTION: only {ra.get('movingBoneCount', 0)} bones rotate across frames!")
            if ra.get("frozenMeshParentBones"):
                failures.append(f"FROZEN_PROXIMAL_LIMB_BONES: {ra['frozenMeshParentBones']} hold limb meshes but never rotate (check off-by-one bone hierarchy!)")
            if ra.get("badWeightVerts", 0) > 0:
                failures.append(f"BROKEN_SKINNED_MESH_WEIGHTS: {ra['badWeightVerts']} vertices have non-normalized skin weights!")
            min_y = ra.get("minRigY")
            if not ra.get("isAerial") and min_y is not None and (min_y < -0.08 or min_y > 0.15):
                failures.append(f"FOOT_SUNKEN_OR_FLOATING: rig lowest Y is {min_y}m (must sit cleanly near ground Y=0.0!)")

    score = max(0, 100 - len(failures) * 18 - len(warnings) * 5)
    report = {
        "ok": len(failures) == 0,
        "deterministic_score": score,
        "mode": args.mode,
        "total_tris": audit.get("totalTris", 0),
        "mesh_count": audit.get("meshCount", 0),
        "bone_count": audit.get("boneCount", 0),
        "skinned_mesh_count": audit.get("skinnedMeshCount", 0),
        "texture_coverage_ratio": audit.get("textureCoverageRatio", 0.0),
        "normal_or_bump_meshes": audit.get("normalOrBumpCount", 0),
        "roughness_map_meshes": audit.get("roughMapCount", 0),
        "refractive_meshes": audit.get("refractiveMeshCount", 0),
        "has_ibl": audit.get("hasEnvironmentIBL", False),
        "motion_delta_pct": {"t0_to_t1": motion_01, "t1_to_t2": motion_12, "max": motion_max},
        "failures": failures,
        "warnings": warnings,
        "outputs": {
            "quad_png": str(quad_png),
            "anim_png": str(anim_png),
        },
    }

    if args.review and quad_png.exists() and anim_png.exists():
        telemetry = {
            "mode": args.mode,
            "total_tris": report["total_tris"],
            "mesh_count": report["mesh_count"],
            "bone_count": report["bone_count"],
            "skinned_mesh_count": report["skinned_mesh_count"],
            "texture_coverage_ratio": report["texture_coverage_ratio"],
            "normal_or_bump_meshes": report["normal_or_bump_meshes"],
            "refractive_meshes": report["refractive_meshes"],
            "has_ibl": report["has_ibl"],
            "motion_delta_pct": report["motion_delta_pct"],
            "failures": failures,
            "warnings": warnings,
        }
        try:
            ref_path = Path(args.ref).resolve() if args.ref else (scene_dir / "ref_sheet.jpg")
            if not ref_path.exists():
                ref_path = None
            report["reference_photo"] = str(ref_path) if ref_path else None
            report["blind_review"] = call_blind_reviewer(
                args.endpoint, args.model, args.brief or scene_dir.name, args.mode, quad_png, anim_png, telemetry, ref_img=ref_path
            )
        except Exception as e:
            report["blind_review"] = {"ok": False, "error": str(e)}

    (scene_dir / "gate_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
