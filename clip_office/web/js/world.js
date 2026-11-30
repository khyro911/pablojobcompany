// World: renderer, rooms, walls, furniture, live screens, walking grid.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CSS2DRenderer, CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { CATALOG } from './catalog.js';

export const W = { items: new Map(), walls: new Map(), layout: null, agents: {}, state: null, clips: [] };
const MODELS = '/static/models/';

// ------------------------------------------------------------------ renderer
const host = document.getElementById('scene');
export const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.6));
renderer.setSize(host.clientWidth, host.clientHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.outputColorSpace = THREE.SRGBColorSpace;
host.appendChild(renderer.domElement);
export const labels = new CSS2DRenderer();
labels.setSize(host.clientWidth, host.clientHeight);
Object.assign(labels.domElement.style, { position: 'absolute', top: '0', left: '0', pointerEvents: 'none' });
host.appendChild(labels.domElement);

export const scene = new THREE.Scene();
scene.background = new THREE.Color(0x161922);
scene.fog = new THREE.Fog(0x161922, 55, 95);
export const camera = new THREE.PerspectiveCamera(36, host.clientWidth / host.clientHeight, 0.1, 250);
export const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI * 0.47;
controls.minDistance = 4; controls.maxDistance = 70;
export const VIEWS = {
  overview: [[17, 30, 34], [0, 0, -1]],
  reception: [[-6, 11, 20], [-12, 0, 6]], work: [[-2, 13, 9], [-8, 0, -7]], theater: [[14, 9, 7], [10.5, 1.2, -8]],
  outputs: [[17, 10, 17], [10, 0, 5]], lounge: [[3, 9, 17], [-1.5, 0, 6]],
};
camera.position.set(...VIEWS.overview[0]); controls.target.set(...VIEWS.overview[1]); controls.update();
let fly = null;
export function flyTo(name) {
  const v = VIEWS[name]; if (!v) return;
  fly = { t: 0, p0: camera.position.clone(), t0: controls.target.clone(), p1: new THREE.Vector3(...v[0]), t1: new THREE.Vector3(...v[1]) };
}
export function updateFly(dt) {
  if (!fly) return;
  fly.t = Math.min(1, fly.t + dt / 0.9);
  const e = fly.t < 0.5 ? 2 * fly.t * fly.t : 1 - Math.pow(-2 * fly.t + 2, 2) / 2;
  camera.position.lerpVectors(fly.p0, fly.p1, e); controls.target.lerpVectors(fly.t0, fly.t1, e);
  if (fly.t >= 1) fly = null;
}

scene.add(new THREE.HemisphereLight(0xfff4e6, 0x5e5246, 1.25));
const sun = new THREE.DirectionalLight(0xffe2b8, 2.0);
sun.position.set(12, 26, 14); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -22, right: 22, top: 17, bottom: -17, near: 1, far: 80 });
sun.shadow.bias = -0.0006; scene.add(sun);
const fill = new THREE.DirectionalLight(0x9ec5ff, 0.5); fill.position.set(-14, 9, -8); scene.add(fill);

// ------------------------------------------------------------------ helpers
export const M = (c, o = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.75, ...o });
export function box(w, h, d, mat, x = 0, y = 0, z = 0, parent) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat.isMaterial ? mat : M(mat));
  m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; (parent || scene).add(m); return m;
}
export function cyl(rt, rb, h, mat, x = 0, y = 0, z = 0, parent, seg = 18) {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), mat.isMaterial ? mat : M(mat));
  m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; (parent || scene).add(m); return m;
}
export function canvasTex(w, h, draw) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  t.redraw = (...a) => { draw(c.getContext('2d'), w, h, ...a); t.needsUpdate = true; };
  t.redraw(); return t;
}
export const rand = (a, b) => a + Math.random() * (b - a);
export const pick = a => a[Math.floor(Math.random() * a.length)];
export function localToWorld(item, lx, lz) {
  const c = Math.cos(item.rot || 0), s = Math.sin(item.rot || 0);
  return new THREE.Vector3(item.x + lx * c + lz * s, 0, item.z - lx * s + lz * c);
}

// ------------------------------------------------------------------ model loading
const loader = new GLTFLoader();
const cache = new Map();
export function loadGLB(path) {
  if (!cache.has(path)) cache.set(path, loader.loadAsync(MODELS + path + '.glb').catch(e => { console.warn('model failed', path, e); return null; }));
  return cache.get(path);
}
/** Static furniture: centred on X/Z, bottom on the floor, scaled. */
export async function furniture(path, scale = 2, tint = null) {
  const g = await loadGLB(path); const wrap = new THREE.Group();
  if (!g) { box(0.5, 0.5, 0.5, 0xff00ff, 0, 0.25, 0, wrap); return wrap; }
  const o = g.scene.clone(true); o.scale.setScalar(scale);
  const b = new THREE.Box3().setFromObject(o), c = b.getCenter(new THREE.Vector3());
  o.position.set(-c.x, -b.min.y, -c.z);
  o.traverse(m => { if (m.isMesh) { m.castShadow = true; m.receiveShadow = true;
    if (tint) { m.material = m.material.clone(); if ((m.material.color.r + m.material.color.g + m.material.color.b) > 1.2) m.material.color.setHex(tint); } } });
  wrap.add(o); wrap.userData.size = b.getSize(new THREE.Vector3());
  return wrap;
}

// ------------------------------------------------------------------ floors
const FLOORS = {
  wood: (g, w, h) => planks(g, w, h, [185, 139, 94]), wood2: (g, w, h) => planks(g, w, h, [204, 168, 120]),
  tiles: (g, w, h) => { g.fillStyle = '#d9dde3'; g.fillRect(0, 0, w, h); g.strokeStyle = '#b9bec7'; g.lineWidth = 3;
    for (let i = 0; i <= w; i += 128) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i, h); g.stroke(); g.beginPath(); g.moveTo(0, i); g.lineTo(w, i); g.stroke(); } },
  marble: (g, w, h) => { g.fillStyle = '#ece8e1'; g.fillRect(0, 0, w, h); g.strokeStyle = 'rgba(150,140,130,.25)'; g.lineWidth = 2;
    for (let i = 0; i < 26; i++) { g.beginPath(); let x = Math.random() * w, y = Math.random() * h; g.moveTo(x, y);
      for (let k = 0; k < 6; k++) { x += rand(-90, 90); y += rand(-90, 90); g.lineTo(x, y); } g.stroke(); }
    g.strokeStyle = 'rgba(120,110,100,.25)'; for (let i = 0; i <= w; i += 256) { g.strokeRect(i, 0, 256, h); } },
  cinema: (g, w, h) => { g.fillStyle = '#4a1418'; g.fillRect(0, 0, w, h); g.fillStyle = 'rgba(255,200,80,.10)';
    for (let y = 0; y < h; y += 64) for (let x = (y / 64 % 2) * 32; x < w; x += 64) { g.beginPath(); g.arc(x, y, 6, 0, 7); g.fill(); } },
};
function planks(g, w, h, [r, gg, b]) {
  g.fillStyle = `rgb(${r},${gg},${b})`; g.fillRect(0, 0, w, h);
  for (let y = 0, row = 0; y < h; y += 64, row++) {
    let x = (row % 3) * -120;
    while (x < w) { const L = 260 + Math.random() * 180, s = 0.86 + Math.random() * 0.22;
      g.fillStyle = `rgb(${r * s | 0},${gg * s | 0},${b * s | 0})`; g.fillRect(x + 1, y + 1, L - 2, 62);
      g.strokeStyle = 'rgba(70,45,25,.3)'; g.strokeRect(x + 0.5, y + 0.5, L - 1, 63); x += L; }
  }
}
const floorTex = {};
function floorMat(kind) {
  if (!floorTex[kind]) { const t = canvasTex(1024, 1024, FLOORS[kind] || FLOORS.wood); t.wrapS = t.wrapT = THREE.RepeatWrapping; floorTex[kind] = t; }
  return new THREE.MeshStandardMaterial({ map: floorTex[kind], roughness: kind === 'cinema' ? 1 : 0.6 });
}

// ------------------------------------------------------------------ static room (floor + zones + walls)
const roomGroup = new THREE.Group(); scene.add(roomGroup);
const zoneLabels = [];
export function buildRoom(layout) {
  roomGroup.clear(); zoneLabels.forEach(l => l.parent && l.parent.remove(l)); zoneLabels.length = 0;
  const f = layout.floor;
  box(f.x1 - f.x0 + 0.6, 0.3, f.z1 - f.z0 + 0.6, 0x2a2622, (f.x0 + f.x1) / 2, -0.16, (f.z0 + f.z1) / 2, roomGroup);
  for (const z of layout.zones) {
    const mat = floorMat(z.floor), w = z.x1 - z.x0, d = z.z1 - z.z0;
    const m = mat.clone(); m.map = mat.map.clone(); m.map.needsUpdate = true; m.map.repeat.set(w / 6, d / 6);
    const p = new THREE.Mesh(new THREE.PlaneGeometry(w, d), m); p.rotation.x = -Math.PI / 2; p.position.set(z.x0 + w / 2, 0.002, z.z0 + d / 2);
    p.receiveShadow = true; p.userData.floor = true; roomGroup.add(p);
    const el = document.createElement('div'); el.className = 'zone'; el.textContent = z.name;
    el.onclick = () => flyTo({ 'WORK AREA': 'work', THEATER: 'theater', OUTPUTS: 'outputs', RECEPTION: 'reception', LOUNGE: 'lounge' }[z.name]);
    const lab = new CSS2DObject(el); lab.position.set(z.x0 + w / 2, 2.9, z.z1 - 1.3); roomGroup.add(lab); zoneLabels.push(lab);
  }
  W.walls.forEach(w => w.mesh && w.mesh.parent && w.mesh.parent.remove(w.mesh)); W.walls.clear();
  for (const wl of layout.walls) addWallMesh(wl);
}
const skyTex = canvasTex(1024, 256, (g, w, h) => {
  const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, '#6fb7ff'); gr.addColorStop(1, '#ffd9a8'); g.fillStyle = gr; g.fillRect(0, 0, w, h);
  for (let x = 0; x < w;) { const bw = 30 + Math.random() * 60, bh = 60 + Math.random() * 150;
    g.fillStyle = `hsl(220,15%,${28 + Math.random() * 18}%)`; g.fillRect(x, h - bh, bw, bh); g.fillStyle = 'rgba(255,230,150,.55)';
    for (let yy = h - bh + 8; yy < h - 6; yy += 14) for (let xx = x + 5; xx < x + bw - 6; xx += 11) if (Math.random() < .4) g.fillRect(xx, yy, 5, 7);
    x += bw + 4; }
});
const WALL_MAT = { solid: M(0xEDE6DA), base: M(0xd9d2c5), frame: M(0x3a3f4b, { metalness: 0.4, roughness: 0.4 }),
  glass: new THREE.MeshStandardMaterial({ color: 0xcfe9ff, transparent: true, opacity: 0.16, roughness: 0.05, metalness: 0.1, depthWrite: false }),
  smoked: new THREE.MeshStandardMaterial({ color: 0x1b2030, transparent: true, opacity: 0.42, roughness: 0.1, depthWrite: false }) };
export function addWallMesh(wl) {
  const g = new THREE.Group(); g.userData.wall = wl.id;
  const dx = wl.x2 - wl.x1, dz = wl.z2 - wl.z1, L = Math.hypot(dx, dz);
  g.position.set((wl.x1 + wl.x2) / 2, 0, (wl.z1 + wl.z2) / 2); g.rotation.y = -Math.atan2(dz, dx);
  const kind = wl.kind || 'glass';
  if (kind === 'solid' || kind === 'window') {
    const H = 3.6;
    if (kind === 'window') {
      box(L, 1.1, 0.25, WALL_MAT.solid, 0, 0.55, 0, g); box(L, 0.6, 0.25, WALL_MAT.solid, 0, H - 0.3, 0, g);
      const n = Math.max(1, Math.floor(L / 4.6)), seg = L / n;
      for (let i = 0; i < n; i++) {
        const cx = -L / 2 + seg * (i + 0.5);
        const win = new THREE.Mesh(new THREE.PlaneGeometry(seg - 0.5, H - 1.7), new THREE.MeshBasicMaterial({ map: skyTex })); win.position.set(cx, 1.1 + (H - 1.7) / 2, -0.02); g.add(win);
        const win2 = win.clone(); win2.rotation.y = Math.PI; win2.position.z = 0.02; g.add(win2);
        box(0.5, H - 1.7, 0.27, WALL_MAT.solid, -L / 2 + seg * i + 0.25 - (i === 0 ? 0 : 0), 1.1 + (H - 1.7) / 2, 0, g);
      }
      box(0.5, H - 1.7, 0.27, WALL_MAT.solid, L / 2 - 0.25, 1.1 + (H - 1.7) / 2, 0, g);
    } else box(L, H, 0.25, WALL_MAT.solid, 0, H / 2, 0, g);
  } else {
    box(L, 0.9, 0.16, WALL_MAT.base, 0, 0.45, 0, g);
    const gl = new THREE.Mesh(new THREE.BoxGeometry(L, 1.7, 0.05), kind === 'smoked' ? WALL_MAT.smoked : WALL_MAT.glass); gl.position.y = 1.75; g.add(gl);
    box(L, 0.06, 0.1, WALL_MAT.frame, 0, 2.62, 0, g);
    for (let x = -L / 2; x <= L / 2 + 0.01; x += Math.max(1.2, L / Math.ceil(L / 2))) box(0.05, 1.7, 0.08, WALL_MAT.frame, x, 1.75, 0, g);
  }
  scene.add(g); W.walls.set(wl.id, { data: wl, mesh: g }); return g;
}

// ------------------------------------------------------------------ live textures
export function deskScreenTex() {
  return canvasTex(320, 180, (g, w, h, a) => {
    g.fillStyle = '#0b0d12'; g.fillRect(0, 0, w, h);
    if (!a) { g.fillStyle = '#334'; g.font = 'bold 18px Segoe UI'; g.fillText('PABLO JOB CO.', 100, 95); return; }
    g.fillStyle = a.color; g.fillRect(0, 0, w, 22); g.fillStyle = '#111'; g.font = 'bold 14px Consolas, monospace'; g.fillText(`${a.name} · ${a.role}`, 8, 16);
    g.font = '12px Consolas, monospace';
    const lines = (a.log || []).slice(-8);
    lines.forEach((l, i) => { g.fillStyle = i === lines.length - 1 ? '#FFE45C' : '#9EF0B5'; g.fillText(l.slice(9, 50), 8, 40 + i * 15); });
    g.fillStyle = '#222'; g.fillRect(8, h - 12, w - 16, 6); g.fillStyle = a.color; g.fillRect(8, h - 12, (w - 16) * (a.progress || 0) / 100, 6);
  });
}
function drawWhiteboard(g, w, h, wb) {
  g.fillStyle = '#FAF8F2'; g.fillRect(0, 0, w, h);
  g.fillStyle = '#1d3557'; g.font = 'bold 40px "Segoe Print","Comic Sans MS",cursive'; g.fillText('TODAY: ' + ((wb && wb.title) || 'waiting for a video…').slice(0, 32), 30, 60);
  if (!wb) return;
  let x = 30, y = 110; g.font = 'bold 22px "Segoe Print","Comic Sans MS",cursive';
  for (const s of wb.steps || []) {
    const t = (s.state === 'done' ? '✔ ' : s.state === 'doing' ? '▶ ' : '○ ') + s.name, tw = g.measureText(t).width + 16;
    if (x + tw > w - 20) { x = 30; y += 34; }
    g.fillStyle = s.state === 'done' ? '#2E9E4F' : s.state === 'doing' ? '#E08A00' : '#888'; g.fillText(t, x, y); x += tw;
  }
  g.font = '24px "Segoe Print","Comic Sans MS",cursive';
  (wb.clips || []).slice(0, 7).forEach((c, i) => { g.fillStyle = '#C62828'; g.fillText('#' + c.rank, 30, y + 54 + i * 40);
    g.fillStyle = '#222'; g.fillText(`${c.name.slice(0, 26)}  ${c.len}s  — ${c.state}`, 90, y + 54 + i * 40); });
}
export const wbTex = canvasTex(1024, 560, drawWhiteboard);
const videoPool = new Map();
export function videoTexture(src, muted = true) {
  let v = videoPool.get(src);
  if (!v) {
    const el = document.createElement('video'); el.src = src; el.muted = muted; el.loop = true; el.playsInline = true; el.crossOrigin = 'anonymous';
    const t = new THREE.VideoTexture(el); t.colorSpace = THREE.SRGBColorSpace; v = { el, t }; videoPool.set(src, v);
    el.play().catch(() => {});
  }
  return v;
}
const texLoader = new THREE.TextureLoader();
export function imageTex(url) { const t = texLoader.load(url); t.colorSpace = THREE.SRGBColorSpace; return t; }

// ------------------------------------------------------------------ special builders
const SPECIAL = {
  async workdesk(g, item) {
    g.add(await furniture('furniture/desk', 2));
    const mon = await furniture('furniture/computerScreen', 2); mon.position.set(0, 0.77, -0.12); g.add(mon);
    const kb = await furniture('furniture/computerKeyboard', 2); kb.position.set(0, 0.77, 0.16); g.add(kb);
    const ms = await furniture('furniture/computerMouse', 2); ms.position.set(0.42, 0.77, 0.16); g.add(ms);
    const ch = await furniture('furniture/chairDesk', 2); ch.position.set(0, 0, 0.9); ch.rotation.y = Math.PI; g.add(ch);
    const tex = deskScreenTex(); const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.68, 0.38), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false }));
    scr.position.set(0, 0.77 + 0.36, -0.12 + 0.108); g.add(scr);
    g.userData.screen = tex; g.userData.chair = ch;
    const cup = cyl(0.045, 0.04, 0.1, 0xffffff, 0.62, 0.82, 0.05, g); cup.castShadow = false;
  },
  async managerDesk(g, item) {
    const d = await furniture('furniture/deskCorner', 2); d.rotation.y = Math.PI / 2; g.add(d);
    const mon = await furniture('furniture/computerScreen', 2); mon.position.set(0.2, 0.77, -0.55); g.add(mon);
    const lap = await furniture('furniture/laptop', 1.4); lap.position.set(-0.6, 0.77, 0.0); lap.rotation.y = 0.5; g.add(lap);
    const ch = await furniture('furniture/chairDesk', 2.1); ch.position.set(0.2, 0, 0.9); ch.rotation.y = Math.PI; g.add(ch);
    const tex = deskScreenTex(); const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.68, 0.38), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false }));
    scr.position.set(0.2, 0.77 + 0.36, -0.55 + 0.108); g.add(scr); g.userData.screen = tex;
    const pl = await furniture('furniture/plantSmall1', 2.2); pl.position.set(0.75, 0.77, -0.6); g.add(pl);
  },
  async receptionDesk(g, item) {
    for (const x of [-0.86, 0, 0.86]) { const b = await furniture('furniture/kitchenBar', 2); b.position.x = x; g.add(b); }
    const sign = canvasTex(512, 96, (c, w, h) => { c.fillStyle = '#FFD60A'; c.fillRect(0, 0, w, h); c.fillStyle = '#111'; c.font = '900 56px Segoe UI'; c.textAlign = 'center'; c.fillText('RECEPTION', w / 2, 70); });
    const s = new THREE.Mesh(new THREE.PlaneGeometry(1.6, 0.3), new THREE.MeshBasicMaterial({ map: sign })); s.position.set(0, 0.55, 0.23); g.add(s);
    const mon = await furniture('furniture/computerScreen', 1.6); mon.position.set(0.6, 0.86, -0.05); mon.rotation.y = Math.PI; g.add(mon);
    cyl(0.07, 0.09, 0.06, M(0xd4af37, { metalness: 0.8, roughness: 0.3 }), -0.6, 0.89, 0.0, g);
    const ch = await furniture('furniture/chairDesk', 2); ch.position.set(0, 0, -0.9); g.add(ch);
  },
  async coffeeStation(g) {
    for (const x of [-0.45, 0.45]) { const c = await furniture('furniture/kitchenCabinet', 2); c.position.x = x; g.add(c); }
    const cm = await furniture('furniture/kitchenCoffeeMachine', 2.2); cm.position.set(-0.35, 0.9, -0.05); g.add(cm);
    const mw = await furniture('furniture/kitchenMicrowave', 2); mw.position.set(0.45, 0.9, -0.1); g.add(mw);
    [0xffffff, 0xFFD60A, 0xFF3B3B].forEach((c, i) => cyl(0.045, 0.04, 0.1, c, 0.05 + i * 0.13, 0.95, 0.25, g));
    const light = new THREE.Mesh(new THREE.SphereGeometry(0.025), new THREE.MeshBasicMaterial({ color: 0x33ff66 })); light.position.set(-0.2, 1.25, 0.18); g.add(light);
    g.userData.light = light;
  },
  async waterCooler(g) { cyl(0.22, 0.22, 1.0, 0xe8ecf0, 0, 0.5, 0, g); cyl(0.17, 0.17, 0.45, new THREE.MeshStandardMaterial({ color: 0x7cc4ff, transparent: true, opacity: 0.75 }), 0, 1.22, 0, g); },
  async whiteboard(g) {
    box(3.5, 2.0, 0.06, 0xb7b0a0, 0, 2.0, 0, g);
    const b = new THREE.Mesh(new THREE.PlaneGeometry(3.35, 1.85), new THREE.MeshBasicMaterial({ map: wbTex })); b.position.set(0, 2.0, 0.035); g.add(b);
    box(3.3, 0.05, 0.12, 0x999999, 0, 1.0, 0.06, g);
  },
  async cinemaScreen(g) {
    box(7.8, 4.4, 0.12, 0x0a0a0a, 0, 2.5, 0, g);
    const idle = canvasTex(1024, 576, (c, w, h) => { const gr = c.createRadialGradient(w / 2, h / 2, 50, w / 2, h / 2, w / 1.2); gr.addColorStop(0, '#2b2f3a'); gr.addColorStop(1, '#07080b');
      c.fillStyle = gr; c.fillRect(0, 0, w, h); c.fillStyle = '#FFD60A'; c.font = '900 92px Segoe UI'; c.textAlign = 'center'; c.fillText('PABLO CINEMA', w / 2, h / 2);
      c.fillStyle = '#9aa0ae'; c.font = '30px Segoe UI'; c.fillText('Open 🎬 Theater to screen a clip', w / 2, h / 2 + 60); });
    const mat = new THREE.MeshBasicMaterial({ map: idle, toneMapped: false });
    const scr = new THREE.Mesh(new THREE.PlaneGeometry(7.5, 4.2), mat); scr.position.set(0, 2.5, 0.07); g.add(scr);
    g.userData.screenMat = mat; g.userData.idleTex = idle;
    const pm = new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false });
    const portrait = new THREE.Mesh(new THREE.PlaneGeometry(2.36, 4.2), pm); portrait.position.set(0, 2.5, 0.08); portrait.visible = false; g.add(portrait);
    g.userData.portrait = portrait;
    for (const sx of [-1, 1]) { const c = box(0.7, 4.8, 0.3, M(0x8b1a1a, { roughness: 0.9 }), sx * 4.3, 2.4, 0.15, g); }
    box(9.4, 0.4, 0.4, M(0x8b1a1a, { roughness: 0.9 }), 0, 4.95, 0.15, g);
  },
  async galleryBoard(g, item) {
    box(3.3, 2.3, 0.1, 0x22252e, 0, 1.55, 0, g); box(0.1, 0.4, 0.1, 0x22252e, -1.2, 0.2, 0, g); box(0.1, 0.4, 0.1, 0x22252e, 1.2, 0.2, 0, g);
    g.userData.posters = [];
    for (let i = 0; i < 3; i++) {
      const frame = box(0.92, 1.6, 0.04, 0xFFD60A, -1.05 + i * 1.05, 1.55, 0.06, g);
      const mat = new THREE.MeshBasicMaterial({ color: 0x333844, toneMapped: false });
      const p = new THREE.Mesh(new THREE.PlaneGeometry(0.84, 1.5), mat); p.position.set(-1.05 + i * 1.05, 1.55, 0.085); g.add(p);
      const badgeTex = canvasTex(128, 64, (c, w, h, txt, col) => { c.clearRect(0, 0, w, h); if (!txt) return; c.fillStyle = col || '#FF3B3B'; c.beginPath(); c.roundRect(4, 4, w - 8, h - 8, 16); c.fill();
        c.fillStyle = '#fff'; c.font = '900 34px Segoe UI'; c.textAlign = 'center'; c.fillText(txt, w / 2, 45); });
      const badge = new THREE.Mesh(new THREE.PlaneGeometry(0.4, 0.2), new THREE.MeshBasicMaterial({ map: badgeTex, transparent: true, toneMapped: false }));
      badge.position.set(-1.05 + i * 1.05 + 0.24, 2.2, 0.1); g.add(badge);
      p.userData.poster = true;
      g.userData.posters.push({ mesh: p, mat, badgeTex, clip: null });
    }
    const t = canvasTex(512, 64, (c, w, h) => { c.fillStyle = '#FFD60A'; c.font = '900 40px Segoe UI'; c.textAlign = 'center'; c.fillText('★ FINISHED CLIPS ★', w / 2, 46); });
    const tl = new THREE.Mesh(new THREE.PlaneGeometry(2.4, 0.3), new THREE.MeshBasicMaterial({ map: t, transparent: true })); tl.position.set(0, 2.55, 0.06); g.add(tl);
  },
  async displayScreen(g) {
    box(0.7, 0.06, 0.45, 0x222222, 0, 0.03, 0, g); box(0.07, 0.9, 0.07, 0x222222, 0, 0.5, 0, g); box(1.0, 1.75, 0.07, 0x111111, 0, 1.75, 0, g);
    const mat = new THREE.MeshBasicMaterial({ color: 0x20232b, toneMapped: false });
    const s = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 1.6), mat); s.position.set(0, 1.75, 0.04); g.add(s); g.userData.screenMat = mat;
  },
  async dogBed(g) {
    const r = new THREE.Mesh(new THREE.TorusGeometry(0.38, 0.13, 10, 24), M(0x8e5a3c)); r.rotation.x = Math.PI / 2; r.position.y = 0.12; r.castShadow = true; g.add(r);
    cyl(0.36, 0.36, 0.06, M(0xd9c7a8), 0, 0.05, 0, g, 24);
    const bone = canvasTex(256, 64, (c, w, h) => { c.fillStyle = '#fff'; c.font = '900 40px Segoe UI'; c.textAlign = 'center'; c.fillText('🦴 BISCUIT', w / 2, 46); });
    const s = new THREE.Mesh(new THREE.PlaneGeometry(0.8, 0.2), new THREE.MeshBasicMaterial({ map: bone, transparent: true })); s.rotation.x = -Math.PI / 2; s.position.set(0, 0.011, 0.6); g.add(s);
  },
  async dogBowl(g) { cyl(0.16, 0.12, 0.08, M(0x2b7bd6, { metalness: 0.3 }), 0, 0.04, 0, g); cyl(0.12, 0.12, 0.02, M(0x8b5a2b), 0, 0.075, 0, g); },
  async inboxPile(g, item) { g.userData.count = -1; },
  async neonSign(g, item) {
    const txt = item.text || 'PABLO JOB COMPANY';
    const t = canvasTex(1024, 256, (c, w, h) => { c.clearRect(0, 0, w, h); let fs = 150; do { c.font = `900 ${fs}px Segoe UI, Arial`; fs -= 6; } while (c.measureText(txt).width > w - 60 && fs > 40); c.textAlign = 'center'; c.textBaseline = 'middle';
      c.shadowColor = '#FFD60A'; c.shadowBlur = 30; c.fillStyle = '#FFE45C'; c.fillText(txt, w / 2, h / 2 + 6); });
    const s = new THREE.Mesh(new THREE.PlaneGeometry(3.8, 0.95), new THREE.MeshBasicMaterial({ map: t, transparent: true, toneMapped: false })); s.position.set(0, 2.15, 0.02); g.add(s);
  },
};

// ------------------------------------------------------------------ items
export async function addItemMesh(item) {
  const def = CATALOG[item.type]; if (!def) return null;
  const g = new THREE.Group(); g.position.set(item.x, item.y || 0, item.z); g.userData.item = item.id;
  scene.add(g);
  const rec = { data: item, group: g, def };
  W.items.set(item.id, rec);
  if (def.special) await SPECIAL[item.type](g, item);
  else g.add(await furniture(def.model, def.scale || 2, def.tint));
  if (def.light) { const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.09), new THREE.MeshBasicMaterial({ color: 0xfff1c1 })); bulb.position.y = def.light; g.add(bulb); }
  if (def.foot) rec.foot = def.foot;
  else { const b = new THREE.Box3().setFromObject(g); const sz = b.getSize(new THREE.Vector3()); rec.foot = [sz.x, sz.z]; rec.height = sz.y; }
  g.rotation.y = item.rot || 0;
  g.traverse(o => { o.userData.itemRoot = item.id; });
  return rec;
}
export function removeItemMesh(id) { const r = W.items.get(id); if (r) { scene.remove(r.group); W.items.delete(id); } }
export async function buildItems(layout) {
  W.items.forEach(r => scene.remove(r.group)); W.items.clear();
  await Promise.all(layout.items.map(addItemMesh));
}
export function anchors(kind) {
  const out = [];
  for (const r of W.items.values()) for (const a of (r.def.anchors || [])) if (a.kind === kind)
    out.push({ pos: localToWorld(r.data, a.at[0], a.at[1]), yaw: (r.data.rot || 0) + a.face, item: r.data, key: r.data.id + ':' + a.at.join(','), h: a.h });
  return out;
}
export function deskFor(agentId) {
  for (const r of W.items.values()) if (r.data.owner === agentId) return r;
  return null;
}

// ------------------------------------------------------------------ walking grid
const CELL = 0.5;
let GX, GZ, F0, grid;
export function buildGrid() {
  const f = W.layout.floor; F0 = f; GX = Math.round((f.x1 - f.x0) / CELL); GZ = Math.round((f.z1 - f.z0) / CELL);
  grid = new Uint8Array(GX * GZ);
  const rects = [];
  for (const r of W.items.values()) { if (r.def.block === false) continue; const [w, d] = r.foot || [0.5, 0.5]; rects.push([r.data, w / 2 + 0.2, d / 2 + 0.2]); }
  const walls = [...W.walls.values()].map(w => w.data);
  for (let i = 0; i < GX; i++) for (let j = 0; j < GZ; j++) {
    const x = f.x0 + (i + 0.5) * CELL, z = f.z0 + (j + 0.5) * CELL, k = j * GX + i;
    if (i === 0 || j === 0 || i === GX - 1 || j === GZ - 1) { grid[k] = 1; continue; }
    for (const [it, hw, hd] of rects) {
      const c = Math.cos(it.rot || 0), s = Math.sin(it.rot || 0), dx = x - it.x, dz = z - it.z;
      const lx = dx * c - dz * s, lz = dx * s + dz * c;
      if (Math.abs(lx) < hw && Math.abs(lz) < hd) { grid[k] = 1; break; }
    }
    if (grid[k]) continue;
    for (const w of walls) if (segDist(x, z, w) < 0.38) { grid[k] = 1; break; }
  }
}
function segDist(x, z, w) {
  const dx = w.x2 - w.x1, dz = w.z2 - w.z1, L2 = dx * dx + dz * dz || 1;
  const t = Math.max(0, Math.min(1, ((x - w.x1) * dx + (z - w.z1) * dz) / L2));
  return Math.hypot(x - (w.x1 + t * dx), z - (w.z1 + t * dz));
}
const cellOf = p => [Math.max(0, Math.min(GX - 1, Math.floor((p.x - F0.x0) / CELL))), Math.max(0, Math.min(GZ - 1, Math.floor((p.z - F0.z0) / CELL)))];
const centerOf = (i, j) => new THREE.Vector3(F0.x0 + (i + 0.5) * CELL, 0, F0.z0 + (j + 0.5) * CELL);
function nearestFree(i, j) {
  if (!grid[j * GX + i]) return [i, j];
  for (let r = 1; r < 14; r++) for (let di = -r; di <= r; di++) for (let dj = -r; dj <= r; dj++) {
    const a = i + di, b = j + dj; if (a > 0 && b > 0 && a < GX && b < GZ && !grid[b * GX + a]) return [a, b];
  }
  return [i, j];
}
export function findPath(from, to) {
  if (!grid) return [to.clone()];
  const [si, sj] = nearestFree(...cellOf(from)), [ti, tj] = nearestFree(...cellOf(to));
  const N = GX * GZ, gS = new Float32Array(N).fill(1e9), fS = new Float32Array(N).fill(1e9), came = new Int32Array(N).fill(-1), state = new Uint8Array(N);
  const s = sj * GX + si, t = tj * GX + ti; gS[s] = 0;
  const h = k => Math.hypot(k % GX - ti, Math.floor(k / GX) - tj); fS[s] = h(s);
  const open = [s]; state[s] = 1;
  while (open.length) {
    let bi = 0; for (let q = 1; q < open.length; q++) if (fS[open[q]] < fS[open[bi]]) bi = q;
    const cur = open[bi]; open[bi] = open[open.length - 1]; open.pop(); state[cur] = 2;
    if (cur === t) break;
    const ci = cur % GX, cj = (cur - ci) / GX;
    for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) {
      if (!di && !dj) continue;
      const ni = ci + di, nj = cj + dj; if (ni < 0 || nj < 0 || ni >= GX || nj >= GZ) continue;
      const nk = nj * GX + ni; if (grid[nk] || state[nk] === 2) continue;
      if (di && dj && (grid[cj * GX + ni] || grid[nj * GX + ci])) continue;
      const ng = gS[cur] + (di && dj ? 1.414 : 1);
      if (ng < gS[nk]) { gS[nk] = ng; fS[nk] = ng + h(nk); came[nk] = cur; if (state[nk] !== 1) { state[nk] = 1; open.push(nk); } }
    }
  }
  if (came[t] === -1 && t !== s) return [to.clone()];
  const cells = []; let k = t; while (k !== -1 && k !== s) { cells.push(k); k = came[k]; } cells.reverse();
  const pts = cells.map(c => centerOf(c % GX, Math.floor(c / GX)));
  const out = []; let anchor = from.clone();
  for (let q = 0; q < pts.length; q++) { const nxt = pts[q + 1]; if (nxt && clearLine(anchor, nxt)) continue; out.push(pts[q]); anchor = pts[q]; }
  out.push(to.clone());
  return out;
}
function clearLine(a, b) {
  const steps = Math.ceil(a.distanceTo(b) / (CELL * 0.5));
  for (let q = 1; q < steps; q++) { const p = a.clone().lerp(b, q / steps), [i, j] = cellOf(p); if (grid[j * GX + i]) return false; }
  return true;
}

export { THREE, CSS2DObject };
