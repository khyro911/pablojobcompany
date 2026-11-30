// Office life: staff work at their desks, hand off jobs, take coffee, chat, pet Biscuit; the dog does dog things.
import { W, THREE, anchors, deskFor, rand, pick, wbTex, imageTex, videoTexture, furniture, localToWorld } from './world.js';
import { Person, Dog, now } from './people.js';
import { STAFF_MODELS, AUDIENCE } from './catalog.js';

export const people = {};     // staff by id
export const audience = {};   // theater test audience by id
export let dog = null;
const reserved = new Set();

const BANTER = [
  ['Did you see the GTA clip numbers?', 'The red circle did all the work 😂'], ['Who took my coffee mug?', 'Not me… ☕'],
  ['Hook in the first 2 seconds!', 'Or they swipe. Always.'], ['Are the captions too big?', 'Bigger is better 💪'],
  ['Rex found a banger today', 'The money one? 🔥'], ['Loudness at -15 LUFS?', 'You know it 🎧'], ['Credit tag on every clip', 'Rule number one 👍'],
  ['Freeze frame + record scratch', "Chef's kiss 🤌"], ['Is it lunch yet?', 'After this render 😩'], ['Biscuit stole my sandwich', 'He has no regrets 🐶'],
  ['What did Theo score the last one?', 'The audience loved it'], ['Sage, best hashtag ever?', '#shorts, obviously'], ['Vertical or nothing', '9:16 gang 📱'],
];
const REPLIES = ['On it! 👍', 'Got it!', 'Leave it to me 😎', "Let's gooo 🔥", 'Say less', 'Coming right up!'];

function freeAnchor(kind, filter = () => true) {
  const list = anchors(kind).filter(a => !reserved.has(a.key) && filter(a));
  return list.length ? pick(list) : null;
}
function reserve(p, a) { release(p); if (a) { reserved.add(a.key); p.reserved = a.key; } }
function release(p) { if (p.reserved) { reserved.delete(p.reserved); p.reserved = null; } }
function settle(p, a, pose) { p.sitLift = a.h ?? 0.4; p.pos.set(a.pos.x, 0, a.pos.z); p.root.rotation.y = a.yaw; p.targetYaw = a.yaw; p.setPose(pose); p.seated = pose === 'sit' || pose === 'work'; }
function standUp(p) { if (p.seated) { p.seated = false; p.setPose(p.cup.visible ? 'cup' : 'idle'); } p.atDesk = false; }

export function workAnchor(id) {
  const d = deskFor(id); if (!d) return null;
  const a = (d.def.anchors || []).find(x => x.kind === 'work');
  return a ? { pos: localToWorld(d.data, a.at[0], a.at[1]), yaw: (d.data.rot || 0) + a.face, item: d.data, key: d.data.id + ':work', h: a.h ?? 0.44 } : null;
}
function visitAnchor(id) {
  const d = deskFor(id); if (!d) return null;
  const a = (d.def.anchors || []).find(x => x.kind === 'visit');
  return a ? { pos: localToWorld(d.data, a.at[0], a.at[1]), yaw: (d.data.rot || 0) + a.face } : null;
}

// ------------------------------------------------------------------ spawn
export async function spawn(agents) {
  for (const a of agents) {
    if (people[a.id]) continue;
    const p = new Person(a, STAFF_MODELS[a.id] || 'character-male-a');
    await p.load(); people[a.id] = p;
    const w = workAnchor(a.id);
    if (w) { settle(p, w, 'sit'); p.atDesk = true; } else p.pos.set(rand(-4, 0), 0, rand(3, 9));
  }
  const seats = anchors('cinema');
  for (let i = 0; i < AUDIENCE.length; i++) {
    const [id, name, model] = AUDIENCE[i];
    if (audience[id]) continue;
    const p = new Person({ id, name, emoji: '🍿', color: '#ffffff' }, model, { audience: true, height: 1.4 });
    await p.load(); audience[id] = p;
    const s = seats[i]; if (s) { settle(p, s, 'sit'); reserved.add(s.key); p.reserved = s.key; p.home = s; }
  }
  dog = new Dog(); await dog.load();
  const bed = anchors('dogbed')[0]; if (bed) dog.pos.copy(bed.pos);
}

/** after the layout changed in the editor: send everyone back to valid places */
export function relocate() {
  reserved.clear();
  for (const p of Object.values(people)) { p.path = []; p.walking = false; p.task = null; p.cup.visible = false; p.pkg.visible = false;
    const w = workAnchor(p.id); if (w) { settle(p, w, p.status === 'working' ? 'work' : 'sit'); p.atDesk = true; } }
  const seats = anchors('cinema');
  Object.values(audience).forEach((p, i) => { const s = seats[i]; p.path = []; if (s) { settle(p, s, 'sit'); reserved.add(s.key); p.reserved = s.key; p.home = s; } else p.pos.set(0, -50, 0); });
  if (dog) { dog.path = []; const bed = anchors('dogbed')[0]; if (bed) dog.pos.copy(bed.pos); }
}

// ------------------------------------------------------------------ staff actions
function goDesk(p, working) {
  const w = workAnchor(p.id);
  if (!w) { p.task = null; return; }
  release(p);
  if (p.atDesk && p.pos.distanceTo(w.pos) < 0.05) { settle(p, w, working ? 'work' : 'sit'); return; }
  standUp(p); p.task = 'desk';
  p.goTo(w.pos, () => { settle(p, w, working || p.status === 'working' ? 'work' : 'sit'); p.atDesk = true; p.task = null; });
}

function deliver(p, ev) {
  if (Date.now() / 1000 - (ev.time || 0) > 25 && ev.to !== 'all') { p.say(ev.text, 3); return; }  // old news: just say it
  release(p); standUp(p); p.task = 'talk'; p.cup.visible = false;
  const target = ev.to === 'all' ? null : people[ev.to];
  if (p.id === 'reception') p.pkg.visible = true;
  let spot;
  if (target) { const v = target.atDesk ? visitAnchor(target.id) : null; spot = v ? v.pos : target.pos.clone().add(new THREE.Vector3(0.9, 0, 0.4)); }
  else spot = new THREE.Vector3(-1.5, 0, 4.2);
  p.goTo(spot, () => {
    if (target) p.face(target.pos); else p.face(new THREE.Vector3(-1.5, 0, 0));
    p.setPose('talk'); p.say(ev.text, 4);
    setTimeout(() => {
      p.pkg.visible = false; p.setPose('idle');
      if (target) {
        if (!target.seated) target.face(p.pos);
        target.say(pick(REPLIES), 2.5);
      } else {
        for (const o of Object.values(people)) if (o !== p && !o.walking) { release(o); standUp(o); o.task = 'cheer'; o.setPose('cheer');
          o.say(pick(['Yesss! 🎉', 'Coffee time ☕', 'GG team!', '🔥🔥🔥']), 2.5); setTimeout(() => { o.setPose('idle'); o.task = null; o.nextIdleAt = now() + rand(0.5, 3); }, 2400); }
        if (dog) { dog.path = []; dog.walking = false; dog.play('dance'); dog.say('🎉 Woof woof!', 2.5, false); dog.task = 'dance'; setTimeout(() => { dog.task = null; dog.play('idle'); }, 4000); }
        p.setPose('wave');
      }
      setTimeout(() => { p.setPose('idle'); p.task = null; p.nextIdleAt = now() + rand(0.5, 2); }, 2400);
    }, 2600);
  });
}

function idle(p) {
  const free = Object.values(people).filter(o => o !== p && o.status !== 'working' && !o.task && !o.walking);
  const r = Math.random();
  if (r < 0.22) return coffee(p);
  if (r < 0.42 && free.length) return chat(p, pick(free));
  if (r < 0.52) return petDog(p);
  if (r < 0.66) { const a = freeAnchor('sit'); if (a) return sitSomewhere(p, a); }
  if (r < 0.76) { const a = freeAnchor('look'); if (a) return look(p, a); }
  if (r < 0.82) { const a = freeAnchor('drink'); if (a) return look(p, a, '💧'); }
  if (r < 0.88) { const a = freeAnchor('cinema'); if (a) return sitSomewhere(p, a, ['Watching the clips on the big screen 🍿', 'Nice seats 😎']); }
  goDesk(p, false);
  setTimeout(() => { if (!p.task && p.atDesk && p.status !== 'working') p.say(pick(['*leans back*', 'Quick break 😌', 'Checking messages']), 2.5); }, 3500);
}
function coffee(p) {
  const a = freeAnchor('coffee'); if (!a) return idle2(p);
  standUp(p); reserve(p, a); p.task = 'coffee';
  p.goTo(a.pos, () => {
    p.root.rotation.y = a.yaw; p.targetYaw = a.yaw; p.setPose('talk'); p.say(pick(['☕ coffee time', 'Need. Caffeine.', 'One espresso please', '☕☕☕']), 2.5);
    setTimeout(() => {
      p.cup.visible = true; p.setPose('cup'); release(p);
      const s = freeAnchor('sit', x => x.item.type !== 'cinemaSeat') || freeAnchor('chat');
      if (!s) { setTimeout(() => { p.cup.visible = false; p.task = null; }, 6000); return; }
      reserve(p, s);
      p.goTo(s.pos, () => { settle(p, s, s.item.type === 'tableRound' || s.item.type === 'table' ? 'cup' : 'sit'); p.cup.visible = true;
        setTimeout(() => { release(p); standUp(p); p.cup.visible = false; p.task = null; }, rand(7000, 12000)); });
    }, 2600);
  });
}
function idle2(p) { const a = freeAnchor('look'); if (a) look(p, a); else goDesk(p, false); }
function chat(p, o) {
  const a = freeAnchor('chat'); if (!a) return idle2(p);
  reserved.add(a.key); const b = freeAnchor('chat', x => x.item.id === a.item.id) || freeAnchor('chat'); reserved.delete(a.key);
  if (!b) return idle2(p);
  [p, o].forEach(x => { standUp(x); x.task = 'chat'; }); reserve(p, a); reserve(o, b);
  let arrived = 0;
  const go = () => { if (++arrived < 2) return;
    p.face(o.pos); o.face(p.pos); const [l1, l2] = pick(BANTER);
    p.setPose('talk'); p.say(l1, 3);
    setTimeout(() => { p.setPose('idle'); o.setPose('talk'); o.say(l2, 3); }, 2800);
    setTimeout(() => { o.setPose('idle'); [p, o].forEach(x => { release(x); x.task = null; x.nextIdleAt = now() + rand(2, 6); }); }, 6200); };
  p.goTo(a.pos, go); o.goTo(b.pos, go);
}
function petDog(p) {
  if (!dog || dog.task) return idle2(p);
  standUp(p); release(p); p.task = 'pet'; dog.task = 'petted'; dog.path = []; dog.walking = false; dog.play('idle');
  const spot = dog.pos.clone().add(new THREE.Vector3(0.75, 0, 0.35));
  p.goTo(spot, () => { p.face(dog.pos); dog.face(p.pos); p.setPose('pet'); p.say(pick(["Who's a good boy? 🐶", 'Biscuit!! 🥰', 'Good doggo', 'Gimme paw 🐾']), 3);
    setTimeout(() => { dog.play('gesture-positive', { once: true }); dog.say(pick(['*happy wiggle*', 'Woof! 💛', '🐾🐾']), 2.4, false); }, 900);
    setTimeout(() => { p.setPose('idle'); p.task = null; dog.task = null; dog.play('idle'); dog.nextAt = now() + rand(2, 5); }, 3800); });
}
function sitSomewhere(p, a, lines) {
  standUp(p); reserve(p, a); p.task = 'sit';
  p.goTo(a.pos, () => { settle(p, a, 'sit'); if (lines || Math.random() < 0.5) p.say(pick(lines || ['📱 scrolling Shorts for research', 'Watching our clips 😎', '*stretches*']), 3);
    setTimeout(() => { release(p); standUp(p); p.task = null; }, rand(6000, 12000)); });
}
function look(p, a, line) {
  standUp(p); reserve(p, a); p.task = 'look';
  p.goTo(a.pos, () => { p.root.rotation.y = a.yaw; p.targetYaw = a.yaw;
    p.say(line || pick(a.item.type === 'galleryBoard' ? ['Look at these clips 🔥', 'Our best work right here', 'That #1 is a banger'] :
      a.item.type === 'whiteboard' ? ['Hmm, the plan…', 'Who wrote this? 😂', 'Clip #1 looks good'] : ['Nice 👀', 'Love this one']), 3);
    setTimeout(() => { release(p); p.task = null; }, rand(3500, 6000)); });
}
function managerRounds(p) {
  const workers = Object.values(people).filter(o => o.status === 'working' && o !== p);
  if (!workers.length) return idle(p);
  const w = pick(workers), v = visitAnchor(w.id); if (!v) return idle(p);
  standUp(p); release(p); p.task = 'rounds';
  p.goTo(v.pos, () => { p.face(w.pos); p.setPose('talk'); p.say(pick(["How's it going?", 'Looking good! 👀', 'Need anything?']), 2.5);
    setTimeout(() => { p.setPose('idle'); w.say(`${w.data.progress || 0}% done!`, 2.5); }, 1800);
    setTimeout(() => { p.task = null; p.nextIdleAt = now() + rand(3, 7); }, 4200); });
}

// ------------------------------------------------------------------ dog
function dogThink() {
  if (!dog || dog.task || dog.walking) return;
  if (now() < dog.nextAt) return;
  dog.nextAt = now() + rand(6, 14);
  const r = Math.random(), staff = Object.values(people).filter(p => !p.walking);
  if (r < 0.3 && staff.length) { const p = pick(staff); dog.speed = 1.4; dog.goTo(p.pos.clone().add(new THREE.Vector3(rand(-1, 1), 0, 0.9)), () => { dog.face(p.pos); if (Math.random() < 0.5) dog.say(pick(['*sniff sniff*', '🐾', 'Woof?']), 2, false); }); }
  else if (r < 0.45) { const b = anchors('dogbowl')[0]; if (b) { dog.speed = 1.4; dog.goTo(b.pos, () => { dog.face(localToWorld(b.item, 0, 0)); dog.play('eat'); dog.say('nom nom 🍖', 2.5, false); dog.task = 'eat'; setTimeout(() => { dog.task = null; dog.play('idle'); }, 4000); }); } }
  else if (r < 0.62) { const bed = anchors('dogbed')[0]; if (bed) { dog.speed = 1.4; dog.goTo(bed.pos, () => { dog.say('💤', 6, false); dog.task = 'nap'; setTimeout(() => { dog.task = null; }, 9000); }); } }
  else if (r < 0.75) { dog.speed = 3.2; const pts = [0, 1, 2].map(() => new THREE.Vector3(rand(-5, 2), 0, rand(2.5, 12)));
    dog.say('ZOOMIES! 💨', 2, false); dog.goTo(pts[0], () => dog.goTo(pts[1], () => dog.goTo(pts[2], () => { dog.speed = 1.4; }))); }
  else { const f = W.layout.floor; dog.speed = 1.4; dog.goTo(new THREE.Vector3(rand(f.x0 + 2, f.x1 - 2), 0, rand(f.z0 + 2, f.z1 - 2))); }
}

// ------------------------------------------------------------------ sync with the server
let lastEvent = null;
const seenLog = {};
let wbKey = '', galleryKey = '', inboxN = -1;
export function onState(st) {
  W.state = st;
  for (const a of st.agents) {
    const p = people[a.id]; if (!p) continue;
    const was = p.status; p.status = a.status; p.data = a;
    p.tagEl.querySelector('i').className = a.status;
    const d = deskFor(a.id); d?.group.userData.screen?.redraw(a);
    const n = a.log.length;
    if (seenLog[a.id] !== undefined && n > seenLog[a.id] && a.status === 'working' && p.atDesk && !p.bubbleUntil) {
      const line = a.log[n - 1].slice(9); if (!line.startsWith('→')) p.say(line.length > 60 ? line.slice(0, 58) + '…' : line, 2.6);
    }
    seenLog[a.id] = n;
    if (a.status === 'working' && was !== 'working' && p.task !== 'talk' && !p.inTheater) { p.queue = p.queue.filter(e => e.from !== a.id); release(p); p.cup.visible = false; goDesk(p, true); }
  }
  const evs = st.events || [];
  if (lastEvent === null) lastEvent = evs.length ? evs[evs.length - 1].id : 0;
  for (const e of evs) if (e.id > lastEvent) { lastEvent = e.id; people[e.from]?.queue.push(e); }
  const k = JSON.stringify(st.whiteboard); if (k !== wbKey) { wbKey = k; wbTex.redraw(st.whiteboard); }
  // finished clips → gallery posters + display screens
  const clips = []; for (const j of st.jobs || []) for (const c of j.clips || []) if (c.file) clips.push({ job: j.id, video: j.video, ...c });
  W.clips = clips;
  const gk = clips.map(c => c.job + c.rank + (c.virality?.score || '')).join('|');
  if (gk !== galleryKey) { galleryKey = gk; refreshGallery(clips); }
  if (st.inbox_count !== inboxN) { inboxN = st.inbox_count; refreshInbox(inboxN); }
}
export function refreshGallery(clips = W.clips) {
  let i = 0;
  for (const r of W.items.values()) if (r.data.type === 'galleryBoard') for (const pst of r.group.userData.posters || []) {
    const c = clips[i++]; pst.clip = c || null;
    if (c && c.thumb) { pst.mat.map = imageTex(`/files/${c.job}/${encodeURIComponent(c.thumb)}`); pst.mat.color.setHex(0xffffff); }
    else { pst.mat.map = null; pst.mat.color.setHex(0x333844); }
    pst.mat.needsUpdate = true;
    const sc = c?.virality?.score; pst.badgeTex.redraw(c ? (sc ? sc + '/100' : '#' + c.rank) : '', sc >= 80 ? '#FF3B3B' : sc >= 66 ? '#FF9F0A' : '#5b6170');
  }
  let d = 0;
  for (const r of W.items.values()) if (r.data.type === 'displayScreen') {
    const c = clips[d++]; const m = r.group.userData.screenMat;
    if (c) { const v = videoTexture(`/files/${c.job}/${encodeURIComponent(c.file)}`); m.map = v.t; m.color.setHex(0xffffff); } else { m.map = null; m.color.setHex(0x20232b); }
    m.needsUpdate = true;
  }
}
async function refreshInbox(n) {
  for (const r of W.items.values()) if (r.data.type === 'inboxPile') {
    const g = r.group; [...g.children].forEach(c => g.remove(c));
    for (let i = 0; i < Math.min(8, n); i++) { const b = await furniture('furniture/cardboardBoxClosed', 1.3); b.position.set((i % 3) * 0.3 - 0.3, 0.86 + Math.floor(i / 3) * 0.36, (i % 2) * 0.05); b.rotation.y = rand(-0.3, 0.3); g.add(b); }
  }
}

export function think() {
  for (const p of Object.values(people)) {
    if (p.inTheater) continue;
    if (p.queue.length && p.task !== 'talk') { deliver(p, p.queue.shift()); continue; }
    if (p.status === 'working') {
      if (!p.atDesk && p.task !== 'desk' && p.task !== 'talk') { release(p); p.cup.visible = false; goDesk(p, true); }
      else if (p.atDesk && p.pose !== 'work' && !p.walking) p.setPose('work');
      continue;
    }
    if (p.task || p.walking) continue;
    if (p.atDesk && p.pose === 'work') p.setPose('sit');
    if (now() > p.nextIdleAt) { p.nextIdleAt = now() + rand(10, 20); if (p.id === 'manager' && Math.random() < 0.5) managerRounds(p); else idle(p); }
  }
  dogThink();
  // audience chit-chat when no screening
  if (!window.__screening && Math.random() < 0.01) { const a = pick(Object.values(audience)); a?.say(pick(['Popcorn? 🍿', 'When does the next clip start?', 'I hope it has a freeze frame 😂', 'Front row gang']), 2.5, false); }
}
export function updateAll(dt, t) {
  for (const p of Object.values(people)) p.update(dt, t);
  for (const p of Object.values(audience)) p.update(dt, t);
  dog?.update(dt, t);
  for (const r of W.items.values()) if (r.data.type === 'coffeeStation') { const l = r.group.userData.light; if (l) l.material.color.setHex(Object.values(people).some(p => p.task === 'coffee' && p.reserved && p.reserved.startsWith(r.data.id)) && Math.sin(t * 8) > 0 ? 0xffaa00 : 0x33ff66); }
}
export { reserved, settle, release, standUp };
