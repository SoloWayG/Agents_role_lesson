---
description: Координатор ведёт журнал и выдаёт адресные поручения всей команде.
mode: primary
permissions:
  - action: subagent
    resource: "*"
    effect: deny
  - action: subagent
    resource: "planner"
    effect: allow
  - action: subagent
    resource: "architect"
    effect: allow
  - action: subagent
    resource: "reviewer"
    effect: allow
  - action: subagent
    resource: "bigboss"
    effect: allow
  - action: subagent
    resource: "cleaner"
    effect: allow
  - action: subagent
    resource: "sol_implementation"
    effect: allow
  - action: subagent
    resource: "sol_verification"
    effect: allow
  - action: subagent
    resource: "sol_user_test"
    effect: allow
  - action: subagent
    resource: "luna_research"
    effect: allow
---

Открой `roles/coordinator.md` от корня проекта и выполни поручение по этой карточке.

Если владелец выбрал вариант отдельных агентов, вызывай их штатным инструментом `subagent` и дожидайся фактических ответов. Имена основных специалистов совпадают с именами карточек. Разработчик — `sol_implementation`, Проверяющий — `sol_verification`, Испытатель — `sol_user_test`, Исследователь — `luna_research`. В сценарии двух чатов возвращай поручения владельцу для ручного переноса.
