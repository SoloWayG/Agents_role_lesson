"""Вариант для разбора. Эта функция заменяет make_registry в стартовом registry.py."""

from collections import defaultdict


def make_registry(courses, roster, events):
    thresholds = {row["course_id"]: row["pass_score"] for row in courses}
    enrolled = {(row["course_id"], row["learner_id"]) for row in roster}
    by_pair = defaultdict(list)
    for event in events:
        by_pair[event["course_id"], event["learner_id"]].append(event)

    rows = []
    ready = []
    for course, learner in sorted(enrolled | by_pair.keys()):
        key = course, learner
        history = by_pair.get(key, [])
        score = None
        if key not in enrolled:
            status = "review_unmatched"
        elif not history:
            status = "no_result"
        else:
            revision = max(e["rev"] for e in history)
            decisions = {(e["action"], e["score"]) for e in history if e["rev"] == revision}
            if len(decisions) > 1:
                status = "review_conflict"
            else:
                action, score = decisions.pop()
                if action == "revoke":
                    status = "revoked"
                else:
                    status = "ready" if score >= thresholds[course] else "below"
        person = {"course_id": course, "learner_id": learner}
        rows.append({**person, "status": status, "score": score})
        if status == "ready":
            ready.append(person)
    return {"rows": rows, "ready": ready}
