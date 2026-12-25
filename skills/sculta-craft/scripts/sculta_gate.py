#!/usr/bin/env python3
"""
Sculta Anti-Blob & Anti-Gaming Craftsmanship Gate v6 + Stateless Fresh Blind Reviewer.

Calibrated empirically against showcase-grade props AND museum-grade architectural dioramas:
  - Normalizes CRLF -> LF (Sculta Windows issue #798).
  - Runs `sculta eval --strict --critique --raw-box --scene --size 1024 --view quad --json`.
  - Distinguishes showcase/render assemblies from 3D-print single-solid lint:
      * HARD FAILURES: non-watertightness, invalid/self-intersecting solids, boolean perturbation,
        TRUE disconnected floating assembly islands, low part/tri/op complexity, high naked box ratio.
      * DIORAMA ANTI-GAMING CHECKS (`--tier diorama`): enforces real carved architectural `cut()`
        openings (>=4), distinct instanced prototype groups (>=8), organic `rot=`/`scale=` + `rand()`
        variation on terrain/foliage (blocks straight picket-fence cone/sphere spam), faceted
        `icosphere()` rocks instead of smooth sphere pebbles, and non-pancake vertical massing!
  - Renders auto-framed Front-3/4 + Rear-3/4 close-up sheet (`preview_hero.png`).
  - Optional `--review --brief "..."` invokes a STATELESS, ZERO-HISTORY Fresh Blind Reviewer
    (auto-detecting `ref_sheet.jpg`, `ref_hero.png`, `ref_4view.png`) with a strict rubric.
"""

import argparse
import base64
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

SCULTA_BIN = os.environ.get("SCULTA_BIN", "sculta")

CRAFT_OP_PATTERNS = {
    "bevel": r"\bbevel\s*\(",
    "inset": r"\binset\s*\(",
    "extrude_face": r"\bextrude\s*\(",
    "extrude2d": r"\bextrude2d\s*\(",
    "revolve": r"\brevolve\s*\(",
    "loft": r"\bloft\s*\(",
    "sweep": r"\bsweep\s*\(",
    "bezier": r"\bbezier\s*\(",
    "nurbs": r"\bnurbs\s*\(",
    "arc_tube": r"\barc_tube\s*\(",
    "tube": r"\btube\s*\(",
    "sheet": r"\bsheet\s*\(",
    "shell": r"\bshell\s*\(",
    "solidify": r"\bsolidify\s*\(",
    "deform": r"\bdeform\s*\(",
    "cut": r"\bcut\s*\(",
    "array": r"\b(?:array|pattern_linear)\s*\(",
    "radial": r"\b(?:radial|pattern_radial)\s*\(",
    "inst": r"\binst\s*\(",
    "vcolor": r"\bvcolor\s*\(",
    "subsurf": r"\bsubsurf\s*\(",
    "thread": r"\bthread\s*\(",
    "gear": r"\bgear\s*\(",
    "torus": r"\btorus\s*\(",
    "pipe": r"\bpipe\s*\(",
    "cone": r"\bcone\s*\(",
    "icosphere": r"\bicosphere\s*\(",
    "text3d": r"\btext3d\s*\(",
}

PROFILE_OPS = {"revolve", "extrude2d", "loft", "sweep", "bezier", "nurbs", "arc_tube", "shell", "cut"}


def normalize_lf(path: Path) -> str:
    raw = path.read_bytes()
    text = raw.decode("utf-8", errors="replace")
    clean = text.replace("\r\n", "\n").replace("\r", "\n")
    if clean != text:
        path.write_bytes(clean.encode("utf-8"))
    return clean


def strip_comments(src: str) -> str:
    lines = []
    for line in src.splitlines():
        out = []
        in_str = False
        for ch in line:
            if ch == '"':
                in_str = not in_str
            if ch == "#" and not in_str:
                break
            out.append(ch)
        lines.append("".join(out))
    return "\n".join(lines)


def analyze_source(src: str) -> dict:
    code = strip_comments(src)
    ops_found = {k: len(re.findall(pat, code)) for k, pat in CRAFT_OP_PATTERNS.items()}
    ops_used = {k: v for k, v in ops_found.items() if v > 0}

    mat_calls = re.findall(r'\bmat\s*\(\s*"([^"\n]+)"([^)]*)\)', code)
    mat_names = set()
    bare_mats = []
    for name, rest in mat_calls:
        mat_names.add(name)
        if "color" not in rest and "emissive" not in rest:
            bare_mats.append(name)

    dyn_mats = re.findall(r'\bmat\s*\(\s*"([^"\n]+)"\s*\+', code)
    for dm in dyn_mats:
        mat_names.add(dm + "*")

    decimal_names = re.findall(r'"[^\n"]*\.\d{3,}[^\n"]*"', code)
    has_flat = bool(re.search(r"\bflat\s*\(", code))
    has_smooth = bool(re.search(r"\bsmooth\s*\(", code))
    def_count = len(re.findall(r"^\s*def\s+\w+", code, re.M))
    comp_count = len(re.findall(r"\bfor\b.+\bin\s+(?:range\s*\(|\[|\()", code))
    profile_op_calls = sum(ops_used.get(k, 0) for k in PROFILE_OPS)

    # Anti-gaming diorama signals
    inst_protos = set(re.findall(r"\binst\s*\(\s*([A-Za-z_]\w*)", code))
    rand_calls = len(re.findall(r"\brand\s*\(", code))
    inst_rot_calls = len(re.findall(r"\binst\s*\([^;]*\brot\s*=", code))
    inst_scale_calls = len(re.findall(r"\binst\s*\([^;]*\bscale\s*=", code))
    sphere_rock_smell = bool(re.search(r"_(?:rock|crag|boulder|stone)\w*\s*=\s*sphere\s*\(", code))

    return {
        "lines": len([l for l in code.splitlines() if l.strip()]),
        "chars": len(src),
        "ops_used": ops_used,
        "distinct_craft_ops": len(ops_used),
        "profile_op_calls": profile_op_calls,
        "cut_calls": ops_used.get("cut", 0),
        "icosphere_calls": ops_used.get("icosphere", 0),
        "inst_proto_count": len(inst_protos),
        "inst_protos": sorted(inst_protos),
        "rand_calls": rand_calls,
        "inst_rot_calls": inst_rot_calls,
        "inst_scale_calls": inst_scale_calls,
        "sphere_rock_smell": sphere_rock_smell,
        "distinct_materials": sorted(mat_names),
        "material_count": len(mat_names),
        "bare_mat_warnings": sorted(set(bare_mats)),
        "decimal_name_risks": decimal_names[:5],
        "has_flat_and_smooth_mix": has_flat and has_smooth,
        "def_macros": def_count,
        "comprehensions": comp_count,
    }


def compute_scene_bbox(parts: dict):
    if not parts:
        return None
    xs0, ys0, zs0, xs1, ys1, zs1 = [], [], [], [], [], []
    for p in parts.values():
        b0, b1 = p.get("bbox_min"), p.get("bbox_max")
        if b0 and b1:
            xs0.append(b0[0]); ys0.append(b0[1]); zs0.append(b0[2])
            xs1.append(b1[0]); ys1.append(b1[1]); zs1.append(b1[2])
    if not xs0:
        return None
    return [min(xs0), min(ys0), min(zs0)], [max(xs1), max(ys1), max(zs1)]


def find_floating_parts(parts: dict, contacts: list, scene_bbox) -> list:
    """Detect disconnected assembly islands using BOTH named parts AND instance contact nodes."""
    if len(parts) <= 1 or not scene_bbox:
        return []
    z_floor = scene_bbox[0][2]
    diag = math.dist(scene_bbox[0], scene_bbox[1])
    z_tol = max(1e-3, diag * 0.02)

    all_nodes = set(parts.keys())
    for c in contacts or []:
        if c.get("a"):
            all_nodes.add(c["a"])
        if c.get("b"):
            all_nodes.add(c["b"])

    adj = {n: set() for n in all_nodes}
    for c in contacts or []:
        a, b, kind = c.get("a"), c.get("b"), c.get("kind", "")
        if a in adj and b in adj and kind in ("FlushContact", "Intersecting", "NearGap"):
            adj[a].add(b)
            adj[b].add(a)

    visited = set()
    components = []
    for n in all_nodes:
        if n in visited:
            continue
        comp = []
        stack = [n]
        visited.add(n)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nxt in adj[cur]:
                if nxt not in visited:
                    visited.add(nxt)
                    stack.append(nxt)
        named_in_comp = [x for x in comp if x in parts]
        if not named_in_comp:
            continue
        grounded = any(parts[p]["bbox_min"][2] <= z_floor + z_tol for p in named_in_comp)
        comp_vol = sum(parts[p].get("volume", 0.0) for p in named_in_comp)
        components.append((grounded, comp_vol, named_in_comp))

    if len(components) <= 1:
        return []

    has_grounded = any(g for g, _, _ in components)
    max_vol = max(v for _, v, _ in components)
    floating = []
    for g, v, names in components:
        is_main = g if has_grounded else (v >= max_vol * 0.99)
        if not is_main:
            floating.extend(names)
    return sorted(floating)


def render_hero_sheet(script_path: Path, scene_bbox, out_png: Path) -> bool:
    if not scene_bbox:
        return False
    bmin, bmax = scene_bbox
    cx = 0.5 * (bmin[0] + bmax[0])
    cy = 0.5 * (bmin[1] + bmax[1])
    cz = 0.5 * (bmin[2] + bmax[2])
    dx, dy, dz = bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2]
    radius = max(0.01, 0.5 * math.sqrt(dx * dx + dy * dy + dz * dz))
    dist = radius * 2.85

    views = [
        ("FRONT 3/4", [cx + dist * 0.65, cy - dist * 0.74, cz + dist * 0.36]),
        ("REAR 3/4", [cx - dist * 0.65, cy + dist * 0.74, cz + dist * 0.40]),
    ]
    imgs = []
    with tempfile.TemporaryDirectory() as td:
        for idx, (label, eye) in enumerate(views):
            cam_file = Path(td) / f"cam_{idx}.json"
            img_file = Path(td) / f"view_{idx}.png"
            cam = {
                "eye": eye,
                "target": [cx, cy, cz],
                "up": [0.0, 0.0, 1.0],
                "width": 640,
                "height": 640,
                "fov_y_degrees": 36.0,
            }
            cam_file.write_text(json.dumps(cam), encoding="utf-8")
            proc = subprocess.run(
                [
                    SCULTA_BIN, "render", "--strict", "--scene",
                    "--camera", str(cam_file),
                    "--render", str(img_file),
                    str(script_path),
                ],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
            )
            if proc.returncode != 0 or not img_file.exists():
                return False
            im = Image.open(img_file).convert("RGB")
            draw = ImageDraw.Draw(im)
            draw.rectangle([8, 8, 128, 30], fill=(20, 24, 30))
            draw.text((14, 13), label, fill=(240, 244, 248))
            imgs.append(im)

    sheet = Image.new("RGB", (1280, 640), (24, 26, 30))
    sheet.paste(imgs[0], (0, 0))
    sheet.paste(imgs[1], (640, 0))
    sheet.save(out_png)
    return True


def call_blind_reviewer(
    endpoint: str,
    model: str,
    brief: str,
    quad_png: Path,
    hero_png: Path | None,
    telemetry: dict,
    ref_imgs: list[Path] | None = None,
    tier: str = "prop",
) -> dict:
    def b64_img(p: Path) -> str:
        mime = "image/jpeg" if p.suffix.lower() in (".jpg", ".jpeg") else "image/png"
        return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")

    refs = [p for p in (ref_imgs or []) if p and p.exists()]
    ref_text = ""
    img_idx = 1
    img_lines = []
    if refs:
        ref_text = (
            "REFERENCE COMPARISON (MANDATORY & STRICT):\n"
            "The first image(s) are the TARGET REFERENCE SHEET(S). Compare the rendered Sculta model DIRECTLY against the reference(s)!\n"
            "RUTHLESSLY penalize (silhouette_score <= 5, verdict=REVISE) if you see ANY of these failure modes:\n"
            "  - Flat extruded cake-slab cliffs with smooth round sphere pebbles pasted on one side instead of sculpted craggy rock strata on all sides\n"
            "  - Straight marching picket-fence rows of identical cone trees blocking the architecture instead of organic asymmetric clusters in hedged gardens\n"
            "  - Giant empty flat concrete courtyard/parking-lot deck with tiny buried central dome or isolated fat silo towers\n"
            "  - Missing carved open gorge/ravine, missing multi-arch bridges spanning open air, or flat boxes with pasted yellow squares instead of real recessed arched arcades!\n\n"
        )
        for r_i, rp in enumerate(refs, 1):
            img_lines.append(f"{img_idx}. TARGET REFERENCE IMAGE {r_i} ({rp.name}).")
            img_idx += 1
    img_lines.append(f"{img_idx}. 2x2 Quad view (F=Front from -Y, R=Right from +X, T=Top, ISO).")
    img_idx += 1
    if hero_png:
        img_lines.append(f"{img_idx}. Front-3/4 and Rear-3/4 perspective close-ups.")

    tier_extra = (
        "DIORAMA EVALUATION: Judge architectural depth (real cut arches, colonnades, cornices, multi-arch bridges over an open gorge), "
        "pyramid massing (central dome/keep towering over integrated wings/towers), organic faceted rock terrain on ALL sides, and naturalistic clustered foliage.\n\n"
        if tier == "diorama" else ""
    )

    content = [
        {
            "type": "text",
            "text": (
                "You are an exacting, calibrated 3D industrial design, architecture & game-asset art director.\n"
                "You have NEVER seen the builder's script or chat. Judge ONLY the rendered images + numeric telemetry.\n"
                "NOTE: This is a showcase/render multi-part assembly, NOT a single-solid 3D print; ignore normal seated-mount overlaps.\n\n"
                f"{ref_text}{tier_extra}"
                "CALIBRATED 1-10 SCORING RUBRIC:\n"
                "  1-4: Primitive toy/blob, flat cake-slab cliff, picket-fence cone rows, backwards orientation, buried features, or disconnected floating parts.\n"
                "  5-6: Recognizable blockout, but boxy/flat silhouette, missing carved arches/gorge/iconic anatomy, or un-beveled shapes.\n"
                "  7:   Solid detailed model with real architectural relief/craftsmanship, but still 1-2 noticeable proportion, terrain, or micro-detail weaknesses.\n"
                "  8-9: Showcase museum-grade miniature / industrial-design quality — unmistakable stepped pyramid/articulated silhouette, rich carved arches & secondary details, organic faceted cliffs & clustered foliage, zero floating parts, strong material separation.\n"
                "  10:  Museum-grade masterwork.\n\n"
                f"ORIGINAL BRIEF: {brief}\n\n"
                f"NUMERIC TELEMETRY:\n{json.dumps(telemetry, indent=2)}\n\n"
                "IMAGES:\n"
                + "\n".join(img_lines)
                + "\n\nRespond ONLY with valid JSON:\n"
                "{\n"
                '  "silhouette_score": 1-10,\n'
                '  "detail_craft_score": 1-10,\n'
                '  "assembly_contact_score": 1-10,\n'
                '  "material_readability_score": 1-10,\n'
                '  "looks_like_primitive_blob": true|false,\n'
                '  "top_defects": [\n'
                '    {"rank": 1, "severity": "critical|major|minor", "part_or_zone": "...", "defect": "...", "exact_sculta_fix": "..."}\n'
                "  ],\n"
                '  "missing_iconic_features": ["..."],\n'
                '  "verdict": "PASS|REVISE"\n'
                "}\n"
                "Rules: Rank defects by Silhouette/Proportions & Reference Fidelity > "
                "Carved Architectural Depth & Terrain Realism > Floating/Clipping Parts > "
                "Micro-Detail/Instancing/Bevels > Materials. "
                "Set verdict=PASS ONLY if ALL four scores >= 8, looks_like_primitive_blob is false, and ZERO critical/major defects remain."
            ),
        },
    ]
    for rp in refs:
        content.append({"type": "image_url", "image_url": {"url": b64_img(rp)}})
    content.append({"type": "image_url", "image_url": {"url": b64_img(quad_png)}})
    if hero_png and hero_png.exists():
        content.append({"type": "image_url", "image_url": {"url": b64_img(hero_png)}})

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
    ap = argparse.ArgumentParser(description="Sculta Anti-Blob & Anti-Gaming Gate v6 + Reference-Grounded Blind Reviewer")
    ap.add_argument("script", help="Path to .sculta file")
    ap.add_argument("--out-dir", help="Output directory (default: same dir as script)")
    ap.add_argument("--tier", choices=["prop", "diorama"], default="prop", help="prop (hero object) or diorama (large architectural/landscape heavy-instancing build)")
    ap.add_argument("--brief", default="", help="Plain-English design brief for blind reviewer")
    ap.add_argument("--ref", action="append", default=[], help="Reference image path(s); auto-detects ref_sheet.jpg / ref_hero.png / ref_4view.png if omitted")
    ap.add_argument("--review", action="store_true", help="Invoke stateless Fresh Blind Reviewer at --endpoint")
    ap.add_argument("--endpoint", default=os.environ.get("CRAFT_VISION_ENDPOINT", "http://127.0.0.1:8080/v1/chat/completions"))
    ap.add_argument("--model", default=os.environ.get("CRAFT_VISION_MODEL", "local-vlm"))
    ap.add_argument("--min-parts", type=int, default=None)
    ap.add_argument("--min-materials", type=int, default=None)
    ap.add_argument("--min-craft-ops", type=int, default=6)
    ap.add_argument("--min-profile-calls", type=int, default=5)
    ap.add_argument("--min-tris", type=int, default=None)
    ap.add_argument("--min-instances", type=int, default=None)
    args = ap.parse_args()

    if args.min_parts is None:
        args.min_parts = 60 if args.tier == "diorama" else 28
    if args.min_materials is None:
        args.min_materials = 12 if args.tier == "diorama" else 6
    if args.min_tris is None:
        args.min_tris = 24000 if args.tier == "diorama" else 16000
    if args.min_instances is None:
        args.min_instances = 250 if args.tier == "diorama" else 0

    script_path = Path(args.script).resolve()
    if not script_path.exists():
        print(json.dumps({"ok": False, "error": f"File not found: {script_path}"}))
        sys.exit(2)

    if not shutil.which(SCULTA_BIN):
        print(json.dumps({"ok": False, "error": f"'{SCULTA_BIN}' not found: install Sculta or set SCULTA_BIN"}))
        sys.exit(2)

    out_dir = Path(args.out_dir).resolve() if args.out_dir else script_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    glb_path = out_dir / "model.glb"
    quad_png = out_dir / "preview.png"
    hero_png = out_dir / "preview_hero.png"

    src = normalize_lf(script_path)
    src_stats = analyze_source(src)

    cmd = [
        SCULTA_BIN, "eval", "--strict", "--critique", "--raw-box", "--scene",
        "--size", "1024", "--view", "quad",
        "--out", str(glb_path),
        "--render", str(quad_png),
        "--json", str(script_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace")
    try:
        ev = json.loads(proc.stdout)
    except Exception:
        print(json.dumps({"ok": False, "returncode": proc.returncode, "stdout": proc.stdout[:1500], "stderr": proc.stderr[:1500]}, indent=2))
        sys.exit(1)

    if not ev.get("ok"):
        print(json.dumps({"ok": False, "sculta_eval": ev, "stderr": proc.stderr[:1500]}, indent=2))
        sys.exit(1)

    parts = ev.get("parts") or {}
    lint = ev.get("lint") or {}
    findings = lint.get("findings") or []
    contacts = lint.get("contacts") or []
    scene_bbox = compute_scene_bbox(parts)
    floating = find_floating_parts(parts, contacts, scene_bbox)

    total_tris = sum(p.get("tris", 0) for p in parts.values())
    total_faces = sum(p.get("faces", 0) for p in parts.values())
    total_verts = sum(p.get("verts", 0) for p in parts.values())
    raw_boxes = [name for name, p in parts.items() if p.get("faces") == 6 and p.get("verts") == 8]
    non_wt = [name for name, p in parts.items() if not p.get("watertight") or p.get("non_manifold_edges", 0) > 0]

    part_count = len(parts)
    m_inst = re.search(r"insts=(\d+)", ev.get("text", ""))
    inst_count = int(m_inst.group(1)) if m_inst else 0
    total_elements = part_count + inst_count

    failures = []
    warnings = []
    advisory_counts = {}

    if non_wt:
        failures.append(f"NON_WATERTIGHT: {non_wt}")
    if ev.get("boolean_approximate"):
        failures.append("SCULTA_BOOLEAN_APPROXIMATE: boolean required perturbation")

    hard_lint = {"INVALID_SOLID", "OVERLAPPING_SHELLS", "SELF_INTERSECTION", "EMPTY_SCENE"}
    soft_warn_lint = {"DEGENERATE_FACES", "RAW_BOX"}
    for f in findings:
        code = f.get("code", "UNKNOWN")
        if code in hard_lint:
            failures.append(f"LINT_{code}: {f.get('message') or f}")
        elif code in soft_warn_lint:
            warnings.append(f"LINT_{code}: {f.get('message') or f}")
        else:
            advisory_counts[code] = advisory_counts.get(code, 0) + 1

    total_vol = sum(p.get("volume", 0.0) for p in parts.values()) or 1.0
    major_floating = [p for p in floating if parts[p].get("volume", 0.0) / total_vol >= 0.0002 or len(floating) >= 2]
    if major_floating:
        failures.append(f"DISCONNECTED_FLOATING_PARTS ({len(major_floating)}): {major_floating[:12]} (connect every sub-assembly via physical struts/mounts/anchors!)")
    elif floating:
        warnings.append(f"TINY_FLOATING_DETAIL: {floating} (seat flush or overlap 1mm into parent)")

    if total_elements < args.min_parts:
        failures.append(f"TOO_FEW_PARTS: {total_elements} ({part_count} parts + {inst_count} insts) < {args.min_parts}")
    if src_stats["material_count"] < args.min_materials:
        failures.append(f"TOO_FEW_MATERIALS: {src_stats['material_count']} < {args.min_materials} (define reusable material wrapper macros at top)")
    if src_stats["distinct_craft_ops"] < args.min_craft_ops:
        failures.append(
            f"LOW_CRAFT_OP_DIVERSITY: {src_stats['distinct_craft_ops']} < {args.min_craft_ops} "
            f"(used {list(src_stats['ops_used'].keys())}; use bevel, revolve, extrude2d, cut, tube/bezier, sweep, pipe, shell, icosphere, radial/inst)"
        )
    if src_stats["profile_op_calls"] < args.min_profile_calls:
        failures.append(
            f"TOO_FEW_PROFILE_OPS: only {src_stats['profile_op_calls']} calls to revolve/extrude2d/loft/sweep/bezier/arc_tube/shell/cut (need >= {args.min_profile_calls})"
        )
    if total_tris < args.min_tris:
        failures.append(f"LOW_GEOMETRIC_DETAIL: {total_tris} unique tris < {args.min_tris} (use richer carved arches, multi-point revolve profiles, bevels, and architectural modules)")
    if args.min_instances > 0 and inst_count < args.min_instances:
        failures.append(f"LOW_DIORAMA_INSTANCING: {inst_count} inst() placements < {args.min_instances} (use inst() for arches, columns, balustrades, dormers, rocks, trees, and foam!)")

    size_xyz = [round(scene_bbox[1][i] - scene_bbox[0][i], 3) for i in range(3)] if scene_bbox else [0, 0, 0]

    # DIORAMA ANTI-GAMING CHECKS (prevents flat cake-slab + uniform pebble/cone spam!)
    if args.tier == "diorama":
        if src_stats["cut_calls"] < 4:
            failures.append(
                f"DIORAMA_FLAT_FACADES: only {src_stats['cut_calls']} cut() calls (< 4). "
                "Carve REAL recessed arched arcades, bridge arches, window bays, and cliff gorges with cut()!"
            )
        if src_stats["inst_proto_count"] < 7:
            failures.append(
                f"DIORAMA_LOW_PROTOTYPE_DIVERSITY: only {src_stats['inst_proto_count']} distinct inst() prototypes (< 7). "
                "Do not spam 1-2 rock/cone loops; instance architectural modules (columns, balusters, merlons, dormers, arches, lanterns, faceted rocks, organic trees)!"
            )
        if src_stats["rand_calls"] < 4 or (src_stats["inst_rot_calls"] + src_stats["inst_scale_calls"]) < 2:
            failures.append(
                "DIORAMA_ROBOTIC_PLACEMENT: missing organic rand() + inst(..., rot=..., scale=...) variation! "
                "Avoid straight picket-fence tree rows and identical pebbles; vary rock & foliage rot/scale with rand(i, seed)."
            )
        if src_stats["sphere_rock_smell"] or src_stats["icosphere_calls"] == 0:
            warnings.append(
                "DIORAMA_SOAP_PEBBLE_ROCKS: use faceted icosphere(r, subdiv=1) with randomized non-uniform scale & rot for cliff crags and foliage clusters, NOT smooth sphere()!"
            )
        horiz = max(size_xyz[0], size_xyz[1], 1e-6)
        height_ratio = size_xyz[2] / horiz
        if height_ratio < 0.56:
            warnings.append(
                f"DIORAMA_PANCAKE_PROPORTION: height/width = {height_ratio:.2f} (< 0.56). "
                "Raise the cliff terraces and central dome/crown into a dramatic stepped pyramid!"
            )

    raw_box_ratio = len(raw_boxes) / max(1, part_count)
    if raw_box_ratio > 0.25 and len(raw_boxes) >= 4:
        warnings.append(f"HIGH_NAKED_BOX_RATIO: {len(raw_boxes)}/{part_count} ({raw_box_ratio:.0%}) parts are un-beveled 6-face boxes: {raw_boxes[:8]}")
    if src_stats["bare_mat_warnings"]:
        warnings.append(f"BARE_MAT_CALLS (defaults to grey): {src_stats['bare_mat_warnings']}")
    if src_stats["decimal_name_risks"]:
        failures.append(f"BLENDER52_DECIMAL_NAME_RISK: {src_stats['decimal_name_risks']}")
    if src_stats["has_flat_and_smooth_mix"]:
        warnings.append("SCULTA_ISSUE_822_RISK: mixing flat() and smooth() in one --scene can clobber preview shading; avoid flat() when using smooth()")

    hero_ok = render_hero_sheet(script_path, scene_bbox, hero_png)

    score = 100
    score -= min(55, len(failures) * 15)
    score -= min(25, len(warnings) * 5)
    if raw_box_ratio > 0.20:
        score -= 10
    score = max(0, score)

    report = {
        "ok": len(failures) == 0,
        "deterministic_craft_score": score,
        "elapsed_ms": round(ev.get("elapsed_ms", 0), 2),
        "scene_size_xyz": size_xyz,
        "part_count": part_count,
        "inst_count": inst_count,
        "total_elements": total_elements,
        "total_verts": total_verts,
        "total_faces": total_faces,
        "total_tris": total_tris,
        "raw_6face_boxes": len(raw_boxes),
        "raw_box_ratio": round(raw_box_ratio, 3),
        "distinct_materials": src_stats["distinct_materials"],
        "distinct_craft_ops": src_stats["distinct_craft_ops"],
        "profile_op_calls": src_stats["profile_op_calls"],
        "inst_proto_count": src_stats["inst_proto_count"],
        "rand_calls": src_stats["rand_calls"],
        "ops_used": src_stats["ops_used"],
        "def_macros": src_stats["def_macros"],
        "comprehensions": src_stats["comprehensions"],
        "script_lines": src_stats["lines"],
        "floating_parts": floating,
        "print_advisories": advisory_counts,
        "failures": failures,
        "warnings": warnings,
        "outputs": {
            "glb": str(glb_path),
            "quad_png": str(quad_png),
            "hero_png": str(hero_png) if hero_ok else None,
        },
    }

    if args.review:
        telemetry = {
            "scene_size_xyz": size_xyz,
            "part_count": part_count,
            "inst_count": inst_count,
            "inst_proto_count": src_stats["inst_proto_count"],
            "cut_calls": src_stats["cut_calls"],
            "rand_calls": src_stats["rand_calls"],
            "total_tris": total_tris,
            "raw_6face_boxes_count": len(raw_boxes),
            "floating_parts": floating,
            "distinct_materials": src_stats["distinct_materials"],
            "ops_used": src_stats["ops_used"],
            "deterministic_failures": failures,
            "deterministic_warnings": warnings,
        }
        ref_paths = [Path(r).resolve() for r in args.ref if Path(r).exists()]
        if not ref_paths:
            for cand in ("ref_sheet.jpg", "ref_hero.png", "ref_4view.png"):
                p = script_path.parent / cand
                if p.exists():
                    ref_paths.append(p)
        report["tier"] = args.tier
        report["reference_images"] = [str(p) for p in ref_paths]
        try:
            rev = call_blind_reviewer(
                endpoint=args.endpoint,
                model=args.model,
                brief=args.brief or script_path.stem,
                quad_png=quad_png,
                hero_png=hero_png if hero_ok else None,
                telemetry=telemetry,
                ref_imgs=ref_paths,
                tier=args.tier,
            )
            report["blind_review"] = rev
        except Exception as e:
            report["blind_review"] = {"ok": False, "error": str(e)}

    (out_dir / "gate_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
