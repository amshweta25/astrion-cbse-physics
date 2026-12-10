import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

// ============================================================================
// State & Persistence
// ============================================================================
const state = {
  curriculum: null,
  activeGradeId: "class6",
  activeTab: "learn",
  isPlaying: true,
  speed: 1.0,
  autoRotate: false,
  xp: Number(localStorage.getItem("astrion_xp") || 0),
  streak: 0,
  answeredQuizzes: {},
  rewardedQuizzes: JSON.parse(localStorage.getItem("astrion_rewarded") || "{}"),
  quizMode: "all", // 'all' | 'flashcard'
  flashcardIdx: 0,
  currentModelRoot: null,
  mixer: null,
  baseTimeScale: 1.0,
  highlightedMesh: null,
  highlightedPrevEmissive: null,
  planetCreator: {
    active: false,
    biome: "terrestrial",
    radiusRe: 1.0,
    densityRel: 1.0,
    tiltDeg: 23.4,
    atmoOpacity: 0.35,
    hasRings: true,
    rotSpeed: 1.0,
    prompt: "Earth-like ocean world with clouds and blue atmosphere",
    group: null,
    tiltGroup: null,
    planetMesh: null,
    atmoMesh: null,
    ringMesh: null,
    moonPivot: null,
  },
  arcade: {
    active: false,
    missionIdx: 0,
    completed: JSON.parse(localStorage.getItem("astrion_missions") || "{}"),
    animRaf: null,
    simResult: null,
  },
  stopwatch: { running: false, startMs: 0, elapsedMs: 0, rafId: null },
};

// ============================================================================
// DOM References
// ============================================================================
const gradeNav = document.getElementById("gradeNav");
const ncertTag = document.getElementById("ncertTag");
const chapterTitle = document.getElementById("chapterTitle");
const chapterTagline = document.getElementById("chapterTagline");
const modelBadge = document.getElementById("modelBadge");
const formulaHud = document.getElementById("formulaHud");
const loadingOverlay = document.getElementById("loadingOverlay");
const conceptsList = document.getElementById("conceptsList");
const solvedExampleCard = document.getElementById("solvedExampleCard");
const examTipsCard = document.getElementById("examTipsCard");
const funFactText = document.getElementById("funFactText");
const labContainer = document.getElementById("labContainer");
const quizContainer = document.getElementById("quizContainer");
const xpRank = document.getElementById("xpRank");
const xpScore = document.getElementById("xpScore");

const canvasWrap = document.getElementById("canvasWrap");
const canvas = document.getElementById("threeCanvas");
const arcadeCanvas = document.getElementById("arcadeCanvas");
const viewerControls = document.getElementById("viewerControls");
const viewerHint = document.getElementById("viewerHint");

const inspectCallout = document.getElementById("inspectCallout");
const closeInspectBtn = document.getElementById("closeInspectBtn");
const inspectTitle = document.getElementById("inspectTitle");
const inspectDesc = document.getElementById("inspectDesc");

const playPauseBtn = document.getElementById("playPauseBtn");
const speedSlider = document.getElementById("speedSlider");
const speedVal = document.getElementById("speedVal");
const autoRotateBtn = document.getElementById("autoRotateBtn");
const resetCamBtn = document.getElementById("resetCamBtn");
const readAloudBtn = document.getElementById("readAloudBtn");

const assistantDrawer = document.getElementById("assistantDrawer");
const toggleAssistantBtn = document.getElementById("toggleAssistantBtn");
const closeAssistantBtn = document.getElementById("closeAssistantBtn");
const assistantChips = document.getElementById("assistantChips");
const assistantMessages = document.getElementById("assistantMessages");
const assistantForm = document.getElementById("assistantForm");
const assistantInput = document.getElementById("assistantInput");

// ============================================================================
// Three.js Scene Setup
// ============================================================================
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.12;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(45, 16 / 9, 0.1, 400);
camera.position.set(0, 4.5, 13.5);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.06;

scene.add(new THREE.HemisphereLight(0x93c5fd, 0x0b1736, 1.15));
const keyLight = new THREE.DirectionalLight(0xffffff, 2.2);
keyLight.position.set(10, 18, 14);
scene.add(keyLight);
const rimLight = new THREE.DirectionalLight(0x38bdf8, 1.1);
rimLight.position.set(-14, 8, -12);
scene.add(rimLight);

(function createStarfield() {
  const starGeo = new THREE.BufferGeometry();
  const count = 900;
  const pos = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const r = 65 + Math.random() * 90;
    const theta = Math.random() * Math.PI * 2;
    const phi = Math.acos(2 * Math.random() - 1);
    pos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
    pos[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
    pos[i * 3 + 2] = r * Math.cos(phi);
  }
  starGeo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  const starMat = new THREE.PointsMaterial({ color: 0xe2e8f0, size: 0.45, transparent: true, opacity: 0.78 });
  scene.add(new THREE.Points(starGeo, starMat));
})();

const loader = new GLTFLoader();
const clock = new THREE.Clock();

function resizeRenderer() {
  const w = canvasWrap.clientWidth || 800;
  const h = canvasWrap.clientHeight || 500;
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  renderer.setSize(w, h, false);
  if (state.arcade.active) {
    arcadeCanvas.width = w;
    arcadeCanvas.height = h;
    drawArcadeIdle();
  }
}
window.addEventListener("resize", resizeRenderer);
resizeRenderer();

function animate() {
  requestAnimationFrame(animate);
  if (state.arcade.active) return;
  const dt = clock.getDelta();
  if (state.mixer && state.isPlaying) {
    state.mixer.update(dt * state.speed * state.baseTimeScale);
  }
  if (state.planetCreator.active && state.planetCreator.group && state.isPlaying) {
    const rs = state.planetCreator.rotSpeed * state.speed;
    if (state.planetCreator.planetMesh) state.planetCreator.planetMesh.rotation.y += dt * 0.55 * rs;
    if (state.planetCreator.moonPivot) state.planetCreator.moonPivot.rotation.y += dt * 0.9 * rs;
  }
  controls.autoRotate = state.autoRotate;
  controls.autoRotateSpeed = 1.4;
  controls.update();
  renderer.render(scene, camera);
}
animate();

// ============================================================================
// 3D Click-to-Inspect (Raycaster)
// ============================================================================
const raycaster = new THREE.Raycaster();
const pointerDownPos = { x: 0, y: 0 };

canvas.addEventListener("pointerdown", (e) => {
  pointerDownPos.x = e.clientX;
  pointerDownPos.y = e.clientY;
});

function clearMeshHighlight() {
  if (state.highlightedMesh && state.highlightedMesh.material && state.highlightedPrevEmissive) {
    state.highlightedMesh.material.emissive?.copy(state.highlightedPrevEmissive);
  }
  state.highlightedMesh = null;
  state.highlightedPrevEmissive = null;
}

canvas.addEventListener("pointerup", (e) => {
  const dist = Math.hypot(e.clientX - pointerDownPos.x, e.clientY - pointerDownPos.y);
  if (dist > 6 || !state.currentModelRoot || state.arcade.active) return;

  const rect = canvas.getBoundingClientRect();
  const ndc = new THREE.Vector2(
    ((e.clientX - rect.left) / rect.width) * 2 - 1,
    -((e.clientY - rect.top) / rect.height) * 2 + 1
  );
  raycaster.setFromCamera(ndc, camera);
  const hits = raycaster.intersectObject(state.currentModelRoot, true);
  if (hits.length === 0) return;

  const hitObj = hits[0].object;
  clearMeshHighlight();
  if (hitObj.material && hitObj.material.emissive) {
    state.highlightedMesh = hitObj;
    state.highlightedPrevEmissive = hitObj.material.emissive.clone();
    hitObj.material = hitObj.material.clone();
    hitObj.material.emissive.setHex(0x1d4ed8);
  }

  const grade = state.curriculum.grades.find((g) => g.id === state.activeGradeId);
  const inspectMap = grade?.inspectables || {};
  let info = null;
  let cur = hitObj;
  while (cur) {
    const cleanName = cur.name.replace(/_Mesh$/, "");
    for (const key of Object.keys(inspectMap)) {
      if (cleanName.startsWith(key) || cleanName === key) {
        info = inspectMap[key];
        break;
      }
    }
    if (info || cur === state.currentModelRoot) break;
    cur = cur.parent;
  }

  if (!info) {
    const pretty = hitObj.name.replace(/^C\d+_/, "").replace(/_Mesh$/, "").replace(/_/g, " ");
    info = {
      title: pretty || "3D Simulation Component",
      desc: `Part of ${grade ? grade.chapterTitle : "ASTRION 3D Simulation"}. Drag to orbit around it or use the Fun Experiment tab to manipulate physics parameters!`,
    };
  }
  inspectTitle.textContent = info.title;
  inspectDesc.textContent = info.desc;
  inspectCallout.classList.remove("hidden");
});

closeInspectBtn.addEventListener("click", () => {
  inspectCallout.classList.add("hidden");
  clearMeshHighlight();
});

// ============================================================================
// Helpers: XP, Speech, Camera & Model Loading
// ============================================================================
function addXP(amount) {
  state.xp += amount;
  localStorage.setItem("astrion_xp", String(state.xp));
  renderXP();
}

function renderXP() {
  let rank = "Space Cadet";
  if (state.xp >= 900) rank = "Astrophysics Legend";
  else if (state.xp >= 500) rank = "Einstein Explorer";
  else if (state.xp >= 250) rank = "Kepler Navigator";
  else if (state.xp >= 100) rank = "Newton Apprentice";
  xpRank.textContent = rank;
  xpScore.textContent = `${state.xp} XP`;
}

function stopSpeech() {
  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }
  readAloudBtn.classList.remove("speaking");
  readAloudBtn.textContent = "Read Aloud";
}

readAloudBtn.addEventListener("click", () => {
  if (!("speechSynthesis" in window)) return;
  if (readAloudBtn.classList.contains("speaking")) {
    stopSpeech();
    return;
  }
  const grade = state.curriculum?.grades.find((g) => g.id === state.activeGradeId);
  const parts = [chapterTitle.textContent, chapterTagline.textContent];
  if (grade) {
    grade.concepts.forEach((c) => parts.push(`${c.title}. ${c.body}`));
    parts.push(`Fun fact: ${grade.funFact}`);
  }
  const utt = new SpeechSynthesisUtterance(parts.join(" "));
  utt.rate = 1.02;
  utt.onend = stopSpeech;
  readAloudBtn.classList.add("speaking");
  readAloudBtn.textContent = "Stop Audio";
  window.speechSynthesis.speak(utt);
});

function set3DViewportVisible(visible) {
  canvas.classList.toggle("hidden", !visible);
  viewerControls.classList.toggle("hidden", !visible);
  viewerHint.classList.toggle("hidden", !visible);
  arcadeCanvas.classList.toggle("hidden", visible);
  if (!visible) {
    loadingOverlay.classList.add("hidden");
    inspectCallout.classList.add("hidden");
  }
}

function clearCurrent3DModel() {
  clearMeshHighlight();
  inspectCallout.classList.add("hidden");
  if (state.mixer) {
    state.mixer.stopAllAction();
    state.mixer = null;
  }
  if (state.currentModelRoot) {
    scene.remove(state.currentModelRoot);
    state.currentModelRoot = null;
  }
  if (state.planetCreator.group) {
    scene.remove(state.planetCreator.group);
    state.planetCreator.group = null;
  }
  state.planetCreator.active = false;
  state.arcade.active = false;
  if (state.arcade.animRaf) cancelAnimationFrame(state.arcade.animRaf);
  state.baseTimeScale = 1.0;
}

function setCameraView(pos, target) {
  camera.position.set(pos[0], pos[1], pos[2]);
  controls.target.set(target[0], target[1], target[2]);
  controls.update();
}

function loadBlenderGLB(url, camPos, camTarget) {
  clearCurrent3DModel();
  set3DViewportVisible(true);
  loadingOverlay.classList.remove("hidden");
  setCameraView(camPos, camTarget);

  loader.load(
    url,
    (gltf) => {
      const root = gltf.scene;
      scene.add(root);
      state.currentModelRoot = root;
      if (gltf.animations && gltf.animations.length > 0) {
        state.mixer = new THREE.AnimationMixer(root);
        gltf.animations.forEach((clip) => state.mixer.clipAction(clip).play());
      }
      loadingOverlay.classList.add("hidden");
    },
    undefined,
    (err) => {
      console.error("GLB load error:", err);
      loadingOverlay.innerHTML = `<span>Could not load ${url}</span>`;
    }
  );
}

// ============================================================================
// Interactive Planet Creator (Three.js Live Rig + Prompt Parser)
// ============================================================================
const BIOME_CONFIG = {
  terrestrial: { base: 0x1d4ed8, accent: 0x22c55e, atmo: 0x38bdf8, emissive: 0x051b38, roughness: 0.65 },
  lava: { base: 0x1c1917, accent: 0xf97316, atmo: 0xfb923c, emissive: 0x7c2d12, roughness: 0.78 },
  ice: { base: 0x0284c7, accent: 0xe0f2fe, atmo: 0x67e8f9, emissive: 0x0c4a6e, roughness: 0.25 },
  gas: { base: 0xb45309, accent: 0xfde68a, atmo: 0xfbbf24, emissive: 0x451a03, roughness: 0.5 },
};

function buildPlanetCreator3D() {
  clearCurrent3DModel();
  set3DViewportVisible(true);
  loadingOverlay.classList.add("hidden");
  state.planetCreator.active = true;
  setCameraView([0, 3.2, 10.5], [0, 0, 0]);

  const group = new THREE.Group();
  const tiltGroup = new THREE.Group();
  group.add(tiltGroup);

  group.add(
    new THREE.Mesh(
      new THREE.TorusGeometry(3.4, 0.03, 16, 96),
      new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.5 })
    )
  );
  tiltGroup.add(
    new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 5.2, 12), new THREE.MeshBasicMaterial({ color: 0x67e8f9 }))
  );

  const planetMesh = new THREE.Mesh(
    new THREE.SphereGeometry(1.85, 48, 32),
    new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.6, metalness: 0.08 })
  );
  tiltGroup.add(planetMesh);

  const atmoMesh = new THREE.Mesh(
    new THREE.SphereGeometry(2.04, 40, 24),
    new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: state.planetCreator.atmoOpacity, side: THREE.BackSide })
  );
  tiltGroup.add(atmoMesh);

  const ringMesh = new THREE.Mesh(
    new THREE.RingGeometry(2.4, 3.35, 72),
    new THREE.MeshStandardMaterial({ color: 0xbae6fd, side: THREE.DoubleSide, transparent: true, opacity: 0.52, roughness: 0.4 })
  );
  ringMesh.rotation.x = Math.PI / 2;
  tiltGroup.add(ringMesh);

  const moonPivot = new THREE.Group();
  tiltGroup.add(moonPivot);
  const moon = new THREE.Mesh(new THREE.SphereGeometry(0.24, 24, 16), new THREE.MeshStandardMaterial({ color: 0xcbd5e1, roughness: 0.8 }));
  moon.position.set(3.8, 0, 0);
  moonPivot.add(moon);

  scene.add(group);
  state.planetCreator.group = group;
  state.planetCreator.tiltGroup = tiltGroup;
  state.planetCreator.planetMesh = planetMesh;
  state.planetCreator.atmoMesh = atmoMesh;
  state.planetCreator.ringMesh = ringMesh;
  state.planetCreator.moonPivot = moonPivot;
  syncPlanetCreator3D();
}

function paintThreePlanetColors(geo, hexA, hexB, banded) {
  const pos = geo.attributes.position;
  const colors = new Float32Array(pos.count * 3);
  const cA = new THREE.Color(hexA);
  const cB = new THREE.Color(hexB);
  const tmp = new THREE.Color();
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
    const len = Math.hypot(x, y, z) || 1;
    const ny = y / len;
    let t = banded
      ? 0.5 + 0.5 * Math.sin(ny * 14 + 0.5 * Math.sin((x / len) * 4))
      : 0.5 + 0.45 * Math.sin((x / len) * 3.8) * Math.cos((z / len) * 3.8) + 0.25 * Math.sin(ny * 6.0);
    t = Math.max(0, Math.min(1, t));
    tmp.copy(cA).lerp(cB, t);
    colors[i * 3] = tmp.r;
    colors[i * 3 + 1] = tmp.g;
    colors[i * 3 + 2] = tmp.b;
  }
  geo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
}

function syncPlanetCreator3D() {
  const pc = state.planetCreator;
  if (!pc.group) return;
  const cfg = BIOME_CONFIG[pc.biome] || BIOME_CONFIG.terrestrial;
  const s = Math.max(0.5, Math.min(1.65, 0.6 + pc.radiusRe * 0.4));
  pc.tiltGroup.rotation.z = THREE.MathUtils.degToRad(pc.tiltDeg);
  pc.planetMesh.scale.setScalar(s);
  pc.atmoMesh.scale.setScalar(s);
  pc.ringMesh.scale.setScalar(s);
  pc.ringMesh.visible = pc.hasRings;
  paintThreePlanetColors(pc.planetMesh.geometry, cfg.base, cfg.accent, pc.biome === "gas");
  pc.planetMesh.material.roughness = cfg.roughness;
  pc.planetMesh.material.emissive = new THREE.Color(cfg.emissive);
  pc.planetMesh.material.emissiveIntensity = pc.biome === "lava" ? 0.85 : 0.12;
  pc.atmoMesh.material.color = new THREE.Color(cfg.atmo);
  pc.atmoMesh.material.opacity = pc.atmoOpacity;
}

function applyPlanetPrompt(text) {
  const lower = text.toLowerCase();
  const pc = state.planetCreator;
  pc.prompt = text;
  if (/(lava|magma|volcan|fire|hot|red|molten)/.test(lower)) {
    pc.biome = "lava";
    pc.densityRel = 1.3;
  } else if (/(ice|frozen|snow|cryo|cold|methane|cyan)/.test(lower)) {
    pc.biome = "ice";
    pc.densityRel = 0.72;
  } else if (/(gas|giant|jupiter|saturn|storm|band|hydrogen)/.test(lower)) {
    pc.biome = "gas";
    pc.densityRel = 0.25;
    pc.radiusRe = 1.8;
  } else {
    pc.biome = "terrestrial";
    pc.densityRel = 1.0;
  }
  if (/(huge|giant|massive|super|big)/.test(lower)) pc.radiusRe = 1.75;
  else if (/(tiny|small|dwarf|mini)/.test(lower)) pc.radiusRe = 0.65;
  if (/(no ring|without ring)/.test(lower)) pc.hasRings = false;
  else if (/(ring|saturn)/.test(lower)) pc.hasRings = true;
  if (/(thick|dense|glow|haze)/.test(lower)) pc.atmoOpacity = 0.58;
  else if (/(thin|airless|no atmosphere)/.test(lower)) pc.atmoOpacity = 0.08;
  if (/(tilt|sideways|uranus)/.test(lower)) pc.tiltDeg = 78;
  syncPlanetCreator3D();
}

// ============================================================================
// Navigation & Notes Rendering
// ============================================================================
function renderNav() {
  gradeNav.innerHTML = "";
  state.curriculum.grades.forEach((g) => {
    const btn = document.createElement("button");
    btn.className = `grade-btn ${state.activeGradeId === g.id ? "active" : ""}`;
    btn.textContent = g.gradeLabel;
    btn.type = "button";
    btn.addEventListener("click", () => selectGrade(g.id));
    gradeNav.appendChild(btn);
  });

  const pcBtn = document.createElement("button");
  pcBtn.className = `grade-btn planet-creator-btn ${state.activeGradeId === "planet_creator" ? "active" : ""}`;
  pcBtn.textContent = "Planet Creator";
  pcBtn.type = "button";
  pcBtn.addEventListener("click", selectPlanetCreatorMode);
  gradeNav.appendChild(pcBtn);

  const arcBtn = document.createElement("button");
  arcBtn.className = `grade-btn arcade-btn ${state.activeGradeId === "physics_arcade" ? "active" : ""}`;
  arcBtn.textContent = "Physics Arcade";
  arcBtn.type = "button";
  arcBtn.addEventListener("click", selectPhysicsArcadeMode);
  gradeNav.appendChild(arcBtn);
}

function selectGrade(gradeId) {
  stopSpeech();
  state.activeGradeId = gradeId;
  renderNav();
  const grade = state.curriculum.grades.find((g) => g.id === gradeId);
  if (!grade) return;

  ncertTag.textContent = grade.ncertBook;
  chapterTitle.textContent = grade.chapterTitle;
  chapterTagline.textContent = grade.tagline;
  modelBadge.textContent = "Blender GLB • Click 3D Parts";

  formulaHud.innerHTML = grade.formulas
    .map((f) => `<div class="formula-chip"><strong>${f.label}</strong><span>${f.expr}</span></div>`)
    .join("");

  conceptsList.innerHTML = grade.concepts
    .map((c) => `<div class="concept-card" style="border-left-color:${grade.accentColor}"><h3>${c.title}</h3><p>${c.body}</p></div>`)
    .join("");

  if (grade.solvedExample) {
    const ex = grade.solvedExample;
    solvedExampleCard.classList.remove("hidden");
    solvedExampleCard.innerHTML = `
      <div class="card-kicker">SOLVED CBSE NUMERICAL</div>
      <h4>${ex.title}</h4>
      <div class="solved-line"><strong>Given:</strong> ${ex.given}</div>
      <div class="solved-line"><strong>Formula:</strong> ${ex.formula}</div>
      <div class="solved-line"><strong>Steps:</strong> ${ex.steps}</div>
      <div class="solved-ans">Answer: ${ex.answer}</div>
    `;
  } else {
    solvedExampleCard.classList.add("hidden");
  }

  if (grade.examTips && grade.examTips.length) {
    examTipsCard.classList.remove("hidden");
    examTipsCard.innerHTML = `
      <div class="card-kicker">CBSE EXAM TIPS</div>
      <ul>${grade.examTips.map((t) => `<li>${t}</li>`).join("")}</ul>
    `;
  } else {
    examTipsCard.classList.add("hidden");
  }

  funFactText.textContent = grade.funFact;
  loadBlenderGLB(grade.modelUrl, grade.cameraPos, grade.cameraTarget);
  renderLabForGrade(grade);
  renderQuizForGrade(grade);
}

function selectPlanetCreatorMode() {
  stopSpeech();
  state.activeGradeId = "planet_creator";
  renderNav();
  ncertTag.textContent = "ASTRION Lab • Class 8–11 Gravitation";
  chapterTitle.textContent = "Interactive Planet Creator";
  chapterTagline.textContent = "Design a custom world with sliders or text prompts and compute its gravity & escape velocity!";
  modelBadge.textContent = "Live Procedural 3D Rig";
  formulaHud.innerHTML = `
    <div class="formula-chip"><strong>Surface Gravity</strong><span>g = (4/3)π G ρ R</span></div>
    <div class="formula-chip"><strong>Escape Velocity</strong><span>v_esc = √(2gR)</span></div>
  `;
  conceptsList.innerHTML = `
    <div class="concept-card" style="border-left-color:#f59e0b">
      <h3>Radius, Density & Gravity</h3>
      <p>Surface gravity scales linearly with radius (R) and bulk density (ρ). Rocky worlds are denser than gas giants!</p>
    </div>
    <div class="concept-card" style="border-left-color:#38bdf8">
      <h3>Escape Velocity & Atmosphere</h3>
      <p>Planets with higher v_esc retain lighter atmospheric gases like hydrogen and helium over billions of years.</p>
    </div>
  `;
  solvedExampleCard.classList.add("hidden");
  examTipsCard.classList.add("hidden");
  funFactText.textContent = "Type 'molten lava giant with rings and thick orange atmosphere' in the Fun Experiment tab to transform your planet live!";
  buildPlanetCreator3D();
  renderPlanetCreatorLab();
  quizContainer.innerHTML = `<div class="lab-card"><h3>Planet Design Challenge</h3><p style="font-size:0.85rem;color:#cbd5e1;line-height:1.5">Create a planet whose escape velocity exceeds <strong>15 km/s</strong> in the Fun Experiment tab, or select Class 6–12 above for 15-question NCERT quizzes!</p></div>`;
  switchTab("lab");
}

// ============================================================================
// Live SVG Diagrams & Interactive Grade Experiments
// ============================================================================
function renderLabForGrade(grade) {
  const lt = grade.labType;

  if (lt === "shadows") {
    labContainer.innerHTML = `
      <div class="lab-card">
        <h3>Shadow & Eclipse Simulator</h3>
        <div class="slider-row">
          <label><span>Moon / Obstacle Alignment</span><span id="c6AlignVal">0.00 (Totality)</span></label>
          <input id="c6Align" type="range" min="-1.2" max="1.2" step="0.05" value="0.0" />
        </div>
        <svg id="c6Svg" class="diagram-svg" viewBox="0 0 340 130"></svg>
        <div class="readout-grid">
          <div class="readout-box"><div class="r-label">Eclipse State</div><div class="r-val" id="c6State">Total Solar</div></div>
          <div class="readout-box"><div class="r-label">Shadow Region</div><div class="r-val" id="c6Region">Umbra</div></div>
        </div>
      </div>
    `;
    const slider = document.getElementById("c6Align");
    function drawShadowSvg(v) {
      const my = 65 + v * 28;
      document.getElementById("c6Svg").innerHTML = `
        <circle cx="38" cy="65" r="24" fill="#fbbf24" />
        <polygon points="155,${my - 9} 295,${my - 2} 295,${my + 2} 155,${my + 9}" fill="rgba(15,23,42,0.85)" />
        <polygon points="155,${my - 9} 295,${my - 28} 295,${my + 28} 155,${my + 9}" fill="rgba(56,189,248,0.22)" />
        <line x1="38" y1="41" x2="295" y2="${my - 2}" stroke="#fde68a" stroke-width="1.2" />
        <line x1="38" y1="89" x2="295" y2="${my + 2}" stroke="#fde68a" stroke-width="1.2" />
        <circle cx="155" cy="${my}" r="9" fill="#94a3b8" />
        <circle cx="302" cy="65" r="20" fill="#2563eb" />
        <text x="20" y="118" fill="#94a3b8" font-size="10">Sun</text>
        <text x="142" y="118" fill="#94a3b8" font-size="10">Moon</text>
        <text x="286" y="118" fill="#94a3b8" font-size="10">Earth</text>
      `;
    }
    drawShadowSvg(0);
    slider.addEventListener("input", () => {
      const v = parseFloat(slider.value);
      const abs = Math.abs(v);
      document.getElementById("c6AlignVal").textContent = v.toFixed(2);
      document.getElementById("c6State").textContent = abs < 0.25 ? "Total Solar" : abs < 0.75 ? "Partial Eclipse" : "No Eclipse";
      document.getElementById("c6Region").textContent = abs < 0.25 ? "Umbra" : abs < 0.75 ? "Penumbra" : "Misses Earth";
      drawShadowSvg(v);
      if (state.currentModelRoot) {
        const mp = state.currentModelRoot.getObjectByName("C6_MoonPivot");
        if (mp) {
          state.isPlaying = false;
          playPauseBtn.textContent = "Play";
          mp.position.z = v * 0.9;
        }
      }
    });
  } else if (lt === "pendulum") {
    labContainer.innerHTML = `
      <div class="lab-card">
        <h3>Pendulum Time Period & Live SHM Wave</h3>
        <div class="slider-row">
          <label><span>String Length (L)</span><span id="c7LVal">1.00 m</span></label>
          <input id="c7L" type="range" min="0.25" max="3.0" step="0.05" value="1.0" />
        </div>
        <div class="slider-row">
          <label><span>Planet Gravity (g)</span><span id="c7GVal">9.81 m/s²</span></label>
          <select id="c7G">
            <option value="9.81">Earth (9.81 m/s²)</option>
            <option value="1.62">Moon (1.62 m/s²)</option>
            <option value="3.72">Mars (3.72 m/s²)</option>
            <option value="24.79">Jupiter (24.79 m/s²)</option>
          </select>
        </div>
        <svg id="c7Svg" class="diagram-svg" viewBox="0 0 340 100"></svg>
        <div class="readout-grid">
          <div class="readout-box"><div class="r-label">Time Period (T)</div><div class="r-val" id="c7T">2.01 s</div></div>
          <div class="readout-box"><div class="r-label">Frequency (f)</div><div class="r-val" id="c7F">0.50 Hz</div></div>
        </div>
      </div>
      <div class="lab-card">
        <h3>Oscillation Stopwatch</h3>
        <div class="readout-box" style="margin-bottom:10px"><div class="r-label">Elapsed Time</div><div class="r-val" id="swReadout">0.00 s</div></div>
        <div class="pill-btn-row">
          <button id="swToggle" class="mini-pill-btn" type="button">Start / Stop</button>
          <button id="swReset" class="mini-pill-btn" type="button">Reset</button>
        </div>
      </div>
    `;
    const lIn = document.getElementById("c7L");
    const gIn = document.getElementById("c7G");
    function drawShmWave(T) {
      const pts = [];
      for (let x = 0; x <= 320; x += 4) {
        const t = (x / 320) * 6.0;
        const y = 50 - 30 * Math.cos((2 * Math.PI * t) / T);
        pts.push(`${10 + x},${y.toFixed(1)}`);
      }
      document.getElementById("c7Svg").innerHTML = `
        <line x1="10" y1="50" x2="330" y2="50" stroke="rgba(148,163,184,0.35)" stroke-dasharray="4 4" />
        <polyline fill="none" stroke="#14b8a6" stroke-width="2.5" points="${pts.join(" ")}" />
        <text x="12" y="16" fill="#5eead4" font-size="10">Displacement x(t) over 6 seconds (T = ${T.toFixed(2)} s)</text>
      `;
    }
    function updatePend() {
      const L = parseFloat(lIn.value);
      const g = parseFloat(gIn.value);
      const T = 2 * Math.PI * Math.sqrt(L / g);
      document.getElementById("c7LVal").textContent = `${L.toFixed(2)} m`;
      document.getElementById("c7GVal").textContent = `${g.toFixed(2)} m/s²`;
      document.getElementById("c7T").textContent = `${T.toFixed(2)} s`;
      document.getElementById("c7F").textContent = `${(1 / T).toFixed(2)} Hz`;
      state.baseTimeScale = 2.006 / T;
      drawShmWave(T);
    }
    updatePend();
    lIn.addEventListener("input", updatePend);
    gIn.addEventListener("change", updatePend);

    const swRead = document.getElementById("swReadout");
    document.getElementById("swToggle").addEventListener("click", () => {
      if (state.stopwatch.running) {
        state.stopwatch.running = false;
        state.stopwatch.elapsedMs += performance.now() - state.stopwatch.startMs;
        cancelAnimationFrame(state.stopwatch.rafId);
      } else {
        state.stopwatch.running = true;
        state.stopwatch.startMs = performance.now();
        const tick = () => {
          if (!state.stopwatch.running) return;
          const tot = state.stopwatch.elapsedMs + (performance.now() - state.stopwatch.startMs);
          if (document.getElementById("swReadout")) {
            document.getElementById("swReadout").textContent = `${(tot / 1000).toFixed(2)} s`;
            state.stopwatch.rafId = requestAnimationFrame(tick);
          }
        };
        tick();
      }
    });
    document.getElementById("swReset").addEventListener("click", () => {
      state.stopwatch.running = false;
      state.stopwatch.elapsedMs = 0;
      swRead.textContent = "0.00 s";
    });
  } else if (lt === "solar_system") {
    const planets = state.curriculum.planets;
    labContainer.innerHTML = `
      <div class="lab-card">
        <h3>Planet Fact Explorer (Click a World)</h3>
        <div class="pill-btn-row" id="planetPickRow">
          ${planets.map((p, idx) => `<button class="mini-pill-btn ${idx === 2 ? "active" : ""}" data-pidx="${idx}" type="button">${p.name}</button>`).join("")}
        </div>
        <div id="planetInfoCard" style="margin-top:12px"></div>
      </div>
      <div class="lab-card">
        <h3>Class 8 Force & Pressure Tester</h3>
        <div class="slider-row">
          <label><span>Applied Force (F)</span><span id="c8FVal">100 N</span></label>
          <input id="c8F" type="range" min="10" max="500" step="10" value="100" />
        </div>
        <div class="slider-row">
          <label><span>Contact Area (A)</span><span id="c8AVal">0.50 m²</span></label>
          <input id="c8A" type="range" min="0.05" max="2.0" step="0.05" value="0.50" />
        </div>
        <div class="readout-box"><div class="r-label">Pressure (P = F/A)</div><div class="r-val" id="c8PVal">200 Pa</div></div>
      </div>
    `;
    function showPlanet(idx) {
      const p = planets[idx];
      document.querySelectorAll("#planetPickRow .mini-pill-btn").forEach((b, i) => b.classList.toggle("active", i === idx));
      document.getElementById("planetInfoCard").innerHTML = `
        <div class="readout-grid">
          <div class="readout-box"><div class="r-label">Distance</div><div class="r-val">${p.au} AU</div></div>
          <div class="readout-box"><div class="r-label">Orbit Period</div><div class="r-val">${p.period}</div></div>
          <div class="readout-box"><div class="r-label">Gravity</div><div class="r-val">${p.g} m/s²</div></div>
          <div class="readout-box"><div class="r-label">Mean Temp</div><div class="r-val">${p.temp}</div></div>
        </div>
        <p style="font-size:0.83rem;color:#cbd5e1;margin:10px 0 0">${p.fact}</p>
      `;
    }
    showPlanet(2);
    document.querySelectorAll("#planetPickRow .mini-pill-btn").forEach((btn) => {
      btn.addEventListener("click", () => showPlanet(Number(btn.dataset.pidx)));
    });
    const fEl = document.getElementById("c8F");
    const aEl = document.getElementById("c8A");
    function updP() {
      const f = parseFloat(fEl.value), a = parseFloat(aEl.value);
      document.getElementById("c8FVal").textContent = `${f} N`;
      document.getElementById("c8AVal").textContent = `${a.toFixed(2)} m²`;
      document.getElementById("c8PVal").textContent = `${(f / a).toFixed(0)} Pa`;
    }
    fEl.addEventListener("input", updP);
    aEl.addEventListener("input", updP);
  } else if (lt === "gravity_lab") {
    const worlds = [
      { name: "Moon", g: 1.62 },
      { name: "Mars", g: 3.72 },
      { name: "Earth", g: 9.81 },
      { name: "Jupiter", g: 24.79 },
      { name: "Saturn", g: 10.44 },
      { name: "Mercury", g: 3.70 },
    ];
    labContainer.innerHTML = `
      <div class="lab-card">
        <h3>Weight & Jump Height Comparator</h3>
        <div class="slider-row">
          <label><span>Your Mass (Constant Everywhere!)</span><span id="c9MassVal">60 kg</span></label>
          <input id="c9Mass" type="range" min="25" max="120" step="1" value="60" />
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">
          <div class="slider-row">
            <label><span>World A</span></label>
            <select id="c9WA">${worlds.map((w, i) => `<option value="${w.g}" ${i === 2 ? "selected" : ""}>${w.name}</option>`).join("")}</select>
          </div>
          <div class="slider-row">
            <label><span>World B</span></label>
            <select id="c9WB">${worlds.map((w, i) => `<option value="${w.g}" ${i === 0 ? "selected" : ""}>${w.name}</option>`).join("")}</select>
          </div>
        </div>
        <svg id="c9Svg" class="diagram-svg" viewBox="0 0 340 110"></svg>
        <div class="readout-grid">
          <div class="readout-box"><div class="r-label">Weight A</div><div class="r-val" id="c9WtA">589 N</div></div>
          <div class="readout-box"><div class="r-label">Weight B</div><div class="r-val" id="c9WtB">97 N</div></div>
          <div class="readout-box"><div class="r-label">Jump Height A</div><div class="r-val" id="c9JmA">0.50 m</div></div>
          <div class="readout-box"><div class="r-label">Jump Height B</div><div class="r-val" id="c9JmB">3.03 m</div></div>
        </div>
      </div>
    `;
    const mIn = document.getElementById("c9Mass");
    const wa = document.getElementById("c9WA");
    const wb = document.getElementById("c9WB");
    function updGrav() {
      const m = parseFloat(mIn.value), ga = parseFloat(wa.value), gb = parseFloat(wb.value);
      const v0 = 3.13;
      const ha = (v0 * v0) / (2 * ga), hb = (v0 * v0) / (2 * gb);
      const maxH = Math.max(ha, hb, 0.5);
      const barA = (ha / maxH) * 65, barB = (hb / maxH) * 65;
      document.getElementById("c9MassVal").textContent = `${m} kg`;
      document.getElementById("c9WtA").textContent = `${(m * ga).toFixed(0)} N`;
      document.getElementById("c9WtB").textContent = `${(m * gb).toFixed(0)} N`;
      document.getElementById("c9JmA").textContent = `${ha.toFixed(2)} m`;
      document.getElementById("c9JmB").textContent = `${hb.toFixed(2)} m`;
      document.getElementById("c9Svg").innerHTML = `
        <rect x="65" y="${90 - barA}" width="60" height="${barA}" rx="5" fill="#38bdf8" />
        <rect x="205" y="${90 - barB}" width="60" height="${barB}" rx="5" fill="#f59e0b" />
        <text x="95" y="103" text-anchor="middle" fill="#e2e8f0" font-size="10">${wa.options[wa.selectedIndex].text} (${ha.toFixed(2)}m)</text>
        <text x="235" y="103" text-anchor="middle" fill="#e2e8f0" font-size="10">${wb.options[wb.selectedIndex].text} (${hb.toFixed(2)}m)</text>
        <text x="12" y="16" fill="#94a3b8" font-size="10">Relative Jump Height Comparison</text>
      `;
    }
    updGrav();
    mIn.addEventListener("input", updGrav);
    wa.addEventListener("change", updGrav);
    wb.addEventListener("change", updGrav);
  } else if (lt === "optics") {
    labContainer.innerHTML = `
      <div class="lab-card">
        <h3>Live Convex Lens Ray Diagram</h3>
        <div class="slider-row">
          <label><span>Focal Length (f)</span><span id="c10FVal">+20 cm</span></label>
          <input id="c10F" type="range" min="10" max="40" step="2" value="20" />
        </div>
        <div class="slider-row">
          <label><span>Object Distance (u)</span><span id="c10UVal">−35 cm</span></label>
          <input id="c10U" type="range" min="-80" max="-12" step="1" value="-35" />
        </div>
        <svg id="c10Svg" class="diagram-svg" viewBox="0 0 340 130"></svg>
        <div class="readout-grid">
          <div class="readout-box"><div class="r-label">Image Dist (v)</div><div class="r-val" id="c10V">+46.7 cm</div></div>
          <div class="readout-box"><div class="r-label">Magnification (m)</div><div class="r-val" id="c10M">−1.33×</div></div>
          <div class="readout-box"><div class="r-label">Lens Power (P)</div><div class="r-val" id="c10P">+5.00 D</div></div>
          <div class="readout-box"><div class="r-label">Image Nature</div><div class="r-val" id="c10Nat">Real, Inverted</div></div>
        </div>
      </div>
    `;
    const fEl = document.getElementById("c10F");
    const uEl = document.getElementById("c10U");
    function updOptics() {
      const f = parseFloat(fEl.value), u = parseFloat(uEl.value);
      document.getElementById("c10FVal").textContent = `+${f} cm`;
      document.getElementById("c10UVal").textContent = `${u} cm`;
      document.getElementById("c10P").textContent = `+${(100 / f).toFixed(2)} D`;
      const cx = 170, cy = 65, sc = 1.65;
      const ox = cx + u * sc, oh = 24;
      const fxR = cx + f * sc, fxL = cx - f * sc;
      let svgExtra = "";
      if (Math.abs(u + f) < 0.2) {
        document.getElementById("c10V").textContent = "∞";
        document.getElementById("c10M").textContent = "∞";
        document.getElementById("c10Nat").textContent = "At Infinity";
      } else {
        const v = 1 / (1 / f + 1 / u);
        const m = v / u;
        document.getElementById("c10V").textContent = `${v >= 0 ? "+" : ""}${v.toFixed(1)} cm`;
        document.getElementById("c10M").textContent = `${m.toFixed(2)}×`;
        document.getElementById("c10Nat").textContent = v > 0 ? "Real, Inverted" : "Virtual, Erect";
        const ix = Math.max(12, Math.min(328, cx + v * sc));
        const ih = Math.max(-46, Math.min(46, -oh * m));
        svgExtra = `
          <line x1="${ox}" y1="${cy - oh}" x2="${cx}" y2="${cy - oh}" stroke="#fde68a" stroke-width="1.4" />
          <line x1="${cx}" y1="${cy - oh}" x2="${ix}" y2="${cy + ih}" stroke="#fde68a" stroke-width="1.4" />
          <line x1="${ox}" y1="${cy - oh}" x2="${ix}" y2="${cy + ih}" stroke="#38bdf8" stroke-width="1.3" />
          <line x1="${ix}" y1="${cy}" x2="${ix}" y2="${cy + ih}" stroke="#f59e0b" stroke-width="2.5" />
        `;
      }
      document.getElementById("c10Svg").innerHTML = `
        <line x1="8" y1="${cy}" x2="332" y2="${cy}" stroke="#64748b" stroke-dasharray="4 3" />
        <ellipse cx="${cx}" cy="${cy}" rx="5" ry="44" fill="rgba(56,189,248,0.35)" stroke="#38bdf8" />
        <circle cx="${fxL}" cy="${cy}" r="2.5" fill="#f59e0b" />
        <circle cx="${fxR}" cy="${cy}" r="2.5" fill="#f59e0b" />
        <text x="${fxL - 4}" y="${cy + 13}" fill="#fde68a" font-size="9">F</text>
        <text x="${fxR - 3}" y="${cy + 13}" fill="#fde68a" font-size="9">F</text>
        <line x1="${ox}" y1="${cy}" x2="${ox}" y2="${cy - oh}" stroke="#22c55e" stroke-width="2.6" />
        ${svgExtra}
      `;
    }
    updOptics();
    fEl.addEventListener("input", updOptics);
    uEl.addEventListener("input", updOptics);
  } else if (lt === "projectile") {
    labContainer.innerHTML = `
      <div class="lab-card">
        <h3>Projectile Motion & Trajectory Plot</h3>
        <div class="slider-row">
          <label><span>Launch Speed (u)</span><span id="c11UVal">25 m/s</span></label>
          <input id="c11U" type="range" min="10" max="60" step="1" value="25" />
        </div>
        <div class="slider-row">
          <label><span>Launch Angle (θ)</span><span id="c11AVal">45°</span></label>
          <input id="c11A" type="range" min="15" max="80" step="1" value="45" />
        </div>
        <svg id="c11Svg" class="diagram-svg" viewBox="0 0 340 120"></svg>
        <div class="readout-grid">
          <div class="readout-box"><div class="r-label">Range (R)</div><div class="r-val" id="c11R">63.7 m</div></div>
          <div class="readout-box"><div class="r-label">Max Height (H)</div><div class="r-val" id="c11H">15.9 m</div></div>
          <div class="readout-box"><div class="r-label">Time of Flight</div><div class="r-val" id="c11T">3.60 s</div></div>
          <div class="readout-box"><div class="r-label">Equal Range Angle</div><div class="r-val" id="c11Comp">45°</div></div>
        </div>
      </div>
      <div class="lab-card">
        <h3>Want to Design a Planet for Escape Velocity?</h3>
        <button id="jumpPlanetCreatorBtn" class="ctrl-btn primary" type="button" style="width:100%">Open Planet Creator (Ch. 8)</button>
      </div>
    `;
    const uIn = document.getElementById("c11U"), aIn = document.getElementById("c11A");
    function updProj() {
      const u = parseFloat(uIn.value), deg = parseFloat(aIn.value), g = 9.81;
      const rad = (deg * Math.PI) / 180;
      const R = (u * u * Math.sin(2 * rad)) / g;
      const H = (u * u * Math.sin(rad) ** 2) / (2 * g);
      const T = (2 * u * Math.sin(rad)) / g;
      document.getElementById("c11UVal").textContent = `${u} m/s`;
      document.getElementById("c11AVal").textContent = `${deg}°`;
      document.getElementById("c11R").textContent = `${R.toFixed(1)} m`;
      document.getElementById("c11H").textContent = `${H.toFixed(1)} m`;
      document.getElementById("c11T").textContent = `${T.toFixed(2)} s`;
      document.getElementById("c11Comp").textContent = `${90 - deg}°`;
      state.baseTimeScale = u / 25;

      const rMax = (u * u) / g;
      const pts = [];
      for (let i = 0; i <= 30; i++) {
        const t = (T * i) / 30;
        const px = 20 + ((u * Math.cos(rad) * t) / Math.max(rMax, 1)) * 295;
        const py = 104 - ((u * Math.sin(rad) * t - 0.5 * g * t * t) / Math.max(rMax * 0.5, 1)) * 82;
        pts.push(`${px.toFixed(1)},${py.toFixed(1)}`);
      }
      document.getElementById("c11Svg").innerHTML = `
        <line x1="16" y1="104" x2="324" y2="104" stroke="#64748b" />
        <polyline fill="none" stroke="#f59e0b" stroke-width="2.6" points="${pts.join(" ")}" />
        <text x="18" y="16" fill="#fde68a" font-size="10">θ = ${deg}°  |  R = ${R.toFixed(1)} m  |  H = ${H.toFixed(1)} m</text>
      `;
    }
    updProj();
    uIn.addEventListener("input", updProj);
    aIn.addEventListener("input", updProj);
    document.getElementById("jumpPlanetCreatorBtn").addEventListener("click", selectPlanetCreatorMode);
  } else if (lt === "bohr_blackhole") {
    labContainer.innerHTML = `
      <div class="lab-card">
        <h3>Switch Blender 3D Simulation</h3>
        <div class="pill-btn-row">
          <button id="btnBohrModel" class="mini-pill-btn active" type="button">Bohr Atom (Ch. 12)</button>
          <button id="btnBHModel" class="mini-pill-btn" type="button">Black Hole Spacetime</button>
        </div>
      </div>
      <div class="lab-card">
        <h3>Hydrogen Energy Level Transition</h3>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">
          <div class="slider-row">
            <label><span>Initial Shell (nᵢ)</span></label>
            <select id="c12Ni"><option value="2">n = 2</option><option value="3" selected>n = 3</option><option value="4">n = 4</option><option value="5">n = 5</option></select>
          </div>
          <div class="slider-row">
            <label><span>Final Shell (n_f)</span></label>
            <select id="c12Nf"><option value="1">n = 1 (Lyman)</option><option value="2" selected>n = 2 (Balmer)</option><option value="3">n = 3 (Paschen)</option></select>
          </div>
        </div>
        <svg id="c12Svg" class="diagram-svg" viewBox="0 0 340 120"></svg>
        <div class="readout-grid">
          <div class="readout-box"><div class="r-label">Photon ΔE</div><div class="r-val" id="c12E">1.89 eV</div></div>
          <div class="readout-box"><div class="r-label">Wavelength λ</div><div class="r-val" id="c12L">656 nm (Red)</div></div>
        </div>
      </div>
      <div class="lab-card">
        <h3>Black Hole Schwarzschild Radius</h3>
        <div class="slider-row">
          <label><span>Mass (M☉)</span><span id="c12MVal">10 M☉</span></label>
          <input id="c12BHMass" type="range" min="1" max="100" step="1" value="10" />
        </div>
        <div class="readout-box"><div class="r-label">Event Horizon (R_s = 2GM/c²)</div><div class="r-val" id="c12Rs">29.5 km</div></div>
      </div>
    `;
    document.getElementById("btnBohrModel").addEventListener("click", (e) => {
      e.target.classList.add("active");
      document.getElementById("btnBHModel").classList.remove("active");
      loadBlenderGLB(grade.modelUrl, [0, 5.2, 12.0], [0, 0, 0]);
    });
    document.getElementById("btnBHModel").addEventListener("click", (e) => {
      e.target.classList.add("active");
      document.getElementById("btnBohrModel").classList.remove("active");
      loadBlenderGLB(grade.altModelUrl, [0, 7.5, 16.5], [0, -0.5, 0]);
    });
    const niEl = document.getElementById("c12Ni"), nfEl = document.getElementById("c12Nf");
    const levelY = { 1: 105, 2: 65, 3: 44, 4: 30, 5: 20 };
    function updBohr() {
      const ni = Number(niEl.value), nf = Number(nfEl.value);
      let arrowSvg = "";
      if (ni <= nf) {
        document.getElementById("c12E").textContent = "Absorb Energy";
        document.getElementById("c12L").textContent = "Choose nᵢ > n_f";
      } else {
        const dE = 13.6 * (1 / (nf * nf) - 1 / (ni * ni));
        const lam = 1240 / dE;
        const col = lam < 380 ? "#a78bfa" : lam < 495 ? "#38bdf8" : lam < 590 ? "#22c55e" : lam <= 750 ? "#ef4444" : "#f59e0b";
        const band = lam < 380 ? "UV" : lam < 495 ? "Blue/Cyan" : lam < 590 ? "Green" : lam <= 750 ? "Red" : "IR";
        document.getElementById("c12E").textContent = `${dE.toFixed(2)} eV`;
        document.getElementById("c12L").textContent = `${lam.toFixed(0)} nm (${band})`;
        arrowSvg = `<line x1="170" y1="${levelY[ni]}" x2="170" y2="${levelY[nf]}" stroke="${col}" stroke-width="3" />
                    <circle cx="170" cy="${levelY[nf]}" r="4" fill="${col}" />`;
      }
      const lines = [1, 2, 3, 4, 5].map((n) => {
        const e = (-13.6 / (n * n)).toFixed(2);
        return `<line x1="40" y1="${levelY[n]}" x2="250" y2="${levelY[n]}" stroke="#475569" />
                <text x="260" y="${levelY[n] + 3}" fill="#cbd5e1" font-size="9">n=${n} (${e} eV)</text>`;
      }).join("");
      document.getElementById("c12Svg").innerHTML = lines + arrowSvg;
    }
    updBohr();
    niEl.addEventListener("change", updBohr);
    nfEl.addEventListener("change", updBohr);
    const bhM = document.getElementById("c12BHMass");
    bhM.addEventListener("input", () => {
      const m = Number(bhM.value);
      document.getElementById("c12MVal").textContent = `${m} M☉`;
      document.getElementById("c12Rs").textContent = `${(2.95 * m).toFixed(1)} km`;
    });
  }
}

function renderPlanetCreatorLab() {
  const pc = state.planetCreator;
  const gSurf = 9.81 * pc.densityRel * pc.radiusRe;
  const vEsc = 11.186 * Math.sqrt(pc.densityRel * pc.radiusRe * pc.radiusRe);

  labContainer.innerHTML = `
    <div class="lab-card">
      <h3>Describe Your Planet (Text Prompt)</h3>
      <form id="pcPromptForm" style="display:flex;gap:6px;margin-bottom:8px">
        <input id="pcPromptInput" class="text-prompt-input" style="flex:1" type="text" value="${pc.prompt}" />
        <button class="ctrl-btn primary" type="submit">Generate</button>
      </form>
      <div class="pill-btn-row">
        <button class="mini-pill-btn ${pc.biome === "terrestrial" ? "active" : ""}" data-biome="terrestrial" type="button">Rocky Earth</button>
        <button class="mini-pill-btn ${pc.biome === "lava" ? "active" : ""}" data-biome="lava" type="button">Lava World</button>
        <button class="mini-pill-btn ${pc.biome === "ice" ? "active" : ""}" data-biome="ice" type="button">Ice World</button>
        <button class="mini-pill-btn ${pc.biome === "gas" ? "active" : ""}" data-biome="gas" type="button">Gas Giant</button>
      </div>
    </div>
    <div class="lab-card">
      <h3>Customize Physics & Atmosphere</h3>
      <div class="slider-row">
        <label><span>Planet Radius (R)</span><span id="pcRVal">${pc.radiusRe.toFixed(2)} R⊕</span></label>
        <input id="pcR" type="range" min="0.4" max="2.5" step="0.05" value="${pc.radiusRe}" />
      </div>
      <div class="slider-row">
        <label><span>Bulk Density (ρ)</span><span id="pcDVal">${pc.densityRel.toFixed(2)} ρ⊕</span></label>
        <input id="pcD" type="range" min="0.2" max="2.0" step="0.05" value="${pc.densityRel}" />
      </div>
      <div class="slider-row">
        <label><span>Axial Tilt</span><span id="pcTVal">${pc.tiltDeg.toFixed(1)}°</span></label>
        <input id="pcT" type="range" min="0" max="98" step="1" value="${pc.tiltDeg}" />
      </div>
      <div class="slider-row">
        <label><span>Atmosphere Glow</span><span id="pcAVal">${Math.round(pc.atmoOpacity * 100)}%</span></label>
        <input id="pcA" type="range" min="0" max="0.7" step="0.05" value="${pc.atmoOpacity}" />
      </div>
      <div class="pill-btn-row" style="margin-bottom:10px">
        <button id="pcRingToggle" class="mini-pill-btn ${pc.hasRings ? "active" : ""}" type="button">Planetary Rings: ${pc.hasRings ? "ON" : "OFF"}</button>
      </div>
      <div class="readout-grid">
        <div class="readout-box"><div class="r-label">Surface Gravity</div><div class="r-val" id="pcGOut">${gSurf.toFixed(2)} m/s²</div></div>
        <div class="readout-box"><div class="r-label">Escape Velocity</div><div class="r-val" id="pcVOut">${vEsc.toFixed(2)} km/s</div></div>
      </div>
    </div>
  `;

  document.getElementById("pcPromptForm").addEventListener("submit", (e) => {
    e.preventDefault();
    applyPlanetPrompt(document.getElementById("pcPromptInput").value);
    addXP(10);
    renderPlanetCreatorLab();
  });
  document.querySelectorAll("[data-biome]").forEach((btn) => {
    btn.addEventListener("click", () => {
      pc.biome = btn.dataset.biome;
      syncPlanetCreator3D();
      renderPlanetCreatorLab();
    });
  });
  function updateReadouts() {
    const g = 9.81 * pc.densityRel * pc.radiusRe;
    const v = 11.186 * Math.sqrt(pc.densityRel * pc.radiusRe * pc.radiusRe);
    document.getElementById("pcGOut").textContent = `${g.toFixed(2)} m/s²`;
    document.getElementById("pcVOut").textContent = `${v.toFixed(2)} km/s`;
  }
  document.getElementById("pcR").addEventListener("input", (e) => {
    pc.radiusRe = parseFloat(e.target.value);
    document.getElementById("pcRVal").textContent = `${pc.radiusRe.toFixed(2)} R⊕`;
    syncPlanetCreator3D();
    updateReadouts();
  });
  document.getElementById("pcD").addEventListener("input", (e) => {
    pc.densityRel = parseFloat(e.target.value);
    document.getElementById("pcDVal").textContent = `${pc.densityRel.toFixed(2)} ρ⊕`;
    updateReadouts();
  });
  document.getElementById("pcT").addEventListener("input", (e) => {
    pc.tiltDeg = parseFloat(e.target.value);
    document.getElementById("pcTVal").textContent = `${pc.tiltDeg.toFixed(1)}°`;
    syncPlanetCreator3D();
  });
  document.getElementById("pcA").addEventListener("input", (e) => {
    pc.atmoOpacity = parseFloat(e.target.value);
    document.getElementById("pcAVal").textContent = `${Math.round(pc.atmoOpacity * 100)}%`;
    syncPlanetCreator3D();
  });
  document.getElementById("pcRingToggle").addEventListener("click", () => {
    pc.hasRings = !pc.hasRings;
    syncPlanetCreator3D();
    renderPlanetCreatorLab();
  });
}

// ============================================================================
// UNIQUE FEATURE: Physics Arcade (4 Playable CBSE Challenge Missions)
// ============================================================================
const ARCADE_MISSIONS = [
  {
    id: "m_pendulum",
    title: "Mission 1 (Class 7): Tune the Pendulum Clock",
    goal: "Set string length L so the Earth pendulum (g = 9.81 m/s²) ticks with Time Period T = 2.50 s (±0.12 s)!",
    formula: "T = 2π √(L / g)",
    type: "pendulum",
    targetT: 2.5,
  },
  {
    id: "m_lunar",
    title: "Mission 2 (Class 9): Lunar Probe Jump",
    goal: "On the Moon (g = 1.62 m/s²), launch the probe to reach a target height of 12.0 m (±1.0 m)!",
    formula: "h = v₀² / (2g)",
    type: "lunar",
    targetH: 12.0,
  },
  {
    id: "m_cannon",
    title: "Mission 3 (Class 11): Projectile Target Hit",
    goal: "Hit the cosmic landing pad at Range R = 80.0 m (±4.0 m) under Earth gravity (g = 9.81 m/s²)!",
    formula: "R = u² sin(2θ) / g",
    type: "cannon",
    targetR: 80.0,
  },
  {
    id: "m_photon",
    title: "Mission 4 (Class 12): Bohr Photon Sniper",
    goal: "Select the electron jump (nᵢ → n_f) that emits a Red Balmer H-alpha photon of λ = 656 nm!",
    formula: "ΔE = 13.6 (1/n_f² − 1/nᵢ²) eV",
    type: "photon",
    targetLam: 656,
  },
];

function selectPhysicsArcadeMode() {
  stopSpeech();
  clearCurrent3DModel();
  state.activeGradeId = "physics_arcade";
  state.arcade.active = true;
  renderNav();
  set3DViewportVisible(false);
  resizeRenderer();

  ncertTag.textContent = "ASTRION Arcade • Interactive Missions";
  chapterTitle.textContent = "CBSE Physics Arcade";
  chapterTagline.textContent = "Solve real physics equations to beat animated missions and earn +50 XP per challenge!";
  modelBadge.textContent = "Interactive Physics Arena";
  formulaHud.innerHTML = `<div class="formula-chip"><strong>Active Mission Formula</strong><span id="arcFormulaChip">${ARCADE_MISSIONS[state.arcade.missionIdx].formula}</span></div>`;

  conceptsList.innerHTML = ARCADE_MISSIONS.map((m, i) => `
    <div class="concept-card" style="border-left-color:#8b5cf6">
      <h3>${m.title} ${state.arcade.completed[m.id] ? "✓" : ""}</h3>
      <p>${m.goal}</p>
    </div>
  `).join("");
  solvedExampleCard.classList.add("hidden");
  examTipsCard.classList.add("hidden");
  funFactText.textContent = "Every Physics Arcade mission uses authentic NCERT formulas—calculate first, then test it live in the arena!";

  renderArcadeControls();
  drawArcadeIdle();
  switchTab("lab");
}

function drawArcadeIdle() {
  if (!state.arcade.active) return;
  const ctx = arcadeCanvas.getContext("2d");
  const w = arcadeCanvas.width, h = arcadeCanvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#061026";
  ctx.fillRect(0, 0, w, h);

  const m = ARCADE_MISSIONS[state.arcade.missionIdx];
  ctx.fillStyle = "#e2e8f0";
  ctx.font = "bold 18px Inter, sans-serif";
  ctx.fillText(m.title, 26, 92);
  ctx.fillStyle = "#94a3b8";
  ctx.font = "14px Inter, sans-serif";
  ctx.fillText(m.goal, 26, 118);

  if (m.type === "cannon") {
    ctx.strokeStyle = "#334155";
    ctx.beginPath();
    ctx.moveTo(40, h - 70);
    ctx.lineTo(w - 40, h - 70);
    ctx.stroke();
    ctx.fillStyle = "#38bdf8";
    ctx.fillRect(48, h - 92, 24, 22);
    const tx = 60 + (m.targetR / 120) * (w - 130);
    ctx.fillStyle = "#22c55e";
    ctx.fillRect(tx - 22, h - 76, 44, 10);
    ctx.fillStyle = "#bbf7d0";
    ctx.font = "12px monospace";
    ctx.fillText(`TARGET ${m.targetR}m`, tx - 38, h - 46);
  } else if (m.type === "lunar") {
    ctx.fillStyle = "#475569";
    ctx.fillRect(40, h - 55, w - 80, 14);
    const ty = h - 55 - (m.targetH / 20) * (h - 210);
    ctx.strokeStyle = "#22c55e";
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    ctx.moveTo(w * 0.25, ty);
    ctx.lineTo(w * 0.75, ty);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = "#86efac";
    ctx.font = "13px monospace";
    ctx.fillText(`TARGET ALTITUDE: ${m.targetH} m`, w * 0.5 - 85, ty - 10);
    ctx.fillStyle = "#f59e0b";
    ctx.beginPath();
    ctx.arc(w * 0.5, h - 68, 12, 0, Math.PI * 2);
    ctx.fill();
  } else if (m.type === "pendulum") {
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(w * 0.5, 145);
    ctx.lineTo(w * 0.5 + 80, 310);
    ctx.stroke();
    ctx.fillStyle = "#f59e0b";
    ctx.beginPath();
    ctx.arc(w * 0.5 + 80, 310, 18, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineWidth = 1;
  } else if (m.type === "photon") {
    const cx = w * 0.5, cy = h * 0.57;
    [44, 86, 130].forEach((r, idx) => {
      ctx.strokeStyle = "rgba(56,189,248,0.45)";
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fillStyle = "#94a3b8";
      ctx.font = "11px monospace";
      ctx.fillText(`n=${idx + 1}`, cx + r + 5, cy);
    });
    ctx.fillStyle = "#ef4444";
    ctx.beginPath();
    ctx.arc(cx, cy, 14, 0, Math.PI * 2);
    ctx.fill();
  }
}

function renderArcadeControls() {
  const m = ARCADE_MISSIONS[state.arcade.missionIdx];
  const chip = document.getElementById("arcFormulaChip");
  if (chip) chip.textContent = m.formula;

  const picker = `
    <div class="lab-card">
      <h3>Choose Physics Mission</h3>
      <div class="pill-btn-row">
        ${ARCADE_MISSIONS.map((mis, idx) => `<button class="mini-pill-btn ${idx === state.arcade.missionIdx ? "active" : ""}" data-midx="${idx}" type="button">M${idx + 1}${state.arcade.completed[mis.id] ? " ✓" : ""}</button>`).join("")}
      </div>
    </div>
  `;

  let body = "";
  if (m.type === "pendulum") {
    body = `
      <div class="lab-card">
        <h3>${m.title}</h3>
        <p style="font-size:0.82rem;color:#cbd5e1">${m.goal}</p>
        <div class="slider-row">
          <label><span>String Length (L)</span><span id="arcLVal">1.00 m</span></label>
          <input id="arcL" type="range" min="0.5" max="2.5" step="0.05" value="1.0" />
        </div>
        <button id="arcRunBtn" class="ctrl-btn primary" type="button" style="width:100%">Test Swing</button>
        <div id="arcResult" class="quiz-explain" style="margin-top:10px"></div>
      </div>
    `;
  } else if (m.type === "lunar") {
    body = `
      <div class="lab-card">
        <h3>${m.title}</h3>
        <p style="font-size:0.82rem;color:#cbd5e1">${m.goal}</p>
        <div class="slider-row">
          <label><span>Launch Velocity (v₀)</span><span id="arcV0Val">5.0 m/s</span></label>
          <input id="arcV0" type="range" min="2.0" max="10.0" step="0.1" value="5.0" />
        </div>
        <button id="arcRunBtn" class="ctrl-btn primary" type="button" style="width:100%">Launch Lunar Probe</button>
        <div id="arcResult" class="quiz-explain" style="margin-top:10px"></div>
      </div>
    `;
  } else if (m.type === "cannon") {
    body = `
      <div class="lab-card">
        <h3>${m.title}</h3>
        <p style="font-size:0.82rem;color:#cbd5e1">${m.goal}</p>
        <div class="slider-row">
          <label><span>Speed (u)</span><span id="arcUVal">25 m/s</span></label>
          <input id="arcU" type="range" min="15" max="40" step="1" value="25" />
        </div>
        <div class="slider-row">
          <label><span>Angle (θ)</span><span id="arcThVal">45°</span></label>
          <input id="arcTh" type="range" min="15" max="75" step="1" value="45" />
        </div>
        <button id="arcRunBtn" class="ctrl-btn primary" type="button" style="width:100%">Fire Cannon</button>
        <div id="arcResult" class="quiz-explain" style="margin-top:10px"></div>
      </div>
    `;
  } else if (m.type === "photon") {
    body = `
      <div class="lab-card">
        <h3>${m.title}</h3>
        <p style="font-size:0.82rem;color:#cbd5e1">${m.goal}</p>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px">
          <div class="slider-row"><label><span>From nᵢ</span></label><select id="arcNi"><option value="2">2</option><option value="3">3</option><option value="4" selected>4</option><option value="5">5</option></select></div>
          <div class="slider-row"><label><span>To n_f</span></label><select id="arcNf"><option value="1" selected>1</option><option value="2">2</option><option value="3">3</option></select></div>
        </div>
        <button id="arcRunBtn" class="ctrl-btn primary" type="button" style="width:100%">Trigger Electron Jump</button>
        <div id="arcResult" class="quiz-explain" style="margin-top:10px"></div>
      </div>
    `;
  }

  labContainer.innerHTML = picker + body;
  document.querySelectorAll("[data-midx]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.arcade.missionIdx = Number(btn.dataset.midx);
      if (state.arcade.animRaf) cancelAnimationFrame(state.arcade.animRaf);
      renderArcadeControls();
      drawArcadeIdle();
    });
  });

  if (m.type === "pendulum") {
    const lEl = document.getElementById("arcL");
    lEl.addEventListener("input", () => (document.getElementById("arcLVal").textContent = `${parseFloat(lEl.value).toFixed(2)} m`));
    document.getElementById("arcRunBtn").addEventListener("click", () => runArcadeMission(m, { L: parseFloat(lEl.value) }));
  } else if (m.type === "lunar") {
    const vEl = document.getElementById("arcV0");
    vEl.addEventListener("input", () => (document.getElementById("arcV0Val").textContent = `${parseFloat(vEl.value).toFixed(1)} m/s`));
    document.getElementById("arcRunBtn").addEventListener("click", () => runArcadeMission(m, { v0: parseFloat(vEl.value) }));
  } else if (m.type === "cannon") {
    const uEl = document.getElementById("arcU"), tEl = document.getElementById("arcTh");
    uEl.addEventListener("input", () => (document.getElementById("arcUVal").textContent = `${uEl.value} m/s`));
    tEl.addEventListener("input", () => (document.getElementById("arcThVal").textContent = `${tEl.value}°`));
    document.getElementById("arcRunBtn").addEventListener("click", () => runArcadeMission(m, { u: parseFloat(uEl.value), deg: parseFloat(tEl.value) }));
  } else if (m.type === "photon") {
    document.getElementById("arcRunBtn").addEventListener("click", () => {
      runArcadeMission(m, { ni: Number(document.getElementById("arcNi").value), nf: Number(document.getElementById("arcNf").value) });
    });
  }
}

function completeArcadeMission(m, msg) {
  const res = document.getElementById("arcResult");
  if (!state.arcade.completed[m.id]) {
    state.arcade.completed[m.id] = true;
    localStorage.setItem("astrion_missions", JSON.stringify(state.arcade.completed));
    addXP(50);
    res.innerHTML = `<span style="color:#4ade80;font-weight:800">MISSION COMPLETE! (+50 XP)</span> ${msg}`;
    renderArcadeControls();
  } else {
    res.innerHTML = `<span style="color:#4ade80;font-weight:800">GREAT SHOT!</span> ${msg}`;
  }
}

function runArcadeMission(m, params) {
  const res = document.getElementById("arcResult");
  const ctx = arcadeCanvas.getContext("2d");
  const w = arcadeCanvas.width, h = arcadeCanvas.height;
  if (state.arcade.animRaf) cancelAnimationFrame(state.arcade.animRaf);

  if (m.type === "pendulum") {
    const T = 2 * Math.PI * Math.sqrt(params.L / 9.81);
    const win = Math.abs(T - m.targetT) <= 0.12;
    let start = performance.now();
    const step = (now) => {
      const elapsed = (now - start) / 1000;
      drawArcadeIdle();
      const ang = 0.48 * Math.cos((2 * Math.PI * elapsed) / T);
      const lenPx = 90 + params.L * 65;
      const bx = w * 0.5 + lenPx * Math.sin(ang);
      const by = 145 + lenPx * Math.cos(ang);
      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(w * 0.5, 145);
      ctx.lineTo(bx, by);
      ctx.stroke();
      ctx.fillStyle = win ? "#22c55e" : "#f59e0b";
      ctx.beginPath();
      ctx.arc(bx, by, 18, 0, Math.PI * 2);
      ctx.fill();
      if (elapsed < 4.0 && state.arcade.active) state.arcade.animRaf = requestAnimationFrame(step);
    };
    state.arcade.animRaf = requestAnimationFrame(step);
    if (win) completeArcadeMission(m, `Your pendulum ticked at T = ${T.toFixed(2)} s!`);
    else res.innerHTML = `<span style="color:#fca5a5">Measured T = ${T.toFixed(2)} s (Target: 2.50 s). Hint: L ≈ 1.55 m!</span>`;
  } else if (m.type === "lunar") {
    const peak = (params.v0 * params.v0) / (2 * 1.62);
    const win = Math.abs(peak - m.targetH) <= 1.0;
    const tTotal = (2 * params.v0) / 1.62;
    let start = performance.now();
    const step = (now) => {
      const t = Math.min(tTotal, ((now - start) / 1000) * 2.2);
      drawArcadeIdle();
      const curH = Math.max(0, params.v0 * t - 0.5 * 1.62 * t * t);
      const py = h - 68 - (curH / 20) * (h - 210);
      ctx.fillStyle = win ? "#22c55e" : "#f59e0b";
      ctx.beginPath();
      ctx.arc(w * 0.5, py, 13, 0, Math.PI * 2);
      ctx.fill();
      if (t < tTotal && state.arcade.active) state.arcade.animRaf = requestAnimationFrame(step);
    };
    state.arcade.animRaf = requestAnimationFrame(step);
    if (win) completeArcadeMission(m, `Reached peak height ${peak.toFixed(2)} m!`);
    else res.innerHTML = `<span style="color:#fca5a5">Peak = ${peak.toFixed(2)} m (Target: 12.0 m). Hint: v₀ = √(2 × 1.62 × 12) ≈ 6.2 m/s!</span>`;
  } else if (m.type === "cannon") {
    const rad = (params.deg * Math.PI) / 180;
    const g = 9.81;
    const R = (params.u * params.u * Math.sin(2 * rad)) / g;
    const win = Math.abs(R - m.targetR) <= 4.0;
    const tTotal = (2 * params.u * Math.sin(rad)) / g;
    let start = performance.now();
    const trail = [];
    const step = (now) => {
      const t = Math.min(tTotal, ((now - start) / 1000) * 1.8);
      drawArcadeIdle();
      const x = params.u * Math.cos(rad) * t;
      const y = Math.max(0, params.u * Math.sin(rad) * t - 0.5 * g * t * t);
      const px = 60 + (x / 120) * (w - 130);
      const py = h - 76 - (y / 65) * (h - 220);
      trail.push([px, py]);
      ctx.strokeStyle = "#f59e0b";
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      trail.forEach(([tx, ty], i) => (i === 0 ? ctx.moveTo(tx, ty) : ctx.lineTo(tx, ty)));
      ctx.stroke();
      ctx.fillStyle = win ? "#22c55e" : "#ef4444";
      ctx.beginPath();
      ctx.arc(px, py, 8, 0, Math.PI * 2);
      ctx.fill();
      if (t < tTotal && state.arcade.active) state.arcade.animRaf = requestAnimationFrame(step);
    };
    state.arcade.animRaf = requestAnimationFrame(step);
    if (win) completeArcadeMission(m, `Direct hit at R = ${R.toFixed(1)} m!`);
    else res.innerHTML = `<span style="color:#fca5a5">Landed at ${R.toFixed(1)} m (Target: 80.0 m). Try u = 28 m/s at θ = 45°!</span>`;
  } else if (m.type === "photon") {
    if (params.ni <= params.nf) {
      res.innerHTML = `<span style="color:#fca5a5">Electron must drop from higher nᵢ to lower n_f!</span>`;
      return;
    }
    const dE = 13.6 * (1 / (params.nf * params.nf) - 1 / (params.ni * params.ni));
    const lam = Math.round(1240 / dE);
    const win = params.ni === 3 && params.nf === 2;
    drawArcadeIdle();
    const cx = w * 0.5, cy = h * 0.57;
    ctx.strokeStyle = win ? "#ef4444" : "#38bdf8";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(cx + 130, cy);
    ctx.lineTo(cx + 86, cy);
    ctx.stroke();
    ctx.fillStyle = win ? "#ef4444" : "#38bdf8";
    ctx.font = "bold 14px monospace";
    ctx.fillText(`EMITTED λ = ${lam} nm`, cx + 100, cy - 18);
    if (win) completeArcadeMission(m, `n=3 → n=2 emitted ${lam} nm Red H-alpha photon!`);
    else res.innerHTML = `<span style="color:#fca5a5">Emitted ${lam} nm (Balmer Red H-alpha is nᵢ = 3 → n_f = 2).</span>`;
  }
}

// ============================================================================
// Upgraded 15-Question CBSE Quiz Engine
// ============================================================================
function renderQuizForGrade(grade) {
  const total = grade.quiz.length;
  let answeredCount = 0;
  let correctCount = 0;
  grade.quiz.forEach((item, idx) => {
    const ans = state.answeredQuizzes[`${grade.id}_q${idx}`];
    if (ans !== undefined) {
      answeredCount++;
      if (ans === item.answer) correctCount++;
    }
  });
  const pct = Math.round((answeredCount / total) * 100);

  quizContainer.innerHTML = `
    <div class="quiz-toolbar">
      <div class="quiz-stats-row">
        <span>Progress: ${answeredCount} / ${total} (${correctCount} Correct)</span>
        <span style="color:#5eead4">Streak: ${state.streak}</span>
      </div>
      <div class="quiz-progress-track">
        <div class="quiz-progress-fill" style="width:${pct}%"></div>
      </div>
      <div class="pill-btn-row">
        <button id="qModeAll" class="mini-pill-btn ${state.quizMode === "all" ? "active" : ""}" type="button">All ${total} Questions</button>
        <button id="qModeCard" class="mini-pill-btn ${state.quizMode === "flashcard" ? "active" : ""}" type="button">One-by-One Challenge</button>
        <button id="qResetBtn" class="mini-pill-btn" type="button" style="margin-left:auto">Reset Quiz</button>
      </div>
    </div>
    <div id="quizCardsHost"></div>
  `;

  document.getElementById("qModeAll").addEventListener("click", () => {
    state.quizMode = "all";
    renderQuizForGrade(grade);
  });
  document.getElementById("qModeCard").addEventListener("click", () => {
    state.quizMode = "flashcard";
    state.flashcardIdx = Math.min(state.flashcardIdx, total - 1);
    renderQuizForGrade(grade);
  });
  document.getElementById("qResetBtn").addEventListener("click", () => {
    grade.quiz.forEach((_, idx) => delete state.answeredQuizzes[`${grade.id}_q${idx}`]);
    state.flashcardIdx = 0;
    state.streak = 0;
    renderQuizForGrade(grade);
  });

  const host = document.getElementById("quizCardsHost");
  const indices = state.quizMode === "flashcard" ? [state.flashcardIdx] : grade.quiz.map((_, i) => i);

  indices.forEach((qIdx) => {
    const item = grade.quiz[qIdx];
    const key = `${grade.id}_q${qIdx}`;
    const prevChoice = state.answeredQuizzes[key];

    const card = document.createElement("div");
    card.className = "quiz-card";
    card.innerHTML = `
      <div class="quiz-meta">
        <span class="quiz-tag">${item.topic || "CBSE"}</span>
        <span class="quiz-tag diff">${item.difficulty || "Concept"}</span>
        ${prevChoice !== undefined ? `<button class="mini-pill-btn retry-q-btn" type="button" style="margin-left:auto;padding:2px 8px;font-size:0.7rem">Retry</button>` : ""}
      </div>
      <div class="quiz-q">${qIdx + 1}. ${item.q}</div>
      <div class="quiz-opts"></div>
      <div class="quiz-explain ${prevChoice === undefined ? "hidden" : ""}">${item.explain}</div>
    `;
    const optsDiv = card.querySelector(".quiz-opts");
    const retryBtn = card.querySelector(".retry-q-btn");
    if (retryBtn) {
      retryBtn.addEventListener("click", () => {
        delete state.answeredQuizzes[key];
        renderQuizForGrade(grade);
      });
    }

    item.options.forEach((optText, oIdx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "quiz-opt";
      btn.textContent = optText;
      if (prevChoice !== undefined) {
        if (oIdx === item.answer && (prevChoice === item.answer || oIdx === prevChoice)) {
          btn.classList.add("correct");
        } else if (oIdx === item.answer) {
          btn.classList.add("correct");
        } else if (oIdx === prevChoice) {
          btn.classList.add("wrong");
        }
      }
      btn.addEventListener("click", () => {
        if (state.answeredQuizzes[key] === oIdx) {
          // Clicking the currently selected option again clears it so user can retry cleanly
          delete state.answeredQuizzes[key];
          renderQuizForGrade(grade);
          return;
        }
        state.answeredQuizzes[key] = oIdx;
        if (oIdx === item.answer) {
          state.streak += 1;
          if (!state.rewardedQuizzes[key]) {
            state.rewardedQuizzes[key] = true;
            localStorage.setItem("astrion_rewarded", JSON.stringify(state.rewardedQuizzes));
            addXP(state.streak >= 3 ? 35 : 25);
          }
        } else {
          state.streak = 0;
        }
        renderQuizForGrade(grade);
      });
      optsDiv.appendChild(btn);
    });
    host.appendChild(card);
  });

  if (state.quizMode === "flashcard") {
    const navRow = document.createElement("div");
    navRow.className = "pill-btn-row";
    navRow.innerHTML = `
      <button id="fcPrev" class="mini-pill-btn" type="button" ${state.flashcardIdx === 0 ? "disabled" : ""}>← Previous</button>
      <span style="font-size:0.8rem;color:#94a3b8;align-self:center;margin:0 auto">Question ${state.flashcardIdx + 1} of ${total}</span>
      <button id="fcNext" class="mini-pill-btn" type="button" ${state.flashcardIdx >= total - 1 ? "disabled" : ""}>Next →</button>
    `;
    host.appendChild(navRow);
    document.getElementById("fcPrev").addEventListener("click", () => {
      state.flashcardIdx = Math.max(0, state.flashcardIdx - 1);
      renderQuizForGrade(grade);
    });
    document.getElementById("fcNext").addEventListener("click", () => {
      state.flashcardIdx = Math.min(total - 1, state.flashcardIdx + 1);
      renderQuizForGrade(grade);
    });
  }
}

// ============================================================================
// Tabs, Viewer Controls & Space Assistant
// ============================================================================
function switchTab(tabName) {
  state.activeTab = tabName;
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
  document.getElementById("tabLearn").classList.toggle("hidden", tabName !== "learn");
  document.getElementById("tabLab").classList.toggle("hidden", tabName !== "lab");
  document.getElementById("tabQuiz").classList.toggle("hidden", tabName !== "quiz");
}

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

playPauseBtn.addEventListener("click", () => {
  state.isPlaying = !state.isPlaying;
  playPauseBtn.textContent = state.isPlaying ? "Pause" : "Play";
});

speedSlider.addEventListener("input", () => {
  state.speed = parseFloat(speedSlider.value);
  speedVal.textContent = `${state.speed.toFixed(1)}×`;
});

autoRotateBtn.addEventListener("click", () => {
  state.autoRotate = !state.autoRotate;
  autoRotateBtn.textContent = `Auto-Orbit: ${state.autoRotate ? "On" : "Off"}`;
});

resetCamBtn.addEventListener("click", () => {
  if (state.activeGradeId === "planet_creator") {
    setCameraView([0, 3.2, 10.5], [0, 0, 0]);
  } else {
    const grade = state.curriculum.grades.find((g) => g.id === state.activeGradeId);
    if (grade) setCameraView(grade.cameraPos, grade.cameraTarget);
  }
});

toggleAssistantBtn.addEventListener("click", () => assistantDrawer.classList.toggle("hidden"));
closeAssistantBtn.addEventListener("click", () => assistantDrawer.classList.add("hidden"));

function askAssistant(queryText) {
  const userMsg = document.createElement("div");
  userMsg.className = "msg user";
  userMsg.textContent = queryText;
  assistantMessages.appendChild(userMsg);

  const lower = queryText.toLowerCase();
  const qaList = state.curriculum.assistantQA;
  const best = qaList.find((item) => item.keywords.some((kw) => lower.includes(kw)));
  const reply = best
    ? best.answer
    : "Great question! Try exploring the Textbook Notes above, or ask about eclipses, pendulums, gravity, prisms, Ohm's law, echo, magnets, projectile 45°, Bohr orbits, or black holes.";

  const botMsg = document.createElement("div");
  botMsg.className = "msg bot";
  botMsg.textContent = reply;
  assistantMessages.appendChild(botMsg);
  assistantMessages.scrollTop = assistantMessages.scrollHeight;
}

assistantForm.addEventListener("submit", (e) => {
  e.preventDefault();
  const txt = assistantInput.value.trim();
  if (!txt) return;
  assistantInput.value = "";
  askAssistant(txt);
});

// ============================================================================
// Bootstrap
// ============================================================================
async function init() {
  renderXP();
  const res = await fetch("./data/cbse_curriculum.json");
  state.curriculum = await res.json();

  assistantChips.innerHTML = state.curriculum.assistantQA
    .slice(0, 5)
    .map((qa) => `<button class="chip-q" type="button">${qa.question}</button>`)
    .join("");
  assistantChips.querySelectorAll(".chip-q").forEach((btn) => {
    btn.addEventListener("click", () => askAssistant(btn.textContent));
  });

  selectGrade("class6");
}

init();
