"""Sage, the SEO Strategist: best title, description, tags and hashtags for each clip."""
import re, string
from collections import Counter
from . import llm, youtube

STOP = set("""a an the and or but if then so to of in on at by for with from up down out over under again further once here there
when where why how all any both each few more most other some such no nor not only own same than too very can will just don should now
i me my we our you your he him his she her it its they them their what which who whom this that these those am is are was were be been
being have has had having do does did doing gonna gotta wanna yeah okay ok oh uh um like got get go going let lets let's know think
right really guys guy bro dude man yes yo hey just one two its it's im i'm dont don't thats that's we're were you're youre this's""".split())
POWER = ["insane", "crazy", "unbelievable", "won't believe", "secret", "never", "finally", "broke", "rich", "epic", "fail", "impossible",
         "shocking", "hilarious", "wait for it", "watch", "how", "why", "best", "worst", "first", "last", "only", "glitch", "trick", "every"]


def keywords(text, extra=""):
    words = re.findall(r"[a-zA-Z0-9$][a-zA-Z0-9$']+", (text + " " + extra).lower())
    words = [w for w in words if w not in STOP and len(w) > 2 and not w.isdigit()]
    c = Counter(words)
    bi = Counter(f"{a} {b}" for a, b in zip(words, words[1:]) if a != b)
    out = [w for w, n in bi.most_common(6) if n > 1] + [w for w, _ in c.most_common(14)]
    seen, res = set(), []
    for w in out:
        if w not in seen:
            seen.add(w); res.append(w)
    return res[:16]


def topic_from_filename(name):
    base = re.sub(r"\.[a-z0-9]+$", "", name or "", flags=re.I)
    base = re.sub(r"[_\-]+", " ", base)
    m = re.findall(r"\b(gta ?\d|gta|minecraft|fortnite|roblox|valorant|cod|warzone|fifa|fc ?\d+|nba ?2k\d*|apex|"
                   r"among us|pokemon|zelda|mario|elden ring|rust|dayz|cs2|league of legends|lol)\b", base, re.I)
    return m[0].upper().replace("GTA6", "GTA 6") if m else ""


def title_score(t):
    """0-100 heuristic for a Shorts title."""
    if not t:
        return 0
    s, L = 50, len(t)
    s += 15 if 30 <= L <= 70 else (5 if 20 <= L <= 90 else -15)
    tl = t.lower()
    s += min(15, 6 * sum(1 for p in POWER if p in tl))
    if re.search(r"\d|\$", t): s += 8
    if "?" in t or re.search(r"\b(how|why|what|who|when)\b", tl): s += 6
    caps = len(re.findall(r"\b[A-Z]{3,}\b", t))
    s += 4 if 1 <= caps <= 2 else (-8 if caps > 4 else 0)
    emo = len(re.findall(r"[\U0001F300-\U0001FAFF]", t))
    s += 4 if 1 <= emo <= 2 else (-6 if emo > 3 else 0)
    if t.count("#") > 2: s -= 8
    return max(0, min(100, s))


def optimize(clip, clip_text, video_name, settings, research=None, log=print):
    """Return {title, title_options:[{title,score}], description, tags, hashtags, keywords, research_used}."""
    credit = settings.get("credit_handle", "").strip()
    topic = topic_from_filename(video_name)
    kws = keywords(clip_text, topic)
    base_tags = settings.get("hashtags", "").split()
    result = None
    if settings.get("provider", "none") != "none":
        try:
            result = _ai(clip, clip_text, topic, kws, credit, settings, research)
        except Exception as e:
            log(f"AI SEO failed ({str(e)[:150]}), using the built-in method")
    if not result:
        result = _builtin(clip, topic, kws, research)
    # final polish + guarantees
    opts = [{"title": o.strip()[:100], "score": title_score(o)} for o in result["titles"] if o and o.strip()]
    opts.sort(key=lambda o: -o["score"])
    best = opts[0]["title"] if opts else (clip.get("title") or "")
    if credit and settings.get("title_prefix_credit") and credit.lower() not in best.lower():
        best = f"{credit} {best}"[:100]
    hashtags = []
    for h in result["hashtags"] + base_tags + ["#shorts"]:
        h = "#" + re.sub(r"[^\w]", "", h.lstrip("#")).lower()
        if len(h) > 2 and h not in hashtags:
            hashtags.append(h)
    hashtags = hashtags[:5] if "#shorts" in hashtags[:5] else hashtags[:4] + ["#shorts"]
    tags, total = [], 0
    for t in result["tags"] + ([topic.lower()] if topic else []) + kws:
        t = re.sub(r"[<>\"#]", "", str(t)).strip().lower()
        if t and t not in tags and total + len(t) + 1 <= 450:
            tags.append(t); total += len(t) + 1
    return {"title": best, "title_options": opts[:5], "description": result["description"].strip(), "tags": tags[:25],
            "hashtags": hashtags, "keywords": kws, "topic": topic, "research_used": bool(research)}


def _builtin(clip, topic, kws, research):
    hook = string.capwords(" ".join(h for h in clip.get("hook", []) if h).strip().lower())
    draft = clip.get("title") or hook
    tp = (topic + " ") if topic else ""
    k1 = kws[0] if kws else "this"
    titles = [draft, f"{tp}{hook} 😳".strip(), (f"He Really Did This in {topic}... 💀" if topic else "He Really Did This... 💀"),
              (f"Wait For The Ending ({topic})" if topic else "Wait For The Ending 😳"), f"Nobody Expected This {tp.strip()} Moment"]
    if research and research.get("title_examples"):
        titles.append(f"{tp}{draft}".strip())
    tags = (research or {}).get("top_tags", [])[:12] + [f"{topic.lower()} clips" if topic else "gaming clips", "funny moments", "shorts"]
    hashtags = (research or {}).get("top_hashtags", [])[:3] + ([f"#{topic.replace(' ', '').lower()}"] if topic else []) + ["#gaming"]
    desc = (clip.get("description") or hook) + (f" {topic} moments you won't believe." if topic else "")
    return {"titles": titles, "tags": tags, "hashtags": hashtags, "description": desc}


def _ai(clip, clip_text, topic, kws, credit, settings, research):
    ex = "\n".join((research or {}).get("title_examples", [])[:8]) or "(no YouTube research available)"
    rtags = ", ".join((research or {}).get("top_tags", [])[:20]) or "(none)"
    prompt = f"""You are Sage, an SEO strategist for YouTube Shorts and TikTok gaming clips.
Clip transcript: \"\"\"{clip_text[:2500]}\"\"\"
On-screen hook: {' / '.join(clip.get('hook', []))}
Draft title: {clip.get('title', '')}
Game/topic: {topic or 'unknown'}   Keywords: {', '.join(kws)}
Top recent Shorts on this topic (with views):
{ex}
Popular tags on those videos: {rtags}

Write 5 different title options (max 70 characters, curiosity + clarity, no clickbait lies, at most 1 emoji, do NOT include the
creator handle {credit or ''}), a 2-3 sentence description that naturally uses the main keywords, 12-20 search tags (lowercase,
mix of broad and specific), and 3-4 hashtags (no #shorts, it is added automatically).
Return ONLY JSON: {{"titles":["..."],"description":"...","tags":["..."],"hashtags":["#..."]}}"""
    d = llm.extract_json(llm.ask(settings, prompt, want_json=True))
    if not d.get("titles"):
        raise llm.LLMError("no titles in reply")
    return {"titles": [str(x) for x in d["titles"]][:6], "description": str(d.get("description", "")),
            "tags": [str(x) for x in d.get("tags", [])], "hashtags": [str(x) for x in d.get("hashtags", [])]}
