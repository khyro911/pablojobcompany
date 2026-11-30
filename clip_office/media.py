"""ffmpeg helpers that work on Windows, macOS and Linux."""
import os, re, shutil, subprocess, wave, math, struct
from functools import lru_cache


@lru_cache(maxsize=1)
def ffmpeg_exe() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        raise RuntimeError("ffmpeg not found. Install it (Windows: winget install Gyan.FFmpeg) and reopen the terminal.")


def run(args, cwd=None, timeout=None):
    """Run ffmpeg with args (list, without the exe). Raises with the tail of stderr on failure."""
    cmd = [ffmpeg_exe(), "-hide_banner", *args]
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + r.stderr[-2500:])
    return r


@lru_cache(maxsize=1)
def filters() -> str:
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-filters"], capture_output=True, text=True, errors="replace")
    return r.stdout


def has_filter(name: str) -> bool:
    return re.search(rf"^\s*\S+\s+{re.escape(name)}\s", filters(), re.M) is not None


def probe(path: str) -> dict:
    """Duration (s), width, height, fps, has_audio, via `ffmpeg -i` (no ffprobe needed)."""
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", path], capture_output=True, text=True, errors="replace")
    t = r.stderr
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", t)
    dur = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)) if d else 0.0
    v = re.search(r"Video: .*?(\d{2,5})x(\d{2,5})", t)
    fps = re.search(r"([\d.]+) fps", t)
    return {
        "duration": dur,
        "width": int(v.group(1)) if v else 0,
        "height": int(v.group(2)) if v else 0,
        "fps": float(fps.group(1)) if fps else 30.0,
        "has_audio": "Audio:" in t,
    }


def extract_audio_16k(src: str, dst: str):
    run(["-y", "-i", src, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", dst])


def snapshot(src: str, t: float, dst: str, width=960):
    run(["-y", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "3", dst])


def contact_sheet(src: str, dst: str, duration: float, n=6):
    step = max(duration / n, 0.5)
    run(["-y", "-i", src, "-vf", f"fps=1/{step:.3f},scale=180:320,tile={n}x1:padding=4", "-frames:v", "1", "-q:v", "4", dst])


def black_segments(src: str) -> int:
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", src, "-vf", "blackdetect=d=0.15:pix_th=0.08", "-an", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace")
    return r.stderr.count("black_start")


def mean_volume(src: str):
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", src, "-af", "volumedetect", "-vn", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace")
    m = re.search(r"mean_volume: (-?[\d.]+) dB", r.stderr)
    return float(m.group(1)) if m else None


# ---------- sound effects (generated, license-free) ----------
def _write_wav(path, samples, sr=48000):
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        frames = bytearray()
        for s in samples:
            v = int(max(-1.0, min(1.0, s)) * 32000)
            frames += struct.pack("<hh", v, v)
        w.writeframes(bytes(frames))


def make_sfx(folder: str):
    os.makedirs(folder, exist_ok=True)
    sr = 48000
    import random
    rnd = random.Random(7)
    if not os.path.exists(os.path.join(folder, "whoosh.wav")):
        n = int(0.32 * sr); out = []; lp = 0.0
        for i in range(n):
            t = i / n
            env = math.sin(math.pi * t) ** 2
            lp += (rnd.uniform(-1, 1) - lp) * (0.05 + 0.5 * t)  # brightening noise sweep
            out.append(lp * env * 0.9)
        _write_wav(os.path.join(folder, "whoosh.wav"), out)
    if not os.path.exists(os.path.join(folder, "boom.wav")):
        n = int(0.8 * sr); out = []; ph = 0.0
        for i in range(n):
            t = i / sr
            f = 45 + 90 * math.exp(-9 * t)
            ph += 2 * math.pi * f / sr
            out.append(0.9 * math.sin(ph) * math.exp(-4.5 * t))
        _write_wav(os.path.join(folder, "boom.wav"), out)
    if not os.path.exists(os.path.join(folder, "ding.wav")):
        n = int(0.5 * sr)
        out = [0.35 * (math.sin(2 * math.pi * 1568 * i / sr) + 0.6 * math.sin(2 * math.pi * 2093 * i / sr)) * math.exp(-7 * i / sr)
               for i in range(n)]
        _write_wav(os.path.join(folder, "ding.wav"), out)
    if not os.path.exists(os.path.join(folder, "scratch.wav")):  # record-scratch for freeze frames
        n = int(0.42 * sr); out = []; ph = 0.0
        for i in range(n):
            t = i / sr
            f = 900 * math.exp(-6 * t) + 120 + 400 * math.sin(2 * math.pi * 9 * t) ** 2
            ph += 2 * math.pi * f / sr
            saw = 2 * ((ph / (2 * math.pi)) % 1) - 1
            out.append((0.55 * saw + 0.35 * rnd.uniform(-1, 1)) * min(1, t * 60) * math.exp(-3.5 * t))
        _write_wav(os.path.join(folder, "scratch.wav"), out)
    if not os.path.exists(os.path.join(folder, "pop.wav")):  # bubbly pop when the arrow appears
        n = int(0.16 * sr); out = []; ph = 0.0
        for i in range(n):
            t = i / sr
            ph += 2 * math.pi * (380 + 2600 * t) / sr
            out.append(0.7 * math.sin(ph) * math.exp(-28 * t))
        _write_wav(os.path.join(folder, "pop.wav"), out)


def gray_frame(src: str, t: float, w=64, h=36) -> bytes:
    """Tiny grayscale frame at time t (raw bytes, w*h)."""
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", src, "-frames:v", "1",
                        "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"], capture_output=True)
    return r.stdout if len(r.stdout) == w * h else b""
