"""Развернуть демонстрационное пространство команды ролей."""

import argparse
import json
import stat
import sys
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_FILES = (
    "PLAN.md",
    "TEAM.md",
    "items/I01.md",
    "items/I02.md",
    "schedule.py",
    "sessions.json",
    "data/events.json",
)
ROLES = {
    "plan-orchestrator": ("primary", "Ведёт общий план и принимает результат пункта"),
    "item-orchestrator": ("primary", "Согласует и проводит один пункт в отдельном чате"),
    "executor": ("primary", "Координирует выполнение плана по прямому назначению"),
    "developer": ("subagent", "Реализует согласованный результат пункта"),
    "reviewer": ("subagent", "Независимо проверяет изменения и сохранение контрактов"),
    "tester": ("subagent", "Проверяет поведение через штатную точку входа"),
    "validator": ("subagent", "Сопоставляет критерии пункта с доказательствами"),
}
DELEGATES = ("developer", "reviewer", "tester", "validator")
EDITABLE_FILES = {
    "plan-orchestrator": ("PLAN.md", "sessions.json"),
    "item-orchestrator": ("items/*.md",),
    "executor": ("PLAN.md", "sessions.json", "items/*.md"),
    "developer": ("schedule.py", "handout.md"),
}
PYTHON_COMMANDS = ("python", "python3", "py -3")
MARKER = ".workspace-role-team"
SIGNATURES = {
    "portable": b"workspace-role-team 1 portable\n",
    "opencode": b"workspace-role-team 1 opencode\n",
}


def agent_profile(role):
    mode, description = ROLES[role]
    rules = [("*", "*", "deny")]
    rules.extend((action, "*", "allow") for action in ("read", "glob", "grep"))
    if mode == "primary":
        rules.append(("question", "*", "allow"))
    rules.extend(("edit", path, "ask") for path in EDITABLE_FILES.get(role, ()))
    if role in ("item-orchestrator", "executor"):
        rules.extend(("subagent", delegate, "ask") for delegate in DELEGATES)
    for python_command in PYTHON_COMMANDS:
        for candidate in ("schedule.py", "handout.md", "data/events.json"):
            hash_code = ("import hashlib,pathlib; print(hashlib.sha256("
                         f"pathlib.Path('{candidate}').read_bytes()).hexdigest())")
            rules.append(("shell", f'{python_command} -c "{hash_code}"', "ask"))
        if role in ("item-orchestrator", "executor", "developer", "tester", "validator"):
            rules.append(("shell", f"{python_command} schedule.py", "ask"))

    # JSON strings are valid YAML scalars, including for the wildcard and descriptions.
    lines = ["---", f"description: {json.dumps(description, ensure_ascii=False)}",
             f"mode: {mode}", "permissions:"]
    for action, resource, effect in rules:
        lines.extend((
            f"  - action: {json.dumps(action)}",
            f"    resource: {json.dumps(resource)}",
            f"    effect: {effect}",
        ))
    lines.extend(("---", "", f"Выполняй роль по карточке `roles/{role}.md`.",
                  "Прочти её и `TEAM.md` в текущем рабочем пространстве.", ""))
    return "\n".join(lines).encode("utf-8")


def source_files():
    workspace = Path("assets/workspace")
    files = {Path(name): workspace / name for name in WORKSPACE_FILES}
    files.update({Path("roles") / f"{role}.md": Path("references") / f"{role}.md"
                  for role in ROLES})
    return files


def existing_adapter(target, sources):
    if not any(target.iterdir()):
        return None

    marker = target / MARKER
    contents = marker.read_bytes() if marker.is_file() and not marker.is_symlink() else None
    for adapter, signature in SIGNATURES.items():
        if contents == signature:
            required = list(sources)
            if adapter == "opencode":
                required.extend(Path(".opencode/agents") / f"{role}.md" for role in ROLES)
            for path in required:
                if not (target / path).is_file():
                    raise ValueError(f"В рабочем пространстве отсутствует {path}. "
                                     "Для новой копии укажите другой пустой каталог.")
            return adapter

    raise ValueError("Каталог непустой, а завершённая настройка не распознана. "
                     "Для новой копии укажите другой пустой каталог.")


def setup(target, adapter):
    # Windows junctions are reparse points even when Path.is_symlink() is false.
    try:
        info = target.lstat()
    except FileNotFoundError:
        pass
    else:
        if (stat.S_ISLNK(info.st_mode) or
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("Укажите сам каталог вместо ссылки на него.")

    target = target.resolve()
    if target.is_relative_to(SKILL_ROOT) or SKILL_ROOT.is_relative_to(target):
        raise ValueError("Рабочий каталог пересекается с папкой раздаваемого навыка.")

    sources = source_files()
    if target.exists():
        if not target.is_dir():
            raise ValueError("По указанному пути уже существует файл.")
        installed = existing_adapter(target, sources)
        if installed:
            if adapter is not None and adapter != installed:
                raise ValueError("Для другого адаптера укажите новый или пустой каталог.")
            print(f"Рабочее пространство уже готово. Изменения сохранены. {target}")
            return

    files = {}
    for path, name in sources.items():
        source = (SKILL_ROOT / name).resolve()
        if not source.is_relative_to(SKILL_ROOT):
            raise ValueError(f"Файл {name} находится за пределами раздачи.")
        if not source.is_file():
            raise ValueError(f"В раздаче отсутствует файл {name}.")
        files[path] = source.read_bytes()
    selected = adapter or "portable"
    if selected == "opencode":
        files.update({Path(".opencode/agents") / f"{role}.md": agent_profile(role)
                      for role in ROLES})

    target.mkdir(parents=True, exist_ok=True)
    if any(target.iterdir()):
        raise ValueError("В каталоге появились файлы. Укажите другой пустой каталог.")

    # Reserve the directory for this setup. An empty marker means setup was interrupted.
    created_dirs = {target}
    with (target / MARKER).open("xb") as marker:
        for path, contents in files.items():
            destination = target / path
            for parent in reversed(destination.parents):
                if parent.is_relative_to(target) and parent not in created_dirs:
                    parent.mkdir()
                    created_dirs.add(parent)
            with destination.open("xb") as stream:
                stream.write(contents)
        marker.write(SIGNATURES[selected])

    print(f"Рабочее пространство создано. {target}")
    if selected == "opencode":
        print("Профили OpenCode записаны в .opencode/agents/.")
    print("Откройте TEAM.md и PLAN.md для начала работы.")


def main():
    parser = argparse.ArgumentParser(
        description="Развернуть демонстрационное пространство команды ролей.",
        epilog="Первый запуск требует новый или пустой каталог. Повторный запуск "
               "сохраняет работу. Для другого адаптера или после прерывания "
               "используйте новый пустой каталог.",
    )
    parser.add_argument("target", type=Path, help="рабочий каталог")
    parser.add_argument("--adapter", choices=("opencode",), help="добавить профили OpenCode")
    args = parser.parse_args()
    try:
        setup(args.target.expanduser(), args.adapter)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Настройка остановлена. {error}\n")
    except KeyboardInterrupt:
        parser.exit(130, "Настройка прервана. Для новой попытки укажите другой пустой каталог.\n")


if __name__ == "__main__":
    # Сохраняем русские сообщения и Unicode в путях при перенаправлении вывода.
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    main()
