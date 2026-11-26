// Interactive 3D view of the monitoring pipeline (Three.js).
// Built into vendor/pipeline3d.js with: scripts/build_3d.sh (the built file is committed, no Node needed to run the app).
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

const COLORS = { stream: 0x596070, image: 0x757f99, inference: 0x94a9be, resource: 0xb2cddf, neutral: 0xc9d9e6, engine: 0x596070, alert: 0xa3262a, off: 0xd7e2ea };

// Positions are in scene units. Nothing here is data: it is the fixed shape of the pipeline.
const NODES = [
  { id: "source", label: "Camera or video", short: "Camera", pos: [-7.2, 0, 0], size: [2.4, 1.6, 1.2], color: COLORS.neutral, desc: "Frames come in from a video file or a live camera stream." },
  { id: "stream", label: "Stream", pos: [-2.8, 3.4, 0], size: [2.6, 1.2, 1.2], color: COLORS.stream, layer: true, desc: "Stream health: finds gaps, a stalled stream, frozen video, delayed delivery and resolution changes." },
  { id: "image", label: "Image", pos: [-2.8, 1.15, 0.5], size: [2.6, 1.2, 1.2], color: COLORS.image, layer: true, desc: "Image quality: finds pictures that become too dark or blurred compared with the start of the run." },
  { id: "inference", label: "Inference", short: "Detector", pos: [-2.8, -1.15, 0.5], size: [2.6, 1.2, 1.2], color: COLORS.inference, layer: true, desc: "Inference service: finds failed or slow detector calls. Seeing zero objects is not a failure." },
  { id: "resource", label: "Resources", pos: [-2.8, -3.4, 0], size: [2.6, 1.2, 1.2], color: COLORS.resource, layer: true, desc: "Machine resources: finds high CPU and memory use that could slow the pipeline." },
  { id: "engine", label: "Incident engine", short: "Engine", pos: [1.9, 0, 0], size: [3.0, 2.4, 1.6], color: COLORS.engine, desc: "Groups symptoms into one incident per problem and only closes it after the problem has stayed away." },
  { id: "reports", label: "Reports", pos: [5.6, 1.7, -0.5], size: [2.4, 1.4, 1.2], color: COLORS.stream, desc: "Writes a short report for each incident: facts, likely cause, alternatives, missing evidence and the next test." },
  { id: "store", label: "Dashboard", pos: [5.6, -1.7, 0.5], size: [2.4, 1.4, 1.2], color: COLORS.neutral, desc: "Saves everything to a database. This dashboard reads it and never changes it." },
];
const EDGES = [["source", "stream"], ["source", "image"], ["source", "inference"], ["source", "resource"], ["stream", "engine"], ["image", "engine"], ["inference", "engine"], ["resource", "engine"], ["engine", "reports"], ["engine", "store"]];

const STATUS_TEXT = { incident: "Active incident", clear: "No active incident", not_monitored: "Not monitored", unknown: "Unknown" };

export function webglAvailable() {
  try {
    const c = document.createElement("canvas");
    return !!(window.WebGLRenderingContext && (c.getContext("webgl2") || c.getContext("webgl")));
  } catch { return false; }
}

/**
 * mount(el, { status, onSelect, onHover })
 *   status: null (example, all normal) or { stream|image|inference|resource: "incident"|"clear"|"not_monitored"|"unknown" }
 *   onSelect(id): a part was clicked or activated with the keyboard
 *   onHover(id|null): a part was hovered or focused (for the caption)
 * returns { update(status), destroy() }
 */
export function mount(el, { status = null, onSelect = () => {}, onHover = () => {} } = {}) {
  if (!webglAvailable()) throw new Error("WebGL is not available");
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const coarse = window.matchMedia("(pointer: coarse)").matches;

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.domElement.setAttribute("aria-hidden", "true");   // the labels below are the accessible version
  el.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 100);
  scene.add(new THREE.AmbientLight(0xffffff, 1.35));
  const sun = new THREE.DirectionalLight(0xffffff, 1.6);
  sun.position.set(-6, 10, 12);
  scene.add(sun);
  const root = new THREE.Group();
  scene.add(root);

  const meshes = {}, labels = {}, rings = {};
  for (const n of NODES) {
    const mat = new THREE.MeshStandardMaterial({ color: n.color, roughness: 0.55, metalness: 0.05, transparent: true });
    const mesh = new THREE.Mesh(new RoundedBoxGeometry(n.size[0], n.size[1], n.size[2], 4, 0.22), mat);
    mesh.position.set(...n.pos);
    mesh.userData.id = n.id;
    root.add(mesh);
    meshes[n.id] = mesh;
    if (n.layer) {   // a ring that pulses around a part with an active incident
      const ring = new THREE.Mesh(new THREE.TorusGeometry(Math.max(n.size[0], n.size[1]) * 0.62, 0.07, 12, 48), new THREE.MeshBasicMaterial({ color: COLORS.alert, transparent: true, opacity: 0 }));
      ring.position.set(...n.pos);
      root.add(ring);
      rings[n.id] = ring;
    }
    const b = document.createElement("button");
    b.type = "button";
    b.className = "n3d-label";
    b.dataset.id = n.id;
    b.innerHTML = `<span class="n3d-name"></span><span class="n3d-state"></span>`;
    b.querySelector(".n3d-name").textContent = n.label;
    b.addEventListener("click", () => onSelect(n.id));
    b.addEventListener("mouseenter", () => setHover(n.id));
    b.addEventListener("mouseleave", () => setHover(null));
    b.addEventListener("focus", () => setHover(n.id));
    b.addEventListener("blur", () => setHover(null));
    el.appendChild(b);
    labels[n.id] = b;
  }

  // lines and moving dots that show the direction of data (they do not show volume)
  const byId = Object.fromEntries(NODES.map((n) => [n.id, n]));
  const pulses = [];
  const lineMat = new THREE.MeshBasicMaterial({ color: 0x94a9be });
  for (const [a, b] of EDGES) {
    const p1 = new THREE.Vector3(...byId[a].pos), p2 = new THREE.Vector3(...byId[b].pos);
    p1.x += byId[a].size[0] / 2; p2.x -= byId[b].size[0] / 2;
    const mid = p1.clone().lerp(p2, 0.5);
    const curve = new THREE.QuadraticBezierCurve3(p1, mid, p2);
    root.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 24, 0.045, 6, false), lineMat));
    const dot = new THREE.Mesh(new THREE.SphereGeometry(0.15, 16, 12), new THREE.MeshBasicMaterial({ color: 0x262c3a }));
    root.add(dot);
    pulses.push({ curve, dot, offset: Math.random() });
  }

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableZoom = false;
  controls.enablePan = false;
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.minAzimuthAngle = -0.75; controls.maxAzimuthAngle = 0.75;
  controls.minPolarAngle = Math.PI / 2 - 0.4; controls.maxPolarAngle = Math.PI / 2 + 0.3;
  controls.enabled = !coarse;                       // on touch screens the page must keep scrolling
  renderer.domElement.style.touchAction = "pan-y";

  let current = status, hovered = null, w = 0, h = 0, raf = 0, visible = true, destroyed = false;
  const target = new THREE.Vector3(-0.8, 0, 0);   // centre of the pipeline

  function applyStatus() {
    for (const n of NODES) {
      const m = meshes[n.id].material;
      const s = n.layer && current ? current[n.id] : "clear";
      m.color.setHex(s === "incident" ? COLORS.alert : s === "not_monitored" || s === "unknown" ? COLORS.off : n.color);
      m.opacity = s === "not_monitored" || s === "unknown" ? 0.55 : 1;
      const st = labels[n.id].querySelector(".n3d-state");
      st.textContent = n.layer && current ? STATUS_TEXT[s] || "" : "";
      labels[n.id].classList.toggle("is-incident", s === "incident");
      labels[n.id].setAttribute("aria-label", `${n.label}${n.layer && current ? ": " + (STATUS_TEXT[s] || "") : ""}. ${n.desc}`);
    }
  }
  function setHover(id) {
    hovered = id;
    for (const k in labels) labels[k].classList.toggle("is-hover", k === id);
    renderer.domElement.style.cursor = id ? "pointer" : "grab";
    onHover(id, id ? byId[id].desc : null);
    if (reduced) draw();
  }
  function resize() {
    const r = el.getBoundingClientRect();
    w = Math.max(200, r.width); h = Math.max(200, r.height);
    renderer.setSize(w, h, false);
    renderer.domElement.style.width = "100%"; renderer.domElement.style.height = "100%";
    camera.aspect = w / h; camera.updateProjectionMatrix();
    for (const n of NODES) if (n.short) labels[n.id].querySelector(".n3d-name").textContent = w < 480 ? n.short : n.label;   // short names on phones
    const half = Math.tan((camera.fov * Math.PI) / 360);
    const dist = Math.max(19 / (2 * half * camera.aspect), 11.5 / (2 * half));   // fit the whole scene, width or height
    camera.position.set(target.x, 1.2, dist); camera.lookAt(target); controls.target.copy(target); controls.update();
    if (reduced) draw();
  }
  const v = new THREE.Vector3();
  function placeLabels() {
    for (const n of NODES) {
      v.set(n.pos[0], n.pos[1] - n.size[1] / 2 - 0.15, n.pos[2] + n.size[2] / 2);
      root.localToWorld(v); v.project(camera);
      const x = (v.x * 0.5 + 0.5) * w, y = (-v.y * 0.5 + 0.5) * h;
      labels[n.id].style.transform = `translate(-50%, 0) translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
    }
  }
  const t0 = performance.now();
  function draw() {
    const t = (performance.now() - t0) / 1000;
    if (!reduced) {
      root.rotation.y = Math.sin(t * 0.35) * 0.08;   // slow idle sway
      pulses.forEach((p, i) => { p.dot.position.copy(p.curve.getPointAt(((t * 0.16 + p.offset + i * 0.07) % 1))); });
      for (const id in rings) {
        const inc = current && current[id] === "incident";
        const r = rings[id];
        r.material.opacity = inc ? 0.5 + 0.4 * Math.sin(t * 4) : 0;
        r.scale.setScalar(inc ? 1 + 0.06 * Math.sin(t * 4) : 1);
      }
    } else {
      pulses.forEach((p, i) => p.dot.position.copy(p.curve.getPointAt((0.15 + i * 0.09) % 1)));
      for (const id in rings) rings[id].material.opacity = current && current[id] === "incident" ? 0.8 : 0;
    }
    for (const id in meshes) {
      const s = id === hovered ? 1.06 : 1;
      meshes[id].scale.setScalar(meshes[id].scale.x + (s - meshes[id].scale.x) * (reduced ? 1 : 0.2));
    }
    controls.update();
    renderer.render(scene, camera);
    placeLabels();
  }
  function loop() {
    if (destroyed) return;
    if (visible && !document.hidden) draw();
    raf = requestAnimationFrame(loop);
  }

  // hover and click on the 3D shapes themselves
  const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
  function pick(e) {
    const r = renderer.domElement.getBoundingClientRect();
    mouse.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(mouse, camera);
    const hit = ray.intersectObjects(Object.values(meshes), false)[0];
    return hit ? hit.object.userData.id : null;
  }
  let downAt = null;
  renderer.domElement.addEventListener("pointermove", (e) => { if (e.buttons === 0) { const id = pick(e); if (id !== hovered) setHover(id); } });
  renderer.domElement.addEventListener("pointerleave", () => setHover(null));
  renderer.domElement.addEventListener("pointerdown", (e) => { downAt = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener("pointerup", (e) => {
    if (downAt && Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) < 6) { const id = pick(e); if (id) onSelect(id); }
    downAt = null;
  });

  const ro = new ResizeObserver(resize); ro.observe(el);
  const io = new IntersectionObserver((es) => { visible = es[0].isIntersecting; }); io.observe(el);
  if (reduced) controls.addEventListener("change", draw);
  applyStatus(); resize();
  if (reduced) draw(); else loop();

  return {
    update(s) { current = s; applyStatus(); if (reduced) draw(); },
    destroy() {
      destroyed = true; cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); controls.dispose();
      scene.traverse((o) => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); });
      renderer.dispose(); el.replaceChildren();
    },
  };
}
