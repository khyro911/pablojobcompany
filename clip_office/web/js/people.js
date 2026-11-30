// Animated people (Kenney Mini Characters) and Biscuit the dog (Kenney Cube Pets).
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { THREE, CSS2DObject, scene, loadGLB, findPath, M } from './world.js';

export const now = () => performance.now() / 1000;
const qx = new THREE.Quaternion(), AX = new THREE.Vector3(1, 0, 0);

class Actor {
  async loadModel(path, height) {
    const g = await loadGLB(path);
    this.root = new THREE.Group(); scene.add(this.root);
    this.body = new THREE.Group(); this.root.add(this.body);
    if (!g) { const b = new THREE.Mesh(new THREE.CapsuleGeometry(0.25, 0.8), M(0xff00ff)); b.position.y = 0.7; this.body.add(b); this.actions = {}; return; }
    this.obj = SkeletonUtils.clone(g.scene);
    const b = new THREE.Box3().setFromObject(this.obj);
    this.S = height / (b.max.y - b.min.y);
    this.obj.scale.setScalar(this.S); this.obj.position.y = -b.min.y * this.S;
    this.obj.traverse(o => { if (o.isMesh) { o.castShadow = true; o.frustumCulled = false; } });
    this.body.add(this.obj);
    this.mixer = new THREE.AnimationMixer(this.obj);
    this.actions = {};
    for (const clip of g.animations) this.actions[clip.name] = this.mixer.clipAction(clip);
    this.current = null;
  }
  play(name, { fade = 0.25, once = false, speed = 1 } = {}) {
    const a = this.actions[name] || this.actions.idle;
    if (!a || this.current === a && !once) { if (a) a.timeScale = speed; return; }
    a.reset(); a.timeScale = speed; a.setLoop(once ? THREE.LoopOnce : THREE.LoopRepeat); a.clampWhenFinished = once;
    a.enabled = true; a.setEffectiveWeight(1);
    if (this.current) this.current.crossFadeTo(a, fade, false);
    a.play(); this.current = a; this.currentName = name;
  }
  makeLabels(tagHtml, tagY, onClick) {
    const tag = document.createElement('div'); tag.className = 'tag'; tag.innerHTML = tagHtml; if (onClick) tag.onclick = onClick;
    this.tagEl = tag; this.tag = new CSS2DObject(tag); this.tag.position.set(0, tagY, 0); this.root.add(this.tag);
    const bub = document.createElement('div'); bub.className = 'bubble'; this.bubEl = bub;
    this.bubble = new CSS2DObject(bub); this.bubble.position.set(0, tagY + 0.42, 0); this.root.add(this.bubble);
    this.bubbleUntil = 0;
  }
  say(text, secs = 3.5, feed = true) {
    if (!text || !this.bubEl) return;
    this.bubEl.textContent = text; this.bubEl.classList.add('on'); this.bubbleUntil = now() + secs;
    if (feed && this.data) window.officeUI?.feed(this.data, text);
  }
  get pos() { return this.root.position; }
  goTo(p, then) { this.seated = false; this.path = findPath(this.pos.clone(), p); this.onArrive = then; this.walking = true; }
  face(p) { const d = new THREE.Vector3().subVectors(p, this.pos); if (d.lengthSq() > 1e-4) this.targetYaw = Math.atan2(d.x, d.z); }
  stepWalk(dt) {
    if (!this.path || !this.path.length) return;
    const target = this.path[0], d = new THREE.Vector3().subVectors(target, this.pos); d.y = 0;
    const dist = d.length(), step = this.speed * dt;
    if (dist <= step) { this.pos.x = target.x; this.pos.z = target.z; this.path.shift(); }
    else { d.multiplyScalar(step / dist); this.pos.add(d); this.targetYaw = Math.atan2(d.x, d.z); }
    if (!this.path.length) { this.walking = false; const cb = this.onArrive; this.onArrive = null; cb && cb(); }
  }
  turn(dt) {
    if (this.targetYaw === undefined) return;
    let dy = this.targetYaw - this.root.rotation.y; dy = Math.atan2(Math.sin(dy), Math.cos(dy));
    this.root.rotation.y += dy * Math.min(1, dt * 9);
  }
}

export class Person extends Actor {
  constructor(data, model, opts = {}) {
    super(); this.id = data.id; this.data = data; this.model = model; this.opts = opts;
    this.status = 'idle'; this.path = []; this.speed = 1.7; this.task = null; this.queue = [];
    this.nextIdleAt = now() + 6 + Math.random() * 30; this.reserved = null; this.seated = false; this.pose = 'idle';
  }
  async load() {
    await this.loadModel('people/' + this.model, this.opts.height || 1.5);
    this.armL = this.obj?.getObjectByName('arm-left'); this.armR = this.obj?.getObjectByName('arm-right');
    this.baseL = this.armL?.quaternion.clone(); this.baseR = this.armR?.quaternion.clone();
    const d = this.data;
    this.makeLabels(this.opts.audience ? `${d.name}` : `<i></i>${d.emoji} ${d.name}`, (this.opts.height || 1.5) + 0.35,
      this.opts.audience ? null : () => window.officeUI?.showLog(d.id));
    if (this.opts.audience) this.tagEl.classList.add('aud');
    this.cup = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.045, 0.12, 12), M(0xffffff)); this.cup.visible = false;
    this.cup.position.set(0.32, 0.78, 0.2); this.root.add(this.cup);
    this.pkg = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.3, 0.32), M(0xc89b62)); this.pkg.visible = false; this.pkg.position.set(0, 0.8, 0.32); this.root.add(this.pkg);
    this.play('idle');
  }
  setPose(p) {
    this.pose = p;
    const map = { idle: 'idle', walk: 'walk', sit: 'sit', work: 'sit', cheer: 'emote-yes', no: 'emote-no', talk: 'interact-right',
                  carry: 'holding-both', cup: 'holding-right', pet: 'pick-up', wave: 'emote-yes' };
    this.play(map[p] || 'idle', { speed: p === 'walk' ? 1.35 : 1 });
  }
  update(dt, t) {
    const wasWalking = this.walking;
    this.stepWalk(dt);
    if (this.walking) { this.pose = 'walk'; const want = this.pkg.visible ? 'holding-both' : 'walk'; if (this.currentName !== want) this.play(want, { speed: want === 'walk' ? 1.35 : 1 }); }
    else if (wasWalking && this.pose === 'walk') this.setPose(this.cup.visible ? 'cup' : 'idle');
    this.turn(dt);
    // sitting height
    const sitY = (this.pose === 'sit' || this.pose === 'work') ? (this.sitLift ?? 0.0) : 0;
    this.body.position.y += (sitY - this.body.position.y) * Math.min(1, dt * 10);
    if (this.armL && this.baseL) { this.armL.quaternion.copy(this.baseL); this.armR.quaternion.copy(this.baseR); }
    this.mixer?.update(dt);
    if (this.pose === 'work' && this.armL) { // typing on top of the sitting pose
      qx.setFromAxisAngle(AX, -1.1 + Math.sin(t * 17) * 0.09); this.armL.quaternion.multiply(qx);
      qx.setFromAxisAngle(AX, -1.1 + Math.sin(t * 17 + 1.9) * 0.09); this.armR.quaternion.multiply(qx);
    }
    if (this.cup.visible && !this.walking && (t % 4) < 1.0 && this.armR) { qx.setFromAxisAngle(AX, -1.6); this.armR.quaternion.multiply(qx); }
    if (this.bubbleUntil && now() > this.bubbleUntil) { this.bubEl.classList.remove('on'); this.bubbleUntil = 0; }
  }
}

export class Dog extends Actor {
  constructor() { super(); this.data = { id: 'dog', name: 'Biscuit', emoji: '🐶', color: '#E8A060' }; this.path = []; this.speed = 1.4; this.task = null; this.nextAt = now() + 3; }
  async load() {
    await this.loadModel('pets/animal-dog', 0.62);
    this.makeLabels('🐶 Biscuit', 0.95, () => { this.say(['Woof! 🐾', 'Bork bork!', '*wags tail*', 'Treat? 🦴'][Math.floor(Math.random() * 4)], 2.5, false); this.play('gesture-positive', { once: true }); setTimeout(() => this.play('idle'), 1500); });
    this.tagEl.classList.add('dogtag');
    this.play('idle');
  }
  update(dt, t) {
    const was = this.walking; this.stepWalk(dt);
    if (this.walking && this.currentName !== 'walk' && this.currentName !== 'run') this.play(this.speed > 2 ? 'run' : 'walk');
    if (!this.walking && was) this.play('idle');
    this.turn(dt); this.mixer?.update(dt);
    if (this.bubbleUntil && now() > this.bubbleUntil) { this.bubEl.classList.remove('on'); this.bubbleUntil = 0; }
  }
}
