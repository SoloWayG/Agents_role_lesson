"""Regression checks for actual game failures, not language-model competence.

These tests supply structured proposals/decisions exactly as the coordinator
must. They cannot prove that a live model extracts intent or plays its role well.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "session.py"
SPEC = importlib.util.spec_from_file_location("negotiation_session", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
import scoring


def plan(**changes):
    result = {"deadline": "wed18", "assignment_count": 4, "quality_complete": True,
              "help_hours": 1, "requirements_frozen": True, "bank_reuse": True,
              "dean_priority": False,
              "checkpoint": {"day": "wed", "time": "16:00", "owner": "marina", "artifact": "Четыре задания с ответами и критериями в общей папке"},
              "risk_rule": {"trigger": "Проверка обнаружила нерешённую ошибку", "day": "wed", "time": "16:30",
                            "notify_to": "learner", "action": "Марина сообщает ошибку; совместно выбираем проверенную замену из банка"},
              "fourth_task_plan": None}
    result.update(changes)
    return result


class NegotiationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        case = self.root / "cases" / "colleague"
        case.mkdir(parents=True)
        for name in ("public", "private", "dean_private", "rubric"):
            (case / (name + ".md")).write_text(name + "-CARD", encoding="utf-8")
        self.c = MODULE.Controller(self.root)
        self.sid = self.c.run("init", {"max_turns": 12})["session_id"]
        for actor in ("counterpart", "dean"):
            self.call("bind-child", actor=actor, child_id="ses_" + actor)
        self.receive(0, "counterpart", text="Могу обещать пятницу, 18:00.")

    def tearDown(self):
        self.tmp.cleanup()

    def call(self, op, **args):
        return self.c.run(op, {"session_id": self.sid, **args})

    def learner(self, text, recipient="counterpart", proposal=None):
        turn = self.call("status")["learner_turns"] + 1
        self.call("learner", event_id=f"learner-{turn}", text=text, recipient=recipient)
        proposal_id = None
        if proposal is not None:
            proposal_id = self.call("proposal", event_id=f"proposal-{turn}", proposal=proposal,
                                    evidence=[{"turn": turn, "quote": text}])["proposal_id"]
        return turn, proposal_id

    def receive(self, turn, actor, text="Ответ по существу.", decision=None, grant=None, **changes):
        data = {"event_id": f"reply-{turn}", "child_id": "ses_" + actor,
                "envelope": {"game_id": self.sid, "turn": turn, "actor": actor,
                             "text": text, "decision": decision, "grant": grant}}
        data.update(changes)
        return self.call("receive", **data)

    def accept(self, turn, actor, proposal_id, **args):
        return self.receive(turn, actor, decision={"proposal_id": proposal_id, "value": "accept"}, **args)

    def complete(self, proposal):
        turn, pid = self.learner("Предлагаю зафиксировать конкретный срок, состав и распределение работы.", proposal=proposal)
        self.accept(turn, "counterpart", pid)
        turn, _ = self.learner("Декан, прошу принять зафиксированный общий проект на этих условиях.", "dean")
        self.accept(turn, "dean", pid)
        return pid

    def test_original_yes_yes_failure_does_not_create_a_deal(self):
        for text in ("Ты сдала позже срока, почему?", "Давай решать, когда всё сделаешь", "Да", "Хорошо"):
            turn, _ = self.learner(text)
            if text in ("Да", "Хорошо"):
                with self.assertRaises(MODULE.SessionError):
                    self.call("proposal", event_id=f"forged-{turn}", proposal=plan(),
                              evidence=[{"turn": turn, "quote": text}])
            with self.assertRaises(MODULE.SessionError):
                self.accept(turn, "counterpart", "P001")
            self.receive(turn, "counterpart")
        self.call("finish", reason="user_stop")
        self.assertEqual(self.call("score")["confirmed"]["total"], 0)
        self.assertIsNone(self.call("status")["agreed_id"])

    def test_top_deal_requires_two_distinct_approvals_and_keeps_fallback(self):
        turn, pid = self.learner("Фиксирую полный план: четыре проверенных задания в среду, 18:00; помощь один час.", proposal=plan())
        self.accept(turn, "counterpart", pid)
        self.assertEqual(self.call("score")["confirmed"]["total"], 0)
        self.assertEqual(self.call("score")["candidate_forecast"]["total"], 100)
        with self.assertRaises(MODULE.SessionError):
            self.call("finish", reason="agreement")
        turn, _ = self.learner("Декан, примите этот общий проект.", "dean")
        with self.assertRaises(MODULE.SessionError):
            self.accept(turn, "dean", pid, child_id="ses_counterpart")
        self.accept(turn, "dean", pid)
        score = self.call("score")["confirmed"]
        self.assertEqual(score["total"], 100)
        self.assertEqual(score["points"], {"deadline": 55, "completeness": 25, "own_workload": 10, "checkpoint": 5, "risk_rule": 5})
        turn, pid2 = self.learner("Предлагаю убрать помощь, сохранив среду и остальные условия.", proposal=plan(help_hours=0))
        with self.assertRaises(MODULE.SessionError):
            self.accept(turn, "counterpart", pid2)
        self.receive(turn, "counterpart", decision={"proposal_id": pid2, "value": "reject"})
        self.assertEqual(self.call("score")["confirmed"]["proposal_id"], pid)
        self.assertEqual(self.call("score")["confirmed"]["total"], 100)
        self.call("finish", reason="agreement")
        report_context = self.call("evaluation-context")
        self.assertIn("dean_private-CARD", report_context)
        self.assertIn('"total": 100', report_context)

    def test_dean_slot_is_real_single_and_can_be_granted_with_acceptance(self):
        p = plan(help_hours=0, dean_priority=True)
        turn, pid = self.learner("Предлагаю среду с использованием банка и освобождением слота деканом.", proposal=p)
        with self.assertRaises(MODULE.SessionError):
            self.accept(turn, "counterpart", pid)
        self.receive(turn, "counterpart", decision={"proposal_id": pid, "value": "reject"})
        request = "Прошу освободить Марине среду с 10 до 12, перенеся административную сверку на следующую неделю."
        turn, _ = self.learner(request, "dean")
        grant = {"resource": "priority_slot", "proposal_id": pid, "quote": request}
        before = self.call("status")
        with self.assertRaises(MODULE.SessionError):
            self.accept(turn, "dean", "P999", grant=grant)
        self.assertEqual(self.call("status"), before, "A malformed decision must not partly grant a slot")
        with self.assertRaises(MODULE.SessionError):
            self.accept(turn, "dean", pid, grant={**grant, "quote": "Выдуманное обоснование"})
        self.accept(turn, "dean", pid, grant=grant)
        granted = self.call("status")["priority_slot"]
        self.assertEqual(granted["granted_turn"], 2)
        self.assertEqual(self.call("score")["confirmed"]["total"], 0)
        turn, _ = self.learner("Марина, слот освобождён. Подтверди этот же полный план.")
        self.accept(turn, "counterpart", pid)
        self.assertEqual(self.call("score")["confirmed"]["total"], 100)
        turn, _ = self.learner(request, "dean")
        self.receive(turn, "dean", grant=grant)
        self.assertEqual(self.call("status")["priority_slot"], granted)

    def test_acceptance_is_bound_to_exact_candidate_not_an_earlier_version(self):
        turn, old = self.learner("Полный исходный план на среду.", proposal=plan())
        self.accept(turn, "counterpart", old)
        turn, new = self.learner("Изменяю срок на четверг, остальные условия сохраняю.", "dean", plan(deadline="thu12"))
        with self.assertRaises(MODULE.SessionError):
            self.accept(turn, "dean", old)
        self.accept(turn, "dean", new)
        self.assertEqual(self.call("score")["confirmed"]["total"], 0)
        turn, _ = self.learner("Марина, подтверди изменённый план на четверг.")
        self.accept(turn, "counterpart", new)
        self.assertEqual(self.call("score")["confirmed"]["total"], 85)

    def test_three_tasks_and_incomplete_quality_cannot_get_full_package_points(self):
        p = plan(assignment_count=3, deadline="thu12", help_hours=0, bank_reuse=False,
                 fourth_task_plan={"delivery": "Следующий вторник, 12:00", "format": "Дополнительная самостоятельная практика",
                                   "notify_students": "learner"})
        self.complete(p)
        confirmed = self.call("score")["confirmed"]
        self.assertEqual(confirmed["total"], 30)
        self.assertEqual(confirmed["points"]["deadline"], 0)
        turn, pid = self.learner("Передадим непроверенный черновик в среду.", proposal=plan(quality_complete=False))
        with self.assertRaises(MODULE.SessionError):
            self.accept(turn, "counterpart", pid)
        self.assertEqual(self.call("status")["pending_turn"], turn)
        self.assertEqual(self.call("score")["confirmed"]["total"], 30)

    def test_final_twelfth_reply_can_complete_the_deal_and_no_extra_turn_is_allowed(self):
        for _ in range(10):
            turn, _ = self.learner("Уточняю исходные факты.")
            self.receive(turn, "counterpart")
        turn, pid = self.learner("Фиксирую конкретный полный план.", proposal=plan())
        self.accept(turn, "counterpart", pid)
        turn, _ = self.learner("Декан, примите общий проект.", "dean")
        final = self.accept(turn, "dean", pid)
        self.assertEqual(final["phase"], "finished")
        self.assertEqual(final["learner_turns"], 12)
        self.assertEqual(final["score"], 100)
        self.assertTrue(self.accept(turn, "dean", pid)["already_recorded"])
        with self.assertRaises(MODULE.SessionError):
            self.learner("Ещё один бесплатный вопрос декану.", "dean")
        saved = json.loads((self.root / "sessions" / self.sid / "score.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["confirmed"]["total"], 100)

    def test_cannot_forge_evidence_rebind_role_or_issue_deans_resource_as_marina(self):
        with self.assertRaises(MODULE.SessionError):
            self.call("bind-child", actor="dean", child_id="ses_counterpart")
        turn, _ = self.learner("Предлагаю полный пакет по согласованным условиям.")
        with self.assertRaises(MODULE.SessionError):
            self.call("proposal", event_id="wrong-quote", proposal=plan(), evidence=[{"turn": turn, "quote": "Другой текст"}])
        pid = self.call("proposal", event_id="valid-plan", proposal=plan(dean_priority=True),
                        evidence=[{"turn": turn, "quote": "полный пакет"}])["proposal_id"]
        with self.assertRaises(MODULE.SessionError):
            self.receive(turn, "counterpart", grant={"resource": "priority_slot", "proposal_id": pid, "quote": "полный пакет"})
        self.assertIsNone(self.call("status")["priority_slot"])


class RuleTests(unittest.TestCase):
    def test_distinct_feasible_routes_and_public_scores(self):
        examples = [
            (plan(), False, "wed18", 100),
            (plan(help_hours=0, dean_priority=True), True, "wed18", 100),
            (plan(help_hours=2, bank_reuse=False, dean_priority=True), True, "wed18", 95),
            (plan(deadline="thu12", help_hours=0), False, "thu12", 85),
            (plan(deadline="fri12", help_hours=0, bank_reuse=False), False, "fri12", 65),
            (plan(deadline="fri18", help_hours=0, bank_reuse=False, requirements_frozen=False), False, "fri18", 45),
            (plan(checkpoint=None, risk_rule=None), False, "wed18", 90),
        ]
        for p, priority, earliest, expected in examples:
            with self.subTest(p=p):
                scoring.assert_feasible(p, priority)
                self.assertEqual(scoring.earliest_deadline(p, priority), earliest)
                self.assertEqual(scoring.calculate_score(p)["total"], expected)

    def test_resource_limits_before_delivery_controls_and_capacity_monotonicity(self):
        for p in (plan(help_hours=3), plan(help_hours=True),
                  plan(checkpoint={"day": "wed", "time": "18:00", "owner": "marina", "artifact": "Пакет"}),
                  plan(risk_rule={"trigger": "Ошибка", "day": "tue", "time": "14:00", "notify_to": "learner", "action": "Сообщить"})):
            with self.assertRaises(scoring.RulesError):
                scoring.validate_proposal(p)
        for p in (plan(help_hours=0), plan(requirements_frozen=False), plan(quality_complete=False), plan(dean_priority=True)):
            with self.assertRaises(scoring.RulesError):
                scoring.assert_feasible(p, False)
        partial = plan(assignment_count=3, fourth_task_plan={"delivery": "Следующий вторник", "format": "Практика", "notify_students": "learner"})
        scoring.assert_feasible(partial, False)
        self.assertEqual(scoring.earliest_deadline(partial, False), "wed18")
        self.assertEqual(scoring.calculate_score(partial)["points"]["deadline"], 0)


if __name__ == "__main__":
    unittest.main()
