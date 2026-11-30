# Эталон: рабочее пространство

## Образец результата

После исправления расписание показывает подтверждённую встречу и предварительную с пометкой. Вывод программы совпадает с расписанием в памятке. [Вывод I01 и памятка I02](result.png)

[Сценарий и критерии](../../../05-workspace-team/teacher/guide.md) · [старт](../../../05-workspace-team/README.md) · [навык](../../../05-workspace-team/workspace-role-team/SKILL.md).

Изначально показаны все три встречи, предварительная не помечена. После исправления «Разбор задач» 02.12 10:00 А-203 остаётся, отменённый «Практикум по графикам» 02.12 14:00 Б-105 исчезает. Если человек выбрал скрытие предварительной встречи, остаётся одна строка; если показ с пометкой — добавляется «Консультация перед зачётом» 03.12 11:00 В-310 с явной пометкой. Оба решения допустимы. Памятка I02 объясняет правило и совпадает с фактическим выводом.

До правки зафиксируйте хэш входных данных и подтвердите неизменность; независимые ревьюер, тестировщик и валидатор проверяют один кандидат. В I02 передайте решение, версию программы и проверенный вывод. При ручной работе реальные отдельные чаты и ответы обязательны для заявления о независимости.

## Готовые файлы для варианта «показ с пометкой»

[Эталон I01 schedule.py](schedule.py) печатает подтверждённые и предварительные встречи. Для предварительной встречи добавляет к названию `(предварительно)`. [Памятка I02 handout.md](handout.md) содержит команду запуска, фактическую выдачу и правило для дежурного преподавателя. В этом образце выбран показ предварительных встреч с пометкой.

## Воспроизводимая проверка

Из корня репозитория разверните демонстрацию в новую временную папку и проверьте штатную команду:

```powershell
$officeDemo = Join-Path ([IO.Path]::GetTempPath()) ("office-demo-" + [guid]::NewGuid())
python ./05-workspace-team/workspace-role-team/scripts/setup.py $officeDemo
$eventsPath = Join-Path $officeDemo 'data/events.json'
$eventsHash = (Get-FileHash -LiteralPath $eventsPath).Hash
Get-FileHash -LiteralPath (Join-Path $officeDemo 'schedule.py')
Copy-Item -LiteralPath ./workshop/05/teacher/schedule.py -Destination $officeDemo -Force
Copy-Item -LiteralPath ./workshop/05/teacher/handout.md -Destination $officeDemo
Push-Location $officeDemo
try {
    python schedule.py
    Get-Content -LiteralPath handout.md -Encoding UTF8
    Get-FileHash -LiteralPath schedule.py,handout.md
} finally {
    Pop-Location
}
if ((Get-FileHash -LiteralPath $eventsPath).Hash -ne $eventsHash) {
    throw 'Изменились исходные записи расписания'
}
```

Вывод команды должен совпасть с блоком расписания в памятке посимвольно.
