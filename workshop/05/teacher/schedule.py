"""Эталон I01. Предварительные встречи показываются с пометкой."""

import json
import sys
from pathlib import Path


def main():
    source = Path(__file__).resolve().parent / "data" / "events.json"
    events = json.loads(source.read_text(encoding="utf-8"))
    for event in events:
        status = event["status"]
        if status not in {"confirmed", "tentative"}:
            continue

        title = event["title"]
        if status == "tentative":
            title += " (предварительно)"
        print(f"{event['date']} {event['time']} | {title} | {event['room']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
