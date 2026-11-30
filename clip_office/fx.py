"""Fiona's (FX Artist) and Vince's (Voice Actor) tools.

Fiona: finds WHO/WHAT to point at, then draws meme-style effects as ASS vector drawings:
  - intro: red arrow + red circle on the subject while the hook plays
  - marks: freeze frame + spotlight + circle + label (+ red X on fails)
Vince: reads the hook commentary out loud (free voices).
"""
import json, math, os, re, subprocess, sys
from . import media, llm

RED, YELLOW, GREEN, WHITE, BLACK = "&H3B3BFF&", "&H0AD6FF&", "&H59C734&", "&HFFFFFF&", "&H120F0F&"
TYPE_COLOR = {"fail": RED, "wow": YELLOW, "money": GREEN}
STREAMER_TARGETS = {"streamer", "the streamer", "facecam", "cam", "webcam", "creator", "the creator", "streamer's face"}


# ---------------------------------------------------------------- locate the subject
def locate(video, t, target, info, layout, settings, workdir, log=print):
    """Return {"cam": True} or {"x":0-1, "y":0-1, "r":0-1, "how": "..."} in SOURCE frame fractions."""
    cam = layout.get("cam") if layout.get("mode") == "camstack" else None
    tgt = (target or "").strip()
    if cam and tgt.lower().strip(" .'\"") in STREAMER_TARGETS:
        return {"cam": True, "how": "streamer cam"}
    os.makedirs(workdir, exist_ok=True)
    if llm.can_see(settings) and tgt:
        try:
            img = os.path.join(workdir, f"look_{t:.2f}.jpg".replace(":", "_"))
            media.snapshot(video, t, img, 960)
            prompt = (f'This is one frame of a gameplay/stream video. Find: "{tgt}". Reply ONLY with JSON '
                      '{"found": true/false, "x": 0-1, "y": 0-1, "r": 0-1} where x,y is the CENTER of that thing as a '
                      'fraction of image width/height and r is a radius (fraction of width) that circles it.')
            d = llm.extract_json(llm.ask_vision(settings, prompt, img))
            if d.get("found") and 0 <= float(d["x"]) <= 1 and 0 <= float(d["y"]) <= 1:
                return {"x": float(d["x"]), "y": float(d["y"]), "r": min(0.25, max(0.04, float(d.get("r", 0.08)))),
                        "how": "AI vision"}
        except Exception as e:
            log(f"vision failed ({str(e)[:120]}), using motion tracking")
    return _motion_guess(video, t, info, cam)


def _motion_guess(video, t, info, cam):
    """No-AI guess: the area that changes most between two frames; otherwise the third-person character spot."""
    w, h = 64, 36
    a, b = media.gray_frame(video, t - 0.25, w, h), media.gray_frame(video, t, w, h)
    W, H = info["width"], info["height"]
    default = {"x": 0.5, "y": 0.62, "r": 0.09, "how": "character spot"}
    if not a or not b:
        return default
    diff = [abs(a[i] - b[i]) for i in range(w * h)]
    mean = sum(diff) / len(diff) + 1e-6
    if cam:  # ignore the facecam and the outer edges (HUD)
        cx0, cy0 = int(cam[0] / W * w), int(cam[1] / H * h)
        cx1, cy1 = int((cam[0] + cam[2]) / W * w) + 1, int((cam[1] + cam[3]) / H * h) + 1
        for y in range(max(0, cy0), min(h, cy1)):
            for x in range(max(0, cx0), min(w, cx1)):
                diff[y * w + x] = 0
    best, bx, by, k = -1, 0, 0, 9
    for y in range(2, h - k - 2):
        for x in range(4, w - k - 4):
            s = sum(diff[(y + j) * w + x + i] for j in range(k) for i in range(k))
            if s > best:
                best, bx, by = s, x, y
    if best / (k * k) < mean * 2.2:  # whole screen moves (camera pan): no clear subject
        return default
    return {"x": (bx + k / 2) / w, "y": (by + k / 2) / h, "r": 0.09, "how": "motion"}


# ---------------------------------------------------------------- map to the 1080x1920 output
def to_output(pt, g, W, H):
    """Source-fraction point -> (x, y, r) on the vertical canvas, using the layout geometry from render._geometry."""
    if pt.get("cam") and g.get("cam"):
        (cx, cy), (tw, th) = g["camxy"], g["camwh"]
        return cx + tw / 2, cy + th / 2, max(90, min(tw, th) * 0.4)
    sx, sy = pt["x"] * W, pt["y"] * H
    if g.get("cam_src"):
        c = g["cam_src"]
        if c[0] <= sx <= c[0] + c[2] and c[1] <= sy <= c[1] + c[3]:
            (cx, cy), (tw, th) = g["camxy"], g["camwh"]
            return cx + (sx - c[0]) / c[2] * tw, cy + (sy - c[1]) / c[3] * th, max(90, min(tw, th) * 0.4)
    x = (sx - g["x0"]) / g["gw"] * 1080
    y = g["gamey"] + sy / H * g["gh"]
    r = pt.get("r", 0.09) * W / g["gw"] * 1080
    r = max(70, min(240, r))
    x = max(r * 0.6, min(1080 - r * 0.6, x))
    y = max(g["gamey"] + r * 0.5, min(g["gamey"] + g["gh"] - r * 0.5, y))
    return x, y, r


# ---------------------------------------------------------------- ASS drawing helpers
def _t(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def _circle(r, cx=None, cy=None):
    """Circle path. Without cx/cy it is drawn in a 0..2r box (use with \\an5). With them: absolute coordinates."""
    k = 0.5523 * r
    ox, oy = (0, 0) if cx is None else (cx - r, cy - r)
    P = lambda x, y: f"{x + ox:.0f} {y + oy:.0f}"
    c = r
    return (f"m {P(c, 0)} b {P(c + k, 0)} {P(2 * r, c - k)} {P(2 * r, c)} b {P(2 * r, c + k)} {P(c + k, 2 * r)} {P(c, 2 * r)} "
            f"b {P(c - k, 2 * r)} {P(0, c + k)} {P(0, c)} b {P(0, c - k)} {P(c - k, 0)} {P(c, 0)}")


def _poly(points):
    return "m " + " l ".join(f"{x:.0f} {y:.0f}" for x, y in points)


def _arrow(sx, sy, tx, ty, shaft=15, head=74, hw=48):
    dx, dy = tx - sx, ty - sy
    L = math.hypot(dx, dy) or 1
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    bx, by = tx - ux * head, ty - uy * head
    pts = [(sx + px * shaft, sy + py * shaft), (bx + px * shaft, by + py * shaft), (bx + px * hw, by + py * hw), (tx, ty),
           (bx - px * hw, by - py * hw), (bx - px * shaft, by - py * shaft), (sx - px * shaft, sy - py * shaft)]
    return _poly(pts)


def _x_mark(cx, cy, s=44, w=13):
    bars = []
    for ang in (45, -45):
        a = math.radians(ang)
        ux, uy, px, py = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
        bars.append(_poly([(cx - ux * s + px * w, cy - uy * s + py * w), (cx + ux * s + px * w, cy + uy * s + py * w),
                           (cx + ux * s - px * w, cy + uy * s - py * w), (cx - ux * s - px * w, cy - uy * s - py * w)]))
    return " ".join(bars)


STYLES = (
    "Style: FX,Arial,20,&H00FFFFFF,&H00FFFFFF,&H00120F0F,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1\n"
    "Style: Lbl,Montserrat Black,66,&H00FFFFFF,&H00FFFFFF,&H003B3BFF,&H003B3BFF,0,0,0,0,100,100,0,0,3,14,0,5,0,0,0,1\n"
)


def ass_events(fx, total):
    """fx = {"intro": {"x","y","r", "start","end"} | None, "marks": [{"x","y","r","type","label","start","end","freeze"}]}
    Coordinates/times are already on the output canvas/timeline."""
    ev = []
    D = lambda layer, a, b, txt, style="FX": ev.append(f"Dialogue: {layer},{_t(a)},{_t(min(b, total))},{style},,0,0,0,,{txt}")
    it = fx.get("intro")
    if it:
        x, y, r, a, b = it["x"], it["y"], it["r"], it["start"], it["end"]
        # arrow comes in diagonally from whichever side has room for a full-length arrow
        L0 = 300
        ux = uy = None
        for ang in (-35, -145, -10, -170, 35, 145, 80, -90):
            cx_, cy_ = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            sx, sy = x + cx_ * (r + L0), y + cy_ * (r + L0)
            if 70 <= sx <= 1010 and 300 <= sy <= 1800:
                ux, uy = cx_, cy_
                break
        if ux is None:
            ux, uy = (-0.7, -0.7) if x > 540 else (0.7, -0.7)
            sx, sy = max(70, min(1010, x + ux * (r + L0))), max(300, min(1800, y + uy * (r + L0)))
        circ = _circle(r)
        D(6, a, b, f"{{\\an5\\pos({x:.0f},{y:.0f})\\1a&HFF&\\3c{BLACK}\\3a&H40&\\bord16\\fscx150\\fscy150\\t(0,160,\\fscx100\\fscy100)\\p1}}{circ}")
        D(7, a, b, f"{{\\an5\\pos({x:.0f},{y:.0f})\\1a&HFF&\\3c{RED}\\bord9\\fscx150\\fscy150\\t(0,160,\\fscx100\\fscy100)\\p1}}{circ}")
        step, k, t0 = 0.24, 0, a + 0.12
        while t0 < b:  # bouncing arrow: alternate between two tip positions
            off = 0 if k % 2 == 0 else 22
            tx, ty = x + ux * (r + 22 + off), y + uy * (r + 22 + off)
            path = _arrow(sx + ux * off, sy + uy * off, tx, ty)
            D(8, t0, min(b, t0 + step), f"{{\\an7\\pos(0,0)\\1c{RED}\\3c{BLACK}\\bord5\\p1}}{path}")
            t0 += step; k += 1
    for m in fx.get("marks", []):
        x, y, r, a, b = m["x"], m["y"], m["r"], m["start"], m["end"]
        col = TYPE_COLOR.get(m.get("type"), RED)
        circ = _circle(r)
        if m.get("freeze"):
            fe = a + m["freeze"]
            D(5, a, fe, f"{{\\an7\\pos(0,0)\\1c&H000000&\\1a&H66&\\fad(90,90)\\iclip(1,{_circle(r + 10, x, y)})\\p1}}m 0 0 l 1080 0 l 1080 1920 l 0 1920")
        D(6, a, b, f"{{\\an5\\pos({x:.0f},{y:.0f})\\1a&HFF&\\3c{BLACK}\\3a&H40&\\bord17\\fscx170\\fscy170\\t(0,150,\\fscx100\\fscy100)\\p1}}{circ}")
        D(7, a, b, f"{{\\an5\\pos({x:.0f},{y:.0f})\\1a&HFF&\\3c{col}\\bord10\\fscx170\\fscy170\\t(0,150,\\fscx100\\fscy100)\\p1}}{circ}")
        if m.get("type") == "fail":
            mx, my = x + r * 0.78, y - r * 0.78
            D(8, a + 0.12, b, f"{{\\an7\\pos(0,0)\\1c{RED}\\3c{BLACK}\\bord5\\fad(60,0)\\p1}}{_x_mark(mx, my)}")
        label = (m.get("label") or "").upper().strip()
        if label:
            ly = y - r - 78 if y - r - 78 > 150 else y + r + 78
            tcol = BLACK if col == YELLOW else WHITE
            D(9, a + 0.05, b, f"{{\\an5\\pos({max(220, min(860, x)):.0f},{ly:.0f})\\1c{tcol}\\3c{col}\\4c{col}\\fscx30\\fscy30"
                              f"\\t(0,110,\\fscx112\\fscy112)\\t(110,190,\\fscx100\\fscy100)}}{label}", "Lbl")
    return ev


# ---------------------------------------------------------------- Vince: voice
def synth_voice(text, out_base, settings, log=print):
    """Return (path, seconds) or None. Tries Microsoft Edge neural voices (free, online), then the Windows/espeak voice."""
    text = re.sub(r"[\U0001F000-\U0001FAFF☀-➿]", "", text or "").strip()
    engine = settings.get("voice_engine", "edge")
    if not text or engine == "off":
        return None
    tries = ["edge", "local"] if engine == "edge" else ["local"]
    for eng in tries:
        out = out_base + (".mp3" if eng == "edge" else ".wav")
        if eng == "edge":
            code = ("import asyncio,sys,edge_tts\n"
                    "asyncio.run(edge_tts.Communicate(sys.argv[1], sys.argv[2], rate=sys.argv[3]).save(sys.argv[4]))")
            args = [sys.executable, "-c", code, text, settings.get("voice_name", "en-US-GuyNeural"),
                    settings.get("voice_rate", "+10%"), out]
        else:
            code = ("import sys,pyttsx3\ne=pyttsx3.init()\ne.setProperty('rate',190)\n"
                    "e.save_to_file(sys.argv[1], sys.argv[2])\ne.runAndWait()")
            args = [sys.executable, "-c", code, text, out]
        try:
            r = subprocess.run(args, capture_output=True, text=True, timeout=90)
            if r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 1000:
                d = media.probe(out)["duration"]
                if d > 0.3:
                    return out, d
            err = (r.stderr or "").strip().splitlines()
            log(f"{eng} voice failed: {(err[-1] if err else 'no audio')[:160]}")
        except Exception as e:
            log(f"{eng} voice failed: {str(e)[:160]}")
    return None
