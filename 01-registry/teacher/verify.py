"""Приёмка из отдельной папки: python verify.py ПУТЬ_К_LAB."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def invoke(lab, script, *args):
    result = subprocess.run(
        [sys.executable, str(lab / script), *map(str, args)],
        cwd=lab, capture_output=True, encoding="utf-8", timeout=30,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    if result.returncode:
        raise ValueError(f"{script}, exit={result.returncode}\n{result.stderr.strip()}")
    return result.stdout.splitlines()


def check_registry(lab, source, output, expected_rows):
    invoke(lab, "registry.py", "--input", source, "--out", output)
    document = load(output)
    rows = document["rows"]
    if len(rows) != len(expected_rows):
        raise ValueError(f"rows: expected {len(expected_rows)}, got {len(rows)}")
    for actual, expected in zip(rows, expected_rows):
        for field, value in expected.items():
            if actual[field] != value or type(actual[field]) is not type(value):
                pair = expected["course_id"], expected["learner_id"]
                raise ValueError(f"{pair} {field}: expected {value!r}, got {actual[field]!r}")
    ready = [
        {"course_id": r["course_id"], "learner_id": r["learner_id"]}
        for r in expected_rows if r["status"] == "ready"
    ]
    if document["ready"] != ready:
        raise ValueError("ready: состав, порядок или формат пары расходятся с ключом")
    actual_notices = invoke(lab, "preview.py", output)
    expected_notices = [
        "{learner_id} | Учебный офис подготовил удостоверение по курсу {course_id}.".format(**r)
        for r in ready
    ]
    if actual_notices != expected_notices:
        raise ValueError("preview: строки рабочего шаблона расходятся с реестром к выдаче")
    return document


def custom_case(folder):
    """Контрольные пары с независимым вручную заданным ожидаемым исходом."""
    folder.mkdir()
    courses = [{"course_id": "X", "pass_score": 55}, {"course_id": "Y", "pass_score": 90}]
    registrations = [("X", "A"), ("X", "B"), ("X", "C"), ("Y", "A"), ("Y", "D")]
    roster = [dict(course_id=c, learner_id=p) for c, p in registrations]
    # Две противоречивые старые правки A сменились одним согласованным решением.
    deliveries = [
        ("m1", "X", "A", 9, 10), ("m2", "X", "A", 9, None),
        ("m3", "X", "A", 10, 55), ("m4", "X", "A", 10, 55),
        ("m5", "Y", "A", 1, 89), ("m6", "X", "B", 3, None),
        ("m7", "X", "B", 3, 56), ("m8", "Y", "Q", 4, 100),
        ("m9", "Y", "D", 2, None), ("m10", "Y", "D", 1, 100),
        ("m1", "X", "A", 9, 10),
    ]
    events = [
        dict(event_id=e, course_id=c, learner_id=p, rev=v,
             action="revoke" if s is None else "grade", score=s)
        for e, c, p, v, s in deliveries
    ]
    for name, data in (("courses.json", courses), ("roster.json", roster)):
        (folder / name).write_text(json.dumps(data), encoding="utf-8")
    (folder / "events.jsonl").write_text(
        "\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8"
    )
    answers = [
        ("X", "A", "ready", 55), ("X", "B", "review_conflict", None),
        ("X", "C", "no_result", None), ("Y", "A", "below", 89),
        ("Y", "D", "revoked", None), ("Y", "Q", "review_unmatched", None),
    ]
    return [dict(course_id=c, learner_id=p, status=t, score=s) for c, p, t, s in answers]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    lab = parser.parse_args().lab.resolve()
    expected = load(Path(__file__).with_name("expected.json"))
    cases = []
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        main_input = lab / "input" / "main"
        ticket = [dict(course_id="EDU", learner_id="L007", status="below", score=57)]
        cases.append(("обращение № 17", lab / "input" / "ticket17", ticket))
        cases.append(("полная выгрузка", main_input, expected))
        lines = (main_input / "events.jsonl").read_text(encoding="utf-8").splitlines()
        for name, variant in (("reverse", lines[::-1]), ("double", lines + lines)):
            copied = root / name
            shutil.copytree(main_input, copied)
            (copied / "events.jsonl").write_text("\n".join(variant) + "\n", encoding="utf-8")
            cases.append((name, copied, expected))
        new_input = root / "new"
        cases.append(("новые пары и пороги", new_input, custom_case(new_input)))

        for index, (label, source, rows) in enumerate(cases):
            output = root / f"run{index}" / "registry.json"
            try:
                first = check_registry(lab, source, output, rows)
                second = check_registry(lab, source, output, rows)
                if second != first:
                    raise ValueError("повторный запуск на тот же путь изменил реестр")
            except (OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired) as exc:
                failures += 1
                print(f"FAIL {label} — {exc}")
            else:
                print(f"PASS {label} — {len(rows)} пар, превью и повторный запуск")
    return int(failures > 0)


if __name__ == "__main__":
    sys.exit(main())
