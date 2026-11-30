"""Эталон сборки реестра учебного офиса для преподавателя."""

import argparse
import json
from collections import defaultdict
from pathlib import Path


def load_inputs(folder):
    def read_json(name):
        return json.loads((folder / name).read_text(encoding="utf-8"))

    with (folder / "events.jsonl").open(encoding="utf-8") as stream:
        events = [json.loads(line) for line in stream if line.strip()]
    return read_json("courses.json"), read_json("roster.json"), events


def make_registry(courses, roster, events):
    thresholds = {course["course_id"]: course["pass_score"] for course in courses}
    enrolled = {(row["course_id"], row["learner_id"]) for row in roster}
    events_by_pair = defaultdict(list)
    for event in events:
        pair = event["course_id"], event["learner_id"]
        events_by_pair[pair].append(event)

    rows = []
    ready = []
    for course_id, learner_id in sorted(enrolled | events_by_pair.keys()):
        pair = course_id, learner_id
        history = events_by_pair.get(pair)
        score = None
        if pair not in enrolled:
            status = "review_unmatched"
        elif not history:
            status = "no_result"
        else:
            latest_revision = max(event["rev"] for event in history)
            # Повторная доставка и одинаковые решения дают один элемент множества.
            decisions = {
                (event["action"], event["score"])
                for event in history
                if event["rev"] == latest_revision
            }
            if len(decisions) > 1:
                status = "review_conflict"
            else:
                (action, score), = decisions
                if action == "revoke":
                    status = "revoked"
                else:
                    status = "ready" if score >= thresholds[course_id] else "below"

        person = {"course_id": course_id, "learner_id": learner_id}
        rows.append({**person, "status": status, "score": score})
        if status == "ready":
            ready.append(person)
    return {"rows": rows, "ready": ready}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    registry = make_registry(*load_inputs(args.input))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"rows={len(registry['rows'])} ready={len(registry['ready'])}")


if __name__ == "__main__":
    main()
