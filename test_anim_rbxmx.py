import json
import math
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import anim_rbxmx as A


def rot_x(deg, pivot=(0, 0, 0)):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    r = [[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]]
    p = A.translate(*pivot)
    return A.mul(A.mul(p, r), A.inv(p))


def flat(m):
    return [v for row in m for v in row]


def bone_rest(head, tilt):
    # blender bones point along their own Y, so rest matrices have rotation in them
    return A.mul(A.translate(*head), rot_x(tilt))


def r15_data(upper_deg):
    rests = {"LowerTorso": (None, bone_rest((0, 0, 2), 90)), "UpperTorso": ("LowerTorso", bone_rest((0, 0, 3), 90)),
             "RightUpperArm": ("UpperTorso", bone_rest((1.5, 0, 4.5), -90))}
    frames = []
    for f, deg in ((1, 0), (2, upper_deg)):
        d_upper = rot_x(deg, (0, 0, 3))
        cur = {}
        for name, (par, rest) in rests.items():
            posed = A.mul(d_upper, rest) if name != "LowerTorso" else rest   # arm follows the torso, no own motion
            cur[name] = {"pose": flat(posed), "basis": flat(A.translate(0, 0, 0))}
        frames.append({"frame": f, "bones": cur})
    return {"fps": 60, "start": 1, "bones": {n: {"parent": p, "rest": flat(r)} for n, (p, r) in rests.items()},
            "frames": frames, "markers": [{"name": "Hit", "frame": 2}], "priority": "action"}


class AnimTests(unittest.TestCase):
    def test_detects_r15(self):
        self.assertEqual(A.detect_rig(r15_data(-22)), "motor6d")

    def test_torso_rotation_converted_and_child_stays_local(self):
        data = r15_data(-22)
        tf = A.pose_transforms(data, data["frames"][1], "motor6d", 1.0)
        want = A.mul(A.mul(A.C, rot_x(-22)), A.inv(A.C))   # same turn, Roblox axes
        for i in range(3):
            for j in range(3):
                self.assertAlmostEqual(tf["UpperTorso"][i][j], want[i][j], places=5)
            self.assertAlmostEqual(tf["UpperTorso"][i][3], 0, places=5)   # turns around its joint, no slide
        ident = A.translate(0, 0, 0)
        for i in range(4):
            for j in range(4):
                self.assertAlmostEqual(tf["RightUpperArm"][i][j], ident[i][j], places=5)
                self.assertAlmostEqual(tf["LowerTorso"][i][j], ident[i][j], places=5)
        # -22 deg about Blender X == +22 deg about Roblox X
        self.assertAlmostEqual(tf["UpperTorso"][1][2], -math.sin(math.radians(22)), places=5)

    def test_rest_frame_is_identity(self):
        data = r15_data(-22)
        tf = A.pose_transforms(data, data["frames"][0], "motor6d", 1.0)
        self.assertAlmostEqual(tf["UpperTorso"][0][0], 1, places=6)

    def test_xml_structure(self):
        xml, rig = A.to_rbxmx(r15_data(-22), "HitReactRight")
        root = ET.fromstring(xml)
        ks = root.find("Item")
        self.assertEqual(ks.get("class"), "KeyframeSequence")
        kfs = ks.findall("Item")
        self.assertEqual(len(kfs), 2)
        self.assertAlmostEqual(float(kfs[1].find("Properties/float").text), 1 / 60, places=4)
        top = kfs[0].find("Item")
        names = []
        node = top
        while node is not None and node.get("class") == "Pose":
            names.append(node.find("Properties/string").text)
            node = node.find("Item")
        self.assertEqual(names, ["HumanoidRootPart", "LowerTorso", "UpperTorso", "RightUpperArm"])
        marker = [i for i in kfs[1].findall("Item") if i.get("class") == "KeyframeMarker"]
        self.assertEqual(marker[0].find("Properties/string").text, "Hit")
        self.assertEqual(ks.find("Properties/token").text, "2")

    def test_forward_rest_rig_still_punches(self):
        # rig built with the arm sticking forward at rest (like PunchRight): at the frame where the arm is
        # forward, Roblox must get "arm forward", not "no movement"
        fwd = A.mul(A.translate(-1, 0, 4.5), rot_x(90))        # bone Y axis -> world -Y (forward in Blender)
        bones = {"UpperTorso": {"parent": None, "rest": flat(A.translate(0, 0, 3.5))},
                 "RightUpperArm": {"parent": "UpperTorso", "rest": flat(fwd)},
                 "LowerTorso": {"parent": None, "rest": flat(A.translate(0, 0, 3))}}
        frame = {"frame": 1, "bones": {"RightUpperArm": {"pose": flat(fwd), "basis": flat(A.translate(0, 0, 0))}}}
        data = {"fps": 60, "start": 1, "bones": bones, "frames": [frame]}
        m = A.pose_transforms(data, frame, "motor6d", 1.0)["RightUpperArm"]
        down = [0, -1, 0]   # Roblox rest: arm hangs down
        after = [sum(m[i][j] * down[j] for j in range(3)) for i in range(3)]
        for got, want in zip(after, [0, 0, -1]):   # Roblox forward is -Z
            self.assertAlmostEqual(got, want, places=5)

    def test_bones_rig_uses_basis(self):
        data = {"fps": 30, "start": 0, "bones": {"Tail": {"parent": None, "rest": flat(A.translate(0, 0, 0))}},
                "frames": [{"frame": 0, "bones": {"Tail": {"pose": flat(A.translate(0, 0, 0)), "basis": flat(rot_x(30))}}}]}
        self.assertEqual(A.detect_rig(data), "bones")
        tf = A.pose_transforms(data, data["frames"][0], "bones", 1.0)
        self.assertAlmostEqual(tf["Tail"][1][1], math.cos(math.radians(30)), places=6)

    def test_convert_file_next_to_fbx(self):
        with tempfile.TemporaryDirectory() as t:
            fbx = Path(t) / "HitReactRight.fbx"
            fbx.write_bytes(b"x")
            self.assertIsNone(A.convert_file(fbx))
            (Path(t) / "HitReactRight.anim.json").write_text(json.dumps(r15_data(-22)))
            out = A.convert_file(fbx)
            self.assertEqual(out.name, "HitReactRight.rbxmx")
            ET.fromstring(out.read_text())


if __name__ == "__main__":
    unittest.main()
