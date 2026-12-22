---
name: blender-craft
description: Photoreal Blender 5.2 local LLM skill covering procedural PBR node-tree texturing on every material, Cycles AgX 3-point studio lighting & glass/water refraction, Mantaflow fluid & ocean wave setups, Armature/IK character rigging with zero floating limbs, and headless verification with a stateless Fresh Blind Reviewer.
---

# Blender-Craft v3 — Web-Grounded Anatomy, Photoreal Cycles, Texturing, Fluids & Rigging Skill (Blender 5.2)

**Stage 0 — Web Reference Grounding:** Before modeling/rigging any creature, vehicle, or iconic asset, if web search/fetch tools are available in your harness, run ONE focused anatomy/proportion query (`"<subject> 3D modeling anatomy proportions silhouette key features reference"`), write concise `anatomy_notes.md`, and build strictly from verified ratios (never guess football/cylinder silhouettes). If visual review flags poor anatomy (`< 7/10`), go back to the drawing board and fix the silhouette before tweaking shaders.

**Macro-Inspection Mindset & LOD Triage (Default = EXTREME Detail):**
Assume every material, bevel, dial, fur tuft, scale, and seam will be inspected at macro close-up under Cycles studio light — never ship flat shaders, smooth-clay rocks, or featureless dials. Default to **extreme hero detail** unless context explicitly indicates a background/game-LOD asset or rough draft (ask one brief triage question if viewing distance is genuinely ambiguous).

**Core Mindset:** Local headless Blender 5.2 (`blender` on PATH, or set `BLENDER_BIN`) renders photoreal Cycles shots with OpenImageDenoise on CPU (keeping VRAM 100% free for your local LLM!). Combine crisp parametric geometry (from Sculta `.glb` or `bmesh`/modifiers) with rich procedural shader node-trees, real optical transmission/refraction, verified armatures/IK, and AgX studio lighting.

---

## 1. Instant Photoreal Studio Render of Any Sculta / Three.js `.glb`

Run the bundled Cycles studio script on any `.glb` to produce a 1280×960 photoreal product photograph (procedural micro-bump/roughness, optical refractive glass, dark textured studio slate floor, 4 studio softboxes, AgX Medium-High Contrast, subtle DOF):
```bash
python "$HOME/.agents/skills/sculta-craft/scripts/blender_studio_render.py" "<input.glb>" "<output_cycles.png>" 96
```

---

## 2. Law 1 — Procedural PBR Texturing on EVERY Material (No Flat Shaders!)

In Blender 5.2 (`Principled BSDF` inputs: `Base Color`, `Metallic`, `Roughness`, `IOR`, `Transmission Weight`, `Coat Weight`, `Coat Roughness`, `Emission Color`, `Emission Strength`, `Normal`):
- **Never leave a material as a bare solid color.** Wire `ShaderNodeTexCoord (Object)` → `ShaderNodeTexNoise` / `ShaderNodeTexWave` / `ShaderNodeTexVoronoi` / `ShaderNodeTexBrick` into:
  1. **Color breakup** (`ShaderNodeMix` / `ColorRamp` subtle patina, edge wear, wood grain, stone mortar, brushed metal streaks).
  2. **Roughness variation** (`ShaderNodeMapRange` modulating `Roughness` around the base value ±0.08–0.15 so highlights feel real).
  3. **Micro-bump** (`ShaderNodeBump` `Strength=0.03–0.15`, `Distance=0.002` → `BSDF.Normal`).
- **Clearcoat for lacquered enamel / porcelain / wet stone:** `Coat Weight = 0.85`, `Coat Roughness = 0.05–0.08`.
- **Optical Glass & Water:** `Transmission Weight = 0.94–1.0`, `Roughness = 0.02–0.05`, `IOR = 1.52` (glass) or `1.333` (water), `Coat Weight = 0.8`, plus `cycles.transmission_bounces = 8` and `cycles.max_bounces = 8`.

---

## 3. Law 2 — Fluids, Ocean Waves & Refraction in Blender 5.2

- **Ocean / Cove Waves (`Ocean` Modifier + Volume Absorption):**
  - Add a plane → `modifiers.new("Ocean", "OCEAN")` (`geometry_mode='GENERATE'`, `resolution=12`, `spatial_size=24`, `choppiness=1.35`, `wave_scale=1.2`, `use_foam=True`, `foam_layer_name="foam"`), animate `mod.time = frame / 24.0`.
  - Material: `Principled BSDF` (`Transmission Weight=0.95, IOR=1.333, Roughness=0.04`) mixed with `ShaderNodeAttribute("foam")` driving white bubbly roughness (`0.45`) on crests, PLUS a `ShaderNodeVolumeAbsorption` (`Color=(0.12, 0.55, 0.68), Density=0.45`) plugged into `Material Output -> Volume` so deeper water naturally darkens and refracts the textured seabed!
- **Pouring / Splashing Fluids (Mantaflow):**
  - Domain cube (`FLUID`, `fluid_type='DOMAIN'`, `domain_type='LIQUID'`, `use_mesh=True`, `resolution_max=64..96`, `cache_type='ALL'`) + Inflow emitter (`fluid_type='FLOW'`, `flow_type='LIQUID'`, `flow_behavior='INFLOW'`) + Collision obstacles (`fluid_type='EFFECTOR'`, `effector_type='COLLISION'`), then bake via `bpy.ops.fluid.bake_all()`.

---

## 4. Law 3 — Verified Blender 5.2 Armature, IK & Zero-Floating-Limb Rigging

Verified directly in headless Blender 5.2 (zero rest drift, zero backwards knees, zero detached parts):

```python
B = arm.data.bones
def pole_angle(base, tip, pole):            # rest-pose bones; NEVER guess 0/90/-90!
    n = (tip.tail_local - base.head_local).cross(pole.head_local - base.head_local)
    axis = base.tail_local - base.head_local; proj = n.cross(axis); x = base.matrix_local.to_3x3().col[0]
    return x.angle(proj) * (-1 if x.cross(proj).dot(axis) > 0 else 1)

for s in ('.L', '.R'):
    c = arm.pose.bones['Shin'+s].constraints.new('IK'); c.target = c.pole_target = arm
    c.subtarget, c.pole_subtarget, c.chain_count = 'FootIK'+s, 'KneePole'+s, 2
    c.pole_angle = pole_angle(B['Thigh'+s], B['Shin'+s], B['KneePole'+s])

def attach(ob, bone):                       # preserves world transform; bone children hang off TAIL
    bpy.context.view_layer.update(); m = ob.matrix_world.copy()
    ob.parent, ob.parent_type, ob.parent_bone = arm, 'BONE', bone
    bpy.context.view_layer.update(); ob.matrix_world = m

def rig_check():                            # MUST return [] at every key pose!
    bpy.context.view_layer.update(); bad = []; P = arm.pose.bones
    for s in ('.L', '.R'):
        th, sh = P['Thigh'+s], P['Shin'+s]; miss = (sh.tail - P['FootIK'+s].head).length
        if miss > .005: bad.append(f'IK_MISS{s} {miss:.3f}m')
        ax = (sh.tail - th.head).normalized(); perp = lambda v: v - ax*v.dot(ax)
        if perp(th.tail - th.head).dot(perp(P['KneePole'+s].head - th.head)) <= 0: bad.append('KNEE_BACKWARDS'+s)
    for o in bpy.data.objects:
        if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers):
            d = {g.index for g in o.vertex_groups if g.name in B and B[g.name].use_deform}
            z = sum(1 for v in o.data.vertices if sum(g.weight for g in v.groups if g.group in d) < .01)
            if z: bad.append(f'UNWEIGHTED {o.name}: {z}/{len(o.data.vertices)}')
        elif o.type == 'MESH' and o.parent is arm and not o.parent_bone: bad.append('NO_BONE ' + o.name)
    return bad
```

- **Orientation & Bone Table:** Z-up, character faces **`-Y`**, `.L` = `+X`, sole rests at `Z = 0`. Define every bone's `(head, tail)` from ONE world-space coordinate table. One bone per joint (`Thigh` = hip→knee, `Shin` = knee→ankle, `Foot` = ankle→toe) — never add extra redundant `Hip`/`Shoulder` offset bones!
- **Connect Flags:** `use_connect=True` within a limb (`Shin`, `Foot`, `Forearm`, `Hand`). Use **`use_connect=False`** for `Thigh` and `UpperArm`, or they snap to the parent bone's tail!
- **Pre-Bend Knees (`2 cm` toward `-Y`):** A dead-straight leg has no defined IK bend plane; always pre-bend knees slightly forward in rest pose.
- **Control Bones:** `FootIK.L/R` and `KneePole.L/R` have `parent = None` and `use_deform = False`. Place `KneePole` ~`0.7 m` in front (`-Y`) of the knee.
- **Always use `attach(ob, bone)`** for rigid armor/parts (setting `parent_bone` directly throws meshes off by bone length!).
- **Weight Validation in Blender 5.2:** Valid `ARMATURE_AUTO` weights sum to `0.92–0.99`; only flag unweighted vertices `< 0.01` (never `< 0.99`).
- **Keyframes in Blender 5.2:** Use `pose_bone.keyframe_insert(...)` — `action.fcurves` was removed in Blender 5.2!
- **Blender 5.2 Safety:** Use `size=2` boxes + immediate `transform_apply(scale=True)`; **NEVER put decimal floats (`0.0999`) inside object/mesh names** (causes `std::stoi` `SIGABRT` on GLB import).
