---
name: sculta-craft
description: Showcase-grade Sculta 3D modeling skill for local LLMs (Muse Glimmer 1.5). Enforces real-world anatomy & curve-direction auditing, high triangle/feature density (16K-50K tris), zero floating parts, zero wall-clipping clearances, multi-point lathe revolves, real subtractive cutouts with dark backing, swept rails/bezier pipes, UV/AO texture readiness, deterministic anti-blob gating, and a stateless Fresh Blind Reviewer vision loop.
---

# Sculta-Craft v3 — Showcase-Grade Local 3D Modeling Skill

**Macro-Inspection Mindset & LOD Triage (Default = EXTREME Detail):**
Imagine EVERY dial, knob, bevel, vent, bolt, rim, and seam will be zoomed in to macro close-up under studio light: **dials must have recessed faces, graduation ticks, and raised needles; knurled knobs must be fluted; vents must be truly `cut()` with dark backing; seams must align cleanly**.
Check the user's context for viewing distance / purpose before building: **Default (`HERO / MACRO`)** → extreme detail (`16,000–50,000+` tris, `segs=48..64`); **Game/Background prop (`GAME-LOD`)** → preserve silhouette & iconic features with tighter segment counts; **Rough/Draft** → only when explicitly asked. If viewing distance is ambiguous in a larger build, ask one brief question first.

**Core Mindset:** Tokens and `sculta` evaluations (~10–60 ms) are LOCAL and FREE. Never settle for a low-poly primitive blockout. Target **showcase density**: **30–100 named parts/instances, 16,000–50,000 triangles, 8–15 distinct PBR materials, <12% naked 6-face boxes, ZERO floating parts, and ZERO accidental wall clipping**.

---

## 1. Coordinate System & Camera Orientation (CRITICAL!)

Sculta is **Z-up** with ground at **`z = 0`**. In default `--view quad`:
- **`F` (Front)** looks from **`-Y` toward `+Y`**!
- **`R` (Right)** looks from **`+X` toward `-X`**!
- **`ISO`** looks from **`(+X, -Y, +Z)`**!

**RULE:** Build the **HERO FRONT** facing **`-Y`** (or `+X` for long vehicles where side profile is hero in `F` and front in `R`), with all feet/wheels/bases resting cleanly on **`z = 0`**.

---

## 2. Stage 0 — Web Reference Grounding, Real-World Anatomy & Clearance Audit (Before Coding!)

**Real Reference Photo Grounding (Stop Guessing!):** Before modeling any unfamiliar real-world object, fetch real reference photos via `python "$HOME/.agents/skills/sculta-craft/scripts/fetch_reference.py" "<subject>" <dir>/ref_sheet.jpg` (or web search if available), inspect the photos to lock real proportions/features in `anatomy_notes.md`, and if the Blind Reviewer scores `silhouette_score < 7`, go back to the drawing board and re-check against `ref_sheet.jpg`!

Before writing geometry, write a concise 10-line design comment at the top of `model.sculta` checking ALL 4 spatial traps that fool 30B models:
1. **Silhouette & Proportions:** Real-world `W : D : H` ratio and stepped/cantilevered massing (never a single fat cube — e.g., set upper/rear housing back to leave an open front deck/alcove; taper vehicle hulls with `extrude2d`).
2. **Real-World Curve & Axis Orientation Check:** Explicitly verify the physical direction of key forms BEFORE coding:
   - Is a glass globe **convex/bulged outward** (pear-shaped hurricane lantern) or concave?
   - Is a group head / burner / turret **vertical** (`axis=z`) hanging from a horizontal neck, or horizontal?
   - Is a dish antenna **concave parabolic** (`revolve` bowl) facing skyward, or flat?
3. **Hard Clearance & Non-Clipping Math:** Declare named plane scalars (`front_face_y`, `deck_top_z`, `axle_z`) and verify **every protruding prop/cup/wheel clears walls/fascias** (`prop_center_y + prop_radius <= front_face_y - 8`) while every mounted part physically touches/seats into its parent (**ZERO floating parts!**).
4. **Iconic Secondary Checklist:** List the 8–12 unmistakable real-world features (e.g., protective wire cage + wooden bail grip + lift lever + chimney vents on a lantern; vertical E61 bell + brew cam lever + protruding slotted drip tray + cup well + twin gauges + curved wands on an espresso machine; rocker-bogie + differential + spoked wheels + mastcam + parabolic dish + RTG + arm + cables on a rover).

---

## 3. The 6 Craftsmanship Laws

1. **High Geometric Density (`16,000–50,000` tris):** Use `segs=48..64` on hero turned profiles, `bevel(vertical, r, segs=5..8)` + `bevel(top_rim, r2, segs=2..3)` on housings, and detailed sub-assemblies — low-poly `<6,000` tri models read as crude toys.
2. **Multi-Point `revolve()` for EVERY Turned/Ergonomic Part:** Never use flat single `cyl()` for feet, knobs, bezels, handles, bells, nozzles, cups, dishes, hubs, or finials. Use 6–16 point `revolve([(r,z), ...], segs=48..64)` profiles with fillets, rims, and inner+outer wall thickness. Make knurled knobs via **subtractive fluting** (`revolve(...) | cut(union([cyl(...) for i in range(12)]))`).
3. **Real Subtractive Cutouts (`cut()`) + Dark Backing Plates:** Never fake vents, grates, louvres, or openings with pasted black rectangles. `cut()` real slots/holes through the shell or grate and place a dark backing plate 2–4 mm behind them!
4. **Material Wrapper & Symmetry Macros at Top:** Define 8–14 1-line material helpers (`def chrome(p) = p | mat(...)`) and symmetry/placement helpers (`def side(s) = ...`, `s in [-1, 1]`). **CRITICAL:** `def` body MUST start on the **same line as `=`**!
5. **Zero Floating Parts — Explicit Physical Connectors:** Connect every wheel, arm, rail, antenna, cage wire, knob, and pipe via exact coordinate-matched `tube(bezier([...]))`, `sweep()`, collars, brackets, flanges, or bosses. Build elevated 360° rails with `sweep(_circle, _railpath, closed=true)` on turned `revolve()` posts.
6. **Storytelling Micro-Detail + Texture/UV Readiness:** Add embossed `text3d()` badges/labels, gauge tick marks + green zones + tapered `extrude2d` needles, hex flange bolts (`segs=6`), braided `bezier()` cables, protective wire guards, and **distinct semantic material slots** (ready for procedural PBR textures when imported into Three.js/Blender; add `| unwrap()` on hero `.glb` exports when UVs are needed, and avoid mixing `flat()` and `smooth()` in one `--scene` due to Sculta v0.4.7 issue #822). Never put decimal floats (`0.0999`) inside part/material names (Blender 5.2 safety). LF line endings only.

---

## 4. Mandatory Multi-Pass Gate + Stateless Blind Vision Loop (2–4 Passes)

Run the bundled gate & Fresh Blind Reviewer after EVERY pass:
```bash
python "$HOME/.agents/skills/sculta-craft/scripts/sculta_gate.py" model.sculta --brief "<exact user prompt>" --review
```
1. After Pass 1, checkpoint `cp model.sculta model_best.sculta`.
2. Fix EVERY deterministic failure (`floating_parts == 0`, `total_tris >= 16000`, `part_count + inst_count >= 28`, `raw_box_ratio <= 0.20`) AND EVERY `critical`/`major` defect or `missing_iconic_feature` from `blind_review`!
3. If Pass 1 has a silhouette/orientation/clipping flaw (`silhouette_score < 8`), **fix the macro profile/coordinates boldly in Pass 2** rather than tweaking tiny trim.
4. Overwrite `model_best.sculta` only when scores improve without regressions; rollback if a pass regresses. Stop when `ok: true` AND `blind_review.verdict == "PASS"` (all 4 scores >= 8, `looks_like_primitive_blob: false`, 0 critical/major defects), or after 4 passes keeping the best checkpoint.

---

## 5. Verified Sculta-Pipe Reference & High-Craft Idiom Cookbook (v0.4.7)

- **Core:** `name = expr | op` (multi-line `|`); `def f(a=1) = expr` (**same line as `=`!**); `_tmp` local helper; `[e for i in range(n)]`; `[e for (x,z) in pairs]`; `union([...])`; `inst(proto, at=[...], rot=[...], name="...")`; `group("path")`; math `+-*/ // % sqrt sin cos tan asin acos atan atan2 abs pi floor ceil round min max clamp pow`.
- **Primitives (`at=`, `z0=`, `rot=`):** `box(sx,sy,sz)` `cyl(r,h,segs=32,axis=x|y|z)` `cone(r0,r1,h,segs=32)` `sphere(r,segs=32,rings=)` `torus(R,r,segs=32,rings=)` `pipe(ro,ri,h,segs=32)` `revolve([(r,z),...],segs=48)` `extrude2d(outer,z0,z1,holes=)` `loft([(z,pts),...],segs=24)` `sheet(grid,t=)` `arc_tube(center=,rx=,rz=,start=,end=,r=)` `tube(pts,r=)` `sweep(profile2d,path3d,scale_end=1,twist=0,closed=false)` `bezier(pts,segs=24)` `nurbs(pts,degree=3,segs=32)` `gear(z,module=,h=,bore=)` `thread(r0,r1,pitch,turns)` `text3d("T",height=,depth=)`.
- **Ops:** `add(b,at=)` `cut(b,at=)` `intersect(b)` `bevel(vertical|top_rim|bottom_rim|outer_rim|sharp|all,w,segs=4)` `shell(t,open_top=true)` `solidify(t)` `extrude(top|bottom|sides|all,d)` `inset(faces,amt,depth=)` `subsurf(levels=1,crease=false)` `deform("bend"|"twist"|"taper"|"curve"|"lattice",...)` `mirror(x|y|z)` `array(n,step=)` `radial(n,r=,axis=z)` `move(x,y,z)` `rot(rx,ry,rz)` `scale(sx,sy,sz)` `on(base)` `align(x|y|z,min|center|max,val)` `align_z0(z)` `mat(name,color=,metallic=,roughness=,alpha=,emissive=,emissive_strength=,transmission=,ior=)` `smooth(angle=35)` `unwrap()` `vcolor(ao=0.35)`.

```sculta
# 1. Subtractive fluted rotary knob
_flute = cyl(3.2, 30, segs=12)
_knob = revolve([(0,0),(17,0),(21,4),(21,20),(17,25),(0,25)], segs=56) | cut(union([_flute | move(22*cos(2*pi*i/12), 22*sin(2*pi*i/12), 12) for i in range(12)]))

# 2. Real slotted plate / grate with dark backing
_slots = [box(9, 42, 14, at=(-90 + 18*i, 0, 0)) for i in range(11)]
grate = brushed(box(240, 100, 4) | bevel(vertical, 10, segs=4) | cut(union(_slots)))

# 3. Continuous 360-deg rounded rail via sweep()
def arcpts(cx, cy, r, z, a0) = [(cx + r*cos((a0 + 15*i)*pi/180), cy + r*sin((a0 + 15*i)*pi/180), z) for i in range(7)]
_railpath = arcpts(110, 130, 18, 40, 0) + arcpts(-110, 130, 18, 40, 90) + arcpts(-110, -130, 18, 40, 180) + arcpts(110, -130, 18, 40, 270)
_circ = [(4.0*cos(2*pi*i/16), 4.0*sin(2*pi*i/16)) for i in range(16)]
rail = chrome(sweep(_circ, _railpath, closed=true)) | smooth(45)

# 4. Bulged convex hollow glass/cup/bowl (outer + inner wall in one revolve!)
_bulged_globe = revolve([(31,0),(38,25),(46,65),(44,105),(35,145),(30,170),(27,170),(32,145),(41,105),(43,65),(35,25),(28,0),(31,0)], segs=56)

# 5. Wire guard cage around a curved globe (radial bezier ribs + horizontal torus rings)
_rib = tube(bezier([(49,0,5), (56,0,65), (52,0,120), (42,0,168)], segs=20), r=1.6)
cage_ribs = darkbrass(_rib | radial(4, axis=z))

# 6. Smooth bezier pipe / wand / braided cable
wand = chrome(tube([(0,0,0)] + bezier([(2,-16,2), (4,-36,4), (10,-44,-26)], segs=16) + [(26,-76,-140)], r=5.2)) | smooth(45)
```
