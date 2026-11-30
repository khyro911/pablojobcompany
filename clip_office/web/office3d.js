// Pablo Job Company: boots the 3D office (rooms, staff, dog, theater, build mode).
import { W, THREE, renderer, labels, scene, camera, controls, buildRoom, buildItems, buildGrid, updateFly, flyTo } from './js/world.js';
import { defaultLayout } from './js/catalog.js';
import { spawn, onState, think, updateAll, people } from './js/life.js';
import { openTheater } from './js/theater.js';
import { toggleBuild, isBuilding } from './js/editor.js';

let ready = false, spawned = false, pending = null;
async function init() {
  let lay = {};
  try { lay = await (await fetch('/api/layout')).json(); } catch (e) {}
  if (!lay || !Array.isArray(lay.items)) lay = defaultLayout();
  W.layout = lay;
  buildRoom(lay); await buildItems(lay); buildGrid();
  ready = true;
  if (pending) boot(pending);
}
async function boot(st) {
  if (spawned) return; spawned = true;
  await spawn(st.agents);
  document.getElementById('loading').style.display = 'none';
  onState(W.lastState || st);
}
window.addEventListener('office-state', e => {
  const st = e.detail; W.lastState = st;
  if (!ready) { pending = st; return; }
  if (!spawned) { boot(st); return; }
  if (document.getElementById('loading').style.display !== 'none') return;
  onState(st);
});

// ------------------------------------------------------------------ clicking things in the office
const ray = new THREE.Raycaster(), m = new THREE.Vector2();
let down = null;
renderer.domElement.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; });
renderer.domElement.addEventListener('pointerup', e => {
  if (!down || isBuilding() || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return;
  const r = renderer.domElement.getBoundingClientRect();
  m.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(m, camera);
  const hits = ray.intersectObjects([...W.items.values()].map(x => x.group), true);
  for (const h of hits) {
    let o = h.object; while (o && o.userData.item === undefined) o = o.parent; if (!o) continue;
    const rec = W.items.get(o.userData.item); if (!rec) continue;
    if (rec.data.type === 'galleryBoard') {
      const pst = (rec.group.userData.posters || []).find(p => p.mesh === h.object);
      if (pst?.clip) return window.officeUI.openClip(pst.clip);
      return window.officeUI.toast('This poster spot is empty. Finished clips appear here.');
    }
    if (rec.data.type === 'cinemaScreen' || rec.data.type === 'cinemaSeat') return openTheater();
    if (rec.data.type === 'displayScreen') { const i = [...W.items.values()].filter(x => x.data.type === 'displayScreen').indexOf(rec); const c = W.clips[i]; if (c) return window.officeUI.openClip(c); }
    if (rec.data.type === 'receptionDesk' || rec.data.type === 'inboxPile') return window.officeUI.openReception();
    if (rec.data.owner && people[rec.data.owner]) return window.officeUI.showLog(rec.data.owner);
    return;
  }
});

// ------------------------------------------------------------------ public API for the page
let follow = null;
window.office3d = {
  home() { follow = null; flyTo('overview'); }, flyTo(v) { follow = null; flyTo(v); },
  follow(id) { follow = people[id] || null; }, toggleBuild, openTheater,
};

// ------------------------------------------------------------------ loop
const clock = new THREE.Clock();
let thinkAcc = 0, perfN = 0, perfT = 0, perfDone = false;
function loop() {
  const raw = clock.getDelta(), dt = Math.min(0.05, raw), t = clock.elapsedTime;
  if (!perfDone && t > 3 && spawned) { perfN++; perfT += raw;
    if (perfT > 4) { perfDone = true; if (perfN / perfT < 24) { renderer.shadowMap.enabled = false; renderer.setPixelRatio(1);
      scene.traverse(o => { if (o.material) o.material.needsUpdate = true; }); console.log('Pablo Job Company: low graphics mode'); } } }
  thinkAcc += dt; if (thinkAcc > 0.25) { thinkAcc = 0; if (spawned) think(); }
  if (spawned) updateAll(dt, t);
  updateFly(dt);
  if (follow) controls.target.lerp(follow.pos.clone().setY(1.0), 0.08);
  controls.update();
  renderer.render(scene, camera); labels.render(scene, camera);
  requestAnimationFrame(loop);
}
loop();
const host = document.getElementById('scene');
window.addEventListener('resize', () => {
  camera.aspect = host.clientWidth / host.clientHeight; camera.updateProjectionMatrix();
  renderer.setSize(host.clientWidth, host.clientHeight); labels.setSize(host.clientWidth, host.clientHeight);
});
init();
