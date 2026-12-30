"""ChatGPT image generation for the village (images, reference sheets, mockups, thumbnails, icons, textures).

Two ways in, picked by config "image_engine":
- "chatgpt" (default): Codex CLI's built-in image generator ($imagegen, gpt-image-2). Uses the ChatGPT login Codex
  already has, counts toward your Codex/ChatGPT usage limits, no API key. Codex saves to $CODEX_HOME/generated_images/
  and we also ask it to copy the result into a scratch folder; we take whichever shows up.
- "api": OpenAI Images API with your own openai_api_key (pay per image, better for big batches).
- "off": helpers go back to drawing SVGs / writing prompts for you.

The API key is only ever sent in the Authorization header to api.openai.com. It's never logged or put in a prompt.
"""
import base64
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

SIZES = {"square": "1024x1024", "wide": "1536x1024", "tall": "1024x1536", "thumbnail": "1536x1024", "auto": "auto"}
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")
API = "https://api.openai.com/v1/images"


def sniff_image(f: Path):
    try:
        h = Path(f).read_bytes()[:12]
    except OSError:
        return None
    if h.startswith(b"\x89PNG"):
        return "png"
    if h[:3] == b"\xff\xd8\xff":
        return "jpg"
    if h[:4] == b"RIFF" and h[8:12] == b"WEBP":
        return "webp"
    return None


def to_png(src: Path, dest: Path):
    """copy as a real PNG (Pillow re-saves it, which also drops anything that isn't pixels)"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image
        with Image.open(src) as im:
            im.load()
            if im.mode not in ("RGB", "RGBA"):
                im = im.convert("RGBA")
            im.save(dest, "PNG")
    except ImportError:          # no Pillow: only accept files that already are PNG
        if sniff_image(src) != "png":
            raise RuntimeError("got a non-PNG image and Pillow isn't installed to convert it")
        shutil.copyfile(src, dest)
    return dest


def engine(config):
    e = str(config.get("image_engine") or "chatgpt").lower()
    return e if e in ("chatgpt", "api", "off") else "chatgpt"


def codex_home():
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def codex_status(codex, run=subprocess.run):
    """(ok, text) - is Codex installed and logged in with ChatGPT?"""
    if not codex:
        return False, "Codex isn't installed. Install it with: npm i -g @openai/codex"
    try:
        r = run([codex, "login", "status"], capture_output=True, text=True, timeout=30)
    except Exception as e:
        return False, f"Couldn't run Codex: {str(e)[:120]}"
    out = (r.stdout + " " + r.stderr).strip()
    if r.returncode != 0 or "not logged in" in out.lower():
        return False, "Codex isn't signed in. Press the button and sign in with your ChatGPT account."
    if "api key" in out.lower() and "chatgpt" not in out.lower():
        return True, "Codex is signed in with an API key (images are billed to that key, not your ChatGPT plan)."
    return True, "Signed in with ChatGPT: images use your ChatGPT plan (they use up limits ~3-5x faster than text)."


def build_prompt(prompt, size="auto", transparent=False, n_refs=0):
    """the instruction for Codex. Kept boring on purpose: one image, copy it here, touch nothing else."""
    bits = [f"$imagegen {prompt.strip()}"]
    if size and size != "auto":
        bits.append(f"Size: {SIZES.get(size, size)}.")
    if transparent:
        bits.append("Transparent background (PNG with alpha).")
    if n_refs:
        bits.append(f"Use the {n_refs} attached image(s) as references.")
    bits.append("Make exactly ONE image. When it's done, copy the final image into the current folder as result.png. "
                "Don't create or change any other files and don't run commands except what the image skill itself needs.")
    return "\n\n".join(bits)


def newest_image(folder: Path, since: float):
    if not folder.is_dir():
        return None
    found = [f for f in folder.rglob("*") if f.suffix.lower() in IMG_EXT and f.is_file() and f.stat().st_mtime >= since]
    return max(found, key=lambda f: f.stat().st_mtime) if found else None


def via_codex(codex, prompt, out: Path, refs=(), size="auto", transparent=False, model=None, timeout=900,
              run=subprocess.run, home=None):
    """generate one image with Codex's built-in ChatGPT image generator. -> dict(ok, path|error, engine)"""
    work = Path(tempfile.mkdtemp(prefix="village-imagegen-"))
    start = time.time() - 2
    try:
        args = [codex, "exec", "--json", "--skip-git-repo-check", "-c", 'sandbox_mode="workspace-write"',
                "-c", 'approval_policy="never"', "-C", str(work)]
        if model:
            args += ["-m", model]
        for r in refs:
            args += ["-i", str(r)]
        args.append(build_prompt(prompt, size, transparent, len(refs)))
        try:
            r = run(args, capture_output=True, text=True, timeout=timeout, cwd=str(work), stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return {"ok": False, "engine": "chatgpt", "error": f"ChatGPT took longer than {timeout // 60} minutes"}
        err = ""
        for line in (r.stdout or "").splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if ev.get("type") in ("error", "turn.failed"):
                err = str((ev.get("error") or {}).get("message") or ev.get("message") or "")[:300]
        pic = None
        for cand in (work / "result.png", newest_image(work, start), newest_image((home or codex_home()) / "generated_images", start)):
            if cand and cand.is_file() and sniff_image(cand):
                pic = cand
                break
        if not pic:
            why = err or (r.stderr or "").strip()[-300:] or "no image came back"
            if "limit" in why.lower():
                why = "ChatGPT usage limit reached: " + why
            return {"ok": False, "engine": "chatgpt", "error": why}
        to_png(pic, out)
        return {"ok": True, "engine": "chatgpt", "path": out}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _post(url, key, body, ctype, timeout):
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": ctype})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def _multipart(fields, files):
    b = uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for k, f in files:
        mime = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}.get(sniff_image(f) or "", "image/png")
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{Path(f).name}"\r\n'
                     f'Content-Type: {mime}\r\n\r\n'.encode() + Path(f).read_bytes() + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={b}"


def via_api(key, prompt, out: Path, refs=(), size="auto", transparent=False, model="gpt-image-2", timeout=300, post=None):
    """OpenAI Images API (pay per image). -> dict(ok, path|error, engine)"""
    post = post or _post
    fields = {"model": model, "prompt": prompt, "n": 1, "size": SIZES.get(size, size or "auto")}
    if transparent:
        fields["background"] = "transparent"
    for attempt in range(2):
        try:
            if refs:
                body, ctype = _multipart({k: str(v) for k, v in fields.items()}, [("image[]", r) for r in refs])
                data = post(API + "/edits", key, body, ctype, timeout)
            else:
                data = post(API + "/generations", key, json.dumps(fields).encode(), "application/json", timeout)
            b64 = (data.get("data") or [{}])[0].get("b64_json")
            if not b64:
                return {"ok": False, "engine": "api", "error": "the API returned no image"}
            raw = out.with_suffix(".download")
            out.parent.mkdir(parents=True, exist_ok=True)
            raw.write_bytes(base64.b64decode(b64))
            try:
                to_png(raw, out)
            finally:
                raw.unlink(missing_ok=True)
            return {"ok": True, "engine": "api", "path": out}
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("error", {}).get("message", "")
            except Exception:
                msg = ""
            if attempt == 0 and "background" in fields and "background" in msg.lower():
                fields.pop("background")      # this model can't do transparency: retry without it
                continue
            return {"ok": False, "engine": "api", "error": f"OpenAI said {e.code}: {msg[:250] or e.reason}"}
        except Exception as e:
            return {"ok": False, "engine": "api", "error": str(e)[:250]}
    return {"ok": False, "engine": "api", "error": "failed"}


def generate(config, codex, prompt, out: Path, refs=(), size="auto", transparent=False, **kw):
    """one image with whatever the user picked. refs: up to 4 image paths."""
    refs = [Path(r) for r in refs if Path(r).is_file() and sniff_image(r)][:4]
    e = engine(config)
    if e == "off":
        return {"ok": False, "engine": "off", "error": "Image generation is turned off (image_engine: off)."}
    if e == "api":
        key = config.get("openai_api_key", "")
        if not key:
            return {"ok": False, "engine": "api", "error": "image_engine is 'api' but openai_api_key is empty in config.json."}
        return via_api(key, prompt, out, refs, size, transparent, config.get("openai_image_model") or "gpt-image-2", **kw)
    if not codex:
        return {"ok": False, "engine": "chatgpt", "error": "Codex isn't installed (npm i -g @openai/codex), so ChatGPT can't make images."}
    return via_codex(codex, prompt, out, refs, size, transparent, config.get("codex_image_model"), **kw)
