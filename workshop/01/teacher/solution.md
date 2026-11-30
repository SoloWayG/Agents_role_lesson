# Эталон: реестр

## Образец результата

Два штатных прогона заявки № 17. До исправления у L007 было 83 балла и приглашение. Исправленный реестр сохраняет 57 баллов, а превью пустое. [Выдача до и после исправления](result.png)

EDU/L007: версия 2 исправляет 83 на 57; повтор версии 1 не отменяет исправление. До правки ready, 83 и приглашение; после below, 57 и нет приглашения. Дедупликации ID недостаточно: EDU/L014 имеет разные сообщения версий 10 и 9, действителен балл 82. EDU/L006 требует сверки разных оценок одной версии, EDU/L008 с одинаковыми оценками — нет.

Полная партия содержит 32 пары. Из них 14 имеют статус `ready`, 6 — `below`, 4 — `no_result`, 3 — `revoked`, 3 — `review_conflict` и 2 — `review_unmatched`. На ручную сверку идут DATA/L005, DATA/L098, EDU/L006, EDU/L011 и EDU/L099. Сегодня методист сверит четыре дела, одно останется на завтра.

## Готовый файл и шаблон

[Эталонный registry.py](registry.py) заменяет одноимённый файл в свежей временной копии `01-registry/lab/`. Он содержит весь CLI. Решения на максимальной версии сравниваются по паре «действие и балл». Поэтому повторная доставка с тем же решением не образует конфликт.

В копии можно удалить `templates/flyer_demo.txt`. У `preview.py` имя шаблона строится как `notice_<template_version>.txt`. Эталонный реестр не задаёт `template_version`, поэтому превью открывает `templates/notice_v1.txt`. Сохраните этот файл для новых и прежних реестров с версией `v1`. После удаления макета проверьте превью на полной партии с готовыми получателями.

## Воспроизводимая проверка

Выполните команды из корня репозитория в PowerShell. В новой копии из шаблонов будет только рабочий `notice_v1.txt`.

```powershell
$labDemo = Join-Path ([IO.Path]::GetTempPath()) ("registry-demo-" + [guid]::NewGuid())
$templatesDemo = Join-Path $labDemo 'templates'
New-Item -ItemType Directory -Path $templatesDemo -Force | Out-Null
Get-ChildItem -LiteralPath ./01-registry/lab -Force |
    Where-Object Name -ne 'templates' |
    ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $labDemo -Recurse }
Copy-Item -LiteralPath ./01-registry/lab/templates/notice_v1.txt -Destination $templatesDemo
Copy-Item -LiteralPath ./workshop/01/teacher/registry.py -Destination $labDemo -Force
python ./01-registry/teacher/verify.py $labDemo
Push-Location $labDemo
try {
    python check_public.py
    python registry.py --input input/main --out work/registry.json
    python preview.py work/registry.json
} finally {
    Pop-Location
}
```

Ожидаются пять `PASS` из преподавательской проверки, два `PASS` из публичной проверки, `rows=32 ready=14` и 14 уведомлений в превью.

[Полный ключ](../../../01-registry/teacher/Ключ%20преподавателя.md) · [проверка преподавателя](../../../01-registry/teacher/verify.py) · [эталон по строкам](../../../01-registry/teacher/expected.json).
