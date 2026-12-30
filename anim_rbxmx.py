"""Blender animation -> Roblox KeyframeSequence (.rbxmx) so animations can be uploaded without the Animation Editor.

Input: the .anim.json that blender-pipeline/scripts/export_anim_json.py writes next to the FBX:
  {"fps", "start", "end", "bones": {name: {"parent", "rest": 16 floats}},
   "frames": [{"frame", "bones": {name: {"pose": 16 floats, "basis": 16 floats}}}], "markers": [{"name", "frame"}],
   optional "rig": "motor6d" | "bones", "loop", "priority", "root"}
Matrices are row-major 4x4 in Blender world space (Z up). 1 Blender unit = 1 stud (blender-pipeline rule).

Two kinds of rigs:
- motor6d (R15 / parts rigs): a Pose CFrame is the Motor6D Transform, a change in the joint's frame. R15 joints are
  lined up with the world at rest, so we take each bone's change from rest relative to its parent, around its head,
  and swap the axes from Blender (Z up) to Roblox (Y up, -Z forward).
- bones (skinned meshes from FBX, like the dog): a Pose CFrame is Bone.Transform, which is the bone's own local
  change from rest. That's Blender's matrix_basis, so it's copied over (translation scaled).
"""
import json
from pathlib import Path
from xml.sax.saxutils import escape

R15_PARTS = {"HumanoidRootPart", "LowerTorso", "UpperTorso", "Head", "LeftUpperArm", "LeftLowerArm", "LeftHand",
             "RightUpperArm", "RightLowerArm", "RightHand", "LeftUpperLeg", "LeftLowerLeg", "LeftFoot",
             "RightUpperLeg", "RightLowerLeg", "RightFoot"}
PRIORITY = {"idle": 0, "movement": 1, "action": 2, "action2": 3, "action3": 4, "action4": 5, "core": 1000}

# Blender (x, y, z) -> Roblox (-x, z, y): Blender characters face -Y with Z up, Roblox ones face -Z with Y up
C = [[-1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0], [0, 0, 0, 1]]


def mat(flat):
    return [list(flat[i * 4:i * 4 + 4]) for i in range(4)]


def mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def inv(m):
    """inverse of a rigid 4x4 (rotation + translation, maybe a little scale) - full gauss-jordan to be safe"""
    n = 4
    a = [row[:] + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(m)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(a[r][c]))
        if abs(a[p][c]) < 1e-12:
            raise ValueError("matrix can't be inverted (zero scale bone?)")
        a[c], a[p] = a[p], a[c]
        d = a[c][c]
        a[c] = [v / d for v in a[c]]
        for r in range(n):
            if r != c:
                f = a[r][c]
                a[r] = [x - f * y for x, y in zip(a[r], a[c])]
    return [row[n:] for row in a]


def translate(x, y, z):
    return [[1, 0, 0, x], [0, 1, 0, y], [0, 0, 1, z], [0, 0, 0, 1]]


def clean_rot(m):
    """drop scale from the 3x3 part (Roblox CFrames are rotation only)"""
    out = [r[:] for r in m]
    for j in range(3):
        n = sum(out[i][j] ** 2 for i in range(3)) ** 0.5 or 1.0
        for i in range(3):
            out[i][j] /= n
    return out


# which way each R15 bone points in Roblox's own rest pose (Blender axes: +Z up). Blender rigs that were built in a
# different rest pose (arm sticking forward, leaning torso) get measured against THIS instead of their own rest,
# otherwise "arm forward" in a forward-rest rig counts as no movement and the punch never shows up in Roblox.
R15_REST_DIR = {name: (0.0, 0.0, 1.0) for name in ("HumanoidRootPart", "LowerTorso", "UpperTorso", "Head")}
R15_REST_DIR.update({name: (0.0, 0.0, -1.0) for name in R15_PARTS if "Arm" in name or "Hand" in name
                     or "Leg" in name or "Foot" in name})


def turn_between(u, v):
    """3x3 rotation turning direction u onto v (shortest way), as a 4x4"""
    nu = sum(x * x for x in u) ** 0.5 or 1.0
    nv = sum(x * x for x in v) ** 0.5 or 1.0
    u = [x / nu for x in u]
    v = [x / nv for x in v]
    c = sum(a * b for a, b in zip(u, v))
    ax = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    s = sum(x * x for x in ax) ** 0.5
    if s < 1e-9:
        if c > 0:
            return translate(0, 0, 0)
        # opposite: turn 180 degrees around any axis at right angles to u
        ax = [1.0, 0.0, 0.0] if abs(u[0]) < 0.9 else [0.0, 1.0, 0.0]
        d = sum(a * b for a, b in zip(ax, u))
        ax = [a - d * b for a, b in zip(ax, u)]
        s = sum(x * x for x in ax) ** 0.5
        ax = [x / s for x in ax]
        x, y, z = ax
        return [[2 * x * x - 1, 2 * x * y, 2 * x * z, 0], [2 * x * y, 2 * y * y - 1, 2 * y * z, 0],
                [2 * x * z, 2 * y * z, 2 * z * z - 1, 0], [0, 0, 0, 1]]
    x, y, z = [a / s for a in ax]
    t = 1 - c
    return [[t * x * x + c, t * x * y - s * z, t * x * z + s * y, 0],
            [t * x * y + s * z, t * y * y + c, t * y * z - s * x, 0],
            [t * x * z - s * y, t * y * z + s * x, t * z * z + c, 0], [0, 0, 0, 1]]


def rest_fix(name, rest):
    """rotation (around the bone's head) taking the Blender rest pose to Roblox's R15 rest pose"""
    want = R15_REST_DIR.get(name)
    if not want:
        return translate(0, 0, 0)
    have = [rest[0][1], rest[1][1], rest[2][1]]   # blender bones point along their own Y
    h = [rest[0][3], rest[1][3], rest[2][3]]
    return mul(mul(translate(*h), turn_between(have, want)), translate(-h[0], -h[1], -h[2]))


def detect_rig(data):
    names = set(data["bones"])
    return "motor6d" if len(names & R15_PARTS) >= 3 else "bones"


def pose_transforms(data, frame, rig, scale):
    """{bone: 4x4 in Roblox space} for one frame"""
    bones, cur = data["bones"], frame["bones"]
    out = {}
    if rig == "bones":
        for name in bones:
            m = mat(cur[name]["basis"]) if name in cur else translate(0, 0, 0)
            m = clean_rot(m)
            for i in range(3):
                m[i][3] *= scale
            out[name] = m
        return out
    delta = {}
    for name, b in bones.items():
        rest = mat(b["rest"])
        posed = mat(cur[name]["pose"]) if name in cur else rest
        # world change from ROBLOX's rest pose (the Blender rest turned to R15's rest first)
        delta[name] = mul(posed, inv(mul(rest_fix(name, rest), rest)))
    cinv = inv(C)
    for name, b in bones.items():
        par = b.get("parent")
        local = mul(inv(delta[par]), delta[name]) if par in delta else delta[name]
        head = mat(b["rest"])
        pivot = translate(head[0][3], head[1][3], head[2][3])
        t = mul(mul(inv(pivot), local), pivot)           # change around the joint
        t = clean_rot(mul(mul(C, t), cinv))              # Blender axes -> Roblox axes
        for i in range(3):
            t[i][3] *= scale
        out[name] = t
    return out


def cframe_xml(m):
    vals = {"X": m[0][3], "Y": m[1][3], "Z": m[2][3]}
    for i in range(3):
        for j in range(3):
            vals[f"R{i}{j}"] = m[i][j]
    inner = "".join(f"<{k}>{round(v, 6):g}</{k}>" for k, v in vals.items())
    return f'<CoordinateFrame name="CFrame">{inner}</CoordinateFrame>'


class Ref:
    def __init__(self):
        self.n = 0

    def __call__(self):
        self.n += 1
        return f"RBX{self.n}"


def pose_xml(name, children, transforms, ref, weight=1):
    m = transforms.get(name, translate(0, 0, 0))
    kids = "".join(pose_xml(c, children, transforms, ref) for c in children.get(name, []))
    return (f'<Item class="Pose" referent="{ref()}"><Properties><string name="Name">{escape(name)}</string>'
            f'{cframe_xml(m)}<token name="EasingDirection">0</token><token name="EasingStyle">0</token>'
            f'<float name="Weight">{weight}</float></Properties>{kids}</Item>')


def to_rbxmx(data, name, scale=1.0):
    rig = data.get("rig") or detect_rig(data)
    root = data.get("root", "HumanoidRootPart")
    fps = float(data.get("fps") or 30)
    start = int(data.get("start", data["frames"][0]["frame"]))
    children = {}
    tops = []
    for b, info in data["bones"].items():
        par = info.get("parent")
        if par and par in data["bones"]:
            children.setdefault(par, []).append(b)
        else:
            tops.append(b)
    if root not in data["bones"]:   # poses hang under the root part, like Studio's own exports
        children[root] = tops
        tops = [root]
    markers = {}
    for mk in data.get("markers", []):
        markers.setdefault(int(mk["frame"]), []).append(mk["name"])
    ref = Ref()
    out = ['<roblox xmlns:xmime="http://www.w3.org/2005/05/xmlmime" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
           'xsi:noNamespaceSchemaLocation="http://www.roblox.com/roblox.xsd" version="4">',
           f'<Item class="KeyframeSequence" referent="{ref()}"><Properties><string name="Name">{escape(name)}</string>'
           f'<bool name="Loop">{"true" if data.get("loop") else "false"}</bool>'
           f'<token name="Priority">{PRIORITY.get(str(data.get("priority", "action")).lower(), 2)}</token></Properties>']
    for fr in data["frames"]:
        t = (int(fr["frame"]) - start) / fps
        tf = pose_transforms(data, fr, rig, scale)
        poses = "".join(pose_xml(top, children, tf, ref) for top in tops)
        marks = "".join(f'<Item class="KeyframeMarker" referent="{ref()}"><Properties><string name="Name">{escape(m)}</string>'
                        f'<string name="Value"></string></Properties></Item>' for m in markers.get(int(fr["frame"]), []))
        out.append(f'<Item class="Keyframe" referent="{ref()}"><Properties><string name="Name">Keyframe</string>'
                   f'<float name="Time">{round(t, 5):g}</float></Properties>{poses}{marks}</Item>')
    out.append("</Item></roblox>")
    return "".join(out), rig


def convert_file(fbx_path: Path):
    """models/anims/X.fbx + X.anim.json -> X.rbxmx. returns the new path, or None if there's no json"""
    js = fbx_path.with_name(fbx_path.stem + ".anim.json")
    if not js.is_file():
        return None
    data = json.loads(js.read_text())
    if not data.get("frames"):
        raise ValueError(f"{js.name} has no frames")
    xml, rig = to_rbxmx(data, fbx_path.stem, float(data.get("scale", 1.0)))
    out = fbx_path.with_suffix(".rbxmx")
    out.write_text(xml, encoding="utf-8")
    return out
