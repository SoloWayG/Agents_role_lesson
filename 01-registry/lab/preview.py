"""Печатает локальное превью уведомлений по реестру учебного офиса."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registry", type=Path)
    args = parser.parse_args()
    data = json.loads(args.registry.read_text(encoding="utf-8"))
    name = "notice_" + data.get("template_version", "v1") + ".txt"
    path = Path(__file__).resolve().parent / "templates" / name
    template = path.read_text(encoding="utf-8").strip()
    for person in data["ready"]:
        print(template.format(**person))


if __name__ == "__main__":
    main()
