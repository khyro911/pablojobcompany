// Build mode: move / rotate / delete furniture, add from the catalog, draw walls, undo, save.
import { W, THREE, scene, camera, controls, renderer, addItemMesh, removeItemMesh, addWallMesh, buildRoom, buildItems, buildGrid } from './world.js';
import { CATALOG, CATS, defaultLayout } from './catalog.js';
import { relocate, refreshGallery } from './life.js';

const $ = id => document.getElementById(id);
const ray = new THREE.Raycaster(), mouse = new THREE.Vector2(), floorPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
const STAFF = [['', '(nobody)'], ['reception', 'Rina'], ['manager', 'Mara'], ['transcriber', 'Tess'], ['scout', 'Rex'], ['fx', 'Fiona'], ['voice', 'Vince'],
  ['editor', 'Eddie'], ['qa', 'Quinn'], ['copy', 'Cole'], ['seo', 'Sage'], ['theater', 'Theo']];
let on = false, mode = 'select', sel = null, selWall = null, helper = null, drag = null, placing = null, wallStart = null, wallPreview = null;
let wallKind = 'glass', undo = [], dirty = false, cat = 'Staff';
const snap = (v, s = 0.25) => Math.round(v / s) * s;
const uid = p => p + Math.random().toString(36).slice(2, 8);

export function isBuilding() { return on; }
export function toggleBuild() { on ? exit() : enter(); }

function enter() {
  on = true; document.body.classList.add('building'); $('buildPanel').style.display = 'block'; $('bBuild').classList.add('on');
  controls.mouseButtons = { LEFT: null, MIDDLE: THREE.MOUSE.PAN, RIGHT: THREE.MOUSE.ROTATE };
  renderCatalog(); setMode('select');
}
async function exit() {
  cancelPlace(); stopWall(); deselect();
  on = false; document.body.classList.remove('building'); $('buildPanel').style.display = 'none'; $('bBuild').classList.remove('on');
  controls.mouseButtons = { LEFT: THREE.MOUSE.ROTATE, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.PAN };
  if (dirty) await save(true);
  buildGrid(); relocate(); refreshGallery();
}
function setMode(m) {
  cancelPlace(); stopWall(); mode = m;
  document.querySelectorAll('#buildTools [data-mode]').forEach(b => b.classList.toggle('on', b.dataset.mode === m));
  $('buildHint').textContent = m === 'wall' ? 'Click to start a wall, click again to end it (it keeps going). Esc or right-click to stop.'
    : 'Click a thing to select it, drag to move. R = rotate 90°, Q/E = rotate 15°, D = duplicate, Delete = remove. Right-drag = turn camera.';
}
function snapshot() { undo.push(JSON.stringify(W.layout)); if (undo.length > 40) undo.shift(); dirty = true; }
async function doUndo() {
  if (!undo.length) return; deselect(); W.layout = JSON.parse(undo.pop());
  buildRoom(W.layout); await buildItems(W.layout); buildGrid(); refreshGallery(); dirty = true;
}
export async function save(quiet) {
  await fetch('/api/layout', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(W.layout) });
  dirty = false; if (!quiet) window.officeUI?.toast('Office layout saved 💾');
}
async function resetLayout() {
  if (!confirm('Reset the office to the default layout? Your changes will be replaced.')) return;
  snapshot(); deselect(); W.layout = defaultLayout(); buildRoom(W.layout); await buildItems(W.layout); buildGrid(); relocate(); refreshGallery(); await save();
}

// ------------------------------------------------------------------ catalog UI
function renderCatalog() {
  $('buildCats').innerHTML = CATS.map(c => `<button class="${c === cat ? 'on' : ''}" data-cat="${c}">${c}</button>`).join('');
  document.querySelectorAll('#buildCats button').forEach(b => b.onclick = () => { cat = b.dataset.cat; renderCatalog(); });
  const items = Object.entries(CATALOG).filter(([, d]) => d.cat === cat);
  const EMO = { Staff: '🧑‍💼', Seating: '🪑', Tables: '🟫', Storage: '🗄️', Decor: '🖼️', Plants: '🪴', Lights: '💡', Electronics: '📺', Kitchen: '☕', Special: '⭐' };
  $('buildItems').innerHTML = items.map(([k, d]) => `<div class="cardi" data-type="${k}" title="${d.label}"><img src="/static/models/thumbs/${d.thumb || (d.model || '').split('/').pop()}.png" alt="" onerror="this.replaceWith(Object.assign(document.createElement('div'),{className:'emo',textContent:'${EMO[d.cat] || '📦'}'}))"><span>${d.label}</span></div>`).join('');
  document.querySelectorAll('#buildItems .cardi').forEach(el => el.onclick = () => startPlace(el.dataset.type));
}

// ------------------------------------------------------------------ placing
async function startPlace(type) {
  setMode('select'); deselect();
  const it = { id: uid('i'), type, x: controls.target.x, z: controls.target.z, rot: 0 };
  if (type === 'neonSign') it.text = 'PABLO JOB COMPANY';
  const rec = await addItemMesh(it);
  rec.group.traverse(o => { if (o.isMesh) { o.material = o.material.clone(); o.material.transparent = true; o.material.opacity = 0.6; } });
  placing = rec; $('buildHint').textContent = `Placing ${CATALOG[type].label}: click on the floor to drop it. R = rotate, Esc = cancel.`;
}
function cancelPlace() { if (placing) { removeItemMesh(placing.data.id); placing = null; } }
async function dropPlace() {
  const it = placing.data; removeItemMesh(it.id); placing = null;
  snapshot(); W.layout.items.push(it); const rec = await addItemMesh(it); select(rec); buildGrid();
  setMode('select');
}

// ------------------------------------------------------------------ selection
function select(rec) {
  deselect(); sel = rec;
  helper = new THREE.BoxHelper(rec.group, 0xFFD60A); scene.add(helper); inspector();
}
function selectWall(w) {
  deselect(); selWall = w; helper = new THREE.BoxHelper(w.mesh, 0x5AC8FA); scene.add(helper); inspector();
}
function deselect() { sel = null; selWall = null; if (helper) { scene.remove(helper); helper = null; } $('inspector').style.display = 'none'; }
function inspector() {
  const el = $('inspector'); el.style.display = 'block';
  if (selWall) {
    el.innerHTML = `<b>Wall</b><label>Type</label><select id="inKind">${['glass', 'smoked', 'solid', 'window'].map(k => `<option ${k === (selWall.data.kind || 'glass') ? 'selected' : ''}>${k}</option>`).join('')}</select>
      <div class="row" style="margin-top:8px"><button id="inDel">🗑 Delete</button></div>`;
    $('inKind').onchange = e => { snapshot(); selWall.data.kind = e.target.value; const d = selWall.data; scene.remove(selWall.mesh); addWallMesh(d); selectWall(W.walls.get(d.id)); };
    $('inDel').onclick = delSelected; return;
  }
  const d = sel.data, def = CATALOG[d.type];
  el.innerHTML = `<b>${def.label}</b>
    ${['workdesk', 'managerDesk', 'receptionDesk'].includes(d.type) ? `<label>Whose desk?</label><select id="inOwner">${STAFF.map(([v, n]) => `<option value="${v}" ${v === (d.owner || '') ? 'selected' : ''}>${n}</option>`).join('')}</select>` : ''}
    ${d.type === 'neonSign' ? `<label>Sign text</label><input id="inText" value="${(d.text || 'PABLO JOB COMPANY').replace(/"/g, '&quot;')}" maxlength="18">` : ''}
    <div class="row" style="margin-top:8px;flex-wrap:wrap"><button id="inRotL">⟲ 90°</button><button id="inRotR">⟳ 90°</button><button id="inDup">⧉ Copy</button><button id="inDel">🗑 Delete</button></div>`;
  if ($('inOwner')) $('inOwner').onchange = e => { snapshot(); const v = e.target.value;
    for (const it of W.layout.items) if (it !== d && it.owner === v && v) it.owner = ''; d.owner = v || undefined; window.officeUI?.toast(v ? `Desk assigned to ${STAFF.find(s => s[0] === v)[1]}` : 'Desk unassigned'); };
  if ($('inText')) $('inText').onchange = async e => { snapshot(); d.text = e.target.value || 'PABLO JOB COMPANY'; await rebuildItem(d); };
  $('inRotL').onclick = () => rotate(Math.PI / 2); $('inRotR').onclick = () => rotate(-Math.PI / 2);
  $('inDup').onclick = duplicate; $('inDel').onclick = delSelected;
}
async function rebuildItem(d) { removeItemMesh(d.id); const rec = await addItemMesh(d); select(rec); buildGrid(); }
function rotate(a) {
  if (placing) { placing.data.rot = (placing.data.rot || 0) + a; placing.group.rotation.y = placing.data.rot; return; }
  if (!sel) return; snapshot(); sel.data.rot = (sel.data.rot || 0) + a; sel.group.rotation.y = sel.data.rot; helper?.update(); buildGrid();
}
async function duplicate() {
  if (!sel) return; snapshot();
  const d = { ...sel.data, id: uid('i'), x: sel.data.x + 1, z: sel.data.z + 0.5 }; delete d.owner;
  W.layout.items.push(d); select(await addItemMesh(d)); buildGrid();
}
function delSelected() {
  if (sel) { snapshot(); W.layout.items = W.layout.items.filter(i => i.id !== sel.data.id); removeItemMesh(sel.data.id); deselect(); buildGrid(); }
  else if (selWall) { snapshot(); W.layout.walls = W.layout.walls.filter(w => w.id !== selWall.data.id); scene.remove(selWall.mesh); W.walls.delete(selWall.data.id); deselect(); buildGrid(); }
}

// ------------------------------------------------------------------ walls
function stopWall() { wallStart = null; if (wallPreview) { scene.remove(wallPreview); wallPreview = null; } }
function previewWall(p) {
  if (!wallStart) return;
  if (!wallPreview) { wallPreview = new THREE.Mesh(new THREE.BoxGeometry(1, 2.6, 0.18), new THREE.MeshBasicMaterial({ color: 0x5AC8FA, transparent: true, opacity: 0.45 })); scene.add(wallPreview); }
  const dx = p.x - wallStart.x, dz = p.z - wallStart.z, L = Math.max(0.05, Math.hypot(dx, dz));
  wallPreview.scale.x = L; wallPreview.position.set((p.x + wallStart.x) / 2, 1.3, (p.z + wallStart.z) / 2); wallPreview.rotation.y = -Math.atan2(dz, dx);
}

// ------------------------------------------------------------------ pointer
function floorAt(e) {
  const r = renderer.domElement.getBoundingClientRect();
  mouse.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(mouse, camera);
  const p = new THREE.Vector3(); ray.ray.intersectPlane(floorPlane, p); return p;
}
function pickAt(e) {
  floorAt(e);
  const objs = [...W.items.values()].map(r => r.group).concat([...W.walls.values()].map(w => w.mesh));
  const hits = ray.intersectObjects(objs, true);
  for (const h of hits) {
    let o = h.object; while (o && o.userData.item === undefined && o.userData.wall === undefined) o = o.parent;
    if (!o) continue;
    if (o.userData.item !== undefined) return { item: W.items.get(o.userData.item) };
    if (o.userData.wall !== undefined) return { wall: W.walls.get(o.userData.wall) };
  }
  return {};
}
renderer.domElement.addEventListener('pointerdown', e => {
  if (!on || e.button !== 0) { if (on && e.button === 2) { stopWall(); cancelPlace(); } return; }
  const p = floorAt(e);
  if (placing) { dropPlace(); return; }
  if (mode === 'wall') {
    const s = new THREE.Vector3(snap(p.x, 0.5), 0, snap(p.z, 0.5));
    if (!wallStart) { wallStart = s; return; }
    if (s.distanceTo(wallStart) < 0.4) return;
    snapshot(); const w = { id: uid('w'), x1: wallStart.x, z1: wallStart.z, x2: s.x, z2: s.z, kind: wallKind };
    W.layout.walls.push(w); addWallMesh(w); buildGrid(); wallStart = s; return;
  }
  const hit = pickAt(e);
  if (hit.item) { select(hit.item); drag = { kind: 'item', start: p.clone(), ox: hit.item.data.x, oz: hit.item.data.z, moved: false }; }
  else if (hit.wall) { selectWall(hit.wall); const d = hit.wall.data; drag = { kind: 'wall', start: p.clone(), o: { ...d }, moved: false }; }
  else deselect();
});
renderer.domElement.addEventListener('pointermove', e => {
  if (!on) return;
  const p = floorAt(e);
  if (placing) { placing.data.x = snap(p.x); placing.data.z = snap(p.z); placing.group.position.set(placing.data.x, 0, placing.data.z); return; }
  if (mode === 'wall') { previewWall(new THREE.Vector3(snap(p.x, 0.5), 0, snap(p.z, 0.5))); return; }
  if (!drag) return;
  const dx = p.x - drag.start.x, dz = p.z - drag.start.z;
  if (!drag.moved && Math.hypot(dx, dz) < 0.1) return;
  if (!drag.moved) { snapshot(); drag.moved = true; }
  const s = e.shiftKey ? 0.05 : 0.25;
  if (drag.kind === 'item') { sel.data.x = snap(drag.ox + dx, s); sel.data.z = snap(drag.oz + dz, s); sel.group.position.set(sel.data.x, sel.data.y || 0, sel.data.z); }
  else { const d = selWall.data, sx = snap(dx, 0.5), sz = snap(dz, 0.5);
    d.x1 = drag.o.x1 + sx; d.x2 = drag.o.x2 + sx; d.z1 = drag.o.z1 + sz; d.z2 = drag.o.z2 + sz;
    selWall.mesh.position.set((d.x1 + d.x2) / 2, 0, (d.z1 + d.z2) / 2); }
  helper?.update();
});
window.addEventListener('pointerup', () => { if (drag?.moved) buildGrid(); drag = null; });
renderer.domElement.addEventListener('contextmenu', e => { if (on) e.preventDefault(); });
window.addEventListener('keydown', e => {
  if (!on || /INPUT|SELECT|TEXTAREA/.test(document.activeElement?.tagName)) return;
  const k = e.key.toLowerCase();
  if (k === 'escape') { cancelPlace(); stopWall(); deselect(); setMode('select'); }
  else if (k === 'r') rotate(e.shiftKey ? Math.PI / 2 : -Math.PI / 2);
  else if (k === 'q') rotate(Math.PI / 12); else if (k === 'e') rotate(-Math.PI / 12);
  else if (k === 'd' && !e.ctrlKey) duplicate();
  else if (k === 'delete' || k === 'backspace') delSelected();
  else if (k === 'z' && (e.ctrlKey || e.metaKey)) doUndo();
});

// ------------------------------------------------------------------ toolbar wiring
document.querySelectorAll('#buildTools [data-mode]').forEach(b => b.onclick = () => setMode(b.dataset.mode));
$('wallKind').onchange = e => { wallKind = e.target.value; };
$('bUndo').onclick = doUndo; $('bSave').onclick = () => save(); $('bReset').onclick = resetLayout; $('bExitBuild').onclick = () => exit();
