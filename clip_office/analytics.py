"""Theo, the Virality Analyst: predicts how a clip will hold viewers and how shareable it is.

These are estimates from the clip itself (hook, pacing, energy, payoff, length, title), optionally boosted by
YouTube data for the topic and an AI audience panel. Real results always depend on the algorithm and timing.
"""
import math, re, subprocess
import numpy as np
from . import media, llm, seo
from .render import Timeline

PERSONAS = [  # the theater audience
    {"id": "a1", "name": "Jay", "who": "GTA & open-world fan, 19", "likes": ["gta", "car", "police", "money", "rich"], "patience": 1.0},
    {"id": "a2", "name": "Mia", "who": "casual scroller, 24", "likes": ["funny", "fail", "what"], "patience": 0.6},
    {"id": "a3", "name": "Leo", "who": "follows streamers, 16", "likes": ["bro", "streamer", "chat"], "patience": 0.9},
    {"id": "a4", "name": "Ana", "who": "doesn't play games, 31", "likes": ["story", "money", "family"], "patience": 0.5},
    {"id": "a5", "name": "Kai", "who": "hardcore gamer, 22", "likes": ["glitch", "trick", "insane"], "patience": 0.8},
    {"id": "a6", "name": "Zoe", "who": "meme lover, 18", "likes": ["no way", "fail", "why"], "patience": 0.7},
    {"id": "a7", "name": "Ben", "who": "dad of two, 42", "likes": ["family", "funny", "kid"], "patience": 0.75},
    {"id": "a8", "name": "Ivy", "who": "TikTok addict, 20", "likes": ["wait", "watch", "omg"], "patience": 0.45},
    {"id": "a9", "name": "Max", "who": "speedrunner, 27", "likes": ["fast", "record", "glitch"], "patience": 0.85},
    {"id": "a10", "name": "R0-B0", "who": "robot critic", "likes": [], "patience": 0.7},
]
CURIOSITY = re.compile(r"won't believe|wont believe|watch|wait|nobody|never|how|why|what|insane|crazy|\$|\d", re.I)


def _audio_rms(path, hop=0.25):
    r = subprocess.run([media.ffmpeg_exe(), "-v", "error", "-i", path, "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                       capture_output=True)
    a = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    n = int(8000 * hop)
    if len(a) < n:
        return np.zeros(1)
    k = len(a) // n
    return np.sqrt((a[:k * n].reshape(k, n) ** 2).mean(axis=1) + 1e-9)


def _motion(path, fps=4):
    r = subprocess.run([media.ffmpeg_exe(), "-v", "error", "-i", path, "-vf", f"fps={fps},scale=32:56,format=gray",
                        "-f", "rawvideo", "-"], capture_output=True)
    f = np.frombuffer(r.stdout, dtype=np.uint8)
    n = 32 * 56
    k = len(f) // n
    if k < 2:
        return np.zeros(1)
    fr = f[:k * n].reshape(k, n).astype(np.float32)
    d = np.abs(np.diff(fr, axis=0)).mean(axis=1)
    return np.concatenate([[d[0]], d])


def _norm(x):
    x = np.asarray(x, dtype=np.float32)
    if x.size == 0 or float(x.max() - x.min()) < 1e-6:
        return np.zeros_like(x)
    lo, hi = np.percentile(x, 5), np.percentile(x, 95)
    return np.clip((x - lo) / max(1e-6, hi - lo), 0, 1)


def _resample(x, n):
    if len(x) == n:
        return np.asarray(x, dtype=np.float32)
    if len(x) < 2:
        return np.full(n, float(x[0]) if len(x) else 0.0, dtype=np.float32)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def analyze(clip_path, clip, words, settings, video_name="", research=None, log=print):
    info = media.probe(clip_path)
    D = max(1.0, info["duration"])
    hop = 0.25
    N = int(math.ceil(D / hop))
    energy = _resample(_norm(_audio_rms(clip_path, hop)), N)
    motion = _resample(_norm(_motion(clip_path)), N)
    # speech on the output timeline
    freezes = [(float(m["t"]), float(m["freeze"])) for m in (clip.get("fx") or {}).get("marks", []) if m.get("freeze")]
    tl = Timeline(clip["segments"], freezes)
    speech = np.zeros(N, dtype=np.float32)
    clip_words = []
    for w in words:
        o = tl.out(w[0])
        if o is not None and o < D:
            clip_words.append((o, w[2]))
            i0, i1 = int(o / hop), int(min(D, (tl.out(w[1]) or o + 0.3)) / hop) + 1
            speech[i0:i1] = 1.0
    events = np.zeros(N, dtype=np.float32)
    fxr = (clip.get("render") or {}).get("fx") or {}
    for m in fxr.get("marks", []):
        events[int(m["start"] / hop):int(m["end"] / hop)] = 1.0
    if fxr.get("intro"):
        events[:int(fxr["intro"]["end"] / hop)] = np.maximum(events[:int(fxr["intro"]["end"] / hop)], 0.6)
    interest = 0.34 * energy + 0.22 * motion + 0.26 * speech + 0.18 * events
    k = 6
    interest = np.convolve(interest, np.ones(k) / k, mode="same")

    # ---------- hook (first 3 seconds)
    first_word = clip_words[0][0] if clip_words else D
    hook_txt = " ".join(clip.get("hook", [])) + " " + clip.get("commentary", "")
    h = 30.0
    h += 18 if first_word < 0.6 else (10 if first_word < 1.5 else -10)
    h += 10 if hook_txt.strip() else 0
    h += 12 if clip.get("vo") else 0
    h += 10 if fxr.get("intro") else 0
    h += 10 * float(np.clip(interest[:int(3 / hop)].mean() * 1.6, 0, 1))
    h += 10 if CURIOSITY.search(hook_txt) else 0
    hook = float(np.clip(h, 0, 100))

    # ---------- retention curve
    secs = int(math.ceil(D))
    ret = [100.0]
    swipe0 = 0.42 - 0.30 * hook / 100  # share lost in the first 3 s
    for s in range(1, secs + 1):
        seg = interest[int((s - 1) / hop):int(s / hop)]
        val = float(seg.mean()) if seg.size else 0.3
        if s <= 3:
            drop = swipe0 / 3 * 100 * (1.25 - val * 0.5)
        else:
            drop = (1.6 - val * 1.4) * 1.4
        ret.append(max(1.0, ret[-1] - max(0.05, drop) * ret[-1] / 100))
    avg_view = float(np.mean(ret))
    completion = ret[-1]

    # ---------- pacing, dead air, payoff, loop
    wps = len(clip_words) / D
    dead = 0.0
    quiet = (speech < 0.5) & (energy < 0.25)
    run = 0
    dead_spots = []
    for i, q in enumerate(quiet):
        run = run + 1 if q else 0
        if run * hop >= 1.0:
            dead += hop
            if run * hop == 1.0:
                dead_spots.append(round(i * hop - 0.75, 1))
    pace = 70 + (15 if 2.0 <= wps <= 3.8 else (-10 if wps < 1.2 else 0)) - min(40, dead / D * 120) + 10 * float(motion.mean())
    pace = float(np.clip(pace, 0, 100))
    last = interest[int(len(interest) * 0.55):]
    peak_t = float(np.argmax(interest) * hop)
    payoff = 50 + 25 * (peak_t > D * 0.5) + 15 * bool(fxr.get("marks")) + 10 * float(last.max() if last.size else 0)
    payoff = float(np.clip(payoff, 0, 100))
    length = 100 if 18 <= D <= 40 else (80 if D <= 58 else 50)
    loop = float(np.clip(40 + 40 * (D <= 30) + 20 * (abs(float(interest[-4:].mean()) - float(interest[:4].mean())) < 0.25), 0, 100))
    title = (clip.get("seo") or {}).get("title") or (clip.get("copy") or {}).get("title") or clip.get("title", "")
    seo_s = float(seo.title_score(title))
    n_hash = len((clip.get("seo") or {}).get("hashtags", []))
    seo_s = float(np.clip(seo_s + (5 if 3 <= n_hash <= 5 else 0) + (5 if (clip.get("seo") or {}).get("tags") else 0), 0, 100))
    trend = None
    if research and research.get("videos"):
        mv = max(1, research.get("median_views", 0))
        trend = float(np.clip(math.log10(mv) / 6.3 * 100 + 4 * research.get("over_100k", 0), 0, 100))
    retention_score = float(np.clip(avg_view * 1.15, 0, 100))
    parts = {"hook": (hook, 25), "retention": (retention_score, 28), "pacing": (pace, 10), "payoff": (payoff, 10),
             "length": (length, 5), "rewatch": (loop, 7), "title_seo": (seo_s, 8)}
    if trend is not None:
        parts["trend"] = (trend, 10)
    score = sum(v * w for v, w in parts.values()) / sum(w for _, w in parts.values())

    sugg = []
    if first_word > 1.0: sugg.append(f"Speech starts at {first_word:.1f}s. Cut the silent start so the hook hits instantly.")
    if not clip.get("vo"): sugg.append("Add a hook voiceover (Settings → voice) to grab people in the first second.")
    for t in dead_spots[:3]: sugg.append(f"Dead air around {t:.0f}s. Trim it or add a zoom/caption beat.")
    if D > 45: sugg.append(f"{D:.0f}s is long for a Short. Try to land it under 40s.")
    if peak_t < D * 0.4: sugg.append("The biggest moment comes early. Consider ending sooner after it, or starting closer to it.")
    if seo_s < 60: sugg.append("Title could be stronger: add a number, a curiosity gap, or a clear stake.")
    if trend is not None and trend < 40: sugg.append("This topic is quiet on YouTube right now. Post it alongside a trending angle.")

    panel = _panel(clip, clip_words, D, ret, hook, score, settings, log)
    peaks = sorted(range(len(interest)), key=lambda i: -interest[i])
    peak_times, used = [], []
    for i in peaks:
        t = i * hop
        if all(abs(t - u) > 3 for u in used) and 1.5 < t < D - 0.5:
            used.append(t); peak_times.append(round(t, 2))
        if len(peak_times) >= 3:
            break
    dips = [round(i * hop, 2) for i in range(len(interest)) if interest[i] < 0.18 and i * hop > 3][:6]
    verdict = ("🔥 Viral-worthy" if score >= 80 else "👍 Strong" if score >= 66 else "😐 Needs polish" if score >= 50 else "🧊 Unlikely to pop")
    return {"score": round(score), "verdict": verdict,
            "parts": {k: round(v) for k, (v, _) in parts.items()},
            "metrics": {"duration": round(D, 1), "first_word_s": round(first_word, 2), "words_per_s": round(wps, 2),
                        "dead_air_s": round(dead, 1), "avg_view_pct": round(avg_view), "completion_pct": round(completion),
                        "peak_s": round(peak_t, 1), "trend_median_views": (research or {}).get("median_views")},
            "retention": [round(x, 1) for x in ret], "interest": [round(float(x), 3) for x in interest[::4]],
            "peaks": peak_times, "dips": dips, "suggestions": sugg[:6], "panel": panel,
            "note": "Estimate based on the clip itself" + (" + YouTube topic data" if trend is not None else "") +
                    ". Real views also depend on the algorithm, timing and your channel."}


def _panel(clip, clip_words, D, ret, hook, score, settings, log):
    text = " ".join(w for _, w in clip_words).lower()
    out = []
    if settings.get("provider", "none") != "none":
        try:
            people = "\n".join(f'- {p["id"]}: {p["name"]}, {p["who"]}' for p in PERSONAS)
            prompt = f"""Act as a test audience for a vertical gaming Short ({D:.0f}s).
Hook on screen: {' / '.join(clip.get('hook', []))}. Voiceover: {clip.get('commentary', '')}
Transcript: \"\"\"{text[:2000]}\"\"\"
Predicted average view: {sum(ret) / len(ret):.0f}%.
For each viewer below give an honest 1-10 score, the second they would swipe away (null if they watch to the end) and a
short spoken reaction (max 12 words, in character).
{people}
Return ONLY JSON: {{"panel":[{{"id":"a1","score":7,"swipe_at":null,"reaction":"..."}}]}}"""
            d = llm.extract_json(llm.ask(settings, prompt, want_json=True))
            got = {x["id"]: x for x in d.get("panel", []) if isinstance(x, dict) and x.get("id")}
            for p in PERSONAS:
                x = got.get(p["id"])
                if x:
                    sw = x.get("swipe_at")
                    out.append({"id": p["id"], "name": p["name"], "who": p["who"], "score": int(max(1, min(10, int(x.get("score", 5))))),
                                "swipe_at": (float(sw) if isinstance(sw, (int, float)) and sw < D else None),
                                "reaction": str(x.get("reaction", ""))[:90]})
            if len(out) >= 6:
                return out
        except Exception as e:
            log(f"AI audience failed ({str(e)[:120]}), using built-in audience")
            out = []
    rng = np.random.default_rng(abs(hash(text[:200])) % (2 ** 32))
    # how many of the 10 viewers leave = predicted drop-off by the end; the least patient leave first
    n_leave = int(round((100 - ret[-1]) / 10))
    order = sorted(PERSONAS, key=lambda p: p["patience"] + rng.normal(0, 0.12))
    leavers = {p["id"]: i for i, p in enumerate(order[:n_leave])}
    good = ["Okay that was actually hilarious 😂", "I'd send this to my group chat", "That ending got me!", "Rewatching. Twice.",
            "W clip, instant follow", "Bro the freeze frame 💀", "Didn't expect that at all"]
    mid = ["Not bad, kinda funny", "Good, but slow in the middle", "Hook was ok, payoff meh", "I'd watch, not share", "Decent, needs a stronger ending"]
    bad = ["Swiped. Took too long to start", "Didn't get what was happening", "Meh, seen this before", "Needs a stronger hook", "Lost me in the middle"]
    for p in PERSONAS:
        like = sum(1 for k in p["likes"] if k in text)
        sw = None
        if p["id"] in leavers:
            i = leavers[p["id"]]
            thr = 100 - (i + 0.5) * 10
            sw = next((float(t) for t, v in enumerate(ret) if v < thr), D * 0.8)
            sw = round(min(D - 0.5, max(1.0, sw + rng.uniform(-0.5, 0.5))), 1)
            sc = int(max(1, min(6, round(2 + 4 * sw / D + like * 0.5 + rng.normal(0, 0.7)))))
        else:
            sc = int(max(4, min(10, round((score - 20) / 7.5 + like * 0.5 + rng.normal(0, 1.1)))))
        pool = good if sc >= 8 else mid if sc >= 5 else bad
        if p["id"] == "a10":
            pool = [f"BEEP. Retention model says {sum(ret) / len(ret):.0f}% average view.", "PROCESSING… humor detected. 🤖",
                    "Hook efficiency acceptable. BOOP."]
        out.append({"id": p["id"], "name": p["name"], "who": p["who"], "score": sc, "swipe_at": sw,
                    "reaction": pool[int(rng.integers(0, len(pool)))]})
    return out
