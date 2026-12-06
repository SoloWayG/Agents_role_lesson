"""Проверка комплекта материалов Кейса 5 из любой рабочей папки."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INDEX = Path("knowledge/INDEX.md")
LINK = re.compile(r"\[[^\]\n]+\]\(([^)\n]+\.md)\)")
REQUIRED = ("roles/course_checker.md", "roles/strict_auditor.md",
            "tests/benchmark.md", "tests/expected_checks.md")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    errors = []
    contents = {}

    def read_file(path):
        try:
            body = (ROOT / path).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            errors.append(f"{path}: ошибка чтения ({exc})")
            return ""
        if not body.strip():
            errors.append(f"{path}: файл пуст")
        contents[path] = body
        return body

    index = read_file(INDEX)
    targets = LINK.findall(index)
    for code in ("РПД", "ФОС", "МЕТОД"):
        if not any(f"[{code}]" in line and LINK.search(line)
                   for line in index.splitlines()):
            errors.append(f"{INDEX}: отсутствует ссылка для [{code}]")

    for target in dict.fromkeys(targets):
        path = Path(target)
        if path.is_absolute() or path.drive or ".." in path.parts:
            errors.append(f"{target}: нужна локальная ссылка внутри knowledge/")
        else:
            read_file(INDEX.parent / path)
    for name in REQUIRED:
        read_file(Path(name))

    if errors:
        for error in errors:
            print(f"Ошибка: {error}")
        return 1

    lines = sum(len(body.splitlines()) for body in contents.values())
    words = sum(len(body.split()) for body in contents.values())
    print(f"Проверено файлов: {len(contents)}. Строк: {lines}. Слов: {words}.")
    print("База знаний и харнесс Кейса 5 готовы к запуску")
    return 0


if __name__ == "__main__":
    sys.exit(main())
