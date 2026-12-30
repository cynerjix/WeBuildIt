"""Playtest recordings: while a tester helper works, grab the Roblox Studio window every few seconds.

- Captures ONLY the Studio window's own pixels (Windows PrintWindow), never the screen around it, so other
  apps on top of Studio (Discord, a browser) are not recorded.
- Costs no AI tokens: the frames never go into a helper's prompt. People (and Discord) see them.
- Skips frames that look the same as the last one; keeps at most MAX_FRAMES (older ones thinned).
- Output per job: frames/*.jpg, an animated recording (.webp, plays ~4x speed) and a contact sheet.
- Windows only. Elsewhere (or if Studio is minimized / refuses capture) it records nothing and says why.
"""
import hashlib
import io
import sys
import threading
import time
from pathlib import Path

MAX_FRAMES = 60
WIDTH = 960


def find_studio_window():
    """(hwnd, title) of a visible, non-minimized Roblox Studio window, or (None, reason)"""
    if sys.platform != "win32":
        return None, "recordings need Windows (Roblox Studio runs there)"
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    found = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                if "Roblox Studio" in buf.value:
                    found.append((hwnd, buf.value))
        return True
    user32.EnumWindows(proc(cb), 0)
    if not found:
        return None, "Roblox Studio isn't open"
    hwnd, title = found[0]
    if user32.IsIconic(hwnd):
        return None, "Roblox Studio is minimized"
    return hwnd, title


def grab_window(hwnd):
    """the window's own content via PrintWindow (works even if other windows cover it). Returns a PIL image or None."""
    import ctypes
    from ctypes import wintypes
    from PIL import Image
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    rect = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    if w < 50 or h < 50:
        return None
    hdc = user32.GetDC(hwnd)
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mdc, bmp)
    try:
        ok = user32.PrintWindow(hwnd, mdc, 3)   # PW_CLIENTONLY | PW_RENDERFULLCONTENT (needed for DirectX views)

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                        ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                        ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
                        ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]
        bi = BITMAPINFOHEADER()
        bi.biSize, bi.biWidth, bi.biHeight, bi.biPlanes, bi.biBitCount = ctypes.sizeof(bi), w, -h, 1, 32
        buf = ctypes.create_string_buffer(w * h * 4)
        gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
        if not ok:
            return None
        img = Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1)
        if img.getextrema() in (((0, 0), (0, 0), (0, 0)),):
            return None   # all black: Studio didn't allow capture this way
        return img
    finally:
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mdc)
        user32.ReleaseDC(hwnd, hdc)


def default_grab():
    hwnd, why = find_studio_window()
    if not hwnd:
        return None, why
    img = grab_window(hwnd)
    return (img, "") if img is not None else (None, "Studio's window couldn't be captured (blank frame)")


def fingerprint(img):
    small = img.convert("L").resize((16, 9))
    return hashlib.md5(bytes(v // 16 for v in small.tobytes())).hexdigest()


class Recording:
    def __init__(self, folder: Path, job_id, agent, task, grab=default_grab, every=3.0, clock=time.time):
        self.folder = Path(folder) / job_id
        self.job_id, self.agent, self.task = job_id, agent, task
        self.grab, self.every, self.clock = grab, every, clock
        self.frames, self.last_fp, self.problem = [], None, ""
        self.started = clock()
        self._stop = threading.Event()
        self._thread = None

    def snap(self):
        try:
            img, why = self.grab()
        except Exception as e:   # never let capture break a job
            img, why = None, f"capture failed: {e}"
        if img is None:
            self.problem = why or self.problem
            return False
        fp = fingerprint(img)
        if fp == self.last_fp:
            return False
        self.last_fp = fp
        if img.width > WIDTH:
            img = img.resize((WIDTH, round(img.height * WIDTH / img.width)))
        self.folder.mkdir(parents=True, exist_ok=True)
        f = self.folder / f"frame-{len(self.frames):03d}-{int(self.clock() - self.started):04d}s.jpg"
        img.convert("RGB").save(f, "JPEG", quality=72)
        self.frames.append(f)
        if len(self.frames) > MAX_FRAMES:   # keep the start and the end, thin the middle
            drop = self.frames.pop(len(self.frames) // 2)
            drop.unlink(missing_ok=True)
        return True

    def start(self):
        def loop():
            while not self._stop.is_set():
                self.snap()
                self._stop.wait(self.every)
        self._thread = threading.Thread(target=loop, daemon=True, name=f"rec-{self.job_id}")
        self._thread.start()
        return self

    def stop(self):
        """finish: last frame, animated recording, contact sheet. Returns a summary dict (or None if nothing captured)."""
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=10)
        self.snap()
        if not self.frames:
            return {"job": self.job_id, "agent": self.agent, "frames": 0, "problem": self.problem or "nothing changed on screen"}
        from PIL import Image
        imgs = [Image.open(f).convert("RGB") for f in self.frames]
        anim = self.folder / "recording.webp"
        imgs[0].save(anim, "WEBP", save_all=True, append_images=imgs[1:], duration=750, loop=0, quality=60)
        sheet = self.folder / "contact.jpg"
        pick = imgs if len(imgs) <= 12 else [imgs[round(i * (len(imgs) - 1) / 11)] for i in range(12)]
        tw = 320
        th = round(pick[0].height * tw / pick[0].width)
        cols = 4
        rows = (len(pick) + cols - 1) // cols
        canvas = Image.new("RGB", (cols * tw, rows * th), (20, 20, 20))
        for i, im in enumerate(pick):
            canvas.paste(im.resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
        canvas.save(sheet, "JPEG", quality=75)
        return {"job": self.job_id, "agent": self.agent, "task": self.task[:200], "frames": len(self.frames),
                "secs": round(self.clock() - self.started), "folder": self.folder.name, "at": self.clock(),
                "files": {"recording": anim.name, "contact": sheet.name, "last": self.frames[-1].name}}


def to_png_bytes(img):
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()
