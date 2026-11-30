"""Local web server for the Pablo Job Company. Open http://localhost:8765"""
import logging, mimetypes, os, shutil, socket, sys, time, traceback
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")   # Windows: speech + math libraries can both bring an OpenMP copy; don't crash on it
os.environ.setdefault("OMP_NUM_THREADS", str(max(1, (os.cpu_count() or 4) - 2)))  # leave CPU for the web page
mimetypes.add_type("application/javascript", ".js")  # Windows sometimes maps .js to text/plain, which breaks the 3D page
from fastapi import FastAPI, UploadFile, File, HTTPException, Body
from fastapi import Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from . import pipeline, media, llm, youtube
import json

VERSION = "3.1"
LOG_DIR = os.path.join(pipeline.ROOT, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(filename=os.path.join(LOG_DIR, "server.log"), level=logging.WARNING,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pablo")

app = FastAPI(title="Pablo Job Company")


class FreshStatic(StaticFiles):
    """Static files that the browser always re-checks, so an update is never hidden by an old cached copy."""
    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        r.headers["Cache-Control"] = "no-cache"
        return r


@app.exception_handler(Exception)
async def on_error(request: Request, exc: Exception):
    log.error("%s %s\n%s", request.method, request.url.path, traceback.format_exc())
    return JSONResponse({"detail": f"{type(exc).__name__}: {exc}"}, status_code=500)
office = pipeline.Office()
WEB = os.path.join(os.path.dirname(__file__), "web")
VIDEO_EXT = (".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi")
app.mount("/files", FreshStatic(directory=pipeline.JOBS), name="files")
app.mount("/static", FreshStatic(directory=WEB), name="static")


@app.get("/", response_class=HTMLResponse)
def index():
    html = open(os.path.join(WEB, "index.html"), encoding="utf-8").read()
    return HTMLResponse(html.replace("/static/office3d.js", f"/static/office3d.js?v={VERSION}"), headers={"Cache-Control": "no-store"})


@app.get("/api/health")
def health():
    return {"ok": True, "app": "Pablo Job Company", "version": VERSION, "folder": pipeline.ROOT}


LAYOUT = os.path.join(pipeline.ROOT, "layout.json")


@app.get("/api/status")
def status():
    st = office.snapshot()
    st["inbox_count"] = len(inbox())
    return st


@app.get("/api/layout")
def get_layout():
    if os.path.exists(LAYOUT):
        try:
            return json.load(open(LAYOUT, encoding="utf-8"))
        except Exception:
            pass
    return {}


@app.post("/api/layout")
def save_layout(data: dict = Body(...)):
    json.dump(data, open(LAYOUT, "w", encoding="utf-8"))
    return {"ok": True}


@app.delete("/api/layout")
def reset_layout():
    if os.path.exists(LAYOUT):
        os.replace(LAYOUT, LAYOUT + ".bak")
    return {"ok": True}


@app.post("/api/screen")
def screen(data: dict = Body(...)):
    try:
        return office.screen_now(data["job"], data["rank"])
    except StopIteration:
        raise HTTPException(404, "Clip not found")


@app.post("/api/test-youtube")
def test_youtube():
    key = pipeline.load_settings().get("youtube_api_key", "").strip()
    if not key:
        return {"ok": False, "error": "No YouTube API key saved yet"}
    try:
        return {"ok": True, "reply": youtube.test(key)}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300]}


@app.post("/api/track")
def track(data: dict = Body(...)):
    key = pipeline.load_settings().get("youtube_api_key", "").strip()
    if not key:
        raise HTTPException(400, "Save a YouTube API key in Settings first")
    try:
        return youtube.video_stats(key, data.get("url", ""))
    except Exception as e:
        raise HTTPException(400, str(e)[:300])


@app.get("/api/settings")
def get_settings():
    s = pipeline.load_settings()
    for k in ("gemini_api_key", "youtube_api_key"):
        if s.get(k):
            s[k] = "•••saved•••"
    return s


@app.post("/api/settings")
def post_settings(data: dict = Body(...)):
    for k in ("gemini_api_key", "youtube_api_key"):
        if data.get(k) == "•••saved•••":
            data.pop(k)
    pipeline.save_settings(data)
    return get_settings()


@app.post("/api/test-provider")
def test_provider():
    s = pipeline.load_settings()
    try:
        return {"ok": True, "reply": llm.test_provider(s)}
    except Exception as e:
        return {"ok": False, "error": str(e)[:500]}


@app.get("/api/system")
def system():
    out = {"ffmpeg": None, "libass": False, "whisper": False}
    try:
        out["ffmpeg"] = media.ffmpeg_exe()
        out["libass"] = media.has_filter("ass")
    except Exception as e:
        out["ffmpeg_error"] = str(e)
    try:
        import faster_whisper  # noqa
        out["whisper"] = True
    except Exception:
        pass
    out["claude_cli"] = shutil.which(pipeline.load_settings().get("claude_cmd", "claude")) is not None
    out["anthropic_key_set"] = bool(os.environ.get("ANTHROPIC_API_KEY"))
    return out


@app.get("/api/inbox")
def inbox():
    items = []
    for n in sorted(os.listdir(pipeline.INBOX)):
        p = os.path.join(pipeline.INBOX, n)
        if n.lower().endswith(VIDEO_EXT) and os.path.isfile(p):
            items.append({"name": n, "path": p, "mb": round(os.path.getsize(p) / 1e6, 1)})
    return items


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    name = os.path.basename(file.filename or "video.mp4")
    if not name.lower().endswith(VIDEO_EXT):
        raise HTTPException(400, "Not a video file")
    dst = os.path.join(pipeline.INBOX, name)
    with open(dst, "wb") as f:
        while chunk := await file.read(8 * 1024 * 1024):
            f.write(chunk)
    return {"name": name, "path": dst}


def _resolve(video):
    p = video if os.path.isabs(video) else os.path.join(pipeline.INBOX, video)
    if not os.path.isfile(p):
        raise HTTPException(404, f"Video not found: {p}")
    return p


@app.get("/api/probe")
def probe(video: str):
    return media.probe(_resolve(video))


@app.get("/api/snapshot")
def snapshot(video: str, t: float = 60):
    p = _resolve(video)
    os.makedirs(os.path.join(pipeline.JOBS, "_snaps"), exist_ok=True)
    dst = os.path.join(pipeline.JOBS, "_snaps", f"snap_{int(time.time() * 1000)}.jpg")
    info = media.probe(p)
    if not info.get("duration"):
        raise HTTPException(400, "This file doesn't look like a video ffmpeg can read")
    t = max(0.0, min(float(t), info["duration"] - 0.5))
    try:
        media.snapshot(p, t, dst, 960)
    except Exception as e:
        raise HTTPException(500, f"ffmpeg could not grab a frame: {str(e)[-200:]}")
    if not os.path.exists(dst) or os.path.getsize(dst) < 100:
        raise HTTPException(500, "ffmpeg made no picture for that moment, try another 'Frame at' time")
    for old in sorted(os.listdir(os.path.dirname(dst)))[:-20]:  # keep the snaps folder small
        try: os.remove(os.path.join(os.path.dirname(dst), old))
        except OSError: pass
    return FileResponse(dst, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.post("/api/jobs")
def start_job(data: dict = Body(...)):
    """data = {video: name-in-inbox or full path, layout: {mode: 'camstack'|'fill', cam: [x,y,w,h] in 0..1}}"""
    p = _resolve(data.get("video", ""))
    layout = data.get("layout") or {"mode": "fill"}
    if layout.get("mode") == "camstack" and not layout.get("cam"):
        raise HTTPException(400, "Draw a box around the facecam first, or pick the Fill layout")
    if layout.get("cam") and all(float(v) <= 1.0 for v in layout["cam"]):  # fractions from the UI -> pixels
        info = media.probe(p)
        x, y, w, h = [float(v) for v in layout["cam"]]
        W, H = info["width"], info["height"]
        layout["cam"] = [int(x * W) // 2 * 2, int(y * H) // 2 * 2, max(16, int(w * W) // 2 * 2), max(16, int(h * H) // 2 * 2)]
    job = office.submit(p, layout)
    return {"id": job["id"]}


def _port_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sk:
        return sk.connect_ex(("127.0.0.1", port)) != 0


def main():
    import uvicorn, webbrowser, threading
    port = int(os.environ.get("CLIP_OFFICE_PORT", "8765"))
    if not _port_free(port):
        print(f"\n  !! Port {port} is already used, probably by an older office window that is still open.")
        print("  !! Close the other black window if you see one. Starting this office on another port instead.\n")
        for p in range(port + 1, port + 20):
            if _port_free(p):
                port = p
                break
    threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{port}")).start()
    print(f"\n  Pablo Job Company {VERSION} is open at  http://localhost:{port}")
    print("  KEEP THIS WINDOW OPEN while you use the office. Closing it turns the office off.")
    print(f"  Errors are saved in: {os.path.join(LOG_DIR, 'server.log')}\n")
    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    except Exception:
        log.error("server crashed\n%s", traceback.format_exc())
        raise


if __name__ == "__main__":
    main()
