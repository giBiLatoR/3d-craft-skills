---
name: sculta-craft
description: Showcase-grade Sculta 3D modeling skill for local LLMs (Muse Glimmer 1.5). Enforces real-world anatomy & curve-direction auditing, high triangle/feature density (16K-50K+ tris), heavy instancing for architectural dioramas, zero floating parts, zero wall-clipping clearances, multi-point lathe revolves, real subtractive cutouts with dark backing, swept rails/bezier pipes, anti-gaming diorama composition, and a stateless Fresh Blind Reviewer vision loop.
---

# Sculta-Craft v7 — Showcase-Grade Props & Museum-Grade Architectural Dioramas

**Macro-Inspection Mindset & LOD Triage (Default = EXTREME Detail):**
Imagine EVERY dial, arch, column, baluster, rock ledge, bevel, vent, bolt, rim, and seam will be zoomed in to macro close-up under studio light: **dials must have recessed faces, graduation ticks, and raised needles; arches and vents must be truly `cut()` with dark backing; cliffs must be faceted craggy rock strata, never flat extruded cakes or smooth spheres; foliage must be organic clusters with `rand()` scale/rotation, never straight picket-fence rows**.
Check the user's context for viewing distance / purpose before building: **Default (`HERO / MACRO`)** → extreme detail (`16,000–50,000+` unique tris, `segs=48..64`); **Game/Background prop (`GAME-LOD`)** → preserve silhouette & iconic features with tighter segment counts; **Rough/Draft** → only when explicitly asked. If viewing distance is ambiguous in a larger build, ask one brief question first.

**Core Mindset:** Tokens and `sculta` evaluations (~10–80 ms) are LOCAL and FREE. Never settle for a low-poly primitive blockout. Target **showcase density**: **30–120+ named parts/instances, 16,000–50,000+ unique triangles (and 500K–1.5M+ instanced triangles for dioramas), 8–18 distinct PBR materials, <12% naked 6-face boxes, ZERO floating parts, and ZERO accidental wall clipping**.

---

## 1. Coordinate System & Camera Orientation (CRITICAL!)

Sculta is **Z-up** with ground at **`z = 0`**. In default `--view quad`:
- **`F` (Front)** looks from **`-Y` toward `+Y`**!
- **`R` (Right)** looks from **`+X` toward `-X`**!
- **`ISO`** looks from **`(+X, -Y, +Z)`**!

**RULE:** Build the **HERO FRONT** facing **`-Y`** (or `+X` for long vehicles where side profile is hero in `F` and front in `R`), with all feet/wheels/plinth bases resting cleanly on **`z = 0`**.

---

## 2. Stage 0 — Reference Grounding, Real-World Anatomy & Clearance Audit (Before Coding!)

**Real Reference Grounding (Stop Guessing!):** Before modeling any unfamiliar real-world object or architectural diorama, fetch real reference photos via `python "$HOME/.agents/skills/sculta-craft/scripts/fetch_reference.py" "<subject>" <dir>/ref_sheet.jpg` (or use user-provided / generated `ref_hero.png` + `ref_4view.png`), inspect them carefully to lock proportions/landmarks in `anatomy_notes.md`, and if the Blind Reviewer scores `silhouette_score < 7`, go back to the drawing board and re-check against the reference!

Before writing geometry, write a concise 10-line design comment at the top of `model.sculta` checking ALL 4 spatial traps that fool 30B models:
1. **Silhouette & Proportions:** Real-world `W : D : H` ratio and stepped/cantilevered massing (never a single fat cube or a flat parking-lot slab — e.g., set upper/rear housing back to leave an open front deck/alcove; for architectural dioramas, build a **steep pyramid composition** where `total_height >= 0.72 * plinth_width` and the central crown/dome dominates the skyline!).
2. **Real-World Curve & Axis Orientation Check:** Explicitly verify the physical direction of key forms BEFORE coding:
   - Is a glass globe **convex/bulged outward** (pear-shaped hurricane lantern) or concave?
   - Is a group head / burner / turret **vertical** (`axis=z`) hanging from a horizontal neck, or horizontal?
   - Is a dish antenna **concave parabolic** (`revolve` bowl) facing skyward, or flat?
3. **Hard Clearance & Non-Clipping Math:** Declare named plane scalars (`front_face_y`, `deck_top_z`, `axle_z`, `terrace_z1`, `terrace_z2`) and verify **every protruding prop/cup/wheel/stair clears walls/fascias** while every mounted part physically touches/seats into its parent (**ZERO floating parts!**).
4. **Iconic Secondary Checklist:** List the 8–14 unmistakable real-world landmarks before writing a single solid.

---

## 3. The 6 Craftsmanship Laws (Props & Mechanical Assemblies)

1. **High Geometric Density (`16,000–50,000+` tris):** Use `segs=48..64` on hero turned profiles, `bevel(vertical, r, segs=5..8)` + `bevel(top_rim, r2, segs=2..3)` on housings, and detailed sub-assemblies — low-poly `<6,000` tri models read as crude toys.
2. **Multi-Point `revolve()` for EVERY Turned/Ergonomic Part:** Never use flat single `cyl()` for feet, knobs, bezels, handles, bells, nozzles, cups, dishes, hubs, columns, or finials. Use 6–16 point `revolve([(r,z), ...], segs=48..64)` profiles with fillets, rims, and inner+outer wall thickness. Make knurled knobs via **subtractive fluting** (`revolve(...) | cut(union([cyl(...) for i in range(12)]))`).
3. **Real Subtractive Cutouts (`cut()`) + Dark Backing Plates:** Never fake vents, grates, louvres, windows, or archways with pasted flat rectangles. `cut()` real slots/arches/openings through the wall or grate and place a dark (or warm-lit) interior backing plate behind them!
4. **Material Wrapper & Symmetry Macros at Top:** Define 8–16 1-line material helpers (`def limestone(p) = p | mat(...)`) and symmetry/placement helpers (`def side(s) = ...`, `s in [-1, 1]`). **CRITICAL:** `def` body MUST start on the **same line as `=`**!
5. **Zero Floating Parts — Explicit Physical Connectors:** Connect every wheel, arm, rail, antenna, bridge pier, stair, and pipe via exact coordinate-matched `tube(bezier([...]))`, `sweep()`, collars, brackets, flanges, or piers seated into the ground/parent.
6. **Storytelling Micro-Detail + Texture/UV Readiness:** Add embossed `text3d()` badges/labels, gauge tick marks + needles, hex flange bolts (`segs=6`), braided `bezier()` cables, protective wire guards, and **distinct semantic material names** (`limestone_wall`, `granite_cliff`, `slate_roof`, `walnut_plinth`, `water_pool`, `waterfall_foam`, `cypress_foliage`, `gold_trim`, `window_glow`) so `blender_turntable.py` automatically attaches scale-normalized procedural PBR + AO crevice shading! Avoid mixing `flat()` and `smooth()` in one `--scene` (Sculta v0.4.7 issue #822). Never put decimal floats (`0.0999`) inside part/material names. LF line endings only.

---

## 4. Museum-Grade Architectural Diorama Laws (`--tier diorama`)

**CRITICAL ANTI-TOY RULES — Read BEFORE modeling any castle, city, village, ruin, or cliffside diorama!**
Local LLMs fail dioramas in 5 predictable ways. NEVER commit ANY of these:
1. **NO Flat Extruded Cake-Slab Cliffs, NO Smooth Sphere Pebbles & NO "Raisins-on-Dough":**
   - NEVER build a mountain out of one smooth trapezoid/box with small `sphere()` or `icosphere()` pebbles dotted across it!
   - Build terrain as **separate rear/left/right `loft()` rock massifs** (using a jagged `rock_rect_ring` superellipse so rectangular corner towers never overhang!) leaving a **deep open carved V-shaped front gorge** descending to a **sunken lagoon inside a hollow molded plinth frame** (`extrude2d(..., holes=[...])`).
   - Clothe **ALL 4 cliff sides + gorge walls** shoulder-to-shoulder with **flat-bottomed fractured vertical granite ribs (`_cliff_rib` via tapered 6-vertex `loft()`)** and flat-bottomed angular `icosphere(r, subdiv=1) | cut(box(...))` shards using `inst(..., at=[...], rot=[...], scale=[...])` with `rand(i, seed)` — ZERO smooth flat slopes and ZERO bulbous egg blobs!
2. **NO Empty Flat Concrete Parking Lots & NO Tiny Buried Crowns:**
   - The upper architecture MUST **fill the upper terraces tightly** (`total_height >= 0.70 * plinth_width`).
   - Connect corner towers **directly into the palace wings** (not stranded isolated silos at the 4 corners of an empty slab!).
   - Make the **central dome/keep the unmistakable tallest peak** (`dome_finial_z > tower_spire_z + 5`), resting on a **tall windowed octagonal drum** with pilasters, gilded ribs, dormers, and a golden lantern cupola.
3. **NO Flat Sticker-Window Facades — Build REAL 3D Carved Architectural Relief:**
   - Build reusable **arched arcade bay modules** using real `cut()` semicircular arches (`box` + `cyl(..., axis=y)`) through thick stone walls, with dark recessed interior backing, projecting classical pilasters/columns, horizontal cornice string-courses, and roof balustrades (`inst()` balusters + continuous top coping rail!).
   - Build **real multi-arch aqueduct bridges** spanning **across open air** over the carved gorge (`cut()` tall arches through bridge spans + tapered stone piers extending all the way down into the lagoon floor + crenellated parapets + buttressed lower curtain walls & round bastions!).
   - Build **curved horseshoe grand staircases** wrapping a **3-arch vaulted grotto terrace** directly in front of the portico — keep the sightline to the stairs, bridges, and gorge 100% UNOBSTRUCTED!
4. **NO Straight Military Picket-Fence Rows of Identical Cone Trees:**
   - NEVER line up 30 identical cones in a straight line (`(-80 + 5*i, -72, 30)` looks like green bowling pins!).
   - Build **formal boxed garden parterres** (low stone curb frames + clipped low geometric hedges + central miniature fountain) with **small asymmetric clusters of 2–5 varied-height organic cypresses** (stacked bumpy `icosphere`/tapered crown, NOT sharp geometric cones!) plus **multi-lobed broadleaf trees/bushes** (`union` of 4–6 offset `icosphere(r, subdiv=1)` lobes on a gnarled trunk) scattered organically with `rand(i, seed)` in cliff crevices and terrace corners!
5. **Molded Display Plinth & Layered Waterfalls:**
   - Build a **stepped 3-tier molded walnut display plinth** (base molding, recessed cove, bevelled upper rim framing the rock & sunken lagoon) — NOT a plain flat brown plank!
   - Build **waterfalls as layered sculpted foam ribbons & cascading chutes** (`tube()` / curved `extrude2d` + clustered `icosphere` mist/foam puffs at the plunge pool), never a single flat white rectangle pasted on a wall!

---

## 5. Mandatory Multi-Pass Gate + Reference-Grounded Blind Vision Loop

Run the bundled gate & Fresh Blind Reviewer after EVERY pass:
```bash
python "$HOME/.agents/skills/sculta-craft/scripts/sculta_gate.py" model.sculta --brief "<exact user prompt>" --review
```
*(Add `--tier diorama` for castles, cities, buildings, or landscapes; `sculta_gate.py` automatically detects `ref_sheet.jpg`, `ref_hero.png`, and `ref_4view.png` in the same folder and passes them directly to the blind critic!)*

**Verification-Before-Completion Discipline** (inspired by [`obra/superpowers`](https://github.com/obra/superpowers) `verification-before-completion` and `@bebuu_ai`'s local Sculta workflow):
1. Never declare victory after Pass 1. Checkpoint `cp model.sculta model_best.sculta`.
2. Fix EVERY deterministic failure (`floating_parts == 0`, watertight `WT=ok`, `total_tris`, `part_count + inst_count`, `raw_box_ratio <= 0.20`, diorama anti-gaming checks) AND EVERY `critical`/`major` defect or `missing_iconic_feature` from `blind_review`!
3. **Props (`--tier prop`):** 2–4 passes (stop after Pass 2 if `ok: true`, zero criticals, and silhouette ≥ 7).
4. **Dioramas / Architecture (`--tier diorama`, "Let It Cook" mode):** Run **5–8 modular passes** (350–600+ lines of parametric Sculta-Pipe):
   - **Pass 1:** 3-tier molded walnut plinth + sculpted multi-strata cliff with carved front gorge & recessed cove pool + central palace massing & towering ribbed dome on windowed drum.
   - **Pass 2:** Integrated 2-story arched arcade wings (`cut()` real arches + dark interior backing + horizontal cornices + mansard slate roofs) + 4 integrated square-to-octagonal corner spire towers with arched belfries.
   - **Pass 3:** Grand twin horseshoe curved staircases wrapping a 3-arch grotto terrace + 2 tall multi-arch aqueduct bridges spanning across the open gorge + crenellated lower curtain walls with buttresses & round bastions.
   - **Pass 4:** Architectural micro-detail `inst()` passes: classical pilasters, portico columns, turned balustrades + coping rails, roof dormers, merlons, window frames, lanterns, and finials.
   - **Pass 5–6:** Organic terrain & foliage `inst()` passes using `icosphere(r, subdiv=1)` + `rand(i, seed)` `rot=`/`scale=`: angular cliff crags wrapping ALL 4 faces & gorge walls, multi-tiered waterfalls + plunge foam, formal hedged parterres with fountains, asymmetric organic cypress clusters & broadleaf trees.
   - **Cinematic Museum Still & 360° Turntable (Scale-Normalized Procedural PBR + AO Crevice Shading + Crisp Sun Shadows):**
     ```bash
     python "$HOME/.agents/skills/sculta-craft/scripts/blender_turntable.py" model.glb --still hero_cycles.png --backdrop light --samples 64
     python "$HOME/.agents/skills/sculta-craft/scripts/blender_turntable.py" model.glb --turntable orbit.mp4 --backdrop dark --frames 90 --fps 24
     ```
     *(Add `--plinth` only if your `.sculta` model does not already include its own molded plinth!)*

---

## 6. Verified Sculta-Pipe Reference & High-Craft Idiom Cookbook (v0.4.7)

- **Core:** `name = expr | op` (multi-line `|`); `def f(a=1) = expr` (**same line as `=`!**); `_tmp` local helper; `[e for i in range(n)]`; `union([...])`; `inst(proto, at=[...], rot=[...], scale=[...], group="...", name="...")`; `group("path")`; math `+-*/ // % sqrt sin cos tan asin acos atan atan2 abs pi floor ceil round min max clamp pow rand(i, seed=0)`.
- **Primitives (`at=`, `z0=`, `rot=`):** `box(sx,sy,sz)` `cyl(r,h,segs=32,axis=x|y|z)` `cone(r0,r1,h,segs=32)` `sphere(r,segs=32,rings=)` `icosphere(r,subdiv=1)` `torus(R,r,segs=32,rings=)` `pipe(ro,ri,h,segs=32)` `revolve([(r,z),...],segs=48)` `extrude2d(outer,z0,z1,holes=)` `loft([(z,pts),...],segs=24)` `sheet(grid,t=)` `arc_tube(center=,rx=,rz=,start=,end=,r=)` `tube(pts,r=)` `sweep(profile2d,path3d,scale_end=1,twist=0,closed=false)` `bezier(pts,segs=24)` `nurbs(pts,degree=3,segs=32)` `gear(z,module=,h=,bore=)` `thread(r0,r1,pitch,turns)` `text3d("T",height=,depth=)`.
- **Ops:** `add(b,at=)` `cut(b,at=)` `intersect(b)` `bevel(vertical|top_rim|bottom_rim|outer_rim|sharp|all,w,segs=4)` `shell(t,open_top=true)` `solidify(t)` `extrude(top|bottom|sides|all,d)` `inset(faces,amt,depth=)` `subsurf(levels=1,crease=false)` `deform("bend"|"twist"|"taper"|"curve"|"lattice",...)` `mirror(x|y|z)` `array(n,step=)` `radial(n,r=,axis=z)` `move(x,y,z)` `rot(rx,ry,rz)` `scale(sx,sy,sz)` `on(base)` `align(x|y|z,min|center|max,val)` `align_z0(z)` `mat(name,color=,metallic=,roughness=,alpha=,emissive=,emissive_strength=,transmission=,ior=)` `smooth(angle=35)` `unwrap()` `vcolor(low=,high=,axis=z,ao=0.35)`.

```sculta
# 1. Real 2-Story Carved Arched Arcade Macro (recessed arches + dark interior backing + instanced pilasters!)
def arch_y(w, h, d) = union([box(w, d, h - w/2 + 0.1, z0=0), cyl(w/2, d, segs=16, axis=y, at=(0, 0, h - w/2))])
def arcade_2story_y(n, bw, d, h1, h2) = box(n*bw + 1.4, d, h1 + h2 + 0.8, z0=0) | cut(union([arch_y(bw*0.68, h1 - 0.85, d + 2.4) | move((i - (n-1)/2)*bw, 0, -0.1) for i in range(n)])) | cut(union([arch_y(bw*0.64, h2 - 1.0, d + 2.4) | move((i - (n-1)/2)*bw, 0, h1 + 0.65) for i in range(n)]))

# 2. Fractured Alpine Vertical Granite Cliff Ribs + Jagged Superellipse Massif (ZERO raisins-on-dough!)
def rock_ring(cx, cy, rx, ry, n, sd, amp) = [(cx + rx*(1.0 + amp*(rand(i, sd) - 0.5))*cos(2*pi*i/n), cy + ry*(1.0 + amp*(rand(i, sd+17) - 0.5))*sin(2*pi*i/n)) for i in range(n)]
def rock_rect_ring(cx, cy, hw, hd, n, sd, amp) = [(cx + (1.0 + amp*(rand(i, sd) - 0.5))*hw*clamp(cos(2*pi*i/n)*1.35, -1.0, 1.0), cy + (1.0 + amp*(rand(i, sd+23) - 0.5))*hd*clamp(sin(2*pi*i/n)*1.35, -1.0, 1.0)) for i in range(n)]
_cliff_rib = granite(loft([(0.0, rock_ring(0,0,2.8,2.2,6,311,0.28)), (5.5, rock_ring(0.1,-0.2,2.6,2.0,6,312,0.30)), (11.0, rock_ring(-0.2,0.1,2.1,1.6,6,313,0.26)), (14.5, rock_ring(0,0,1.3,1.0,6,314,0.22))], segs=8))
inst(_cliff_rib,
  at=[(-48 + 4.5*i, -50 + (rand(i,2)-0.5)*4, 5.8 + rand(i,3)*6) for i in range(22)],
  rot=[(rand(i,4)*14-7, rand(i,5)*14-7, rand(i,6)*360) for i in range(22)],
  scale=[(0.85+rand(i,7)*0.75, 0.85+rand(i,8)*0.65, 1.0+rand(i,9)*1.4) for i in range(22)],
  name="cliff_ribs_front")

# 3. Hollow Molded Walnut Plinth Frame (encloses sunken lagoon!) + Formal Clipped Boxwood Parterre
def rect_poly(hw, hd) = [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]
plinth_frame = walnut(extrude2d(rect_poly(57.4, 57.4), 4.5, 7.6, holes=[rect_poly(54.2, 54.2)]) | bevel(top_rim, 0.35, segs=3))
parterre_hedge = hedge(extrude2d(rect_poly(4.5, 4.0), 40.0, 41.3, holes=[rect_poly(2.8, 2.4)]))

# 4. Organic Clustered Cypress & Broadleaf Tree + Layered Bezier Waterfall Ribbon
_cypress = union([
  bark(cyl(0.26, 2.0, segs=8, z0=0)),
  cypress(icosphere(1.28, subdiv=1) | scale(0.70, 0.70, 1.65) | move(0, 0, 3.1)),
  cypress(icosphere(1.06, subdiv=1) | scale(0.64, 0.64, 1.85) | move(0.08, -0.06, 5.2)),
  cypress(icosphere(0.72, subdiv=1) | scale(0.56, 0.56, 1.95) | move(-0.06, 0.05, 7.3))
])
waterfall = foam(union([tube(bezier([(22+s*0.9, -20, 26), (22+s*1.0, -25, 17), (22+s*1.2, -29, 7.0)], segs=12), r=0.95) for s in [-1, 0, 1]]))

# 5. Subtractive Fluted Knob / Classical Column / Continuous 360 Rail
_flute = cyl(3.2, 30, segs=12)
_knob = revolve([(0,0),(17,0),(21,4),(21,20),(17,25),(0,25)], segs=56) | cut(union([_flute | move(22*cos(2*pi*i/12), 22*sin(2*pi*i/12), 12) for i in range(12)]))
```
