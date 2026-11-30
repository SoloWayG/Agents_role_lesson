import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1] / "workspace-role-team"
SETUP = SKILL / "scripts" / "setup.py"
ROLE_MODES = {
    "plan-orchestrator": "primary",
    "item-orchestrator": "primary",
    "executor": "primary",
    "developer": "subagent",
    "reviewer": "subagent",
    "tester": "subagent",
    "validator": "subagent",
}
ROLE_WRITE_SCOPE = {
    "plan-orchestrator": {"PLAN.md", "sessions.json"},
    "item-orchestrator": {"items/*.md"},
    "executor": {"PLAN.md", "sessions.json", "items/*.md"},
    "developer": {"schedule.py", "handout.md"},
}


def run_setup(target, *options, io_encoding="utf-8"):
    return subprocess.run(
        [sys.executable, str(SETUP), str(target), *options],
        env=dict(os.environ, PYTHONIOENCODING=io_encoding),
        capture_output=True, encoding="utf-8", check=False,
    )


def snapshot(target):
    return {path.relative_to(target): (path.read_bytes(), path.stat().st_mtime_ns)
            for path in target.rglob("*") if path.is_file()}


class SetupTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.target = Path(directory.name) / "Группа 1"

    def test_repeat_preserves_student_files(self):
        result = run_setup(self.target)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.target / ".opencode").exists())
        self.assertEqual({path.stem for path in (self.target / "roles").glob("*.md")},
                         set(ROLE_MODES))
        for name in ("PLAN.md", "schedule.py", "sessions.json", "handout.md"):
            (self.target / name).write_text("Работа группы\n", encoding="utf-8")
        before = snapshot(self.target)

        result = run_setup(self.target)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(snapshot(self.target), before)
        result = run_setup(self.target, "--adapter", "opencode")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(snapshot(self.target), before)

    def test_empty_directory_with_opencode_adapter(self):
        self.target.mkdir()
        result = run_setup(self.target, "--adapter", "opencode")
        self.assertEqual(result.returncode, 0, result.stderr)
        agents = self.target / ".opencode" / "agents"
        self.assertEqual({path.stem for path in agents.glob("*.md")}, set(ROLE_MODES))
        for role, mode in ROLE_MODES.items():
            profile = (agents / f"{role}.md").read_text(encoding="utf-8")
            self.assertIn(f"\nmode: {mode}\n", profile)
            self.assertIn(f"roles/{role}.md", profile)
            self.assertIn('  - action: "*"\n    resource: "*"\n    effect: deny\n', profile)
            edits = re.findall(r'  - action: "edit"\n    resource: "([^"]+)"\n    effect: (\w+)',
                               profile)
            self.assertEqual(set(edits), {(path, "ask") for path in ROLE_WRITE_SCOPE.get(role, ())})
            hash_code = ("import hashlib,pathlib; print(hashlib.sha256("
                         "pathlib.Path('data/events.json').read_bytes()).hexdigest())")
            for runner in ("python", "python3", "py -3"):
                command = json.dumps(f'{runner} -c "{hash_code}"')
                self.assertIn(f'  - action: "shell"\n    resource: {command}\n    effect: ask\n',
                              profile)
        before = snapshot(self.target)
        for options in ((), ("--adapter", "opencode")):
            result = run_setup(self.target, *options)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(snapshot(self.target), before)

    def test_nonempty_and_incomplete_targets_are_preserved(self):
        self.target.mkdir()
        (self.target / "PLAN.md").write_bytes(b"Existing work\n")
        before = snapshot(self.target)
        result = run_setup(self.target)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(snapshot(self.target), before)

        (self.target / ".workspace-role-team").touch()
        before = snapshot(self.target)
        result = run_setup(self.target)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(snapshot(self.target), before)

    def test_unicode_path_and_schedule_with_legacy_stream_encoding(self):
        for encoding in ("cp1251", "cp1252"):
            with self.subTest(encoding=encoding):
                target = self.target.parent / f"Office 学 {encoding}"
                result = run_setup(target, "--adapter", "opencode", io_encoding=encoding)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(str(target), result.stdout)
                before = snapshot(target)

                result = run_setup(target, "--adapter", "opencode", io_encoding=encoding)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(str(target), result.stdout)
                self.assertEqual(snapshot(target), before)

                result = subprocess.run(
                    [sys.executable, "schedule.py"], cwd=target,
                    env=dict(os.environ, PYTHONIOENCODING=encoding),
                    capture_output=True, encoding="utf-8", check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                events = json.loads((target / "data/events.json").read_text(encoding="utf-8"))
                self.assertEqual(result.stdout.splitlines(), [
                    "{date} {time} | {title} | {room}".format(**event) for event in events
                ])

    def test_rejects_targets_overlapping_skill(self):
        for path in (SKILL.parent, SKILL, SKILL / "assets" / "unexpected-target"):
            with self.subTest(path=path):
                result = run_setup(path)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn("пересекается", result.stderr)


if __name__ == "__main__":
    unittest.main()
