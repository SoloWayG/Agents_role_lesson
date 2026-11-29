"""Versioned rules for the fictional Marina negotiation.

Arithmetic and feasibility are deterministic. Interpreting a Russian utterance,
deciding whether its quoted evidence supports a proposal, and judging a dean's
reason for granting a slot remain model/facilitator responsibilities.
"""
from __future__ import annotations

from copy import deepcopy
import re

RULES_VERSION = "marina-100-v1"
DEADLINES = {"wed18": 55, "thu12": 40, "fri12": 20, "fri18": 0}
DEADLINE_MINUTES = {"wed18": 2 * 1440 + 18 * 60, "thu12": 3 * 1440 + 12 * 60,
                    "fri12": 4 * 1440 + 12 * 60, "fri18": 4 * 1440 + 18 * 60}
DAYS = {"tue": 1, "wed": 2, "thu": 3, "fri": 4}
START_MINUTE = 1440 + 14 * 60
FIELDS = {"deadline", "assignment_count", "quality_complete", "help_hours",
          "requirements_frozen", "bank_reuse", "dean_priority", "checkpoint",
          "risk_rule", "fourth_task_plan"}


class RulesError(ValueError):
    pass


def exact_keys(value, keys, label):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise RulesError(f"{label}: expected exactly {', '.join(sorted(keys))}")


def text(value, label):
    if not isinstance(value, str) or not value.strip() or len(value) > 4000:
        raise RulesError(f"{label}: expected non-empty text, at most 4000 characters")


def before_deadline(value, deadline, label):
    day, clock = value["day"], value["time"]
    if not isinstance(day, str) or day not in DAYS:
        raise RulesError(f"{label}.day must be tue, wed, thu or fri")
    if not isinstance(clock, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", clock):
        raise RulesError(f"{label}.time must be HH:MM")
    hour, minute = map(int, clock.split(":"))
    when = DAYS[day] * 1440 + hour * 60 + minute
    if not START_MINUTE < when < DEADLINE_MINUTES[deadline]:
        raise RulesError(f"{label}: time must be after Tuesday 14:00 and strictly before delivery")


def validate_proposal(proposal):
    """Validate a complete structured candidate, not its semantic evidence."""
    exact_keys(proposal, FIELDS, "proposal")
    p = deepcopy(proposal)
    if not isinstance(p["deadline"], str) or p["deadline"] not in DEADLINES:
        raise RulesError("deadline must be wed18, thu12, fri12 or fri18")
    if type(p["assignment_count"]) is not int or p["assignment_count"] not in (3, 4):
        raise RulesError("assignment_count must be 3 or 4")
    if type(p["help_hours"]) is not int or not 0 <= p["help_hours"] <= 2:
        raise RulesError("help_hours must be an integer from 0 to 2")
    for key in ("quality_complete", "requirements_frozen", "bank_reuse", "dean_priority"):
        if type(p[key]) is not bool:
            raise RulesError(f"{key} must be a boolean")
    c = p["checkpoint"]
    if c is not None:
        exact_keys(c, {"day", "time", "owner", "artifact"}, "checkpoint")
        before_deadline(c, p["deadline"], "checkpoint")
        if c["owner"] not in ("marina", "learner", "both"):
            raise RulesError("checkpoint.owner must be marina, learner or both")
        text(c["artifact"], "checkpoint.artifact")
    r = p["risk_rule"]
    if r is not None:
        exact_keys(r, {"trigger", "day", "time", "notify_to", "action"}, "risk_rule")
        before_deadline(r, p["deadline"], "risk_rule")
        if r["notify_to"] not in ("learner", "dean", "both"):
            raise RulesError("risk_rule.notify_to must be learner, dean or both")
        for key in ("trigger", "action"):
            text(r[key], "risk_rule." + key)
    f = p["fourth_task_plan"]
    if f is not None:
        exact_keys(f, {"delivery", "format", "notify_students"}, "fourth_task_plan")
        for key in ("delivery", "format"):
            text(f[key], "fourth_task_plan." + key)
        if f["notify_students"] not in ("learner", "marina"):
            raise RulesError("fourth_task_plan.notify_students must be learner or marina")
        if p["assignment_count"] == 4:
            raise RulesError("fourth_task_plan must be null when all four tasks are delivered")
    return p


def earliest_deadline(proposal, priority_granted):
    """Private capacity matrix. Never publish this function's result in play."""
    p = validate_proposal(proposal)
    frozen, bank, help_hours = p["requirements_frozen"], p["bank_reuse"], p["help_hours"]
    priority = p["dean_priority"] and priority_granted
    if frozen and ((bank and (help_hours >= 1 or priority)) or (priority and help_hours == 2)):
        return "wed18"
    if p["assignment_count"] == 3:
        return "thu12" if frozen else "fri18"
    if frozen and (bank or help_hours >= 1 or priority):
        return "thu12"
    return "fri12" if frozen else "fri18"


def assert_feasible(proposal, priority_granted):
    """Reject an impossible NPC acceptance before its text reaches the player."""
    p = validate_proposal(proposal)
    if not p["quality_complete"]:
        raise RulesError("NPC acceptance blocked: unchecked/incomplete-quality materials cannot be accepted")
    if p["assignment_count"] == 3 and p["fourth_task_plan"] is None:
        raise RulesError("NPC acceptance blocked: three tasks require a fourth-task plan and student notification owner")
    if p["dean_priority"] and not priority_granted:
        raise RulesError("NPC acceptance blocked: the promised priority_slot has not been granted by the dean")
    earliest = earliest_deadline(p, priority_granted)
    if DEADLINE_MINUTES[p["deadline"]] < DEADLINE_MINUTES[earliest]:
        raise RulesError("NPC acceptance blocked by the private capacity matrix; re-check the role card and respond without accepting this candidate")


def calculate_score(proposal):
    """Public arithmetic; confirmation and actual feasibility are checked elsewhere."""
    p = validate_proposal(proposal)
    eligible = p["quality_complete"] and (p["assignment_count"] == 4 or p["fourth_task_plan"] is not None)
    points = {
        "deadline": DEADLINES[p["deadline"]] if p["assignment_count"] == 4 else 0,
        "completeness": 25 if p["assignment_count"] == 4 else 10,
        "own_workload": 10 if p["help_hours"] <= 1 else 5,
        "checkpoint": 5 if p["checkpoint"] is not None else 0,
        "risk_rule": 5 if p["risk_rule"] is not None else 0,
    }
    if not eligible:
        points = {key: 0 for key in points}
    return {"rules_version": RULES_VERSION, "eligible_quality_and_scope": eligible,
            "points": points, "total": sum(points.values()), "maximum": 100}
