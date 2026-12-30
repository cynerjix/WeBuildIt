"""Pictures, sounds and 3D models that stay on GitHub until a helper needs one.

library/cloud/files.jsonl.gz lists every file (made by tools/build_cloud_list.py) at one commit we scanned, with its git blob id.
get(path) downloads just that file, checks the bytes match the id and really are that kind of file, and keeps it in a small
folder (knowledge/cloud). Oldest files go first when the folder is full; the owner's approved pictures always stay.
Nothing is uploaded, no login is used, and nothing downloaded is ever run.
"""
import gzip
import hashlib
import io
import json
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import refs

HOST = "https://raw.githubusercontent.com/"
MAX_FILE = 40 * 1024 * 1024
AREA = {"ui": ["ui"], "modeler": ["model"], "artist": ["ui", "model"], "vfx": ["animation"], "cinematic": ["animation"],
        "critic": ["ui", "model", "animation"], "planner": ["ui"]}


class CloudError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def download(url, limit=MAX_FILE, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "roblox-agent-village"})
    with urllib.request.build_opener(NoRedirect).open(req, timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise CloudError("That file is too big.")
    return data


def blob_id(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def glb_parts(data):
    """(json, binary) of a .glb; raises CloudError when it isn't one or points at anything outside itself"""
    if data[:4] != b"glTF" or len(data) < 20:
        raise CloudError("That isn't a real 3D model file.")
    n, kind = struct.unpack("<II", data[12:20])
    if kind != 0x4E4F534A or 20 + n > len(data):
        raise CloudError("That model file is damaged.")
    g = json.loads(data[20:20 + n])
    rest = data[20 + n:]
    binary = rest[8:8 + struct.unpack("<I", rest[:4])[0]] if len(rest) >= 8 else b""
    if any("uri" in x and not str(x["uri"]).startswith("data:") for x in g.get("buffers", []) + g.get("images", [])):
        raise CloudError("That model points at files outside itself.")
    return g, binary


def make_glb(gltf, parts):
    """a .gltf and its .bin/.png files -> one .glb (Blender and Studio both open it)"""
    g = json.loads(gltf)
    blob, shift = b"", []
    for b in g.get("buffers", []):
        blob += b"\0" * (-len(blob) % 4)
        shift.append(len(blob))
        blob += parts[b["uri"]]
    for v in g.get("bufferViews", []):
        v["byteOffset"] = v.get("byteOffset", 0) + shift[v["buffer"]]
        v["buffer"] = 0
    for im in g.get("images", []):
        if "uri" in im:
            pic = parts[im.pop("uri")]
            blob += b"\0" * (-len(blob) % 4)
            g.setdefault("bufferViews", []).append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(pic)})
            im["bufferView"], im["mimeType"] = len(g["bufferViews"]) - 1, "image/jpeg" if pic[:3] == b"\xff\xd8\xff" else "image/png"
            blob += pic
    blob += b"\0" * (-len(blob) % 4)
    g["buffers"] = [{"byteLength": len(blob)}]
    js = json.dumps(g, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    return (b"glTF" + struct.pack("<II", 2, 28 + len(js) + len(blob)) + struct.pack("<II", len(js), 0x4E4F534A) + js
            + struct.pack("<II", len(blob), 0x004E4942) + blob)


def from_zip(data, name, limit=MAX_FILE):
    """one file out of a .zip, read in memory (nothing is unpacked to disk by name)"""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if z.getinfo(name).file_size > limit:
                raise CloudError("That file is too big.")
            return z.read(name)
    except (KeyError, zipfile.BadZipFile):
        raise CloudError("That file isn't in the pack any more.")


class Cloud:
    def __init__(self, list_file: Path, folder: Path, max_mb=300, fetch=download):
        self.list_file, self.folder, self.max, self.fetch = Path(list_file), Path(folder), max_mb * 1024 * 1024, fetch
        self.sources, self.rows, self._items = {}, None, None
        self.lock, self.busy = threading.RLock(), {}

    def load(self):
        with self.lock:
            if self.rows is None:
                rows = {}
                try:
                    with gzip.open(self.list_file, "rt", encoding="utf-8") as f:
                        self.sources = json.loads(f.readline())["sources"]
                        for line in f:
                            r = json.loads(line)
                            rows[r["p"]] = r
                except (OSError, ValueError, KeyError):
                    rows = {}
                self.rows = rows
            return self.rows

    def items(self):
        """the same shape refs.build_index gives, so one search covers everything"""
        with self.lock:
            if self._items is None:
                out = []
                for p, r in self.load().items():
                    col = p.split("/")[0]
                    if col == "vfx-textures":        # building parts for add_vfx_kit, not pictures to look at
                        continue
                    words = refs.words(p.split("/", 1)[1] if col in ("approved", "models") else p)
                    it = {"p": p, "c": col, "k": "model" if col == "models" else refs.KINDS.get(Path(p).suffix.lower(), "image"), "w": ""}
                    if col == "approved":
                        words += refs.words(r["a"])
                        it.update(name=r["n"], area=r["a"], level=r["l"], why=r["y"])
                    it["w"] = " ".join(dict.fromkeys(words))
                    out.append(it)
                self._items = out
            return self._items

    def credit(self, path):
        r = self.load().get(path)
        return self.sources.get(r["s"], {}) if r else {}

    def local(self, path):
        r = self.load().get(path)
        if not r:
            return None
        keep = "approved" if path.startswith("approved/") else "cache"
        name = blob_id((r["b"] + r["z"]).encode()) if r.get("z") else r["b"]     # many files can come out of one zip
        return self.folder / keep / (name[:16] + Path(path).suffix.lower())

    def pack(self, r):
        """a checked .zip, kept in the cache so the next file from it needs no download"""
        f = self.folder / "cache" / (r["b"][:16] + ".zip")
        with self.lock:
            one = self.busy.setdefault(f.name, threading.Lock())
        with one:
            if f.is_file():
                data = f.read_bytes()
                if blob_id(data) == r["b"]:
                    return data
            data = self._file(r["s"], r["f"], r["b"])
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_name(f.name + ".part")
            tmp.write_bytes(data)
            tmp.replace(f)
        return data

    def get(self, path):
        """the file on this PC, downloading it first if needed"""
        path = str(path or "").replace("\\", "/").lstrip("/")
        f = self.local(path)
        if not f:
            raise CloudError("Unknown file.")
        with self.lock:
            one = self.busy.setdefault(path, threading.Lock())
        with one:        # two helpers asking for the same file download it once
            if f.is_file():
                try:
                    f.touch()
                except OSError:
                    pass
                return f
            r = self.rows[path]
            data = from_zip(self.pack(r), r["z"]) if r.get("z") else self._file(r["s"], r["f"], r["b"])
            if path.startswith("models/"):
                if r.get("d"):
                    data = make_glb(data, {uri: self._file(r["s"], p, b) for uri, p, b in r["d"]})
                if path.endswith(".rbxm"):
                    if not data.startswith(b"<roblox!"):
                        raise CloudError("That isn't a real Roblox model file.")
                else:
                    glb_parts(data)
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_name(f.name + ".part")
            tmp.write_bytes(data)
            if not path.startswith("models/") and refs.sniff(tmp) not in refs.SNIFF_OK.get(f.suffix, set()):
                tmp.unlink(missing_ok=True)
                raise CloudError("That file isn't what its name says, so it was thrown away.")
            tmp.replace(f)
        self.tidy(keep=f)
        return f

    def _file(self, sid, path, blob):
        s = self.sources[sid]
        url = HOST + s["repo"] + "/" + s["commit"] + "/" + urllib.parse.quote(path)
        for wait in (1, 0):
            try:
                data = self.fetch(url)
                break
            except urllib.error.HTTPError as e:
                if e.code < 500 or not wait:
                    raise CloudError("GitHub doesn't have that file any more." if e.code == 404 else f"GitHub said no ({e.code}). Try again later.")
            except (OSError, urllib.error.URLError):
                if not wait:
                    raise CloudError("Couldn't reach GitHub. Check the internet and try again.")
            time.sleep(wait)
        if blob_id(data) != blob:
            raise CloudError("That file changed since it was checked, so it wasn't used.")
        return data

    def files(self):
        d = self.folder / "cache"
        return [(f.stat().st_mtime, f.stat().st_size, f) for f in d.iterdir() if f.is_file()] if d.is_dir() else []

    def tidy(self, keep=None):
        with self.lock:
            try:
                fs = sorted(self.files(), key=lambda x: x[0])
            except OSError:
                return
            total = sum(x[1] for x in fs)
            for _, size, f in fs:
                if total <= self.max:
                    break
                if f != keep:
                    try:
                        f.unlink()
                        total -= size
                    except OSError:      # open somewhere: next time
                        pass

    def used_mb(self):
        try:
            return round(sum(f.stat().st_size for f in self.folder.rglob("*") if f.is_file()) / 1048576, 1)
        except OSError:
            return 0
