"""Печать учебного расписания для слушателей."""
import json
import sys
from pathlib import Path


def main():
    source = Path(__file__).resolve().parent / "data" / "events.json"
    events = json.loads(source.read_text(encoding="utf-8"))
    for event in events:
        print(f"{event['date']} {event['time']} | {event['title']} | {event['room']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
