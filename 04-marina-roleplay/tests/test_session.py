"""Exercise actual turn ordering, limits, persistence and safe restart behavior."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "session.py"
SPEC = importlib.util.spec_from_file_location("roleplay_session", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        case = self.root / "cases" / "colleague"
        case.mkdir(parents=True)
        for name in ("public", "private", "dean_private", "rubric"):
            (case / (name + ".md")).write_text(name + "-CARD", encoding="utf-8")
        self.controller = MODULE.Controller(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def start(self, limit=2):
        state = self.controller.run("init", {"case": "colleague", "max_turns": limit})
        self.sid = state["session_id"]
        self.call("bind-child", child_id="ses_character")
        self.call("opening", event_id="opening-1", text="Начинаем.")

    def call(self, operation, **data):
        return self.controller.run(operation, {"session_id": self.sid, **data})

    def test_exact_text_idempotence_limit_and_completed_report(self):
        self.start()
        text = "  Мне важно понять.\n```\n$(unsafe) `текст`\n  "
        first = self.call("learner", event_id="human-1", text=text)
        retry = self.call("learner", event_id="human-1", text=text)
        self.assertEqual(first["learner_turns"], 1)
        self.assertTrue(retry["already_recorded"])
        with self.assertRaises(MODULE.SessionError):
            self.call("learner", event_id="human-1", text="different")
        with self.assertRaises(MODULE.SessionError):
            self.call("learner", event_id="human-2", text="out of order")
        with self.assertRaises(MODULE.SessionError):
            self.call("reply", event_id="ai-wrong", turn=2, text="wrong turn")
        with self.assertRaises(MODULE.SessionError):
            self.call("finish", reason="agreement")
        self.call("reply", event_id="ai-1", turn=1, text="Понимаю.")
        with self.assertRaises(MODULE.SessionError):
            self.call("evaluation-context")
        self.call("learner", event_id="human-2", text="Предлагаю срок.")
        final = self.call("reply", event_id="ai-2", turn=2, text="Согласен.")
        self.assertEqual(final["phase"], "finished")
        self.assertEqual(final["finish_reason"], "turn_limit")
        self.assertEqual(final["remaining_turns"], 0)
        with self.assertRaises(MODULE.SessionError):
            self.call("learner", event_id="human-3", text="One more")
        folder = self.root / "sessions" / self.sid
        transcript = json.loads((folder / "transcript.json").read_text(encoding="utf-8"))
        self.assertEqual(transcript[1]["text"], text)
        context = self.call("evaluation-context")
        self.assertIn("private-CARD", context)
        self.assertIn("rubric-CARD", context)
        self.call("save-evaluation", text="# Разбор\nЦитата.")
        with self.assertRaises(MODULE.SessionError):
            self.call("save-evaluation", text="replacement")
        self.call("save-evaluation", text="replacement", replace=True)
        history = list((folder / "evaluation-history").glob("*.md"))
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].read_text(encoding="utf-8"), "# Разбор\nЦитата.")

    def test_restart_preserves_pending_old_game_and_requires_new_child(self):
        self.start(12)
        old = self.sid
        self.call("learner", event_id="human-1", text="unfinished")
        with self.assertRaises(MODULE.SessionError):
            self.controller.run("init", {"case": "colleague"})
        fresh = self.call("restart", case="colleague", max_turns=12)
        self.sid = fresh["session_id"]
        self.assertNotEqual(old, self.sid)
        self.assertEqual(fresh["children"], {"counterpart": None, "dean": None})
        old_state = self.controller.run("status", {"session_id": old})
        self.assertEqual(old_state["phase"], "abandoned")
        self.assertEqual(old_state["pending_turn"], 1)
        with self.assertRaises(MODULE.SessionError):
            self.controller.run("reply", {"session_id": old, "event_id": "late", "turn": 1, "text": "late result"})
        with self.assertRaises(MODULE.SessionError):
            self.call("learner", event_id="new-human", text="too early")
        self.call("bind-child", child_id="ses_new")
        self.call("opening", event_id="opening-1", text="Новая попытка.")
        self.assertEqual(self.call("status")["learner_turns"], 0)

    def test_receive_checks_envelope_and_ignores_only_exact_retries(self):
        result = self.controller.run("init", {"case": "colleague", "max_turns": 3})
        self.sid = result["session_id"]
        self.call("bind-child", child_id="ses_character")

        def receive(event_id, turn, text="Ответ.", child_id="ses_character", game_id=None):
            return self.call("receive", event_id=event_id, child_id=child_id,
                             envelope={"game_id": self.sid if game_id is None else game_id,
                                       "turn": turn, "actor": "counterpart", "text": text,
                                       "decision": None, "grant": None})

        receive("opening-1", 0, "Начинаем.")
        self.call("learner", event_id="human-1", text="Первый вопрос.")
        receive("ai-1", 1)
        self.call("learner", event_id="human-2", text="Второй вопрос.")
        before = self.call("status")
        self.assertEqual(before["pending_turn"], 2)
        for args in (("stale-opening", 0), ("stale-ai-1", 1), ("future-ai-3", 3)):
            with self.assertRaises(MODULE.SessionError):
                receive(*args)
        with self.assertRaises(MODULE.SessionError):
            receive("wrong-child", 2, child_id="ses_other")
        with self.assertRaises(MODULE.SessionError):
            receive("wrong-game", 2, game_id="another_game")
        with self.assertRaises(MODULE.SessionError):
            receive("bool-turn", True)
        with self.assertRaises(MODULE.SessionError):
            self.call("receive", event_id="extra", child_id="ses_character",
                      envelope={"game_id": self.sid, "turn": 2, "text": "Ответ.", "hint": "extra"})
        retry = receive("ai-1", 1)
        self.assertTrue(retry["already_recorded"])
        self.assertEqual(retry["recorded_turn"], 1)
        self.assertEqual(self.call("status"), before)
        receive("ai-2", 2, "Второй ответ.")
        self.assertIsNone(self.call("status")["pending_turn"])
        transcript = json.loads((self.root / "sessions" / self.sid / "transcript.json").read_text(encoding="utf-8"))
        self.assertEqual(len(transcript), 5)

    def test_frozen_cards_no_rubric_leak_and_no_child_replacement(self):
        self.start()
        (self.root / "cases" / "colleague" / "private.md").write_text("CHANGED", encoding="utf-8")
        (self.root / "cases" / "colleague" / "public.md").write_text("CHANGED-PUBLIC", encoding="utf-8")
        public = self.call("public-context")
        self.assertEqual(public, "public-CARD")
        self.assertNotIn("private-CARD", public)
        self.assertNotIn("rubric-CARD", public)
        context = self.call("counterpart-context")
        self.assertIn("private-CARD", context)
        self.assertNotIn("CHANGED", context)
        self.assertNotIn("rubric-CARD", context)
        self.assertNotIn("dean_private-CARD", context)
        dean_context = self.call("dean-context")
        self.assertIn("dean_private-CARD", dean_context)
        self.assertNotIn("## Карточка private\n", dean_context)
        self.assertNotIn("rubric-CARD", dean_context)
        with self.assertRaises(MODULE.SessionError):
            self.call("bind-child", child_id="ses_replacement")
        self.call("finish", reason="user_stop")
        self.assertEqual(self.call("status")["phase"], "finished")

    def test_rejects_bad_paths_caps_and_stale_session_requests(self):
        self.assertEqual(self.controller.run("status", {})["phase"], "not_started")
        for value in (13, 0, True, "12"):
            with self.assertRaises(MODULE.SessionError):
                self.controller.run("init", {"max_turns": value})
        with self.assertRaises(MODULE.SessionError):
            self.controller.run("init", {"case": "../other"})
        with self.assertRaises(MODULE.SessionError):
            self.controller.inside("../outside.json")
        self.start()
        with self.assertRaises(MODULE.SessionError):
            self.controller.run("learner", {"event_id": "missing-id", "text": "no session id"})


if __name__ == "__main__":
    unittest.main()
