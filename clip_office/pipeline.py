"""The office: six agents that turn a long video into ranked, finished Shorts."""
import json, os, re, threading, time, traceback, uuid
from . import media, llm, render, fx, seo, analytics, youtube

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JOBS = os.path.join(ROOT, "jobs")
INBOX = os.path.join(ROOT, "inbox")
SETTINGS_PATH = os.path.join(ROOT, "settings.json")
os.makedirs(JOBS, exist_ok=True)
os.makedirs(INBOX, exist_ok=True)

DEFAULT_SETTINGS = {
    "provider": "none",              # none | ollama | claude-cli | gemini
    "ollama_url": "http://localhost:11434",
    "ollama_model": "qwen2.5:7b",
    "claude_cmd": "claude",
    "claude_model": "",
    "gemini_api_key": "",
    "gemini_model": "gemini-2.5-flash",
    "whisper_model": "base.en",      # tiny.en | base.en | small.en | medium.en, or a local folder path
    "clips": 5,
    "min_len": 18,
    "max_len": 55,
    "credit_handle": "",             # e.g. @FoltynFamily  (shown under the facecam, first line of descriptions)
    "brand_handle": "@ragdollroom",  # small watermark
    "title_prefix_credit": True,
    "hashtags": "#shorts",
    "extra_description": "",         # e.g. Full video: @FoltynGaming3
    "rules": "Clips must be positive about the creator. No negativity. Keep it accurate to what happened.",
    "x264_preset": "veryfast",
    "fx_enabled": True,              # Fiona: arrows, red circles, freeze frames
    "freeze_seconds": 1.0,
    "ollama_vision_model": "",       # e.g. qwen2.5vl:7b  (lets Ollama SEE frames to aim the circles)
    "voice_engine": "edge",          # edge (free Microsoft neural voices, needs internet) | local (Windows voice) | off
    "voice_name": "en-US-GuyNeural",
    "voice_rate": "+10%",
    "youtube_api_key": "",           # optional: lets Sage research tags and Theo check topic demand
    "youtube_research": True,
}

AGENTS = [
    ("reception", "Rina", "Receptionist", "🛎️", "#FFB340"),
    ("manager", "Mara", "Manager", "👔", "#FFD60A"),
    ("transcriber", "Tess", "Transcriber", "🎧", "#5AC8FA"),
    ("scout", "Rex", "Moment Scout", "🔎", "#FF9F0A"),
    ("fx", "Fiona", "FX Artist", "🎨", "#FF5FA2"),
    ("voice", "Vince", "Voice Actor", "🎙️", "#00C7BE"),
    ("editor", "Eddie", "Editor", "✂️", "#FF3B3B"),
    ("qa", "Quinn", "QA Checker", "🧪", "#34C759"),
    ("copy", "Cole", "Copywriter", "✍️", "#BF5AF2"),
    ("seo", "Sage", "SEO Strategist", "🏷️", "#32D74B"),
    ("theater", "Theo", "Virality Analyst", "📊", "#7D7AFF"),
]


def load_settings():
    s = dict(DEFAULT_SETTINGS)
    if os.path.exists(SETTINGS_PATH):
        try:
            s.update(json.load(open(SETTINGS_PATH, encoding="utf-8")))
        except Exception:
            pass
    return s


def save_settings(new):
    s = load_settings()
    s.update({k: v for k, v in new.items() if k in DEFAULT_SETTINGS})
    for k, lo, hi in (("clips", 1, 12), ("min_len", 5, 120), ("max_len", 10, 180)):
        try:
            s[k] = max(lo, min(hi, int(float(s[k]))))
        except (TypeError, ValueError):
            s[k] = DEFAULT_SETTINGS[k]
    if s["max_len"] <= s["min_len"]:
        s["max_len"] = s["min_len"] + 10
    try:
        s["freeze_seconds"] = max(0.0, min(3.0, float(s["freeze_seconds"])))
    except (TypeError, ValueError):
        s["freeze_seconds"] = DEFAULT_SETTINGS["freeze_seconds"]
    for k in ("fx_enabled", "title_prefix_credit", "youtube_research"):
        if isinstance(s[k], str):
            s[k] = s[k].lower() in ("1", "true", "yes", "on")
    for k in ("gemini_api_key", "youtube_api_key", "credit_handle", "brand_handle", "hashtags"):
        if isinstance(s.get(k), str):
            s[k] = s[k].strip()
    json.dump(s, open(SETTINGS_PATH, "w", encoding="utf-8"), indent=2)
    return s


class Office:
    def __init__(self):
        self.lock = threading.Lock()
        self.agents = {a[0]: {"id": a[0], "name": a[1], "role": a[2], "emoji": a[3], "color": a[4],
                              "status": "idle", "task": "Waiting for work", "progress": 0, "log": []} for a in AGENTS}
        self.whiteboard = {"title": "No job yet", "steps": [], "clips": []}
        self.current = None
        self.queue = []
        self.events = []  # chat between staff, shown as walk-overs + speech bubbles in the 3D office
        self.event_id = 0
        threading.Thread(target=self._worker, daemon=True).start()

    # ---------- state helpers ----------
    def say(self, agent, msg, status=None, progress=None, task=None):
        with self.lock:
            a = self.agents[agent]
            a["log"].append(time.strftime("%H:%M:%S ") + msg)
            a["log"] = a["log"][-200:]
            if status: a["status"] = status
            if progress is not None: a["progress"] = int(progress)
            if task: a["task"] = task

    def chat(self, frm, to, text):
        """frm walks over to `to` (an agent id or 'all') and says text."""
        with self.lock:
            self.event_id += 1
            self.events.append({"id": self.event_id, "from": frm, "to": to, "text": text, "time": time.time()})
            self.events = self.events[-60:]
        self.say(frm, f"→ {self.agents[to]['name'] if to in self.agents else 'team'}: {text}")
        time.sleep(1.2)  # give the 3D office a moment to show the walk-over

    def step(self, name, state):
        with self.lock:
            for s in self.whiteboard["steps"]:
                if s["name"] == name:
                    s["state"] = state

    def snapshot(self):
        with self.lock:
            return {"agents": list(self.agents.values()), "whiteboard": self.whiteboard, "events": self.events[-30:],
                    "current": self.current, "queue": [q["video"] for q in self.queue], "jobs": list_jobs()}

    # ---------- jobs ----------
    def submit(self, video_path, layout):
        job = {"id": time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4], "video": video_path, "layout": layout,
               "created": time.time(), "status": "queued", "clips": []}
        os.makedirs(os.path.join(JOBS, job["id"]), exist_ok=True)
        self._save(job)
        with self.lock:
            self.queue.append(job)
        self.say("manager", f"New job: {os.path.basename(video_path)}", task="Job queued")
        return job

    def _save(self, job):
        json.dump(job, open(os.path.join(JOBS, job["id"], "job.json"), "w", encoding="utf-8"), indent=2)

    def _worker(self):
        while True:
            job = None
            with self.lock:
                if self.queue and not self.current:
                    job = self.queue.pop(0)
                    self.current = job["id"]
            if not job:
                time.sleep(0.5); continue
            try:
                self.run_job(job)
            except Exception as e:
                job["status"] = "error"; job["error"] = str(e)
                import logging; logging.getLogger("pablo").error("job %s failed\n%s", job.get("id"), traceback.format_exc())
                self.say("manager", "Job failed: " + str(e)[:300], status="error", task="Job failed")
                traceback.print_exc()
            finally:
                self._save(job)
                with self.lock:
                    self.current = None

    def run_job(self, job):
        S = load_settings()
        jdir = os.path.join(JOBS, job["id"])
        for a in self.agents.values():
            a.update(status="idle", progress=0, task="Waiting")
        with self.lock:
            self.whiteboard = {"title": os.path.basename(job["video"]), "steps": [
                {"name": n, "state": "todo"} for n in ("Check-in", "Plan", "Transcribe", "Find moments", "Effects", "Voice", "Edit", "QA", "Copy", "SEO", "Screening")],
                "clips": []}
        job["status"] = "running"

        # ---- Receptionist ----
        self.step("Check-in", "doing")
        self.say("reception", f"Checking in {os.path.basename(job['video'])}", status="working", task="Checking in a video", progress=30)
        mb = os.path.getsize(job["video"]) / 1e6 if os.path.exists(job["video"]) else 0
        self.say("reception", f"Package received: {mb:.0f} MB, layout: {job['layout'].get('mode')}", status="done", progress=100,
                 task="Video checked in")
        self.step("Check-in", "done")
        self.chat("reception", "manager", f"A new video just arrived: {os.path.basename(job['video'])[:40]}. Here you go!")

        # ---- Manager ----
        self.step("Plan", "doing")
        self.say("manager", "Reading the brief and checking the video", status="working", task="Planning the job")
        info = media.probe(job["video"])
        if not info["duration"]:
            raise RuntimeError("Could not read that video file.")
        job["info"] = info
        provider = S["provider"]
        self.say("manager", f"{info['width']}x{info['height']}, {info['duration'] / 60:.1f} min. "
                            f"Brain: {provider}. Target: {S['clips']} clips of {S['min_len']}-{S['max_len']}s. "
                            f"Layout: {job['layout'].get('mode')}", progress=100, status="done", task="Plan ready")
        if not media.has_filter("ass"):
            self.say("manager", "Note: this ffmpeg has no libass, captions will be simpler. Install Gyan.FFmpeg for full style.")
        self.step("Plan", "done")
        self.chat("manager", "transcriber", f"New video in! {info['duration'] / 60:.0f} minutes. Can you write down everything they say?")

        # ---- Transcriber ----
        self.step("Transcribe", "doing")
        words, segments = self.transcribe(job, jdir, S, info)
        self.step("Transcribe", "done")
        self.chat("transcriber", "scout", f"Transcript's ready: {len(words)} words. Find us the gold, Rex!")

        # ---- Scout ----
        self.step("Find moments", "doing")
        clips = self.scout(segments, words, info, S)
        job["clips"] = clips
        with self.lock:
            self.whiteboard["clips"] = [{"rank": c["rank"], "name": c["name"], "why": c.get("why", ""),
                                         "len": round(sum(b - a for a, b in c["segments"]), 1), "state": "planned"} for c in clips]
        self._save(job)
        self.step("Find moments", "done")
        if clips:
            self.chat("scout", "fx", f"Top pick is #{clips[0]['rank']} {clips[0]['name']}. Mark the big moments!")

        # ---- FX Artist ----
        self.step("Effects", "doing")
        self.effects(job, clips, info, S, jdir)
        self.step("Effects", "done")
        self.chat("fx", "voice", "Arrows and circles are planned. Need the hook voice lines!")

        # ---- Voice Actor ----
        self.step("Voice", "doing")
        self.voice(clips, S, jdir)
        self.step("Voice", "done")
        self.chat("voice", "editor", "Voiceovers recorded. All yours, Eddie!")

        # ---- Editor ----
        self.step("Edit", "doing")
        for i, c in enumerate(clips):
            self.say("editor", f"Cutting #{c['rank']} {c['name']}", status="working", task=f"Editing clip {i + 1}/{len(clips)}",
                     progress=100 * i / len(clips))
            out = os.path.join(jdir, f"{c['rank']:02d}_{c['name']}.mp4")
            try:
                r = render.render_clip(job["video"], info, c, words, job["layout"], out, os.path.join(jdir, f"work_{c['rank']:02d}"),
                                       S, log=lambda m: self.say("editor", m))
                c["file"] = os.path.basename(out); c["duration"] = r["duration"]; c["render"] = {"fx": r.get("fx")}
                self._wb_clip(c["rank"], "edited")
            except Exception as e:
                c["error"] = str(e)[-800:]
                self.say("editor", f"Clip #{c['rank']} failed: {str(e)[-300:]}")
                self._wb_clip(c["rank"], "failed")
        self.say("editor", "All cuts done", status="done", progress=100, task="Edits done")
        self.step("Edit", "done")
        self.chat("editor", "qa", "Renders are done. Can you check them?")

        # ---- QA ----
        self.step("QA", "doing")
        for i, c in enumerate([c for c in clips if c.get("file")]):
            self.say("qa", f"Checking #{c['rank']}", status="working", task="Checking renders", progress=100 * i / max(1, len(clips)))
            p = os.path.join(jdir, c["file"])
            pi = media.probe(p)
            sheet = p.replace(".mp4", "_sheet.jpg")
            media.contact_sheet(p, sheet, pi["duration"])
            issues = []
            if not (S["min_len"] - 3 <= pi["duration"] <= S["max_len"] + 3): issues.append(f"length {pi['duration']:.1f}s")
            if media.black_segments(p): issues.append("black frames")
            mv = media.mean_volume(p)
            if mv is not None and mv < -30: issues.append("audio very quiet")
            thumb = p.replace(".mp4", "_thumb.jpg")
            media.snapshot(p, min(1.5, pi["duration"] / 2), thumb, 360)
            c["thumb"] = os.path.basename(thumb)
            c["qa"] = {"issues": issues, "mean_db": mv, "sheet": os.path.basename(sheet)}
            self.say("qa", f"#{c['rank']}: " + ("passed" if not issues else "check: " + ", ".join(issues)))
            self._wb_clip(c["rank"], "passed QA" if not issues else "needs a look")
        self.say("qa", "QA finished", status="done", progress=100, task="QA done")
        self.step("QA", "done")
        self.chat("qa", "copy", "QA done. Write the titles, Cole!")

        # ---- Copywriter ----
        self.step("Copy", "doing")
        self.say("copy", "Drafting descriptions and pinned comments", status="working", task="Writing copy")
        for c in clips:
            title = c.get("title") or " ".join(c.get("hook", [])).strip()
            cr = S["credit_handle"].strip()
            if cr and S.get("title_prefix_credit") and cr.lower() not in title.lower():
                title = f"{cr} {title}"
            desc_parts = [cr] if cr else []
            desc_parts += ["", c.get("description", "").strip()]
            if S["extra_description"].strip(): desc_parts += ["", S["extra_description"].strip()]
            if S["hashtags"].strip(): desc_parts.append(S["hashtags"].strip())
            c["copy"] = {"title": title[:100], "description": "\n".join(desc_parts).strip("\n"),
                         "pinned_comment": c.get("pinned_comment", "")}
        self.say("copy", "Drafts ready", status="done", progress=100, task="Copy done")
        self.step("Copy", "done")
        self.chat("copy", "seo", "Drafts are ready. Make them rank, Sage!")

        # ---- SEO Strategist ----
        self.step("SEO", "doing")
        self.optimize_seo(job, clips, words, S)
        self.step("SEO", "done")
        self.chat("seo", "theater", "Titles, tags and hashtags are locked in. Screen them, Theo!")

        # ---- Virality Analyst ----
        self.step("Screening", "doing")
        self.screening(job, clips, words, S)
        self.step("Screening", "done")
        best = max([c for c in clips if c.get("virality")], key=lambda c: c["virality"]["score"], default=None)
        if best:
            self.chat("theater", "manager", f"Best clip: #{best['rank']} scored {best['virality']['score']}/100. {best['virality']['verdict']}")
        self.write_posting_info(jdir, clips)
        job["status"] = "done"
        self.chat("manager", "all", "Great work team! Coffee break ☕")
        self.say("manager", f"Job done: {sum(1 for c in clips if c.get('file'))} clips ready", status="done", task="Job done")

    # ---------- SEO Strategist ----------
    def _research(self, S, query):
        key = (S.get("youtube_api_key") or "").strip()
        if not key or not S.get("youtube_research", True) or not query:
            return None
        try:
            return youtube.research(key, query)
        except Exception as e:
            self.say("seo", f"YouTube research skipped: {str(e)[:160]}")
            return None

    def optimize_seo(self, job, clips, words, S):
        self.say("seo", "Optimizing titles, tags and hashtags", status="working", task="SEO")
        name = os.path.basename(job["video"])
        for i, c in enumerate(clips):
            text = " ".join(w[2] for w in words if any(a <= w[0] <= b for a, b in c["segments"]))
            topic = seo.topic_from_filename(name)
            q = (topic + " " + " ".join(seo.keywords(text)[:2])).strip()
            research = self._research(S, q)
            if research:
                self.say("seo", f"#{c['rank']}: studied {len(research['videos'])} top Shorts for \"{q}\" (median {research['median_views']:,} views)")
            c["_research"] = research
            r = seo.optimize(c, text, name, S, research, log=lambda m: self.say("seo", m))
            c["seo"] = r
            c["copy"]["title"] = r["title"]
            body = c["copy"]["description"]
            if r["description"] and r["description"] not in body:
                body = body + "\n\n" + r["description"]
            tags_line = " ".join(r["hashtags"])
            body = "\n".join(l for l in body.split("\n") if not (l.strip().startswith("#") and len(l.split()) <= 6))
            c["copy"]["description"] = (body.strip() + "\n\n" + tags_line).strip()
            c["copy"]["tags"] = ", ".join(r["tags"])
            self.say("seo", f"#{c['rank']}: \"{r['title']}\" (title score {r['title_options'][0]['score'] if r['title_options'] else '?'})",
                     progress=100 * (i + 1) / max(1, len(clips)))
        self.say("seo", "SEO done", status="done", progress=100, task="SEO done")

    # ---------- Virality Analyst ----------
    def screening(self, job, clips, words, S):
        self.say("theater", "Screening every clip for the test audience", status="working", task="Screening clips")
        jdir = os.path.join(JOBS, job["id"])
        done = [c for c in clips if c.get("file")]
        for i, c in enumerate(done):
            try:
                v = analytics.analyze(os.path.join(jdir, c["file"]), c, words, S, os.path.basename(job["video"]),
                                      c.get("_research"), log=lambda m: self.say("theater", m))
                c["virality"] = v
                self.say("theater", f"#{c['rank']}: {v['score']}/100 {v['verdict']} (avg view {v['metrics']['avg_view_pct']}%)",
                         progress=100 * (i + 1) / max(1, len(done)))
                self._wb_clip(c["rank"], f"score {v['score']}")
            except Exception as e:
                self.say("theater", f"#{c['rank']}: screening failed ({str(e)[:160]})")
        for c in clips:
            c.pop("_research", None)
        self.say("theater", "Screening done", status="done", progress=100, task="Screening done")

    def screen_now(self, job_id, rank):
        """On-demand screening from the theater (re-analyzes one clip)."""
        jdir = os.path.join(JOBS, job_id)
        job = json.load(open(os.path.join(jdir, "job.json"), encoding="utf-8"))
        c = next(x for x in job["clips"] if x.get("rank") == int(rank))
        S = load_settings()
        words = load_words(job, jdir)
        self.say("theater", f"Screening #{c['rank']} {c.get('name')} in the theater", status="working", task="Live screening")
        text = " ".join(w[2] for w in words if any(a <= w[0] <= b for a, b in c["segments"]))
        q = (seo.topic_from_filename(os.path.basename(job["video"])) + " " + " ".join(seo.keywords(text)[:2])).strip()
        research = self._research(S, q)
        v = analytics.analyze(os.path.join(jdir, c["file"]), c, words, S, os.path.basename(job["video"]), research,
                              log=lambda m: self.say("theater", m))
        c["virality"] = v
        self._save(job)
        self.say("theater", f"#{c['rank']}: {v['score']}/100 {v['verdict']}", status="done", task="Screening done", progress=100)
        return v

    def write_posting_info(self, jdir, clips):
        lines = []
        for c in sorted(clips, key=lambda c: -(c.get("virality") or {}).get("score", 0)):
            cp, v = c.get("copy", {}), c.get("virality") or {}
            lines += [f"#{c['rank']}  {c.get('file', '(failed)')}   VIRALITY {v.get('score', '?')}/100 {v.get('verdict', '')}",
                      "TITLE: " + cp.get("title", ""), "DESCRIPTION:", cp.get("description", ""),
                      "TAGS: " + cp.get("tags", ""), "PINNED COMMENT: " + cp.get("pinned_comment", "")]
            if v.get("suggestions"):
                lines += ["TO IMPROVE:"] + ["  - " + x for x in v["suggestions"]]
            lines += ["", "-" * 40, ""]
        open(os.path.join(jdir, "POSTING_INFO.txt"), "w", encoding="utf-8").write("\n".join(lines))

    def _wb_clip(self, rank, state):
        with self.lock:
            for x in self.whiteboard["clips"]:
                if x["rank"] == rank:
                    x["state"] = state

    # ---------- FX Artist ----------
    def effects(self, job, clips, info, S, jdir):
        if not S.get("fx_enabled", True):
            self.say("fx", "Effects are switched off in Settings", status="done", progress=100, task="Effects off")
            return
        how = "AI vision" if llm.can_see(S) else "motion tracking"
        self.say("fx", f"Planning arrows, circles and freeze frames (aiming with {how})", status="working", task="Planning effects")
        work = os.path.join(jdir, "fx_frames")
        for i, c in enumerate(clips):
            self.say("fx", f"#{c['rank']} {c['name']}", progress=100 * i / max(1, len(clips)), task=f"Effects for clip {i + 1}/{len(clips)}")
            spec = {"intro": None, "marks": []}
            t0 = c["segments"][0][0] + 0.8
            pt = fx.locate(job["video"], t0, c.get("intro_target", "streamer"), info, job["layout"], S, work,
                           log=lambda m: self.say("fx", m))
            spec["intro"] = {"pt": pt, "target": c.get("intro_target", "")}
            self.say("fx", f"  intro arrow → {c.get('intro_target') or 'subject'} ({pt.get('how')})")
            for j, m in enumerate(c.get("fx_marks", [])[:2]):
                t = float(m["t"])
                if not any(a + 0.4 < t < b - 0.4 for a, b in c["segments"]):
                    continue
                mp = fx.locate(job["video"], t, m.get("target", ""), info, job["layout"], S, work, log=lambda x: self.say("fx", x))
                spec["marks"].append({"t": t, "pt": mp, "type": m.get("type", "wow"), "label": m.get("label", ""),
                                      "freeze": S["freeze_seconds"] if j == 0 else 0})
                self.say("fx", f"  {m.get('type', 'wow')} mark at {t:.1f}s \"{m.get('label', '')}\" ({mp.get('how')})")
            c["fx"] = spec
        self.say("fx", "Effects planned", status="done", progress=100, task="Effects planned")

    # ---------- Voice Actor ----------
    def voice(self, clips, S, jdir):
        if S.get("voice_engine", "edge") == "off":
            self.say("voice", "Voiceover is off in Settings", status="done", progress=100, task="Voice off")
            return
        self.say("voice", "Recording hook voice lines", status="working", task="Recording")
        for i, c in enumerate(clips):
            line = c.get("commentary", "").strip()
            if not line:
                continue
            self.say("voice", f'#{c["rank"]}: "{line}"', progress=100 * i / max(1, len(clips)))
            r = fx.synth_voice(line, os.path.join(jdir, f"vo_{c['rank']:02d}"), S, log=lambda m: self.say("voice", m))
            if r:
                c["vo"], c["vo_dur"] = r
            else:
                self.say("voice", "  no voice for this one (it will still have the on-screen hook)")
        self.say("voice", "Voice lines done", status="done", progress=100, task="Voice done")

    # ---------- Transcriber ----------
    def transcribe(self, job, jdir, S, info):
        cache = os.path.join(jdir, "transcript.jsonl")
        side = os.path.splitext(job["video"])[0] + ".transcript.jsonl"
        src = cache if os.path.exists(cache) else (side if os.path.exists(side) else None)
        if src:
            self.say("transcriber", f"Using saved transcript ({os.path.basename(src)})", status="working", task="Loading transcript")
        else:
            self.say("transcriber", f"Loading speech model '{S['whisper_model']}' (first time downloads it)", status="working",
                     task="Transcribing")
            from faster_whisper import WhisperModel
            wav = os.path.join(jdir, "audio16k.wav")
            media.extract_audio_16k(job["video"], wav)
            try:
                model = WhisperModel(S["whisper_model"], device="cpu", compute_type="int8")
            except Exception as e:
                raise RuntimeError(f"Couldn't load the speech model '{S['whisper_model']}'. The first job downloads it (about 150 MB for base.en) "
                                   f"from huggingface.co, so check your internet, or pick a smaller model in Settings. Details: {str(e)[:160]}")
            # feed raw samples (decoded by our own ffmpeg) so faster-whisper never needs PyAV,
            # whose newer versions break faster-whisper's own decoder ("metadata_errors")
            segs, _ = model.transcribe(load_wav16k(wav), word_timestamps=True, vad_filter=True, beam_size=1)
            with open(cache, "w", encoding="utf-8") as f:
                for s in segs:
                    f.write(json.dumps({"s": round(s.start, 2), "e": round(s.end, 2), "t": s.text.strip(),
                                        "w": [[round(w.start, 2), round(w.end, 2), w.word] for w in (s.words or [])]}) + "\n")
                    self.say("transcriber", s.text.strip()[:90], progress=min(99, 100 * s.end / info["duration"]))
            src = cache
        segments = [json.loads(l) for l in open(src, encoding="utf-8") if l.strip()]
        words = []
        for s in segments:
            for w in s.get("w", []):
                tok = w[2].strip()
                if words and tok.startswith(",") and re.search(r"\d$", words[-1][2]):
                    words[-1] = [words[-1][0], w[1], words[-1][2] + tok]
                else:
                    words.append([w[0], w[1], tok])
        self.say("transcriber", f"{len(segments)} lines, {len(words)} words", status="done", progress=100, task="Transcript ready")
        return words, segments

    # ---------- Scout ----------
    def scout(self, segments, words, info, S):
        self.say("scout", "Reading the whole transcript for the best moments", status="working", task="Finding moments")
        clips = None
        if S["provider"] != "none":
            try:
                clips = self._scout_ai(segments, info, S)
            except Exception as e:
                self.say("scout", f"AI brain failed ({str(e)[:200]}). Falling back to the built-in picker.")
        if not clips:
            clips = self._scout_builtin(segments, info, S)
        clips = [self._clean_clip(c, words, info, S) for c in clips]
        clips = [c for c in clips if c][: S["clips"]]
        for i, c in enumerate(clips, 1):
            c["rank"] = i
            self.say("scout", f"#{i} {c['name']} ({sum(b - a for a, b in c['segments']):.0f}s): {c.get('why', '')[:120]}")
        self.say("scout", f"Picked {len(clips)} clips", status="done", progress=100, task="Moments picked")
        return clips

    def _scout_ai(self, segments, info, S):
        limit = 36000 if S["provider"] == "ollama" else 350000  # small local models have a smaller memory
        segs = segments
        while True:
            lines = "\n".join(f"[{s['s']:.1f}-{s['e']:.1f}] {s['t']}" for s in segs)
            if len(lines) <= limit or len(segs) < 2:
                break
            segs = [{"s": segs[i]["s"], "e": segs[min(i + 1, len(segs) - 1)]["e"],
                     "t": " ".join(x["t"] for x in segs[i:i + 2])} for i in range(0, len(segs), 2)]
        prompt = f"""You are the Moment Scout in a short-form clipping studio. From this transcript of a {info['duration'] / 60:.1f}-minute video,
pick the {S['clips']} best moments to turn into vertical Shorts, ranked best first.

What makes a great clip:
- It works on its own: a viewer who never saw the video understands it.
- It has a clear payoff (twist, punchline, fail, reveal) and you can hook viewers in the first 2 seconds.
- Total length {S['min_len']}-{S['max_len']} seconds. You may join up to 4 segments (in time order) if together they tell one story or make a montage.
- Never cut mid-sentence: start and end on line boundaries from the transcript.
- Only use what is in the transcript. Do not invent events or quotes.

Rules from the channel owner / campaign:
{S['rules']}

Return ONLY JSON in this shape:
{{"clips":[{{"name":"short_snake_case_slug","why":"one sentence on why it works",
"segments":[[start_seconds,end_seconds]],"payoff":seconds_of_the_punchline,"money_moments":[seconds where a money amount is said],
"hook":["ON-SCREEN LINE 1 (max 26 chars)","line 2 (max 24 chars)"],"keywords":["words to highlight in captions"],
"title":"YouTube/TikTok title, max 80 chars, curiosity without lying","description":"1-2 sentence description",
"pinned_comment":"a question that makes viewers comment",
"commentary":"voiceover said over the first 2 seconds, max 10 words, e.g. You won't believe what this guy just did",
"intro_target":"streamer  (to point the arrow at the facecam)  OR a short description of the thing in the game to point at, e.g. the green sports car",
"fx_marks":[{{"t":seconds_inside_the_clip,"type":"fail|wow|money","label":"max 14 chars, e.g. BRO WHAT / -$500 / NO WAY","target":"what to circle: streamer OR a thing in the game"}}]}}]}}
fx_marks: 1-2 per clip at the funniest/most shocking instants (the first one gets a freeze frame). Use "fail" when someone messes up.

TRANSCRIPT (seconds):
{lines}
"""
        self.say("scout", f"Asking {S['provider']} ({len(prompt) // 4} tokens)…")
        reply = llm.ask(S, prompt, want_json=True)
        data = llm.extract_json(reply)
        clips = data.get("clips") if isinstance(data, dict) else data
        if not clips:
            raise llm.LLMError("no clips in reply")
        return clips

    def _scout_builtin(self, segments, info, S):
        """No-AI picker: finds windows packed with excitement words, money amounts and fast speech."""
        hype = re.compile(r"(!|oh my gosh|oh my god|what\?|no way|wait|bro|let's go|yes|no no|\$|\d+ dollars|crazy|insane|how)", re.I)
        scored = []
        for s in segments:
            dur = max(0.5, s["e"] - s["s"])
            score = len(hype.findall(s["t"])) * 2 + len(s["t"].split()) / dur * 0.3
            scored.append((s["s"], s["e"], score, s["t"]))
        target = (S["min_len"] + S["max_len"]) / 2
        windows = []
        for i in range(len(scored)):
            a = scored[i][0]; tot = 0; j = i
            while j < len(scored) and scored[j][1] - a <= target:
                tot += scored[j][2]; j += 1
            if j > i:
                windows.append((tot, a, scored[j - 1][1], i, j))
        windows.sort(reverse=True)
        picked = []
        for tot, a, b, i, j in windows:
            if b - a < S["min_len"]: continue
            if any(not (b <= pa or a >= pb) for _, pa, pb in picked): continue
            picked.append((tot, a, b))
            if len(picked) >= S["clips"]: break
        out, used = [], set()
        for k, (tot, a, b) in enumerate(picked):
            seg_lines = sorted([x for x in scored if a <= x[0] < b], key=lambda x: -x[2])
            best = next((x for x in seg_lines if x[3].strip().lower() not in used), seg_lines[0])
            used.add(best[3].strip().lower())
            hook = _two_lines(best[3].strip().rstrip(".").upper())
            money = [x[0] for x in seg_lines if re.search(r"\$|\d+ dollars", x[3])]
            title = best[3].strip().rstrip(".")
            title = (title[:1].upper() + title[1:])[:70]
            late = [x for x in seg_lines if x[0] >= a + 0.35 * (b - a)] or seg_lines  # payoff lands later in the clip
            pay = late[0]
            whole = " ".join(x[3] for x in seg_lines).lower()
            amt = re.search(r"\$[\d,]+|\d[\d,]* dollars", " ".join(x[3] for x in late))
            if re.search(r"police|cops|no no|crash|died|dead|caught|fail|oops|wrong|stop", pay[3].lower()):
                kind, label = "fail", pick_cycle(["BRO WHAT", "NOT AGAIN", "BIG MISTAKE"], k)
                line = pick_cycle(["This guy really thought this would work", "Watch what happens next", "He did NOT think this through"], k)
            elif money or "$" in whole:
                kind, label = "money", ("+" + amt.group(0).replace(" dollars", "").rstrip(",")) if amt else "CASH"
                line = pick_cycle(["Watch how fast this guy gets rich", "From broke to rich in seconds", "He just found a money glitch"], k)
            else:
                kind, label = "wow", pick_cycle(["NO WAY", "WAIT WHAT", "INSANE"], k)
                line = pick_cycle(["You won't believe what this guy just did", "Nobody expected this", "Wait for it"], k)
            payoff_t = min(b - 1.0, max(a + 0.4 * (b - a), pay[0] + 0.6))
            out.append({"name": f"moment_{k + 1}", "why": f"Packed with reactions around \"{best[3].strip()[:60]}\" (built-in picker)",
                        "commentary": line, "intro_target": "streamer",
                        "fx_marks": [{"t": payoff_t, "type": kind, "label": label, "target": "the player character"}],
                        "segments": [[a, b]], "payoff": best[0], "money_moments": money, "hook": hook, "keywords": [],
                        "title": title + " 😳", "description": f"\"{best[3].strip()}\" 💀 Watch till the end.",
                        "pinned_comment": "What would you have done here? 👀"})
        return out

    def _clean_clip(self, c, words, info, S):
        try:
            segs = sorted([(float(a), float(b)) for a, b in c.get("segments", [])])
        except Exception:
            return None
        fixed = []
        for a, b in segs:
            a = max(0.0, a); b = min(info["duration"] - 0.05, b)
            inside = [w for w in words if a - 0.4 <= w[0] <= b + 0.2]
            if inside:  # snap to word edges so we never cut a word in half
                a = max(0.0, inside[0][0] - 0.12); b = min(info["duration"] - 0.05, inside[-1][1] + 0.25)
            if b - a >= 1.0:
                fixed.append((round(a, 2), round(b, 2)))
        if not fixed:
            return None
        total = sum(b - a for a, b in fixed)
        while total > S["max_len"] + 2 and len(fixed) > 0:  # trim the end if the brain went long
            a, b = fixed[-1]
            cut = min(b - a - 1, total - S["max_len"])
            fixed[-1] = (a, round(b - cut, 2)); total = sum(b - a for a, b in fixed)
            if cut <= 0: break
        a, b = fixed[-1]  # after trimming, end on a finished word (or sentence if one ends nearby)
        ends = [w[1] for w in words if a + 1 <= w[1] <= b]
        sent = [w[1] for w in words if a + 1 <= w[1] <= b and w[2].rstrip().endswith((".", "!", "?"))]
        if sent and b - sent[-1] < 6:
            fixed[-1] = (a, round(min(info["duration"] - 0.05, sent[-1] + 0.25), 2))
        elif ends:
            fixed[-1] = (a, round(min(info["duration"] - 0.05, ends[-1] + 0.25), 2))
        name = re.sub(r"[^a-z0-9_]+", "_", str(c.get("name", "clip")).lower()).strip("_")[:40] or "clip"
        payoff = c.get("payoff")
        money = [float(x) for x in (c.get("money_moments") or []) if isinstance(x, (int, float))]
        if not money:
            money = [w[0] for w in words if "$" in w[2] and any(a <= w[0] <= b for a, b in fixed)]
        hook = c.get("hook") or ["", ""]
        if isinstance(hook, str): hook = [hook, ""]
        marks = []
        for m in (c.get("fx_marks") or [])[:2]:
            try:
                marks.append({"t": float(m["t"]), "type": m.get("type", "wow") if m.get("type") in ("fail", "wow", "money") else "wow",
                              "label": _no_emoji(m.get("label", ""))[:16], "target": str(m.get("target", ""))[:80]})
            except Exception:
                pass
        return {"name": name, "why": c.get("why", ""), "segments": [list(x) for x in fixed],
                "hook": [_no_emoji(h)[:34] for h in (list(hook) + ["", ""])[:2]],
                "keywords": [str(k) for k in (c.get("keywords") or [])][:12],
                "punch": ([float(payoff)] if isinstance(payoff, (int, float)) else []) + money[:3],
                "boom": [float(payoff)] if isinstance(payoff, (int, float)) else [],
                "ding": money[:4],
                "title": c.get("title", ""), "description": c.get("description", ""),
                "pinned_comment": c.get("pinned_comment", ""),
                "commentary": _no_emoji(c.get("commentary", ""))[:90],
                "intro_target": str(c.get("intro_target", "streamer"))[:80], "fx_marks": marks}


def load_words(job, jdir):
    for p in (os.path.join(jdir, "transcript.jsonl"), os.path.splitext(job["video"])[0] + ".transcript.jsonl"):
        if os.path.exists(p):
            segs = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
            return [[w[0], w[1], w[2].strip()] for s in segs for w in s.get("w", [])]
    return []


def load_wav16k(path):
    import wave, numpy as np
    with wave.open(path, "rb") as w:
        data = w.readframes(w.getnframes())
        ch = w.getnchannels()
    a = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
    return a.reshape(-1, ch).mean(axis=1) if ch > 1 else a


def pick_cycle(options, k):
    return options[k % len(options)]


def _no_emoji(t):
    # the caption font has no emoji, so keep on-screen hooks to plain text
    return re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]", "", str(t)).strip()


def _two_lines(text, width=22):
    words, l1, l2 = text.split(), "", ""
    for w in words:
        if len(l1) + len(w) + 1 <= width and not l2:
            l1 = (l1 + " " + w).strip()
        elif len(l2) + len(w) + 1 <= width:
            l2 = (l2 + " " + w).strip()
        else:
            break
    return [l1, l2]


def list_jobs():
    out = []
    for d in sorted(os.listdir(JOBS), reverse=True):
        p = os.path.join(JOBS, d, "job.json")
        if os.path.exists(p):
            try:
                j = json.load(open(p, encoding="utf-8"))
                for c in j.get("clips", []):  # older jobs had no thumbnails: make them once
                    if c.get("file") and not c.get("thumb"):
                        th = c["file"].replace(".mp4", "_thumb.jpg"); tp = os.path.join(JOBS, d, th)
                        if not os.path.exists(tp) and os.path.exists(os.path.join(JOBS, d, c["file"])):
                            try: media.snapshot(os.path.join(JOBS, d, c["file"]), 1.5, tp, 360)
                            except Exception: pass
                        if os.path.exists(tp): c["thumb"] = th
                out.append({"id": j["id"], "video": os.path.basename(j["video"]), "status": j.get("status"),
                            "clips": [{k: c.get(k) for k in ("rank", "name", "file", "duration", "qa", "copy", "error", "why", "commentary", "thumb", "seo", "virality")}
                                      for c in j.get("clips", [])]})
            except Exception:
                pass
    return out[:20]
