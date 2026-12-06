"""Быстрое подключение готового предметного набора в Кейсе 5."""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PACKS_DIR = ROOT / "starter_packs"

ALIASES = {
    "physics": "physics_thermal",
    "physics_thermal": "physics_thermal",
    "теплопроводность": "physics_thermal",
    "физика": "physics_thermal",
    "python": "python_algorithms",
    "python_algorithms": "python_algorithms",
    "программирование": "python_algorithms",
    "алгоритмы": "python_algorithms",
    "chemistry": "chemistry_titration",
    "chemistry_titration": "chemistry_titration",
    "химия": "chemistry_titration",
    "титрование": "chemistry_titration",
    "circuits": "circuits_kirchhoff",
    "circuits_kirchhoff": "circuits_kirchhoff",
    "электротехника": "circuits_kirchhoff",
    "кирхгоф": "circuits_kirchhoff",
}

TITLES = {
    "physics_thermal": "Физика — Коэффициент теплопроводности стержня (базовый образец)",
    "python_algorithms": "Программирование на Python — Оценка времени алгоритмов сортировки",
    "chemistry_titration": "Аналитическая химия — Кислотно-основное титрование раствора NaOH",
    "circuits_kirchhoff": "Электротехника — Законы Кирхгофа и баланс мощностей (DC)",
}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "--list", "list"):
        print("Доступные готовые наборы дисциплин для Кейса 5:")
        for key, title in TITLES.items():
            print(f"  python 05-own-mas-blueprint/use_pack.py {key:<20} # {title}")
        return 0

    raw = sys.argv[1].strip().lower()
    pack_name = ALIASES.get(raw)
    if not pack_name or not (PACKS_DIR / pack_name).exists():
        print(f"Неизвестный набор: {sys.argv[1]!r}. Доступны: {', '.join(TITLES)}")
        return 1

    src = PACKS_DIR / pack_name
    for sub in ("knowledge", "roles", "tests"):
        dst = ROOT / sub
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src / sub, dst)

    print(f"Подключён набор: {TITLES[pack_name]}")
    return subprocess.call([sys.executable, str(ROOT / "check_kb.py")])


if __name__ == "__main__":
    sys.exit(main())
