// Theater: screen a finished clip for the test audience and show Theo's virality report.
import { W, THREE, anchors, flyTo, rand, pick, canvasTex } from './world.js';
import { people, audience, settle } from './life.js';
import { now } from './people.js';

const $ = id => document.getElementById(id);
let video = null, timers = [], result = null, current = null, hudTimer = null;

function screenItem() { for (const r of W.items.values()) if (r.data.type === 'cinemaScreen') return r; return null; }

export function openTheater(pre) {
  const list = W.clips;
  $('thList').innerHTML = list.length ? list.map((c, i) => `<div class="thclip" data-i="${i}">
      ${c.thumb ? `<img src="/files/${c.job}/${encodeURIComponent(c.thumb)}">` : '<div class="noimg">🎬</div>'}
      <div><b>#${c.rank} ${esc(c.copy?.title || c.name)}</b><div class="hint">${esc(c.video)} · ${c.duration?.toFixed?.(1) || '?'}s</div>
      ${c.virality ? `<div class="score s${tier(c.virality.score)}">${c.virality.score}/100 ${esc(c.virality.verdict)}</div>` : '<div class="hint">not screened yet</div>'}</div></div>`).join('')
    : '<div class="hint">No finished clips yet. Send a video in at Reception first.</div>';
  document.querySelectorAll('.thclip').forEach(el => el.onclick = () => prepare(list[+el.dataset.i]));
  $('thStage').innerHTML = ''; $('theaterModal').classList.add('on');
  if (pre) prepare(pre);
}
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const tier = s => s >= 80 ? 3 : s >= 66 ? 2 : s >= 50 ? 1 : 0;

async function prepare(clip) {
  current = clip; window.__screening = true;
  $('thStage').innerHTML = `<div class="hint">🎬 Theo is preparing the screening of <b>#${clip.rank} ${esc(clip.copy?.title || clip.name)}</b>… (analysing hook, pacing, energy and retention)</div>`;
  const theo = people.theater;
  const present = anchors('present')[0];
  if (theo && present) { theo.inTheater = true; theo.task = 'present'; theo.seated = false; theo.goTo(present.pos, () => { theo.root.rotation.y = present.yaw; theo.targetYaw = present.yaw; theo.setPose('talk'); theo.say(`Lights down! Screening clip #${clip.rank} 🎬`, 4); }); }
  try {
    const r = await fetch('/api/screen', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ job: clip.job, rank: clip.rank }) });
    if (!r.ok) throw new Error((await r.json()).detail || r.statusText);
    result = await r.json();
  } catch (e) {
    const msg = /fetch|network/i.test(e.message) ? 'The office server stopped answering (the black START window was closed or crashed). Start it again with START PABLO JOB COMPANY.bat, then press the clip again.' : e.message;
    $('thStage').innerHTML = `<div class="formerr">Screening failed: ${esc(msg)}</div>`; cleanup(); return; }
  $('thStage').innerHTML = `<div class="row" style="gap:12px;align-items:center"><button class="primary" id="thGo">▶ Start the screening</button>
    <span class="hint">The test audience is ready. Sound on 🔊</span></div>`;
  $('thGo').onclick = () => start(clip);
}

function start(clip) {
  $('theaterModal').classList.remove('on'); flyTo('theater');
  const sc = screenItem(); if (!sc) return;
  video = document.createElement('video'); video.src = `/files/${clip.job}/${encodeURIComponent(clip.file)}`; video.playsInline = true; video.crossOrigin = 'anonymous';
  const tex = new THREE.VideoTexture(video); tex.colorSpace = THREE.SRGBColorSpace;
  // the clip is 9:16: letterbox it in the middle of the 16:9 screen
  const mat = sc.group.userData.screenMat; mat.map = null; mat.color.setHex(0x050507); mat.needsUpdate = true;
  const pt = sc.group.userData.portrait; pt.material.map = tex; pt.material.needsUpdate = true; pt.visible = true;
  video.play().catch(() => {});
  $('hud').style.display = 'block';
  people.theater?.setPose('idle');
  const D = result.metrics.duration;
  const watching = new Set(Object.keys(audience));
  for (const p of result.panel) {
    const a = audience[p.id]; if (!a) continue;
    if (p.swipe_at != null) at(p.swipe_at, () => { watching.delete(p.id); a.say(pick(['👋 swiped', 'Next…', '*scrolls away*', '🥱']), 2.2, false); leave(a); });
  }
  for (const t of result.peaks) at(t, () => { for (const id of watching) if (Math.random() < 0.7) { const a = audience[id];
    a.say(pick(['😂😂', 'NO WAY', '💀💀', 'OMG', 'WHAT 😳', 'hahaha']), 1.8, false); a.setPose('cheer'); setTimeout(() => a.setPose('sit'), 1300); } });
  for (const t of result.dips) at(t, () => { const ids = [...watching]; if (ids.length) audience[pick(ids)].say(pick(['📱…', '🥱', 'hmm', 'is this going anywhere?']), 2, false); });
  hudTimer = setInterval(() => {
    const s = Math.min(result.retention.length - 1, Math.floor(video.currentTime));
    $('hud').innerHTML = `🎬 Screening #${clip.rank} · ⏱ ${video.currentTime.toFixed(0)}s / ${D.toFixed(0)}s · 👀 <b>${Math.round(result.retention[s])}%</b> predicted still watching`;
  }, 250);
  video.onended = () => finish(clip, watching);
}
function at(t, fn) {
  const chk = setInterval(() => { if (!video) return clearInterval(chk); if (video.currentTime >= t) { clearInterval(chk); fn(); } }, 100);
  timers.push(chk);
}
function leave(a) {
  a.inTheater = true; a.seated = false; a.setPose('idle');
  const door = new THREE.Vector3(10, 0, -1.8), out = new THREE.Vector3(10 + rand(-1.5, 1.5), 0, 2.2);
  a.goTo(door, () => a.goTo(out, () => { a.face(new THREE.Vector3(10, 0, -5)); a.say('📱', 3, false); }));
}
function finish(clip, watching) {
  clearInterval(hudTimer); $('hud').style.display = 'none';
  let k = 0;
  for (const id of watching) { const a = audience[id]; const p = result.panel.find(x => x.id === id);
    setTimeout(() => { a.setPose('cheer'); a.say(p?.reaction || '👏', 3.5, false); setTimeout(() => a.setPose('sit'), 1600); }, (k++) * 450); }
  const theo = people.theater;
  if (theo) { theo.setPose('talk'); theo.say(`Score: ${result.score}/100. ${result.verdict}`, 5); }
  setTimeout(() => showReport(clip), 1800);
}
function showReport(clip) {
  const r = result, m = r.metrics;
  const bars = Object.entries(r.parts).map(([k, v]) => `<div class="bar"><span>${k.replace('_', ' ')}</span><i><b style="width:${v}%;background:${v >= 75 ? '#34C759' : v >= 55 ? '#FF9F0A' : '#FF3B3B'}"></b></i><em>${v}</em></div>`).join('');
  const pts = r.retention.map((v, i) => `${(i / Math.max(1, r.retention.length - 1)) * 300},${100 - v}`).join(' ');
  $('repBody').innerHTML = `
    <div class="rep-top"><div class="gauge s${tier(r.score)}"><b>${r.score}</b><small>/100</small></div>
      <div><h2 style="margin:0">${esc(r.verdict)}</h2><div class="hint">#${clip.rank} ${esc(clip.copy?.title || clip.name)}</div>
      <div class="hint">avg view ≈ ${m.avg_view_pct}% · completion ≈ ${m.completion_pct}% · first word at ${m.first_word_s}s · ${m.words_per_s} words/s · dead air ${m.dead_air_s}s
      ${m.trend_median_views ? ` · topic median ${Number(m.trend_median_views).toLocaleString()} views` : ''}</div></div></div>
    <div class="rep-grid"><div>${bars}</div>
      <div><div class="hint">Predicted retention</div><svg viewBox="0 -5 300 110" class="ret"><polyline points="0,0 300,0" class="g"/><polyline points="0,50 300,50" class="g"/><polyline points="${pts}" class="l"/></svg>
      <div class="hint" style="display:flex;justify-content:space-between"><span>0s</span><span>${m.duration}s</span></div></div></div>
    <h3>🍿 Test audience</h3><div class="panelgrid">${r.panel.map(p => `<div class="pp"><b>${esc(p.name)}</b> <span class="hint">${esc(p.who)}</span>
      <div><span class="pill ${p.score >= 7 ? 'ok' : p.score <= 4 ? 'bad' : ''}">${p.score}/10</span> ${p.swipe_at != null ? `<span class="hint">swiped at ${p.swipe_at}s</span>` : '<span class="hint">watched it all</span>'}</div>
      <div>"${esc(p.reaction)}"</div></div>`).join('')}</div>
    ${r.suggestions.length ? `<h3>🛠 How to make it more viral</h3><ul>${r.suggestions.map(s => `<li>${esc(s)}</li>`).join('')}</ul>` : ''}
    <div class="hint" style="margin-top:10px">${esc(r.note)}</div>`;
  $('reportModal').classList.add('on');
  cleanup(false);
}
export function cleanup(full = true) {
  timers.forEach(clearInterval); timers = []; clearInterval(hudTimer); $('hud').style.display = 'none';
  if (video) { video.pause(); video.removeAttribute('src'); video.load(); video = null; }
  const sc = screenItem(); if (sc) { const m = sc.group.userData.screenMat; m.map = sc.group.userData.idleTex; m.color.setHex(0xffffff); m.needsUpdate = true; sc.group.userData.portrait.visible = false; }
  setTimeout(() => {
    for (const a of Object.values(audience)) if (a.home) { if (a.inTheater || a.pos.distanceTo(a.home.pos) > 0.3) { a.goTo(a.home.pos, () => { settle(a, a.home, 'sit'); a.inTheater = false; }); } else a.setPose('sit'); }
    const theo = people.theater; if (theo) { theo.inTheater = false; theo.task = null; }
    window.__screening = false;
  }, full ? 0 : 2500);
}
