"""The Editor's tools: turn a clip plan into a finished 1080x1920 Short."""
import os, re, shutil
from . import media
from . import fx as fxmod

FPS = 30
YELLOW_ASS = "&H0AD6FF&"  # BGR for #FFD60A
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(os.path.dirname(HERE), "assets", "fonts")


class Timeline:
    """Source segments in play order, with optional freeze-frames inserted at source times."""

    def __init__(self, segs, freezes=()):
        self.segs = [(float(a), float(b)) for a, b in segs]
        fr = sorted((float(t), float(d)) for t, d in freezes)
        self.pieces = []  # (a, b, freeze_after)
        for a, b in self.segs:
            cur = a
            for t, d in fr:
                if a + 0.3 < t < b - 0.3 and t > cur + 0.3:
                    self.pieces.append((cur, t, d)); cur = t
            self.pieces.append((cur, b, 0.0))
        self.total = round(sum(b - a + f for a, b, f in self.pieces), 3)

    def out(self, t):
        acc = 0.0
        for a, b, f in self.pieces:
            if a <= t <= b:
                return acc + (t - a)
            acc += b - a + f
        return None

    def freeze_windows(self):
        acc, out = 0.0, []
        for a, b, f in self.pieces:
            acc += b - a
            if f:
                out.append((acc, acc + f))
            acc += f
        return out


def src_to_out(t, segs):
    tl = segs if isinstance(segs, Timeline) else Timeline(segs)
    return tl.out(t)


def _ass_time(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def build_cards(words, segs, keywords):
    """Group transcript words that fall inside the clip into short caption cards (output-timeline seconds)."""
    tl = segs if isinstance(segs, Timeline) else Timeline(segs)
    segs = tl
    W = [w for w in words if any(a <= w[0] < b - 0.05 for a, b in tl.segs)]
    hl = re.compile(r"(\$|\d)" + ("|" + "|".join(re.escape(k.lower()) for k in keywords if k) if keywords else ""), re.I)
    cards, cur = [], []
    for w in W:
        cur.append(w)
        if len(cur) >= 3 or re.search(r"[.,!?]$", w[2].strip()):
            cards.append(cur); cur = []
    if cur:
        cards.append(cur)
    total = tl.total
    out = []
    for i, card in enumerate(cards):
        st = src_to_out(card[0][0], segs)
        if st is None:
            continue
        en = src_to_out(card[-1][1], segs) or st + 0.4
        nxt = src_to_out(cards[i + 1][0][0], segs) if i + 1 < len(cards) else total
        en = min(max(en, st + 0.45), (nxt if nxt is not None else total) - 0.02, total)
        toks = re.sub(r"[.,]$", "", " ".join(x[2].strip() for x in card)).upper().split()
        out.append({"start": st, "end": en, "tokens": [(t, bool(hl.search(t))) for t in toks]})
    return out


def _geometry(W, H, layout):
    """Return filter snippets for one input stream: background, optional cam, gameplay; plus text anchor positions."""
    g = {}
    cam = layout.get("cam") if layout.get("mode") == "camstack" else None
    if cam:
        cx, cy, cw, ch = [int(v) for v in cam]
        s = min(600 / cw, 520 / ch)
        tw, th = int(cw * s) // 2 * 2, int(ch * s) // 2 * 2
        camx, camy = (1080 - tw) // 2, 320 + (520 - th) // 2
        A = 1080 / 792
        gw = min(W, int(round(H * A))) // 2 * 2
        x0 = (W - gw) // 2
        if cx < x0 + gw and cx + cw > x0:  # cam overlaps the gameplay crop: move the crop away from it
            if cx + cw / 2 < W / 2:
                x0 = min(W - gw, cx + cw)
            else:
                x0 = max(0, cx - gw)
        g.update(cam=f"crop={cw}:{ch}:{cx}:{cy},scale={tw}:{th}:flags=lanczos", camxy=(camx, camy), camwh=(tw, th),
                 cam_src=(cx, cy, cw, ch), x0=x0, gw=gw, gh=792,
                 game=f"crop={gw}:{H}:{x0}:0,scale=1080:792:flags=lanczos", gamey=860,
                 credit_y=camy + th + 4, caption_y=1470)
    else:
        gw = min(W, int(round(H * 0.8))) // 2 * 2
        x0 = (W - gw) // 2
        g.update(cam=None, cam_src=None, x0=x0, gw=gw, gh=1350,
                 game=f"crop={gw}:{H}:{x0}:0,scale=1080:1350:flags=lanczos", gamey=300,
                 credit_y=1615, caption_y=1380)
    return g


def _caption_y(c, g, avoid):
    y = g["caption_y"]
    for a, b, my, r in avoid:
        if c["start"] < b and c["end"] > a and abs(y - my) < r + 110:
            below, above = my + r + 95, my - r - 175
            return below if below < 1800 else above
    return y


def _write_ass(path, cards, hook, total, g, credit, brand, fx_events=(), avoid=()):
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Montserrat Black,78,&H00FFFFFF,&H00FFFFFF,&H00120F0F,&H64000000,0,0,0,0,100,100,0,0,1,8,3,5,60,60,0,1
Style: Hook,Montserrat Black,80,&H00FFFFFF,&H00FFFFFF,&H00120F0F,&H00000000,0,0,0,0,100,100,0,0,1,7,0,8,40,40,110,1
Style: Credit,Montserrat Black,34,&H00120F0F,&H00120F0F,&H000AD6FF,&H000AD6FF,0,0,0,0,100,100,0,0,3,10,0,5,0,0,0,1
Style: WM,Montserrat Black,26,&H40FFFFFF,&H40FFFFFF,&H80120F0F,&H00000000,0,0,0,0,100,100,0,0,1,4,0,1,40,0,330,1
{fxmod.STYLES}
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    h1, h2 = (hook + ["", ""])[:2]
    ev.append(f"Dialogue: 2,{_ass_time(0)},{_ass_time(min(3.2, total))},Hook,,0,0,0,,{{\\fad(0,200)}}{h1.upper()}"
              + (f"\\N{{\\c{YELLOW_ASS}\\fs70}}{h2.upper()}" if h2 else ""))
    for c in cards:
        txt = " ".join("{\\c" + YELLOW_ASS + "}" + t + "{\\c&HFFFFFF&}" if h else t for t, h in c["tokens"])
        ev.append(f"Dialogue: 1,{_ass_time(c['start'])},{_ass_time(c['end'])},Cap,,0,0,0,,"
                  f"{{\\pos(540,{_caption_y(c, g, avoid):.0f})\\fscx80\\fscy80\\t(0,90,\\fscx100\\fscy100)}}{txt}")
    if credit:
        ev.append(f"Dialogue: 3,{_ass_time(0)},{_ass_time(total)},Credit,,0,0,0,,{{\\pos(540,{g['credit_y']})}}{credit}")
    if brand:
        ev.append(f"Dialogue: 3,{_ass_time(0)},{_ass_time(total)},WM,,0,0,0,,{brand}")
    ev += list(fx_events)
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(ev) + "\n")


def _drawtext_chain(workdir, cards, hook, total, g, credit, brand):
    """Fallback when ffmpeg has no libass: one drawtext per caption, text read from small files."""
    parts, n = [], 0
    def add(text, x, y, size, color, start, end, box=False):
        nonlocal n
        fn = f"t{n}.txt"; n += 1
        with open(os.path.join(workdir, fn), "w", encoding="utf-8") as f:
            f.write(text)
        b = ":box=1:boxcolor=0xFFD60A:boxborderw=12" if box else ":borderw=7:bordercolor=0x0F0F12"
        parts.append(f"drawtext=fontfile=fonts/Montserrat-Black.ttf:textfile={fn}:fontsize={size}:fontcolor={color}"
                     f"{b}:x={x}:y={y}:enable='between(t,{start:.2f},{end:.2f})'")
    h1, h2 = (hook + ["", ""])[:2]
    add(h1.upper(), "(w-text_w)/2", 110, 72, "white", 0, min(3.2, total))
    if h2:
        add(h2.upper(), "(w-text_w)/2", 200, 64, "0xFFD60A", 0, min(3.2, total))
    for c in cards:
        add(" ".join(t for t, _ in c["tokens"]), "(w-text_w)/2", f"{g['caption_y']}-text_h/2", 70, "white", c["start"], c["end"])
    if credit:
        add(credit, "(w-text_w)/2", f"{g['credit_y']}-text_h/2", 32, "0x0F0F12", 0, total, box=True)
    if brand:
        add(brand, 40, 1560, 26, "white@0.75", 0, total)
    return ",".join(parts)


def _plan_fx(clip, tl, g, info):
    """Turn the FX plan (source times / source-fraction points) into canvas coordinates + output times."""
    spec = clip.get("fx") or {}
    W, H = info["width"], info["height"]
    out = {"intro": None, "marks": []}
    it = spec.get("intro")
    if it and it.get("pt"):
        x, y, r = fxmod.to_output(it["pt"], g, W, H)
        out["intro"] = {"x": x, "y": y, "r": r, "start": 0.25, "end": min(tl.total, max(2.6, clip.get("vo_dur", 0) + 0.6))}
    wins = tl.freeze_windows()
    for m in spec.get("marks", []):
        if not m.get("pt"):
            continue
        t_out = tl.out(float(m["t"]))
        if t_out is None:
            continue
        x, y, r = fxmod.to_output(m["pt"], g, W, H)
        fz = float(m.get("freeze") or 0)
        if fz and not any(abs(w0 - t_out) < 0.05 for w0, _ in wins):
            fz = 0.0  # freeze was too close to a cut, so it was skipped
        out["marks"].append({"x": x, "y": y, "r": r, "type": m.get("type", "wow"), "label": m.get("label", ""),
                             "freeze": fz, "start": t_out, "end": min(tl.total, t_out + (fz + 0.55 if fz else 1.6))})
    return out


def render_clip(src, info, clip, words, layout, out_path, workdir, settings, log=print):
    """clip: {segments, hook, punch, boom, ding, keywords, fx?, vo?, vo_dur?}; times are source seconds."""
    os.makedirs(workdir, exist_ok=True)
    fdir = os.path.join(workdir, "fonts")
    if not os.path.isdir(fdir):
        shutil.copytree(FONT_DIR, fdir)
    sfx_dir = os.path.join(workdir, "..", "_sfx")
    media.make_sfx(sfx_dir)
    freezes = [(float(m["t"]), float(m["freeze"])) for m in (clip.get("fx") or {}).get("marks", []) if m.get("freeze")]
    tl = Timeline(clip["segments"], freezes)
    total = tl.total
    W, H = info["width"], info["height"]
    g = _geometry(W, H, layout)
    cards = build_cards(words, tl, clip.get("keywords", []))
    fxp = _plan_fx(clip, tl, g, info)
    credit = settings.get("credit_handle", "").strip()
    brand = settings.get("brand_handle", "").strip()
    use_ass = media.has_filter("ass")
    if use_ass:
        _write_ass(os.path.join(workdir, "captions.ass"), cards, clip.get("hook", ["", ""]), total, g, credit, brand,
                   fxmod.ass_events(fxp, total), [(m["start"], m["end"], m["y"], m["r"]) for m in fxp["marks"]])
        text_filter = "ass=captions.ass:fontsdir=fonts"
    else:
        log("ffmpeg has no libass: using simpler drawtext captions (no circles/arrows)")
        text_filter = _drawtext_chain(workdir, cards, clip.get("hook", ["", ""]), total, g, credit, brand)

    inputs, f = [], []
    for k, (a, b, frz) in enumerate(tl.pieces):
        inputs += ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", os.path.abspath(src)]
        hold = f",tpad=stop_mode=clone:stop_duration={frz:.3f}" if frz else ""
        f.append(f"[{k}:v]fps={FPS}{hold},split=3[a{k}][b{k}][c{k}]" if g["cam"] else f"[{k}:v]fps={FPS}{hold},split=2[a{k}][c{k}]")
        f.append(f"[a{k}]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,boxblur=8:1,scale=1080:1920,"
                 f"eq=brightness=-0.18:saturation=0.8[bg{k}]")
        f.append(f"[c{k}]{g['game']}[gp{k}]")
        if g["cam"]:
            (cx, cy), (tw, th) = g["camxy"], g["camwh"]
            f.append(f"[b{k}]{g['cam']}[cam{k}]")
            f.append(f"[bg{k}]drawbox=x={cx - 6}:y={cy - 6}:w={tw + 12}:h={th + 12}:color=0xFFD60A@1:t=fill[bb{k}]")
            f.append(f"[bb{k}][cam{k}]overlay={cx}:{cy}[t{k}];[t{k}][gp{k}]overlay=0:{g['gamey']},setsar=1[v{k}]")
        else:
            f.append(f"[bg{k}][gp{k}]overlay=0:{g['gamey']},setsar=1[v{k}]")
        pad = f",apad=pad_dur={frz:.3f}" if frz else ""
        if info.get("has_audio", True):
            f.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo{pad}[a_{k}]")
        else:
            f.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{b - a + frz:.3f}[a_{k}]")
    n = len(tl.pieces)
    f.append("".join(f"[v{k}][a_{k}]" for k in range(n)) + f"concat=n={n}:v=1:a=1[cv][ca]")
    # punch zooms, but never while a circle/arrow is on screen (it would knock the drawing off target)
    busy = [(m["start"] - 0.3, m["end"]) for m in fxp["marks"]] + ([(0, fxp["intro"]["end"])] if fxp["intro"] else [])
    P = [p for p in (tl.out(float(t)) for t in clip.get("punch", [])) if p is not None and not any(a <= p <= b for a, b in busy)]
    z = "1+0.07*(" + "+".join(f"between(t,{p:.2f},{p + 0.7:.2f})" for p in P) + ")" if P else "1"
    f.append(f"[cv]scale=w='trunc(1080*({z})/2)*2':h='trunc(1920*({z})/2)*2':eval=frame,crop=1080:1920,"
             f"{text_filter},format=yuv420p[vout]")
    events = [("whoosh", 0.0)]
    acc = 0.0
    for a, b in tl.segs[:-1]:
        acc = tl.out(b)
        if acc is not None:
            events.append(("whoosh", max(0.0, acc - 0.15)))
    if fxp["intro"]:
        events.append(("pop", fxp["intro"]["start"]))
    for m in fxp["marks"]:
        if m["freeze"]:
            events.append(("scratch", m["start"]))
        events.append(("boom", m["start"] + 0.04))
        if m["type"] == "money":
            events.append(("ding", m["start"] + 0.2))
    if not fxp["marks"]:
        events += [("boom", tl.out(float(t))) for t in clip.get("boom", [])]
    events += [("ding", tl.out(float(t))) for t in clip.get("ding", [])]
    events = [(nm, t) for nm, t in events if t is not None and t < total - 0.1]
    for j, (nm, t) in enumerate(events):
        inputs += ["-i", os.path.abspath(os.path.join(sfx_dir, nm + ".wav"))]
        d = int(t * 1000)
        f.append(f"[{n + j}:a]adelay={d}|{d}[s{j}]")
    mix = [f"[s{j}]" for j in range(len(events))]
    vo = clip.get("vo")
    duck = ""
    if vo and os.path.exists(vo):
        inputs += ["-i", os.path.abspath(vo)]
        vi = n + len(events)
        f.append(f"[{vi}:a]aresample=48000,aformat=channel_layouts=stereo,volume=1.6,adelay=150|150[vo]")
        mix.append("[vo]")
        duck = f",volume='if(between(t,0.1,{clip.get('vo_dur', 2) + 0.35:.2f}),0.3,1)':eval=frame"
    f.append(f"[ca]loudnorm=I=-15:TP=-1.5:LRA=11,aresample=48000{duck}[voice]")
    f.append("[voice]" + "".join(mix) + f"amix=inputs={len(mix) + 1}:duration=first:normalize=0,alimiter=limit=0.95[aout]")
    media.run(["-y", *inputs, "-filter_complex", ";".join(f), "-map", "[vout]", "-map", "[aout]",
               "-c:v", "libx264", "-preset", settings.get("x264_preset", "veryfast"), "-crf", "20", "-r", str(FPS),
               "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{total:.3f}", os.path.abspath(out_path)],
              cwd=workdir)
    return {"duration": total, "captions": len(cards), "libass": use_ass, "fx": fxp}
