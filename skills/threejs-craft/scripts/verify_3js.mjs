#!/usr/bin/env node
/**
 * Zero-dependency Node 22+ & Real Chrome CDP Three.js Verification Harness.
 * Serves a folder containing index.html, opens it in real GPU-accelerated Chrome,
 * audits geometry/tris/texturing/colorSpace/IBL/rigging/fluids/errors,
 * captures 4 multi-angle shots + 3 animation frames (t=0.0, 0.8, 1.6).
 */
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import os from "node:os";

const args = process.argv.slice(2);
const targetDir = path.resolve(args[0] || ".");
const outDir = path.resolve(args[1] || targetDir);
const mode = args[2] || "general"; // general | fluid | rig

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".glb": "model/gltf-binary",
  ".gltf": "model/gltf+json",
  ".svg": "image/svg+xml",
  ".wasm": "application/wasm",
};

function findChrome() {
  const candidates = [
    process.env.CHROME_BIN,
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
    path.join(process.env.LOCALAPPDATA || "", "Google\\Chrome\\Application\\chrome.exe"),
    "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
    "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/snap/bin/chromium",
    "/usr/bin/microsoft-edge",
  ];
  for (const p of candidates) {
    if (p && fs.existsSync(p)) return p;
  }
  throw new Error("No Chrome/Chromium/Edge found: set CHROME_BIN");
}

function startStaticServer(rootDir) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
      let filePath = path.join(rootDir, urlPath === "/" ? "index.html" : urlPath);
      if (!filePath.startsWith(rootDir)) {
        res.writeHead(403); res.end("Forbidden"); return;
      }
      if (fs.existsSync(filePath) && fs.statSync(filePath).isDirectory()) {
        filePath = path.join(filePath, "index.html");
      }
      if (!fs.existsSync(filePath)) {
        res.writeHead(404); res.end("Not found"); return;
      }
      const ext = path.extname(filePath).toLowerCase();
      res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream", "Cache-Control": "no-store" });
      fs.createReadStream(filePath).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      resolve({ server, port });
    });
    server.on("error", reject);
  });
}

class CDP {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.id = 0;
    this.pending = new Map();
    this.listeners = new Map();
    this.ready = new Promise((res, rej) => {
      this.ws.addEventListener("open", res);
      this.ws.addEventListener("error", rej);
    });
    this.ws.addEventListener("message", (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { res, rej } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) rej(new Error(msg.error.message || JSON.stringify(msg.error)));
        else res(msg.result);
      } else if (msg.method && this.listeners.has(msg.method)) {
        for (const fn of this.listeners.get(msg.method)) fn(msg.params);
      }
    });
  }
  on(method, fn) {
    if (!this.listeners.has(method)) this.listeners.set(method, []);
    this.listeners.get(method).push(fn);
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((res, rej) => {
      this.pending.set(id, { res, rej });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  close() { try { this.ws.close(); } catch {} }
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const IN_PAGE_AUDIT_JS = `(() => {
  const api = window.__SCENE_AUDIT;
  if (!api || !api.scene || !api.camera || !api.renderer) {
    return { ok: false, error: "Missing window.__SCENE_AUDIT ({scene, camera, renderer, setTime, setCamera})" };
  }
  const { scene, camera, renderer } = api;
  scene.updateMatrixWorld(true);

  let meshCount = 0, skinnedMeshCount = 0, instancedMeshCount = 0, boneCount = 0, lightCount = 0;
  let hemiLightCount = 0, shadowCastingLights = 0, invalidBlendingCount = 0;
  let totalTris = 0, totalVerts = 0;
  let opaqueMeshCount = 0, texturedOpaqueCount = 0, normalOrBumpCount = 0, roughMapCount = 0;
  let refractiveMeshCount = 0, shaderMeshCount = 0;
  let rawBoxSphereCount = 0, nanTransformCount = 0, badColorSpace = [], instancedCulled = [];
  let untexturedSamples = [], materialTypes = new Set(), geoTypes = new Set();

  let minX=Infinity, minY=Infinity, minZ=Infinity, maxX=-Infinity, maxY=-Infinity, maxZ=-Infinity;

  scene.traverse((obj) => {
    if (obj.isBone) boneCount++;
    if (obj.isLight) {
      lightCount++;
      if (obj.isHemisphereLight) hemiLightCount++;
      if (obj.castShadow) shadowCastingLights++;
    }
    if (!obj.isMesh || !obj.visible) return;
    meshCount++;
    if (obj.isSkinnedMesh) skinnedMeshCount++;
    if (obj.isInstancedMesh) {
      instancedMeshCount++;
      if (obj.frustumCulled !== false) instancedCulled.push(obj.name || "unnamed_instanced");
    }

    const e = obj.matrixWorld.elements;
    for (let i = 0; i < 16; i++) {
      if (!Number.isFinite(e[i])) { nanTransformCount++; break; }
    }

    const geo = obj.geometry;
    if (geo) {
      geoTypes.add(geo.type || "BufferGeometry");
      const pos = geo.attributes && geo.attributes.position;
      const mult = obj.isInstancedMesh ? (obj.count || 1) : 1;
      if (pos) {
        totalVerts += pos.count * mult;
        const tris = geo.index ? (geo.index.count / 3) : (pos.count / 3);
        totalTris += Math.round(tris * mult);
      }
      if ((geo.type === "BoxGeometry" || geo.type === "SphereGeometry") && !obj.userData?.customDisplaced) {
        if (pos && pos.count <= 24) rawBoxSphereCount++;
      }
      // Compute world bbox for hero meshes (ignore giant ground/ocean/sky slabs)
      if (!geo.boundingBox) geo.computeBoundingBox();
      if (geo.boundingBox) {
        const bb = geo.boundingBox.clone().applyMatrix4(obj.matrixWorld);
        const sx = bb.max.x - bb.min.x, sy = bb.max.y - bb.min.y, sz = bb.max.z - bb.min.z;
        const isFlatGround = sy < 1.2 && Math.max(sx, sz) > 14;
        if (!isFlatGround && Math.max(sx, sy, sz) < 45 && Number.isFinite(bb.min.x)) {
          minX = Math.min(minX, bb.min.x); minY = Math.min(minY, bb.min.y); minZ = Math.min(minZ, bb.min.z);
          maxX = Math.max(maxX, bb.max.x); maxY = Math.max(maxY, bb.max.y); maxZ = Math.max(maxZ, bb.max.z);
        }
      }
    }

    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    for (const m of mats) {
      if (!m) continue;
      if (m.blending === undefined || m.blending === null) invalidBlendingCount++;
      materialTypes.add(m.type || "Material");
      if (m.type === "ShaderMaterial" || m.type === "RawShaderMaterial") shaderMeshCount++;
      if ((m.transmission && m.transmission > 0.05) || (m.ior && m.ior > 1.05 && m.transparent)) refractiveMeshCount++;

      // Skip skyboxes / giant backdrops for texture-coverage stats
      const isGiant = geo?.boundingBox && (geo.boundingBox.max.x - geo.boundingBox.min.x) > 100;
      const isEmissiveOnly = m.emissiveIntensity > 1.5 && m.color && m.emissive;
      const isTransparent = m.transparent && m.opacity < 0.85;
      if (!isGiant && !isEmissiveOnly && !isTransparent) {
        opaqueMeshCount++;
        const hasTex = Boolean(m.map || m.normalMap || m.bumpMap || m.roughnessMap || m.metalnessMap || m.aoMap || m.type === "ShaderMaterial" || m.userData?.proceduralShader);
        if (hasTex) texturedOpaqueCount++;
        else if (untexturedSamples.length < 12) untexturedSamples.push(obj.name || m.name || geo?.type || "unnamed");
        if (m.normalMap || m.bumpMap) normalOrBumpCount++;
        if (m.roughnessMap) roughMapCount++;
      }

      if (m.map && m.map.colorSpace !== "srgb") badColorSpace.push((obj.name || "mesh") + ".map=" + m.map.colorSpace);
      for (const dk of ["normalMap", "roughnessMap", "metalnessMap", "bumpMap", "aoMap"]) {
        if (m[dk] && m[dk].colorSpace === "srgb") badColorSpace.push((obj.name || "mesh") + "." + dk + "=srgb");
      }
    }
  });

  const info = renderer.info ? {
    calls: renderer.info.render?.calls || 0,
    triangles: renderer.info.render?.triangles || 0,
    geometries: renderer.info.memory?.geometries || 0,
    textures: renderer.info.memory?.textures || 0,
  } : {};

  let bboxOut = Number.isFinite(minX) ? { min: [minX, minY, minZ], max: [maxX, maxY, maxZ] } : null;
  if (Array.isArray(api.heroTarget) && Number.isFinite(api.heroRadius) && api.heroRadius > 0) {
    const [hx, hy, hz] = api.heroTarget;
    const hr = api.heroRadius;
    bboxOut = { min: [hx - hr, hy - hr * 0.6, hz - hr], max: [hx + hr, hy + hr * 0.8, hz + hr] };
  }

  return {
    ok: true,
    hasEnvironmentIBL: Boolean(scene.environment),
    hasAtmosphereFog: Boolean(scene.fog),
    hasSoftShadows: Boolean(renderer.shadowMap?.enabled) && shadowCastingLights > 0,
    hasHemisphereOrFill: hemiLightCount > 0 || lightCount >= 3,
    invalidBlendingCount,
    toneMapping: renderer.toneMapping,
    meshCount,
    skinnedMeshCount,
    instancedMeshCount,
    boneCount,
    lightCount,
    totalTris,
    totalVerts,
    opaqueMeshCount,
    texturedOpaqueCount,
    textureCoverageRatio: opaqueMeshCount > 0 ? +(texturedOpaqueCount / opaqueMeshCount).toFixed(3) : 1.0,
    normalOrBumpCount,
    roughMapCount,
    refractiveMeshCount,
    shaderMeshCount,
    rawBoxSphereCount,
    nanTransformCount,
    badColorSpace: badColorSpace.slice(0, 8),
    instancedCulled: instancedCulled.slice(0, 8),
    untexturedSamples,
    materialTypes: [...materialTypes],
    geoTypes: [...geoTypes],
    rendererInfo: info,
    hasSetTime: typeof api.setTime === "function",
    hasSetCamera: typeof api.setCamera === "function",
    detailTarget: Array.isArray(api.detailTarget) ? api.detailTarget : null,
    detailRadius: Number.isFinite(api.detailRadius) && api.detailRadius > 0 ? api.detailRadius : null,
    bbox: bboxOut,
  };
})()`;

async function main() {
  fs.mkdirSync(outDir, { recursive: true });
  const { server, port } = await startStaticServer(targetDir);
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), "cdp-3js-"));
  const chromePath = findChrome();

  const chrome = spawn(
    chromePath,
    [
      "--headless=new",
      "--remote-debugging-port=0",
      `--user-data-dir=${userDataDir}`,
      "--window-size=1280,720",
      ...(process.platform === "win32" ? ["--use-angle=d3d11"] : []),
      "--ignore-gpu-blocklist",
      "--enable-webgl",
      "--enable-unsafe-swiftshader", // software WebGL when there is no GPU (VM, WSL, CI)
      "--no-first-run",
      "--no-default-browser-check",
      "about:blank",
    ],
    { stdio: ["ignore", "pipe", "pipe"] }
  );

  let wsBase = null;
  let stderrBuf = "";
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("Chrome CDP startup timeout: " + stderrBuf.slice(-400))), 20000);
    chrome.stderr.on("data", (chunk) => {
      stderrBuf += chunk.toString("utf8");
      const m = stderrBuf.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (m) {
        wsBase = m[1];
        clearTimeout(timer);
        resolve();
      }
    });
    chrome.on("exit", (code) => {
      clearTimeout(timer);
      reject(new Error(`Chrome exited early (${code}): ${stderrBuf.slice(-400)}`));
    });
  });

  const cdpPort = new URL(wsBase).port;
  const targets = await (await fetch(`http://127.0.0.1:${cdpPort}/json/list`)).json();
  const pageTarget = targets.find((t) => t.type === "page") || targets[0];
  const cdp = new CDP(pageTarget.webSocketDebuggerUrl);
  await cdp.ready;

  const consoleErrors = [];
  const pageErrors = [];
  await cdp.send("Page.enable");
  await cdp.send("Runtime.enable");
  await cdp.send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 720, deviceScaleFactor: 1, mobile: false });

  cdp.on("Runtime.consoleAPICalled", (p) => {
    if (p.type === "error") {
      consoleErrors.push((p.args || []).map((a) => a.value ?? a.description ?? "").join(" "));
    }
  });
  cdp.on("Runtime.exceptionThrown", (p) => {
    pageErrors.push(p.exceptionDetails?.exception?.description || p.exceptionDetails?.text || "Runtime exception");
  });

  const url = `http://127.0.0.1:${port}/index.html`;
  await cdp.send("Page.navigate", { url });
  await sleep(3200);

  // Wait for window.__SCENE_AUDIT up to 6s
  let audit = null;
  for (let i = 0; i < 12; i++) {
    const r = await cdp.send("Runtime.evaluate", { expression: IN_PAGE_AUDIT_JS, returnByValue: true });
    audit = r.result?.value;
    if (audit && audit.ok) break;
    await sleep(500);
  }

  async function capturePng(filePath) {
    const shot = await cdp.send("Page.captureScreenshot", { format: "png" });
    fs.writeFileSync(filePath, Buffer.from(shot.data, "base64"));
  }

  // Render a couple frames via setTime if available
  async function stepTime(t) {
    await cdp.send("Runtime.evaluate", {
      expression: `if (window.__SCENE_AUDIT?.setTime) { window.__SCENE_AUDIT.setTime(${t}); }`,
      awaitPromise: false,
    });
    await sleep(220);
  }

  // Capture 3 animation frames from default hero camera
  const animPaths = [];
  for (const [idx, t] of [[0, 0.0], [1, 0.85], [2, 1.7]]) {
    await stepTime(t);
    const p = path.join(outDir, `anim_${idx}.png`);
    await capturePng(p);
    animPaths.push(p);
  }

  // Capture 4 multi-angle views at t=0.6
  const quadPaths = [];
  if (audit && audit.ok && audit.bbox && audit.hasSetCamera) {
    const b = audit.bbox;
    const cx = 0.5 * (b.min[0] + b.max[0]);
    const cy = 0.5 * (b.min[1] + b.max[1]);
    const cz = 0.5 * (b.min[2] + b.max[2]);
    const dx = b.max[0] - b.min[0], dy = b.max[1] - b.min[1], dz = b.max[2] - b.min[2];
    const r = Math.max(1.5, 0.5 * Math.sqrt(dx * dx + dy * dy + dz * dz));
    const dt = audit.detailTarget || [cx, cy + dy * 0.14, cz + dz * 0.18];
    const dr = audit.detailRadius || r * 0.48;
    const camViews = [
      { pos: [cx + r * 1.45, cy + r * 0.65, cz + r * 1.45], target: [cx, cy, cz] }, // Hero 3/4
      { pos: [cx + r * 1.85, cy + r * 0.35, cz], target: [cx, cy, cz] },             // Side
      { pos: [cx - r * 1.4, cy + r * 0.8, cz - r * 1.4], target: [cx, cy, cz] },     // Rear 3/4
      { pos: [dt[0] + dr * 1.15, dt[1] + dr * 0.45, dt[2] + dr * 1.45], target: dt }, // Macro Face / Detail Close-Up
    ];
    await stepTime(0.6);
    for (let i = 0; i < camViews.length; i++) {
      const v = camViews[i];
      await cdp.send("Runtime.evaluate", {
        expression: `window.__SCENE_AUDIT.setCamera(${JSON.stringify(v.pos)}, ${JSON.stringify(v.target)}); window.__SCENE_AUDIT.setTime?.(0.6);`,
      });
      await sleep(220);
      const p = path.join(outDir, `shot_${i}.png`);
      await capturePng(p);
      quadPaths.push(p);
    }
  } else {
    // Fallback: reuse hero shot
    const p = path.join(outDir, "shot_0.png");
    await capturePng(p);
    quadPaths.push(p);
  }

  // Extra buoyancy & object-interaction audit (mode === "fluid")
  let fluidAudit = null;
  if (mode === "fluid" && audit && audit.ok) {
    const r = await cdp.send("Runtime.evaluate", {
      expression: `(() => {
        const api = window.__SCENE_AUDIT;
        if (typeof api.getInteractionMetrics !== "function") return { hasMetricsHook: false };
        const times = [0.0, 0.45, 0.90, 1.35, 1.80];
        let minFreeboard = Infinity, maxRopeGap = 0;
        const samples = [];
        for (const t of times) {
          if (api.setTime) api.setTime(t);
          const m = api.getInteractionMetrics(t) || {};
          if (Number.isFinite(m.freeboardClearance)) minFreeboard = Math.min(minFreeboard, m.freeboardClearance);
          if (Number.isFinite(m.ropeEndpointGap)) maxRopeGap = Math.max(maxRopeGap, m.ropeEndpointGap);
          samples.push({ t, ...m });
        }
        return {
          hasMetricsHook: true,
          minFreeboardClearance: Number.isFinite(minFreeboard) ? +minFreeboard.toFixed(3) : null,
          maxRopeEndpointGap: +maxRopeGap.toFixed(3),
          samples
        };
      })()`,
      returnByValue: true,
    });
    fluidAudit = r.result?.value || null;
  }

  // Extra rig kinematics, skin-weight & grounding audit (mode === "rig")
  let rigAudit = null;
  if (mode === "rig" && audit && audit.ok) {
    const r = await cdp.send("Runtime.evaluate", {
      expression: `(() => {
        const api = window.__SCENE_AUDIT;
        const { scene, camera } = api;
        const bones = [], skinned = [];
        scene.traverse(o => { if (o.isBone) bones.push(o); if (o.isSkinnedMesh) skinned.push(o); });
        const sampleTimes = [0.0, 0.45, 0.90];
        const quatsByBone = bones.map(() => []);
        let minRigY = Infinity, maxRigY = -Infinity;
        for (const t of sampleTimes) {
          if (api.setTime) api.setTime(t);
          scene.updateMatrixWorld(true);
          bones.forEach((b, i) => quatsByBone[i].push(b.quaternion.clone()));
          scene.traverse(o => {
            if (!o.isMesh || !o.visible || !o.geometry) return;
            let p = o, onRig = o.isSkinnedMesh;
            while (p && !onRig) { if (p.isBone) onRig = true; p = p.parent; }
            if (!onRig) return;
            if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
            const bb = o.geometry.boundingBox.clone().applyMatrix4(o.matrixWorld);
            if (Number.isFinite(bb.min.y)) { minRigY = Math.min(minRigY, bb.min.y); maxRigY = Math.max(maxRigY, bb.max.y); }
          });
        }
        let movingBoneCount = 0;
        const frozenMeshParentBones = [];
        bones.forEach((b, i) => {
          const qs = quatsByBone[i];
          const maxAngle = Math.max(qs[0].angleTo(qs[1]), qs[1].angleTo(qs[2]), qs[0].angleTo(qs[2]));
          if (maxAngle > 0.05) movingBoneCount++;
          const hasChildMesh = b.children.some(c => c.isMesh || (c.isGroup && c.children.some(cc => cc.isMesh)));
          const hasChildBone = b.children.some(c => c.isBone);
          if (hasChildMesh && hasChildBone && /hip|thigh|shoulder|upperArm/i.test(b.name) && maxAngle < 0.03) {
            frozenMeshParentBones.push(b.name);
          }
        });
        let badWeightVerts = 0;
        for (const sm of skinned) {
          const sw = sm.geometry?.attributes?.skinWeight;
          if (!sw) { badWeightVerts += 999; continue; }
          for (let i = 0; i < sw.count; i++) {
            const sum = sw.getX(i) + sw.getY(i) + sw.getZ(i) + sw.getW(i);
            if (!Number.isFinite(sum) || sum < 0.92 || sum > 1.08) badWeightVerts++;
          }
        }
        return {
          isAerial: Boolean(api.isAerial),
          movingBoneCount,
          frozenMeshParentBones,
          badWeightVerts,
          minRigY: Number.isFinite(minRigY) ? +minRigY.toFixed(3) : null,
          maxRigY: Number.isFinite(maxRigY) ? +maxRigY.toFixed(3) : null,
        };
      })()`,
      returnByValue: true,
    });
    rigAudit = r.result?.value || null;
  }

  const out = {
    ok: Boolean(audit?.ok) && consoleErrors.length === 0 && pageErrors.length === 0,
    mode,
    consoleErrors,
    pageErrors,
    audit,
    fluidAudit,
    rigAudit,
    quadPaths,
    animPaths,
  };
  fs.writeFileSync(path.join(outDir, "audit_raw.json"), JSON.stringify(out, null, 2), "utf8");
  console.log(JSON.stringify(out, null, 2));

  cdp.close();
  try { chrome.kill(); } catch {}
  server.close();
  try { fs.rmSync(userDataDir, { recursive: true, force: true }); } catch {}
}

main().catch((err) => {
  console.error(JSON.stringify({ ok: false, error: err.message }));
  process.exit(1);
});
