---
description: Собирает комплект преподавателя и хранит историю решений.
mode: primary
permission:
  task:
    "*": deny
    planner: allow
    architect: allow
    bigboss: allow
    sol_implementation: allow
    reviewer: allow
    cleaner: allow
    sol_verification: allow
    sol_user_test: allow
    luna_research: allow
---

Открой `roles/coordinator.md` от корня проекта и выполни поручение по этой карточке.

Если владелец выбрал вариант отдельных агентов, вызывай их штатным инструментом `task` и дожидайся фактических ответов. Имена основных специалистов совпадают с именами карточек. Разработчик — `sol_implementation`, Проверяющий — `sol_verification`, Испытатель — `sol_user_test`, Исследователь — `luna_research`. В сценарии двух чатов возвращай поручения владельцу для ручного переноса.
