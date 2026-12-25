# 3d-craft-skills

Drop-in skills that get local LLMs to build proper 3D: detailed models, Three.js scenes and Blender renders. Scripts check the work, then a vision model that has never seen the code criticises the renders.

![Espresso machine before and after](assets/compare-espresso.jpg)
![Mars rover before and after](assets/compare-rover.jpg)
![Brass hurricane lantern before and after](assets/compare-lantern.jpg)
![Lighthouse cove before and after](assets/compare-water.jpg)
![Fantasy castle diorama before and after](assets/compare-castle.jpg)

<sub>Everything above was built by Muse Glimmer 1.5 (30B) on one local GPU. The espresso machine, rover, and lantern compare no-skill baselines against `sculta-craft` v7 grounded on real photos fetched by `fetch_reference.py`. The cove on the right is a fourth build with more detailed prompts. The castle used a 2-image concept turnaround sheet and compares our first diorama gate (v5) against the anti-gaming fractured-cliff rules in v7. The numbers come from the gates in this repo.</sub>

## Why

Small local models are bad at 3D out of the box: boxes stuck on boxes, wheels attached to nothing, sinking boats, bare plastic. Muse Glimmer 1.5 struggled even against Qwen 4.

That isn't only a training problem. The model can write the code. What it lacks is craft knowledge, a look at the real thing, and someone checking the result. All three can be added without touching the weights:

1. **Real photos first.** `fetch_reference.py` finds photos of the subject before any modelling starts. No API key.
2. **Working code to build on.** Helpers cover what small models get wrong: sealed organic bodies, PBR textures, planted feet, floating hulls.
3. **A gate after every pass.** It loads the scene in real Chrome, or the model in Sculta, and fails it on measurable faults.
4. **A blind critic.** A vision model in a fresh context sees only the renders and lists defects. It can be the same local model. It is harsh: it still finds faults in the builds above.

In our runs the second pass brought most of the gain, so later passes run only if something is still broken. The best pass is kept.

## Install

**macOS, Linux, WSL**

```bash
curl -fsSL https://raw.githubusercontent.com/giBiLatoR/3d-craft-skills/main/install.sh | bash
```

**Windows**

```powershell
irm https://raw.githubusercontent.com/giBiLatoR/3d-craft-skills/main/install.ps1 | iex
```

Run it again to update.

### Or let your agent do it

Paste this into a frontier agent such as Claude Code, Codex or Antigravity:

```text
Set up https://github.com/giBiLatoR/3d-craft-skills in every coding harness on this machine.

1. Read the README and the install script before you run anything.
2. Find the harnesses I use, and where each one loads skills and global instructions from.
   Check the docs for the installed versions instead of guessing.
3. Install the three skills for each harness. If one already exists, show me the difference
   and ask before replacing it. If a harness has no skills folder, point its rules file at
   the SKILL.md files.
4. Add the README's "3D work" block to each harness's global instructions. Change nothing
   else in those files.
5. Check the README's requirements. List what is missing and ask before installing it.
6. If I run a local vision model, save its address and name as CRAFT_VISION_ENDPOINT and
   CRAFT_VISION_MODEL so they survive a restart.
7. Test it: a new session in each harness lists the three skills, and threejs_gate.py passes
   on a small textured scene in a temp folder.
8. Tell me what you changed, what you tested, what still needs me, and how to undo it.
```

### What goes where

The one-line install covers every harness below. To install for just one, clone the repo and run `./install.sh --target claude` or `.\install.ps1 -Target claude`.

| Harness | Target | Folder |
|---|---|---|
| Codex, OpenCode, Pi, Antigravity | `agents` (or `codex`, `opencode`, `pi`) | `~/.agents/skills` |
| Claude Code | `claude` | `~/.claude/skills` |
| T3 Code, or all of the above | `all` (default) | both |

By hand: copy the folders in `skills/` to `~/.agents/skills`.

Skills load when a task matches. To make sure, add this to your `AGENTS.md`:

```md
## 3D work
Before writing 3D code, read the matching skill and run its gate after every pass:
- Models, props, CAD-style parts: `sculta-craft`
- Three.js scenes, games, water, rigs, ray tracing: `threejs-craft`
- Blender renders, fluids, armatures: `blender-craft`
```

### Requirements

| For | You need |
|---|---|
| Gates | Python 3.10+ and `pip install pillow` |
| `threejs-craft` | Node 22+ and Chrome, Chromium or Edge (`CHROME_BIN` if it isn't found) |
| `sculta-craft` | [Sculta](https://github.com/wrong-nebula/sculta) on PATH, or `SCULTA_BIN` |
| `blender-craft` | [Blender](https://www.blender.org/download/) 5.2 on PATH, or `BLENDER_BIN` |

### Point the critic at your model

`--review` works with any OpenAI-compatible vision server:

```bash
export CRAFT_VISION_ENDPOINT=http://127.0.0.1:8080/v1/chat/completions
export CRAFT_VISION_MODEL=local-vlm
```

Usual ports: llama.cpp and Basalt 8080, vLLM 8000, Ollama 11434, LM Studio 1234. In PowerShell use `$env:CRAFT_VISION_ENDPOINT = "..."`.

## What's inside

| `threejs-craft` | The skill supplies | The gate fails |
|---|---|---|
| **Sculpting** | Surface-Net SDF skin: one sealed mesh, outward winding checked per triangle, baked AO, automatic 4-bone weights | Low detail, broken weights |
| **Textures** | Procedural albedo, normal and roughness maps: stone, wood, brass, brushed metal, cloth, fur, scales, water | Under 75% of surfaces textured |
| **Global illumination and atmosphere** | Image-based light, sky, ground and water bounce, soft shadows, soft light beams, fog | No environment light, soft shadows or fill |
| **Ray tracing** | WebGL2 path tracer recipe: 4–5 bounces, soft area lights, glossy metal, glass with RGB dispersion | No tracing shader, frozen frames |
| **Water and physics** | Gerstner waves, refraction, 4-point buoyancy, mooring ropes, repeatable collisions and pendulums | Sinking hull, detached rope |
| **Rigging** | Planted two-bone IK walk for bipeds; gait recipes for dogs, monkeys and winged creatures | Buried feet, frozen limbs |

**`sculta-craft`** builds detailed multi-part models and architectural dioramas: turned profiles, swept rails, real `cut()` arcades and vents, fractured `loft()` rock strata, and heavy `inst()` instancing. Its gate (`--tier prop|diorama`, auto-detecting `ref_sheet.jpg`, `ref_hero.png`, and `ref_4view.png`) fails floating parts, leaky meshes, box-only models, low detail, and straight-line pebble/tree spam. `blender_turntable.py` turns any `.glb` into a scale-normalized Cycles AO studio still (`--still`) or 360° turntable MP4 (`--turntable`, `--backdrop light|dark`, `--plinth`).

![Fantasy castle diorama: concept reference vs Gemini Neon with sculta-craft v7](assets/castle-diorama-ceiling.jpg)

<sub>Same `sculta-craft` v7 + `blender_turntable.py` pipeline run with Gemini Neon against the same 2-image concept sheet (`52,048` unique tris, `1,302` instances, `0` raw boxes, `0` floating parts).</sub>

**`blender-craft`** covers Cycles lighting, node textures, ocean and Mantaflow fluids, and IK armatures. One command turns any `.glb` into a studio shot like the ones at the top. It has no gate yet.

**Still hard:** animal faces and fur. PRs that improve them are especially welcome.

## Live demos

- [Interactive inspection studio](https://gibilator.synology.me/Projects/glimmer-3d-showcase/index.html): side-by-side 3D GLBs, Cycles stills, 360° turntables, and live WebGL builds.
- [Lighthouse cove](https://gibilator.synology.me/Projects/glimmer-3d-showcase/demos/water-v4/index.html): the scene above. Drag to orbit.

## Credits and inspiration

- [`wrong-nebula/sculta`](https://github.com/wrong-nebula/sculta) — the pure-Rust headless 3D/CAD engine powering `sculta-craft`.
- [`obra/superpowers`](https://github.com/obra/superpowers) — whose `verification-before-completion` discipline inspired our multi-pass verification gates.
- [`@bebuu_ai`](https://x.com/bebuu_ai/status/2136449733040500809) — whose local Qwen4-35B + Sculta fantasy cliffside castle showcase inspired `--tier diorama`, 4-view reference grounding in `sculta_gate.py`, and plinth turntable rendering.

## Contributing

MIT licensed. Forks, issues and PRs are welcome.

Skills written with Gemini Neon, packaged with Claude Opus 5.6. Examples built by Muse Glimmer 1.5.

[![GitHub stars](https://img.shields.io/github/stars/giBiLatoR/3d-craft-skills?style=social&label=Stars)](https://github.com/giBiLatoR/3d-craft-skills) · [Star history](https://star-history.com/#giBiLatoR/3d-craft-skills&Date)
