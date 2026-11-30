"""Проверки преподавательского генератора через CLI."""

import json
import subprocess
import sys
import tempfile
import unittest
from html import unescape
from pathlib import Path


TEACHER = Path(__file__).resolve().parent


class MakeLessonTest(unittest.TestCase):
    def test_special_codes_and_exact_rounding(self):
        ids = ["X|Y", "X\\|Y\nZ & <b>**x**</b>"]
        large = 10**28
        variants = [
            {"id": ids[0], "context": "Context", "values": [0, None, 1, 1, 3]},
            {"id": ids[1], "context": "Context", "values": [large, large + 1]},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            bank = folder / "bank.json"
            bank.write_text(json.dumps({"variants": variants}), encoding="utf-8")
            out = folder / "release"
            subprocess.run(
                [sys.executable, str(TEACHER / "make_lesson.py"),
                 "--bank", str(bank), "--out", str(out)],
                check=True,
            )
            key = (out / "key.md").read_text(encoding="utf-8")

        rows = [line for line in key.splitlines() if line.startswith("|")]
        self.assertEqual(len(rows), 4)
        expected = [
            [ids[0], "4", "5", "1,3", "1,0"],
            [ids[1], "2", str(2 * large + 1), f"{large},5", f"{large},5"],
        ]
        for row, cells in zip(rows[2:], expected):
            self.assertEqual([unescape(cell.strip()) for cell in row.split("|")[1:-1]], cells)
        self.assertEqual(sum(line.startswith("## ") for line in key.splitlines()), 2)
        self.assertNotIn("<b>", key)


if __name__ == "__main__":
    unittest.main()
