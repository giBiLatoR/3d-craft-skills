---
name: threejs-craft
description: High-craft Three.js 3D skill for local LLMs (Muse Glimmer 1.5) covering mandatory procedural PBR texturing (albedo + Sobel normal + roughness maps on every surface), fluids/Gerstner waves & physical refraction, skeletal rigging (THREE.Bone/SkinnedMesh/2-bone IK) & deterministic animation, high-density non-blob geometry, real-GPU Chrome CDP verification, and a stateless Fresh Blind Reviewer loop.
---

# ThreeJS-Craft v7 — Real-Photo Reference Grounding, Macro Face/Fur Sculpting, SDF Rigging, Light Diffusion & GI, Real-Time Ray Tracing & Physics

**Macro-Inspection Mindset & LOD Triage (Default = EXTREME Detail):**
Imagine EVERY surface, dial, fur strand, scale, joint, bevel, and fastener will be zoomed in to macro close-up and examined under studio light: **fur must read as directional layered fur (never wood grain or smooth clay), dials must have recessed faces + graduation ticks + needles, scales must overlap, and joints must seat into sockets**.
Before building, check context for how closely the asset will be viewed:
- **Default (`HERO / MACRO`):** No constraint stated → build to **extreme showcase detail** (25K–120K+ tris, multi-map procedural PBR, sculpted continuous anatomy via `skinTube()`/`shell()`, micro-surface details).
- **Real-Time Game / Interactive / Crowd (`GAME-LOD`):** User mentions a game, many instances, or mobile FPS → keep silhouette/PBR high-craft while budgeting tris via `InstancedMesh` & normal-map detail.
- **Rough / Blockout (`DRAFT`):** Only lower detail if the user explicitly asks for a rough draft/blockout. If a broad project's viewing distance is ambiguous and materially changes architecture, ask one quick clarifying question on how close the asset will be inspected.

**Core Mindset:** Tokens and local GPU Chrome verification (~3s) are FREE. NEVER guess crude football/cylinder anatomy, ship flat untextured plastic primitives, harsh un-diffused glare, sinking boats, detached ropes, frozen animations, or buried limbs. Every scene MUST pass **Stage-0 Web/Anatomy Grounding**, **≥75% procedural PBR texture coverage (with normal + roughness maps)**, **soft diffused lighting + GI bounce + PMREM IBL**, **physically coupled object interactions**, **≥12,000–60,000 triangles** (or WebGL2 multi-bounce ray tracing), **verified frame-to-frame motion**, and a **stateless Fresh Blind Reviewer** pass!

---

## 0. Stage 0 — Real Reference Photo Fetch & Macro Anatomy Grounding (STOP GUESSING!)

Small/local models guess generic cartoons, pasted-on unibrows, or wrong proportions when modeling from memory. **NEVER skip Stage 0:**
1. **Fetch Real Reference Photos (`ref_sheet.jpg`) BEFORE writing ANY geometry:**
   ```bash
   python "$HOME/.agents/skills/threejs-craft/scripts/fetch_reference.py" "<subject full body>" <scene_dir>/ref_sheet.jpg --query2 "<subject face close up>"
   ```
   (Automatically queries public Openverse / Wikipedia photography with zero API keys; gracefully skipped only if completely offline.)
2. **Inspect `ref_sheet.jpg` & write `anatomy_notes.md`** (8–12 bullets beside `index.html`) strictly from what you SEE in the real photos:
   - Exact face structure (eye spacing, recessed eye sockets, brow ridge integrated into skull, nose/muzzle bridge shape, mouth line, ear shape/placement — **NEVER glue separate unibrow cylinder bars, bug-eyes, or donut torus ears onto a flat sphere!**).
   - Body/limb ratios (e.g. horizontal-spine quadrupeds/monkeys vs. upright bipeds; Western dragon `1 : 1.5 : 2` + 4-fingered wingspan `2.5×` body).
   - Real surface material breakup (layered directional fur/feather/scale patterns, cheek/muzzle color transition, matte roughness `0.80–0.94`).
3. **Macro Face / Detail Audit Hook:** ALWAYS set `detailTarget` (e.g. head/face world position) and `detailRadius` (e.g. `0.24` for a monkey/dog face!) on `window.__SCENE_AUDIT` so `verify_3js.mjs` captures a **true macro face close-up** in `DETAIL CLOSE-UP`, AND `threejs_gate.py --review` **automatically compares your render side-by-side against `ref_sheet.jpg`**!
4. **Drawing-Board Reset Rule:** If the Blind Reviewer comparing against `ref_sheet.jpg` scores `geometry_silhouette_score <= 5` (or flags a pasted-on/blank face), **DO NOT tweak sliders** — re-inspect `ref_sheet.jpg`, rebuild the SDF head/body integration cleanly, and re-run!

---

## 1. Mandatory Import Map & Deterministic Audit Hook (`index.html`)

Always produce a self-contained single-file `index.html` using Three.js ES module CDN importmap (`0.172.0`):
```html
<script type="importmap">
{
  "imports": {
    "three": "https://cdn.jsdelivr.net/npm/three@0.172.0/build/three.module.js",
    "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.172.0/examples/jsm/"
  }
}
</script>
```
**MANDATORY AUDIT HOOK + FREEZE GUARD (required by `threejs_gate.py`):**
Place any HUD overlay at **bottom-left** (`bottom: 14px; left: 16px;`) so it never collides with top-left audit labels. In `setTime(t)`, set `auditFrozen = true` so `requestAnimationFrame` NEVER overwrites the captured frame!
```js
let auditFrozen = false;
window.__SCENE_AUDIT = {
  scene, camera, renderer, controls,
  get heroTarget() { return [0, 1.0, 0]; }, // dynamic hero center (e.g. [rig.position.x, 0.98, rig.position.z])
  heroRadius: 1.15,                         // tight framing radius around the hero (excludes giant ocean/floor!)
  setTime(t) {
    auditFrozen = true;
    updateSceneAtTime(t);
    renderer.render(scene, camera);
  },
  setCamera(pos, target) {
    camera.position.set(pos[0], pos[1], pos[2]);
    controls.target.set(target[0], target[1], target[2]);
    controls.update();
    renderer.render(scene, camera);
  }
};
// Inside animate(): if (!auditFrozen) { updateSceneAtTime(t); renderer.render(scene, camera); }
```

---

## 2. Law 1 — Procedural PBR Texturing on EVERYTHING (ZERO Flat Plastic!)

**RULE:** Every opaque surface (stone, wood, metal, brass, painted enamel, fabric, ground, hull, armor) MUST carry a **multi-map procedural `CanvasTexture` PBR set**:
- `map` (albedo, **`colorSpace = THREE.SRGBColorSpace`**)
- `normalMap` (**Sobel height-to-normal** from heightfield, **`colorSpace = THREE.NoColorSpace`**!)
- `roughnessMap` (surface wear / micro-variation, **`colorSpace = THREE.NoColorSpace`**!)
- `wrapS = wrapT = THREE.RepeatWrapping`, `anisotropy = 8`.
- **Never** use `stone` or `cobble` brick-grid patterns on organic rocks/boulders (use pure organic FBM `"rock"` noise!).
- **CRITICAL THREE.JS TRAPS (Never Hit These!):**
  1. **`IcosahedronGeometry` is NON-INDEXED by default!** Calling `computeVertexNormals()` without welding produces ugly flat-shaded triangular crystal facets! Always do: `geo.deleteAttribute('normal'); geo.deleteAttribute('uv'); geo = BufferGeometryUtils.mergeVertices(geo, 1e-4);` → displace with stratified ridged FBM → compute UVs → `geo.computeVertexNormals()` → **`flatShading: false`**!
  2. **`THREE.MathUtils.smoothstep(x, min, max)` has OPPOSITE arg order from GLSL `smoothstep(e0, e1, x)`!** Always use `const sstep = (e0, e1, x) => { const t = Math.max(0, Math.min(1, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t); };`.
  3. **sRGB vs Linear Pigments:** Construct dark coat/environment colors via `new THREE.Color(0xHEX)` (raw sRGB floats in `.setRGB()` wash black markings to pale grey!).
  4. **Never pass negative numbers to `pow()` in GLSL/JS** (`NaN` blackens PMREM & whole frame — clamp `max(x, 0.0)`!).
  5. **Natural Foliage (Zero Cone Grass / Zero Lollipop Spheres!):** Build **curved 6-8 blade `InstancedMesh` grass tufts** (`lean * t²`, dark root → sunlit tip, GPU wind wave) and **forked `CatmullRomCurve3` tree branches + alpha-tested botanical leaf-spray cards** (`CanvasTexture` 40+ lobed leaves, `alphaTest: 0.42, DoubleSide`)!

```js
function hash2(x, y, s) { let n = Math.sin(x * 127.1 + y * 311.7 + s * 74.7) * 43758.5453; return n - Math.floor(n); }
function vnoise(x, y, period, s) {
  const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi;
  const u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
  const x0 = ((xi % period) + period) % period, x1 = (x0 + 1) % period;
  const y0 = ((yi % period) + period) % period, y1 = (y0 + 1) % period;
  const a = hash2(x0, y0, s), b = hash2(x1, y0, s), c = hash2(x0, y1, s), d = hash2(x1, y1, s);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}
function fbm(u, v, freq, oct, s) {
  let sum = 0, amp = 0.5, f = freq;
  for (let o = 0; o < oct; o++) { sum += amp * vnoise(u * f, v * f, f, s + o * 17); f *= 2; amp *= 0.5; }
  return sum;
}
function makePBRSet({ size = 256, seed = 1, repeat = [2, 2], style = "rock", baseRGB = [140, 136, 128], accentRGB = [75, 70, 64], roughRange = [0.45, 0.88], normalStrength = 2.6 }) {
  const h = new Float32Array(size * size);
  const alb = document.createElement("canvas"); alb.width = alb.height = size;
  const rgh = document.createElement("canvas"); rgh.width = rgh.height = size;
  const nrm = document.createElement("canvas"); nrm.width = nrm.height = size;
  const actx = alb.getContext("2d"), rctx = rgh.getContext("2d"), nctx = nrm.getContext("2d");
  const aImg = actx.createImageData(size, size), rImg = rctx.createImageData(size, size), nImg = nctx.createImageData(size, size);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const u = x / size, v = y / size, idx = y * size + x;
      let val = fbm(u, v, 8, 4, seed);
      if (style === "wood") {
        const plank = Math.floor(v * 6), seam = (v * 6) % 1 < 0.04 ? 0.15 : 1.0;
        const grain = 0.5 + 0.5 * Math.sin((u * 4 + fbm(u, v, 6, 3, seed + plank) * 1.4) * Math.PI * 6);
        val = (0.35 + 0.5 * grain + 0.15 * val) * seam;
      } else if (style === "stone" || style === "cobble") {
        const rows = style === "cobble" ? 8 : 6, cols = style === "cobble" ? 8 : 4;
        const row = Math.floor(v * rows), offset = (row % 2) * 0.5;
        const fu = (u * cols + offset) % 1, fv = (v * rows) % 1;
        const mortar = (fu < 0.06 || fv < 0.08) ? 0.12 : 1.0;
        val = (0.45 + 0.35 * val + 0.2 * hash2(Math.floor(u * cols + offset), row, seed + 3)) * mortar;
      } else if (style === "brushed") {
        val = 0.55 + 0.35 * fbm(u * 0.25, v * 4.0, 16, 3, seed) + 0.1 * val;
      } else if (style === "brass") {
        val = 0.5 + 0.35 * val + 0.15 * Math.sin(fbm(u, v, 6, 4, seed + 9) * 12);
      } else if (style === "cloth") {
        const weave = ((x >> 1) + (y >> 1)) % 2 === 0 ? 0.85 : 0.65;
        val = 0.35 * val + 0.65 * weave;
      } else if (style === "fur") {
        // Fine directional hair strokes + soft organic coat mottling (NEVER use wood grain for fur!)
        const hair = fbm(u * 1.4, v * 10.0, 12, 4, seed + 5);
        const tuft = fbm(u * 3.0, v * 3.0, 6, 3, seed + 13);
        val = 0.25 + 0.50 * hair + 0.25 * tuft;
      } else if (style === "scales") {
        // Overlapping offset diamond/hexagonal reptilian scales with raised centers & bevel seams
        const sx = 12, sy = 10, row = Math.floor(v * sy), off = (row % 2) * 0.5;
        const fu = ((u * sx + off) % 1) - 0.5, fv = ((v * sy) % 1) - 0.5;
        const d = Math.hypot(fu * 1.25, fv * 1.15);
        const rim = Math.max(0, 1.0 - Math.pow(d * 1.75, 2.2));
        val = 0.14 + 0.72 * rim + 0.14 * val;
      } else if (style === "water") {
        // Pure multi-octave organic FBM ripples (no regular sine banding!)
        val = 0.55 * fbm(u, v, 10, 4, seed) + 0.45 * fbm(u * 0.7 + 0.3, v * 0.7 + 0.2, 16, 3, seed + 31);
      }
      h[idx] = val;
      const p = idx * 4;
      for (let c = 0; c < 3; c++) aImg.data[p + c] = Math.max(0, Math.min(255, Math.round(accentRGB[c] + (baseRGB[c] - accentRGB[c]) * val)));
      aImg.data[p + 3] = 255;
      const rv = Math.round((roughRange[0] + (roughRange[1] - roughRange[0]) * (1 - val * 0.6)) * 255);
      rImg.data[p] = rImg.data[p + 1] = rImg.data[p + 2] = rv; rImg.data[p + 3] = 255;
    }
  }
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const xm = (x - 1 + size) % size, xp = (x + 1) % size, ym = (y - 1 + size) % size, yp = (y + 1) % size;
      const dx = (h[y * size + xp] - h[y * size + xm]) * normalStrength;
      const dy = (h[yp * size + x] - h[ym * size + x]) * normalStrength;
      const len = Math.hypot(-dx, -dy, 1), p = (y * size + x) * 4;
      nImg.data[p] = Math.round((-dx / len * 0.5 + 0.5) * 255);
      nImg.data[p + 1] = Math.round((-dy / len * 0.5 + 0.5) * 255);
      nImg.data[p + 2] = Math.round((1 / len * 0.5 + 0.5) * 255);
      nImg.data[p + 3] = 255;
    }
  }
  actx.putImageData(aImg, 0, 0); rctx.putImageData(rImg, 0, 0); nctx.putImageData(nImg, 0, 0);
  const setup = (c, srgb) => {
    const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(repeat[0], repeat[1]); t.anisotropy = 8;
    t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; return t;
  };
  return { map: setup(alb, true), roughnessMap: setup(rgh, false), normalMap: setup(nrm, false) };
}
```

---

## 3. Law 2 — Fluids, Gerstner Waves, Real Optical Refraction, Light Diffusion & Non-Sinking Buoyancy

1. **Diffused Atmospheric Lighting & Soft Shadows (ZERO Harsh Plastic / Dead Black Shadows!):**
   - Place the warm key `DirectionalLight(0xfff1dc, 2.8)` on the **front-3/4 hemisphere as the hero camera** (e.g. `(22, 26, 24)`) with **`renderer.shadowMap.type = THREE.PCFSoftShadowMap`**, `shadow.mapSize.set(2048, 2048)`, `shadow.radius = 4`, `shadow.normalBias = 0.03`, and tight shadow camera frustum (`left/right/top/bottom = ±26`).
   - Pair with **Sky-Water Bounce `HemisphereLight(0xbbe4ff, 0x3f7b8c, 1.35)`** + **cool turquoise water bounce fill `DirectionalLight(0x7be0ef, 0.75)` from low opposite side `(-18, 6, -14)`** + `PMREMGenerator.fromScene(new RoomEnvironment(), 0.04).texture` (`environmentIntensity = 0.75`) + `renderer.toneMapping = THREE.ACESFilmicToneMapping`, `toneMappingExposure = 1.1`.
   - **Soft Volumetric Light Diffusion Shader (NEVER harsh opaque cones or `THREE.AddridingBlending` typo!):**
     Always spell **`THREE.AdditiveBlending`** and fade beam/halo edges with a Fresnel + axial falloff `ShaderMaterial`:
     ```js
     function makeDiffusedBeamMat(colorHex = 0xffe8a3, opacity = 0.28) {
       return new THREE.ShaderMaterial({
         transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
         uniforms: { uColor: { value: new THREE.Color(colorHex) }, uOpacity: { value: opacity } },
         vertexShader: `varying vec2 vUv; varying vec3 vN; varying vec3 vV;
           void main() { vUv = uv; vec4 mv = modelViewMatrix * vec4(position, 1.0);
             vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }`,
         fragmentShader: `uniform vec3 uColor; uniform float uOpacity; varying vec2 vUv; varying vec3 vN; varying vec3 vV;
           void main() { float edge = pow(abs(dot(normalize(vN), normalize(vV))), 1.7);
             float axial = smoothstep(0.0, 0.14, vUv.y) * pow(1.0 - vUv.y, 1.5);
             gl_FragColor = vec4(uColor, uOpacity * edge * axial); }`
       });
     }
     ```
   - Keep matte surfaces (stone, wood, sand, cloth) genuinely diffuse (`roughness: 0.72–0.94`, `metalness: 0.0`); reserve low roughness (`0.05–0.32`) for water, glass, wet tide-lines, and polished brass.
2. **Crystal-Clear Shallow Water (`MeshPhysicalMaterial` — NEVER Opaque Dark Teal!):**
   - `new THREE.MeshPhysicalMaterial({ color: 0x5cd4e6, roughness: 0.07, metalness: 0.0, transmission: 0.90, ior: 1.333, thickness: 1.1, attenuationColor: new THREE.Color(0x2299b0), attenuationDistance: 9.5, normalMap: waterPBR.normalMap, normalScale: new THREE.Vector2(0.55, 0.55), clearcoat: 0.65, clearcoatRoughness: 0.08 })`.
   - Optical glass lenses/globes: `transmission: 0.94, ior: 1.52, thickness: 0.35, roughness: 0.04, clearcoat: 1.0`.
3. **Seamless Ocean Horizon + Natural Wet Shoreline:**
   - Extend ocean to radius `>= 240` units + match `scene.fog = new THREE.FogExp2(horizonHex, 0.0075)` seamlessly to a continuous smoothstep sky-dome gradient.
   - Darken rock/piling bases near the waterline (`y = -0.3 .. +0.55`) to look genuinely wet, and add **wave-hugging shoreline & hull foam** (`y = waveHeight(x, z, t) + 0.04`) — NEVER rigid floating torus rings!
4. **4-Point Non-Sinking Buoyancy + World-Anchored Object Interactions (ZERO Sinking Boats or Detached Ropes!):**
   - **CRITICAL:** NEVER set `boat.position.y = waveHeight(x, z, t) * 0.85` (that undershoots crests and swamps the hull!). Build the boat hull with **generous freeboard** (keel at `y = -0.35`, **watertight inner floorboards at `y = +0.04`**, **gunwale rim at `y = +0.62`!**) and couple it via **4-point hull buoyancy**:
     ```js
     function updateBuoyantBoat(boat, basePos, baseYaw, t, halfLen = 2.2, halfBeam = 0.85, gunwaleLocalY = 0.62) {
       const yaw = baseYaw + 0.045 * Math.sin(t * 0.55);
       const cy = Math.cos(yaw), sy = Math.sin(yaw);
       const sample = (lx, lz) => waveHeight(basePos.x + lx * cy + lz * sy, basePos.z - lx * sy + lz * cy, t);
       const hC = sample(0, 0), hBow = sample(halfLen, 0), hStern = sample(-halfLen, 0);
       const hPort = sample(0, -halfBeam), hStbd = sample(0, halfBeam);
       const avgH = (hC * 2 + hBow + hStern + hPort + hStbd) / 6;
       const maxH = Math.max(hC, hBow, hStern, hPort, hStbd);
       // Ride ON TOP of waves with guaranteed positive freeboard (never swamps/sinks!)
       boat.position.set(basePos.x, Math.max(avgH + 0.14, maxH - gunwaleLocalY * 0.35), basePos.z);
       const pitch = THREE.MathUtils.clamp(Math.atan2(hBow - hStern, halfLen * 2) * 0.72, -0.22, 0.22);
       const roll  = THREE.MathUtils.clamp(Math.atan2(hPort - hStbd, halfBeam * 2) * 0.72, -0.24, 0.24);
       boat.rotation.set(roll, yaw, pitch);
       return { maxWaveAtBoat: maxH, gunwaleMinY: boat.position.y + gunwaleLocalY * boat.scale.y - Math.abs(pitch) * halfLen - Math.abs(roll) * halfBeam };
     }
     ```
   - **Hull-Interior Water Clearance:** Inside `updateOcean(t)`, gently depress ocean vertices that lie strictly inside the boat's elliptical footprint (`r < 1`) by `-0.35 * (1 - r*r)` so waves NEVER poke up through the wooden floorboards!
   - **World-Anchored Catenary Mooring Rope:** Attach a real `bowCleat` `Object3D` to `boat` and a real `dockBollard` `Object3D` to `dock` (within `4–8 m` of the bow!). Every frame call `boat.updateMatrixWorld(true); dock.updateMatrixWorld(true); bowCleat.getWorldPosition(pA); dockBollard.getWorldPosition(pB);` and update a curved catenary rope mesh between `pA` and `pB` (sag tightening as distance grows) + animate a wave-hugging foam wake collar around the boat!
   - **Expose Interaction Telemetry:** In fluid scenes, add `getInteractionMetrics()` to `window.__SCENE_AUDIT` returning `{ boatGunwaleMinY, maxWaveAtBoat, freeboardClearance, ropeEndpointGap }` so `threejs_gate.py` deterministically verifies zero sinking and zero detached ropes!

---

## 4. Law 3 — Verified Skeletal Rigging (`THREE.Bone`, `SkinnedMesh` & 2-Bone IK Planted Walk)

**CRITICAL BONE-PIVOT RULE (Zero Off-By-One Bugs!):**
One name per joint — a bone's local `(0,0,0)` IS the proximal joint it rotates! `thigh` = hip joint, `shin` = knee, `foot` = ankle, `upperArm` = shoulder, `forearm` = elbow, `hand` = wrist. **NEVER add separate `hip` or `shoulder` offset bones!**

### 4a. Verified Rig, Skinning & Planted 2-Bone IK Walk Helper (BIPEDS ONLY — NEVER Use Biped `walk()` for Dogs/Monkeys!)
**ARCHETYPE RULE:** Use `walk()` below ONLY for upright bipeds (knights, robots, humans). For **quadrupeds (dogs/wolves/horses) and running monkeys**, ALWAYS author a **horizontal-spine 4-legged rest pose** (`pelvis` at `(0, 0.55, -0.35)`, `chest` at `(0, 0.58, +0.25)`, forelimbs hanging from `chest` down to `groundY=0`, hindlimbs hanging from `pelvis` down to `groundY=0`) and drive a **4-leg rotary gallop / primate bound** (`FL=0.0, FR=0.16, HR=0.52, HL=0.68`, active lumbar spine arch/extend `spine.rotation.x = ±0.24`, head counter-pitch stabilized forward, curling multi-bone tail counterbalance) — NEVER stand a monkey or dog upright on 2 legs!
```js
// REST TABLE = WORLD joint positions (metres). Faces +Z, L = +X. Edit ONLY J to tune proportions.
const J = { pelvis:[null,0,1.0,0], spine:['pelvis',0,1.14,0], chest:['spine',0,1.36,0], neck:['chest',0,1.64,0], head:['neck',0,1.72,0] };
for (const [s, k] of [['L', 1], ['R', -1]]) Object.assign(J, {
  ['upperArm'+s]:['chest',k*.31,1.54,0], ['forearm'+s]:['upperArm'+s,k*.36,1.25,0], ['hand'+s]:['forearm'+s,k*.38,.98,0],
  ['thigh'+s]:['pelvis',k*.13,.94,0], ['shin'+s]:['thigh'+s,k*.13,.51,0], ['foot'+s]:['shin'+s,k*.13,.09,0] });
const rig = new THREE.Group(), bone = {}, rest = n => new THREE.Vector3(...J[n].slice(1));
for (const n in J) { const b = bone[n] = new THREE.Bone(), p = J[n][0]; b.name = n;
  b.position.copy(rest(n)); if (p) b.position.sub(rest(p)); (p ? bone[p] : rig).add(b); }
scene.add(rig); rig.updateMatrixWorld(true);              // MUST run before new Skeleton()!
const bones = Object.values(bone), skeleton = new THREE.Skeleton(bones);
function skin(geo, chain, mat, blend = .07) {             // geo in WORLD rest pose; chain = 2-4 bone names, root first
  const P = geo.attributes.position, idx = new Uint16Array(P.count*4), wgt = new Float32Array(P.count*4), v = new THREE.Vector3();
  for (let i = 0; i < P.count; i++) { let left = 1;
    for (let c = chain.length-1; c >= 0; c--) { let k = 1;
      if (c) { const a = rest(chain[c]), d = a.clone().sub(rest(chain[c-1])).normalize();
        k = THREE.MathUtils.smoothstep(v.fromBufferAttribute(P, i).sub(a).dot(d), -blend, blend); }
      idx[i*4+c] = bones.indexOf(bone[chain[c]]); wgt[i*4+c] = left*k; left *= 1-k; } }
  geo.setAttribute('skinIndex', new THREE.BufferAttribute(idx, 4)); geo.setAttribute('skinWeight', new THREE.BufferAttribute(wgt, 4));
  const m = new THREE.SkinnedMesh(geo, mat); m.castShadow = m.receiveShadow = true; m.frustumCulled = false;
  rig.add(m); m.updateMatrixWorld(true); m.bind(skeleton); return m; }
// WALK: feet pinned to WORLD footprints via 2-bone IK — zero sliding, zero sinking, knees never invert!
const T = 1.15, DUTY = .62, STEP = .84, R = 1.7, X = new THREE.Vector3(1,0,0), Y = new THREE.Vector3(0,1,0), DOWN = new THREE.Vector3(0,-1,0);
const path = t => { const a = t/T*STEP/R; return { x: R*Math.sin(a), z: R*Math.cos(a), yaw: a + Math.PI/2 }; };
const print = (c, off, k) => { const p = path((c + DUTY/2 - off)*T); return { x: p.x + Math.cos(p.yaw)*k*.11, z: p.z - Math.sin(p.yaw)*k*.11, yaw: p.yaw }; };
function leg(s, k, off, t, groundY) {
  const c = t/T + off, n = Math.floor(c), u = Math.max(0, (c-n-DUTY)/(1-DUTY)), e = u*u*(3-2*u), A = print(n, off, k), B = print(n+1, off, k);
  const L1 = J['thigh'+s][2]-J['shin'+s][2], L2 = J['shin'+s][2]-J['foot'+s][2], th = bone['thigh'+s], sh = bone['shin'+s], ft = bone['foot'+s];
  const d = new THREE.Vector3(A.x+(B.x-A.x)*e, groundY + J['foot'+s][2] + .13*Math.sin(Math.PI*u), A.z+(B.z-A.z)*e);
  bone.pelvis.worldToLocal(d).sub(th.position); const D = Math.min(d.length(), L1+L2-1e-4), ac = x => Math.acos(THREE.MathUtils.clamp(x, -1, 1));
  th.quaternion.setFromUnitVectors(DOWN, d.normalize()).multiply(new THREE.Quaternion().setFromAxisAngle(X, -ac((L1*L1+D*D-L2*L2)/(2*L1*D))));
  sh.quaternion.setFromAxisAngle(X, Math.PI - ac((L1*L1+L2*L2-D*D)/(2*L1*L2)));
  ft.quaternion.copy(sh.getWorldQuaternion(new THREE.Quaternion()).invert()).multiply(new THREE.Quaternion().setFromAxisAngle(Y, A.yaw+(B.yaw-A.yaw)*e))
    .multiply(new THREE.Quaternion().setFromAxisAngle(X, .22*Math.sin(2*Math.PI*u))); }
function walk(t, groundY = 0) {
  const w = 2*Math.PI*t/T, c = Math.cos(w), p = path(t); rig.position.set(p.x, groundY, p.z); rig.rotation.y = p.yaw;
  bone.pelvis.position.y = J.pelvis[2] - .045 - .018*Math.cos(2*w - .6); bone.pelvis.rotation.set(.03, -.09*c, .03*Math.sin(w));
  bone.chest.rotation.set(.05, .2*c, 0); bone.head.rotation.set(0, -.11*c, 0);
  bone.upperArmL.rotation.x = .45*c; bone.upperArmR.rotation.x = -.45*c; bone.forearmL.rotation.x = -.45+.2*c; bone.forearmR.rotation.x = -.45-.2*c;
  rig.updateMatrixWorld(true); leg('L', 1, 0, t, groundY); leg('R', -1, .5, t, groundY); rig.updateMatrixWorld(true); }
```
- **Limb attachment & boots:** Rigid limb parts are children of their bone running `y = 0` down to `-length`. The boot is a child of `foot`, spanning `y = -0.09 .. 0.0` (sole at `y = -0.09`, sitting right on `groundY`!). Put a spherical/cylindrical joint housing at `(0,0,0)` of every limb bone (`r >= 0.9x` adjoining shell opening). Plinth radius `>= R + 0.5`, top at `groundY`, keeping loose stones outside the walking ring.
- **Gravity-aligned hanging props (lantern/cape):** Each frame set `lanternPivot.quaternion.copy(bone.handL.getWorldQuaternion(new THREE.Quaternion()).invert())` so it hangs upright under gravity with subtle sway!
- **GLTF export:** Always use `THREE.QuaternionKeyframeTrack` on `.quaternion` (never `.rotation`).

### 4b. Fused Organic SDF Muscle Sculpting (`buildOrganicSdfSkin`), Wing Membranes & Volumetric Clouds

**WHY CREATURES LOOK LIKE DISCONNECTED TOYS (THE #1 FIX):** Building limbs, torso, and head as separate disconnected primitives NEVER fuses smoothly — extra triangles alone don't fix that! Use **ONE smooth-union SDF distance field (`buildOrganicSdfSkin`)** meshed via Surface Nets with **guaranteed outward triangle winding (verified against analytical SDF gradients — ZERO inside-out inverted meshes!)**, free baked Ambient Occlusion, automatic smooth 4-bone skin weights, and automatic X-mirroring!

```js
// A. FUSED SDF SURFACE-NET ORGANIC SCULPTOR (needs §4a rest, bones, bone, skeleton, rig; mat needs vertexColors: true!)
// Mirror X automatically: define right/center primitives at x >= 0; '@' in boneName maps to 'L' (x>=0) / 'R' (x<0).
// Primitive format:
//   Capsule muscle:   { bone: 'thigh@', p0: [x,y,z], p1: [x,y,z], r0, r1, bulge: 0.03, k: 0.14 }
//   Ellipsoid mass:   { bone: 'chest',  center: [x,y,z], radii: [rx,ry,rz], k: 0.18 }
//   Subtractive carve:{ bone: 'head',   center: [x,y,z], radii: [rx,ry,rz], k: 0.03, carve: true } (list last, e.g. eye sockets)
function smoothMin(a, b, k) {
  const h = Math.max(k - Math.abs(a - b), 0) / k;
  return Math.min(a, b) - 0.25 * k * h * h;
}
function evalPrimSdf(pr, x, y, z) {
  if (pr.p0 && pr.p1) {
    const dx = pr.p1[0] - pr.p0[0], dy = pr.p1[1] - pr.p0[1], dz = pr.p1[2] - pr.p0[2];
    const vx = x - pr.p0[0], vy = y - pr.p0[1], vz = z - pr.p0[2];
    const lenSq = dx * dx + dy * dy + dz * dz || 1e-6;
    const t = Math.max(0, Math.min(1, (vx * dx + vy * dy + vz * dz) / lenSq));
    const dist = Math.hypot(vx - dx * t, vy - dy * t, vz - dz * t);
    const rad = pr.r0 + (pr.r1 - pr.r0) * t + (pr.bulge || 0) * Math.sin(Math.PI * Math.pow(t, 0.75));
    return dist - rad;
  }
  const rx = pr.radii[0], ry = pr.radii[1], rz = pr.radii[2];
  const lx = x - pr.center[0], ly = y - pr.center[1], lz = z - pr.center[2];
  const k0 = Math.hypot(lx / rx, ly / ry, lz / rz);
  const k1 = Math.hypot(lx / (rx * rx), ly / (ry * ry), lz / (rz * rz));
  return k1 > 1e-6 ? (k0 * (k0 - 1)) / k1 : -Math.min(rx, ry, rz);
}
function evalField(prims, x, y, z) {
  const ax = Math.abs(x);
  let d = 1e6;
  for (let i = 0; i < prims.length; i++) {
    const pr = prims[i], e = evalPrimSdf(pr, ax, y, z);
    d = pr.carve ? -smoothMin(-d, e, pr.k || 0.03) : smoothMin(d, e, pr.k || 0.12);
  }
  return d;
}
function buildOrganicSdfSkin(prims, boundsMin, boundsMax, cellSize, mat, colorFn, uvScale = 2.0) {
  const nx = Math.ceil((boundsMax[0] - boundsMin[0]) / cellSize) + 2;
  const ny = Math.ceil((boundsMax[1] - boundsMin[1]) / cellSize) + 2;
  const nz = Math.ceil((boundsMax[2] - boundsMin[2]) / cellSize) + 2;
  const strideZ = nx * ny, vals = new Float32Array(nx * ny * nz);
  const idx3 = (i, j, k) => k * strideZ + j * nx + i;
  for (let k = 0; k < nz; k++) {
    const wz = boundsMin[2] + k * cellSize;
    for (let j = 0; j < ny; j++) {
      const wy = boundsMin[1] + j * cellSize;
      for (let i = 0; i < nx; i++) vals[idx3(i, j, k)] = evalField(prims, boundsMin[0] + i * cellSize, wy, wz);
    }
  }
  const solidPrims = prims.filter(p => !p.carve);
  const cellVert = new Int32Array(nx * ny * nz).fill(-1);
  const verts = [], norms = [], cols = [], sIdx = [], sWgt = [];
  const eps = cellSize * 0.5;
  for (let k = 0; k < nz - 1; k++) for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
    let neg = 0, cx = 0, cy = 0, cz = 0, ec = 0;
    const cv = [];
    for (let dz = 0; dz < 2; dz++) for (let dy = 0; dy < 2; dy++) for (let dx = 0; dx < 2; dx++) {
      const val = vals[idx3(i + dx, j + dy, k + dz)];
      cv.push(val); if (val < 0) neg++;
    }
    if (neg === 0 || neg === 8) continue;
    // True Surface-Net edge-crossing centroid (silky-smooth organic surface — ZERO voxel stair-steps!)
    const edges = [[0,1],[2,3],[4,5],[6,7],[0,2],[1,3],[4,6],[5,7],[0,4],[1,5],[2,6],[3,7]];
    for (const [e0, e1] of edges) {
      if ((cv[e0] < 0) !== (cv[e1] < 0)) {
        const t = cv[e0] / (cv[e0] - cv[e1] || 1e-6);
        cx += (e0 & 1) + ((e1 & 1) - (e0 & 1)) * t;
        cy += ((e0 >> 1) & 1) + (((e1 >> 1) & 1) - ((e0 >> 1) & 1)) * t;
        cz += (e0 >> 2) + ((e1 >> 2) - (e0 >> 2)) * t;
        ec++;
      }
    }
    let px = boundsMin[0] + (i + (ec ? cx / ec : 0.5)) * cellSize;
    let py = boundsMin[1] + (j + (ec ? cy / ec : 0.5)) * cellSize;
    let pz = boundsMin[2] + (k + (ec ? cz / ec : 0.5)) * cellSize;
    let gx = 0, gy = 1, gz = 0;
    for (let it = 0; it < 3; it++) {
      gx = evalField(prims, px + eps, py, pz) - evalField(prims, px - eps, py, pz);
      gy = evalField(prims, px, py + eps, pz) - evalField(prims, px, py - eps, pz);
      gz = evalField(prims, px, py, pz + eps) - evalField(prims, px, py, pz - eps);
      const gl = Math.hypot(gx, gy, gz) || 1; gx /= gl; gy /= gl; gz /= gl;
      if (it < 2) { const f = Math.max(-cellSize * 0.5, Math.min(cellSize * 0.5, evalField(prims, px, py, pz))); px -= gx * f; py -= gy * f; pz -= gz * f; }
    }
    // Baked SDF ambient occlusion
    let ao = 1.0;
    for (const [step, w] of [[cellSize * 2.5, 2.2], [cellSize * 6.0, 1.2]]) {
      ao -= w * Math.max(0, step - evalField(prims, px + gx * step, py + gy * step, pz + gz * step));
    }
    ao = Math.max(0.32, Math.min(1.0, ao));
    const rgb = colorFn(px, py, pz, gx, gy, gz);
    const sideTag = px < 0 ? 'R' : 'L', ax = Math.abs(px);
    const dists = solidPrims.map(p => [p, evalPrimSdf(p, ax, py, pz)]);
    let minD = Infinity; for (const [, d] of dists) if (d < minD) minD = d;
    const boneWeights = new Map();
    for (const [p, d] of dists) {
      const bName = p.bone.replace('@', sideTag), bi = bones.indexOf(bone[bName]);
      if (bi >= 0) boneWeights.set(bi, (boneWeights.get(bi) || 0) + Math.exp((minD - d) / (cellSize * 3.2)));
    }
    const top4 = [...boneWeights.entries()].sort((a, b) => b[1] - a[1]).slice(0, 4);
    const wSum = top4.reduce((s, e) => s + e[1], 0) || 1;
    cellVert[idx3(i, j, k)] = verts.length / 3;
    verts.push(px, py, pz); norms.push(gx, gy, gz); cols.push(rgb[0] * ao, rgb[1] * ao, rgb[2] * ao);
    for (let c = 0; c < 4; c++) { sIdx.push(top4[c]?.[0] || 0); sWgt.push((top4[c]?.[1] || 0) / wSum); }
  }
  const posOut = [], nrmOut = [], uvOut = [], colOut = [], siOut = [], swOut = [];
  function emitQuad(a, b, c, d) {
    if (a < 0 || b < 0 || c < 0 || d < 0) return;
    // Per-triangle outward winding verified against average SDF gradient normal (ZERO backface slits, ZERO inside-out triangles!)
    for (const tri of [[a, b, c], [a, c, d]]) {
      const [i0, i1, i2] = tri;
      const ax = verts[i1*3]-verts[i0*3], ay = verts[i1*3+1]-verts[i0*3+1], az = verts[i1*3+2]-verts[i0*3+2];
      const bx = verts[i2*3]-verts[i0*3], by = verts[i2*3+1]-verts[i0*3+1], bz = verts[i2*3+2]-verts[i0*3+2];
      const nx = ay*bz - az*by, ny = az*bx - ax*bz, nz = ax*by - ay*bx;
      const avgNx = norms[i0*3]+norms[i1*3]+norms[i2*3], avgNy = norms[i0*3+1]+norms[i1*3+1]+norms[i2*3+1], avgNz = norms[i0*3+2]+norms[i1*3+2]+norms[i2*3+2];
      const ordered = (nx*avgNx + ny*avgNy + nz*avgNz < 0) ? [i0, i2, i1] : [i0, i1, i2];
      const mx = Math.abs(avgNx), my = Math.abs(avgNy), mz = Math.abs(avgNz);
      const dom = mx > my && mx > mz ? 0 : (my > mz ? 1 : 2);
      for (const vi of ordered) {
        const vx = verts[vi*3], vy = verts[vi*3+1], vz = verts[vi*3+2];
        posOut.push(vx, vy, vz); nrmOut.push(norms[vi*3], norms[vi*3+1], norms[vi*3+2]);
        colOut.push(cols[vi*3], cols[vi*3+1], cols[vi*3+2]);
        uvOut.push((dom === 2 ? vx : vz) * uvScale, (dom === 1 ? vx : vy) * uvScale);
        for (let t = 0; t < 4; t++) { siOut.push(sIdx[vi*4+t]); swOut.push(sWgt[vi*4+t]); }
      }
    }
  }
  for (let k = 1; k < nz - 1; k++) for (let j = 1; j < ny - 1; j++) for (let i = 1; i < nx - 1; i++) {
    const s0 = vals[idx3(i, j, k)] < 0;
    if (s0 !== (vals[idx3(i + 1, j, k)] < 0)) emitQuad(cellVert[idx3(i, j-1, k-1)], cellVert[idx3(i, j, k-1)], cellVert[idx3(i, j, k)], cellVert[idx3(i, j-1, k)]);
    if (s0 !== (vals[idx3(i, j + 1, k)] < 0)) emitQuad(cellVert[idx3(i-1, j, k-1)], cellVert[idx3(i-1, j, k)], cellVert[idx3(i, j, k)], cellVert[idx3(i, j, k-1)]);
    if (s0 !== (vals[idx3(i, j, k + 1)] < 0)) emitQuad(cellVert[idx3(i-1, j-1, k)], cellVert[idx3(i, j-1, k)], cellVert[idx3(i, j, k)], cellVert[idx3(i-1, j, k)]);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(posOut, 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute(nrmOut, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvOut, 2));
  geo.setAttribute('color', new THREE.Float32BufferAttribute(colOut, 3));
  geo.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(siOut, 4));
  geo.setAttribute('skinWeight', new THREE.Float32BufferAttribute(swOut, 4));
  const mesh = new THREE.SkinnedMesh(geo, mat); mesh.castShadow = mesh.receiveShadow = true; mesh.frustumCulled = false;
  rig.add(mesh); mesh.updateMatrixWorld(true); mesh.bind(skeleton); return mesh;
}
// Seat eyes, nose, nostrils, mouth & ears PROUDLY on the exact SDF surface (NEVER buried inside a blank head!)
function seatOnSdf(prims, headCenter, dir, radius = 0.018, sink = 0.3) {
  const len = Math.hypot(...dir) || 1, dx = dir[0]/len, dy = dir[1]/len, dz = dir[2]/len;
  let t = 0.55; for (let i = 0; i < 16; i++) t -= evalField(prims, headCenter[0]+dx*t, headCenter[1]+dy*t, headCenter[2]+dz*t);
  t += radius * (1 - sink);
  return [headCenter[0]+dx*t, headCenter[1]+dy*t, headCenter[2]+dz*t];
}
```
- **INTEGRATED SCULPTED CREATURE FACE RECIPE (ZERO Stick-On Unibrows, Bug Eyes, or Donut Ears!):**
  1. **Sculpt the brow ridge, zygomatic cheekbones, nose bridge, and tapered muzzle DIRECTLY inside the SDF `prims` list** (smooth-unioned with `k: 0.03–0.05` into the skull!) — NEVER glue a separate brown cylinder bar across the forehead or paste a separate oval snout ball on top!
  2. **Carve recessed eye sockets (`carve: true`)** into the SDF skull right under the sculpted brow ridge, then seat glossy dark eyes (`clearcoat: 1`) **deeply inside the sockets (`sink = 0.65`)** with subtle thin skin-colored curved eyelid rims + crisp white catchlight dots!
  3. **Sculpt natural nose/nostrils, curved mouth recess, and anatomical cupped ears** (organic flattened curved teardrop/leaf ear shell merged cleanly at the back-sides of the skull — NEVER round donut toruses!).
  4. **Feathered fur transitions + 512px `"fur"` PBR:** Blend coat-to-face-mask colors with noisy FBM feathering (`sstep` + `fbm`) inside `colorFn` so fur edges look soft and furry (not hard paint stripes!) + add subtle **backlit Fresnel fur sheen** (`sheen: 0.65, sheenRoughness: 0.72`)!
- **Wing Membranes (Zero Detached Poles!):** Build each webbed wing panel directly from the exact finger spline points `curveA(v)` and `curveB(v)` with a scalloped trailing edge `lerp(tipA, tipB, u) + inwardArch * sin(PI * u)` and assign bone weights interpolated across `[wingShoulder, wingElbow, wingWrist, wingTip]`, using `MeshPhysicalMaterial({ side: THREE.DoubleSide, sheen: 0.6, sheenColor: 0xff6622, map, normalMap, roughnessMap })` so sunlight and fire glow warmly through thin leathery wing skins!

And for slender continuous tubes (tails, horns, branches), always use **outward triangle winding `(a, a+1, b, b, a+1, b+1)`** in `skinTube()`:
```js
// chain = ['pelvis','spine1','chest','neck1','head'] (child chains MUST start with their parent socket bone e.g. ['pelvis','tail1',...], ['chest','upperArmL','forearmL','handL']!)
// Auto-capped rounded ends + Parallel Transport (ZERO hollow gaps, ZERO vertical-limb gimbal kinks!)
function skinTube(chain, profileFn, mat, { segs = 48, rad = 20, capStart = true, capEnd = true } = {}) {
  const pts = chain.map(n => rest(n)), curve = new THREE.CatmullRomCurve3(pts);
  const pos = [], uvs = [], idx = [], sIdx = [], sWgt = [], bIds = chain.map(n => bones.indexOf(bone[n]));
  const rings = [];
  if (capStart) rings.push({ s: 0, scale: 0.01 }, { s: 0.015, scale: 0.65 });
  for (let i = 0; i <= segs; i++) rings.push({ s: i / segs, scale: 1.0 });
  if (capEnd) rings.push({ s: 0.985, scale: 0.65 }, { s: 1, scale: 0.01 });
  let prevTan = curve.getTangent(0).normalize();
  let side = Math.abs(prevTan.y) < 0.9 ? new THREE.Vector3(0, 1, 0).cross(prevTan).normalize() : new THREE.Vector3(1, 0, 0).cross(prevTan).normalize();
  for (let ri = 0; ri < rings.length; ri++) {
    const { s, scale } = rings[ri], p = curve.getPoint(s), tan = curve.getTangent(s).normalize();
    const rot = new THREE.Quaternion().setFromUnitVectors(prevTan, tan);
    side.applyQuaternion(rot).normalize(); prevTan.copy(tan);
    const nrm = new THREE.Vector3().crossVectors(tan, side).normalize();
    const [rx0, ry0, yOff = 0] = profileFn(s), rx = rx0 * scale, ry = ry0 * scale;
    const f = s * (chain.length - 1), k0 = Math.min(chain.length - 2, Math.floor(f)), w1 = f - k0;
    for (let j = 0; j <= rad; j++) {
      const a = (j / rad) * Math.PI * 2, ca = Math.cos(a), sa = Math.sin(a);
      const v = p.clone().addScaledVector(side, ca * rx).addScaledVector(nrm, sa * ry + yOff * scale);
      pos.push(v.x, v.y, v.z); uvs.push(s * 4, j / rad);
      sIdx.push(bIds[k0], bIds[k0 + 1], 0, 0); sWgt.push(1 - w1, w1, 0, 0);
    }
  }
  for (let i = 0; i < rings.length - 1; i++) for (let j = 0; j < rad; j++) {
    const a = i * (rad + 1) + j, b = a + rad + 1; idx.push(a, a + 1, b, b, a + 1, b + 1);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geo.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(sIdx, 4));
  geo.setAttribute('skinWeight', new THREE.Float32BufferAttribute(sWgt, 4));
  geo.setIndex(idx); geo.computeVertexNormals();
  const m = new THREE.SkinnedMesh(geo, mat); m.castShadow = m.receiveShadow = true; m.frustumCulled = false;
  rig.add(m); m.updateMatrixWorld(true); m.bind(skeleton); return m;
}
```
- **Multi-Archetype Rigging Rules:**
  - **Quadruped (Dog):** Rotary gallop phase offsets (`FL=0.0, FR=0.18, HR=0.52, HL=0.68`), active lumbar spine arch/extend, deep brisket + abdominal tuck-up via `skinTube()`, backward-bending digitigrade hind hock joints, sliding shoulders, and paw-kick dust puffs on push-off.
  - **Primate (Monkey):** Broader ribcage + slender torso via `skinTube()`, long muscular arms & plantigrade grasping hands/feet, sculpted rounded head with brow ridge/muzzle/ears, and a **smooth continuous `skinTube()` curving prehensile tail** (NEVER segmented sticks!).
  - **Aerial Winged Creature (Dragon — set `isAerial: true` on `window.__SCENE_AUDIT`!):** Rule-of-thirds proportions (`Head+Neck : Torso : Tail ≈ 1 : 1.5 : 2`) lofted continuously with `skinTube()`, angular horned wedge skull + hinged jaw + dorsal ridge crests, **chiropteran bat wings (`wingspan 2.2–3× body length`)** with spar tubes inside `wingShoulder → wingElbow → wingWrist → 3–4 radiating fingers` and `SkinnedMesh` scalloped membranes stretched directly between fingers and flank, muscular tucked haunches (no dangling peg legs!), figure-8 wingbeat with counter-phase lift bob, and warm ember breath light diffusing onto wing undersides and clouds!

```js
// rows = [[radius, y], ...] bottom -> top, BONE-LOCAL. Double wall + rolled rim lips!
function shell(b, rows, mat, { pos = [0,0,0], rot = [0,0,0], scale = [1,1,1], wall = .012, lip = .009 } = {}) {
  const c = new THREE.SplineCurve(rows.map(r => new THREE.Vector2(...r))).getPoints(28), out = c.map(p => p.clone());
  out.push(...c.slice().reverse().map(p => new THREE.Vector2(Math.max(p.x - wall, .0005), p.y))); out.push(out[0].clone());
  const g = new THREE.Group(), add = (geo, y = 0) => { const m = new THREE.Mesh(geo, mat); m.position.y = y; m.castShadow = m.receiveShadow = true; g.add(m); return m; };
  add(new THREE.LatheGeometry(out, 48));
  for (const [r, y] of [rows[0], rows.at(-1)]) if (r > .03) add(new THREE.TorusGeometry(r - wall/2, lip, 10, 48), y).rotation.x = Math.PI/2;
  g.position.set(...pos); g.rotation.set(...rot); g.scale.set(...scale); bone[b].add(g); return g;
}
```
- **Heroic Proportions & Layering:** ~7.5 heads tall; shoulders with pauldrons >= 2× waist width; tapered Lathe cuirass + gorget + 3 overlapping waist/tasset rings + multi-tier pauldrons + tapered vambraces/thighs/greaves + sculpted helm with dark visor band, thin glowing slit, and bevelled crest (no box faces or ball eyes!). Use two distinct metals (bright brass, dark wrought iron) + textured cloth undersuit (`skin()`).

### 4c. Diffused Dramatic Studio Character Staging & Object Interaction (NEVER Harsh Plastic or Washed-Out Grey!)
```js
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.06;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
scene.background = new THREE.Color(0x0b0f17); scene.fog = new THREE.FogExp2(0x0b0f17, .052);
scene.environmentIntensity = .46; // soft studio IBL fill; keep cobbles dark (baseRGB <= 88, accentRGB <= 24)!
scene.add(new THREE.HemisphereLight(0x8bb4e8, 0x2a2018, 0.52)); // diffused sky-to-cobble bounce!
const spot = (c, i, pos, ang, sh) => { const l = new THREE.SpotLight(c, i, 0, ang, .78, 2); l.position.set(...pos); l.target.position.set(0, 1, 0);
  if (sh) { l.castShadow = true; l.shadow.mapSize.set(2048, 2048); l.shadow.bias = -.0003; l.shadow.normalBias = .025; l.shadow.radius = 4; } scene.add(l, l.target); return l; };
spot(0xffe2bd, 155, [3.2, 4.8, 3.6], .58, true); // soft diffused warm key (penumbra 0.78!)
spot(0x6fa4ff, 210, [-3.4, 3.4, -4.2], .64);     // broad cool rim (soft silhouette wrap)
spot(0xffb878, 85,  [3.6, 2.2, -3.6], .62);      // warm bounce kicker
```
- **Dynamic Prop & Ground Interaction:**
  - Attach a soft radial canvas halo `Sprite` (`THREE.AdditiveBlending`) + warm flickering `PointLight(0xffae52, 6.5, 5.5, 1.8)` inside the gravity-swinging lantern so warm light visibly **diffuses across the character's side armour and pools on the cobblestones** as they walk!
  - Add subtle **footstep contact interaction**: animate small soft dust puffs / warm brass pressure ripples right at the active planted footprint `(A.x, groundY + 0.02, A.z)` on heel strike!
  - Make **dorsal gears physically mesh**: space gear centers at exact pitch-circle sum `r1 + r2` and drive `gear2.rotation.z = -gear1.rotation.z * (teeth1 / teeth2)` locked to walk speed!
- **Portrait Camera:** `fov = 34–38°` following `rig.position` so character fills **60–85% of frame height** (`heroRadius: 1.15`, `get heroTarget() { return [rig.position.x, 0.98, rig.position.z]; }`).

---

## 5. Law 4 — Real-Time Browser Ray Tracing, Multi-Bounce GI & Deterministic Physics

### 5a. Real-Time WebGL2 Progressive Multi-Bounce Path Tracing (`--mode raytrace`)
When asked for ray tracing, path tracing, global illumination, caustics, or mirror/glass optics in Three.js:
- Use a zero-external-dependency **GLSL WebGL2 progressive path tracer** (`THREE.WebGLRenderTarget` ping-pong accumulation with `THREE.HalfFloatType`, `4–5` ray bounces, cosine-weighted diffuse GI hemisphere sampling, GGX glossy metallic reflection, Schlick Fresnel dielectric refraction + Beer-Lambert glass tint + RGB chromatic dispersion, and soft area-light sampling!).
- Reset the accumulation frame counter whenever `OrbitControls` moves.
- **Deterministic Noise-Free Audit:** Inside `window.__SCENE_AUDIT.setTime(t)` and `setCamera(pos, target)`, set `auditFrozen = true`, reset accumulation, and synchronously render **`48–64` progressive samples** in a tight GPU ping-pong loop before blitting through the ACES Filmic display pass! Verify with `--mode raytrace --review`.

### 5b. Multi-Body Physics & Object-to-Object Coupling
- Make all physics **100% deterministic at any timestamp `t`** inside `updateSceneAtTime(t)` (either closed-form elastic/pendulum/wave kinematics or a fixed-timestep deterministic pre-sim/accumulator from `t = 0`) so `setTime(t)` renders exact collision moments, spring compressions, swinging bells, expanding water/acoustic ripples, and buoyant floats cleanly!

---

## 6. Adaptive Multi-Pass Verification & Blind-Review Loop (Fast + High-ROI!)

Run after EVERY pass:
```bash
python "$HOME/.agents/skills/threejs-craft/scripts/threejs_gate.py" <scene_dir> --mode <fluid|rig|raytrace|general> --brief "<exact user prompt>" --review
```
1. **Pass 1 → Pass 2 (Always Run unless Pass 1 hits `ok: true` + `PASS`):** Checkpoint `cp index.html index_best.html` after Pass 1, then fix EVERY deterministic failure (`CONSOLE_ERRORS`, `NO_IBL_ENVIRONMENT`, `NO_SOFT_DIFFUSED_LIGHTING`, `INVALID_BLENDING_MODE`, `INSUFFICIENT_TEXTURING < 75%`, `MISSING_NORMAL_BUMP_MAPS`, `LOW_TRIANGLE_DENSITY`, `FROZEN_ANIMATION`, `NO_REFRACTIVE_WATER_OR_GLASS`, `BOAT_SINKING`, `DETACHED_ROPE`, `FOOT_SUNKEN_OR_FLOATING`, `FROZEN_PROXIMAL_LIMB_BONES`, `BROKEN_SKINNED_MESH_WEIGHTS`, `NO_RAYTRACE_SHADER`) AND every `critical`/`major` defect from `blind_review`.
2. **Adaptive Stop After Pass 2 (Save Latency!):** Stop immediately after Pass 2 if `ok: true`, zero `critical` defects remain, AND `geometry_silhouette_score >= 6` (Pass 3 cosmetic tweaks rarely gain >10% and can regress!).
3. **Conditional Pass 3 ("Drawing-Board Reset"):** Trigger Pass 3 ONLY if `ok: false`, a `critical` defect remains, OR `geometry_silhouette_score <= 5` (meaning it still looks like a primitive toy — go back to `anatomy_notes.md` and rebuild the silhouette using `buildOrganicSdfSkin()` SDF blending instead of tweaking parameters!). Always restore and keep the highest-scoring `_best` checkpoint!
