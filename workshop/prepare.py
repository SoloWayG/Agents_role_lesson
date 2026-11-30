"""Выдать группе публичные материалы одного кейса. Python 3.9+, без зависимостей."""
import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = {
    "01": ["01-registry/lab"],
    "02": ["02-assessment-generator/lab"],
    "03": ["03-four-faculties"],
    "04": ["04-marina-roleplay/cases/colleague/public.md"],
    "05": ["05-workspace-team/workspace-role-team"],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=[f"{n:02}" for n in range(1, 12)])
    parser.add_argument("target", type=Path, help="новая папка группы")
    args = parser.parse_args()
    target = args.target.expanduser().resolve()
    card = Path("workshop") / args.case
    inputs = [card / "README.md", *(Path(p) for p in PUBLIC.get(args.case, []))]
    if (ROOT / card / "handout.pdf").is_file():
        inputs.append(card / "handout.pdf")
    if args.case not in PUBLIC:
        filenames = {"06": ["packet.md"], "07": ["submission.md"], "08": ["lesson.md"],
                     "09": ["meeting.md"], "10": ["rooms.csv", "requests.csv"], "11": ["brief.md"]}
        inputs.extend(card / "input" / name for name in filenames[args.case])
    if (ROOT / card / "screens").is_dir():
        inputs.append(card / "screens")
    if any(not (ROOT / name).exists() for name in inputs):
        parser.exit(1, "Неполный комплект исходных файлов.\n")
    if target.is_relative_to(ROOT) and any(target.is_relative_to(ROOT / name) for name in inputs):
        parser.exit(1, "Выберите рабочую папку вне копируемых исходников.\n")
    try:
        target.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.exit(1, "Папка уже существует. Выберите новое имя для этой группы.\n")
    for name in inputs:
        src, dst = ROOT / name, target / name
        dst.parent.mkdir(exist_ok=True, parents=True)
        if src.is_dir():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git", "teacher", ".pytest_cache"))
        else:
            shutil.copy2(src, dst)
    print(f"Кейс {args.case}. Папка группы: {args.target}")
    print(f"Откройте workshop/{args.case}/README.md")
    print("Файлов выдано:", sum(f.is_file() for f in target.rglob("*")))


if __name__ == "__main__":
    main()
