"""Every helper has exactly one desk in the office, and every floor has something to open."""
import re
import unittest
from pathlib import Path

from agents import AGENTS

SRC = (Path(__file__).parent / "static" / "floors.js").read_text(encoding="utf-8")


class Floors(unittest.TestCase):
    def test_all_helpers_once(self):
        ids = [i for part in re.findall(r"agents: \[([^\]]*)\]", SRC) for i in re.findall(r"'([a-z]+)'", part)]
        self.assertEqual(sorted(ids), sorted(AGENTS))

    def test_six_floors_with_a_landmark(self):
        self.assertEqual(re.findall(r"\{ n: (\d)", SRC), list("654321"))
        self.assertEqual(len(re.findall(r"spots: \[\{", SRC)), 6)


if __name__ == "__main__":
    unittest.main()
