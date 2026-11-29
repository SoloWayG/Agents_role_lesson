"""Две открытые проверки. Запуск из проекта: python check_public.py."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def run(*args):
    result = subprocess.run(
        [sys.executable, *map(str, args)], cwd=ROOT,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        capture_output=True, encoding="utf-8", check=True,
    )
    return result.stdout


def main():
    failures = 0
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "registry.json"
        for name, course, learner, status, score, notices in (
            ("main", "DATA", "L002", "ready", 80, 1),
            ("ticket17", "EDU", "L007", "below", 57, 0),
        ):
            run("registry.py", "--input", ROOT / "input" / name, "--out", path)
            data = json.loads(path.read_text(encoding="utf-8"))
            matches = [r for r in data["rows"] if (r["course_id"], r["learner_id"]) == (course, learner)]
            lines = run("preview.py", path).splitlines()
            count = sum(line.startswith(learner + " | ") and line.endswith(course + ".") for line in lines)
            actual = ([(r["status"], r["score"]) for r in matches], count)
            expected = ([(status, score)], notices)
            ok = actual == expected
            failures += int(not ok)
            print(f"{'PASS' if ok else 'FAIL'} {name}/{course}/{learner}  expected={expected}  actual={actual}")
    return int(failures > 0)


if __name__ == "__main__":
    sys.exit(main())
