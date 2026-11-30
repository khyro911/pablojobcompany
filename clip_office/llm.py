"""AI 'brains' for the office. Every provider takes a prompt and returns text.

- none       : no AI; the Scout uses a simple keyword/energy picker
- ollama     : free, runs on your own computer (https://ollama.com)
- claude-cli : uses your Claude Pro/Max plan through Claude Code (`claude -p`)
- gemini     : Google Gemini API key (has a free tier; check Google's current limits)
"""
import json, os, re, shutil, subprocess, urllib.request, urllib.error


class LLMError(RuntimeError):
    pass


def _post_json(url, payload, headers=None, timeout=900):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise LLMError(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:500]}")
    except urllib.error.URLError as e:
        raise LLMError(f"Could not reach {url}: {e.reason}")


def ask(settings: dict, prompt: str, want_json=True) -> str:
    p = settings.get("provider", "none")
    if p == "ollama":
        base = settings.get("ollama_url", "http://localhost:11434").rstrip("/")
        payload = {"model": settings.get("ollama_model", "qwen2.5:7b"), "stream": False,
                   "messages": [{"role": "user", "content": prompt}], "options": {"temperature": 0.4, "num_ctx": 16384}}
        if want_json:
            payload["format"] = "json"
        r = _post_json(base + "/api/chat", payload)
        return r.get("message", {}).get("content", "")
    if p == "gemini":
        key = settings.get("gemini_api_key", "").strip()
        if not key:
            raise LLMError("Add your Gemini API key in Settings.")
        model = settings.get("gemini_model", "gemini-2.5-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {"contents": [{"parts": [{"text": prompt}]}],
                   "generationConfig": {"temperature": 0.4, **({"responseMimeType": "application/json"} if want_json else {})}}
        r = _post_json(url, payload, headers={"x-goog-api-key": key})
        try:
            return r["candidates"][0]["content"]["parts"][0]["text"]
        except Exception:
            raise LLMError("Unexpected Gemini reply: " + json.dumps(r)[:400])
    if p == "claude-cli":
        exe = shutil.which(settings.get("claude_cmd", "claude"))
        if not exe:
            raise LLMError("Claude Code ('claude') not found. Install it and sign in with your Pro plan (see README).")
        env = dict(os.environ)
        if env.get("ANTHROPIC_API_KEY") and not settings.get("allow_api_key"):
            # Make sure the user's Pro/Max subscription is used, not pay-as-you-go API credits.
            env.pop("ANTHROPIC_API_KEY")
        args = [exe, "-p", "--output-format", "json"]
        if settings.get("claude_model"):
            args += ["--model", settings["claude_model"]]
        r = subprocess.run(args, input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=env, timeout=900)
        if r.returncode != 0:
            raise LLMError("claude -p failed: " + (r.stderr or r.stdout)[-600:])
        try:
            out = json.loads(r.stdout)
            if out.get("is_error"):
                raise LLMError("Claude: " + str(out.get("result"))[:400])
            return out.get("result", "")
        except json.JSONDecodeError:
            return r.stdout
    raise LLMError(f"Provider '{p}' has no model (use the built-in picker).")


def extract_json(text: str):
    """Pull the first JSON object/array out of a model reply."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    for open_c, close_c in (("{", "}"), ("[", "]")):
        s = text.find(open_c)
        e = text.rfind(close_c)
        if s != -1 and e > s:
            try:
                return json.loads(text[s:e + 1])
            except Exception:
                continue
    raise LLMError("The AI did not return valid JSON. Try again or switch model.")


def test_provider(settings: dict) -> str:
    if settings.get("provider", "none") == "none":
        return "Built-in picker (no AI) is ready."
    reply = ask(settings, 'Reply with exactly this JSON: {"ok": true, "who": "<your model name>"}', want_json=True)
    return "Connected: " + reply.strip()[:200]


def can_see(settings: dict) -> bool:
    p = settings.get("provider", "none")
    return p in ("gemini", "claude-cli") or (p == "ollama" and bool(settings.get("ollama_vision_model", "").strip()))


def ask_vision(settings: dict, prompt: str, image_path: str) -> str:
    """Ask the brain about one image. Returns text (JSON requested in the prompt)."""
    import base64
    p = settings.get("provider", "none")
    if p == "gemini":
        key = settings.get("gemini_api_key", "").strip()
        model = settings.get("gemini_model", "gemini-2.5-flash")
        b64 = base64.b64encode(open(image_path, "rb").read()).decode()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {"contents": [{"parts": [{"inline_data": {"mime_type": "image/jpeg", "data": b64}}, {"text": prompt}]}],
                   "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}
        r = _post_json(url, payload, headers={"x-goog-api-key": key}, timeout=120)
        return r["candidates"][0]["content"]["parts"][0]["text"]
    if p == "ollama":
        base = settings.get("ollama_url", "http://localhost:11434").rstrip("/")
        b64 = base64.b64encode(open(image_path, "rb").read()).decode()
        r = _post_json(base + "/api/chat", {"model": settings["ollama_vision_model"], "stream": False, "format": "json",
                                            "messages": [{"role": "user", "content": prompt, "images": [b64]}]}, timeout=300)
        return r.get("message", {}).get("content", "")
    if p == "claude-cli":
        exe = shutil.which(settings.get("claude_cmd", "claude"))
        if not exe:
            raise LLMError("Claude Code not found")
        env = dict(os.environ)
        env.pop("ANTHROPIC_API_KEY", None)
        folder, name = os.path.split(os.path.abspath(image_path))
        args = [exe, "-p", "--output-format", "json", "--allowedTools", "Read", "--max-turns", "4"]
        if settings.get("claude_model"):
            args += ["--model", settings["claude_model"]]
        r = subprocess.run(args, input=f"Use the Read tool to look at the image file ./{name} . {prompt}", cwd=folder,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=240)
        if r.returncode != 0:
            raise LLMError("claude -p failed: " + (r.stderr or r.stdout)[-400:])
        try:
            return json.loads(r.stdout).get("result", "")
        except json.JSONDecodeError:
            return r.stdout
    raise LLMError("This brain cannot see images")
