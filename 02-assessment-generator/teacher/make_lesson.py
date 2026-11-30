"""Пример решения для преподавателя. Python 3.9+, стандартная библиотека."""

import argparse
import json
from fractions import Fraction
from html import escape
from pathlib import Path
from string import punctuation


MARKDOWN_TEXT = str.maketrans({
    char: f"&#{ord(char)};" for char in punctuation + "\t\r\n"
})


def number(value):
    tenths, remainder = divmod(value.numerator * 10, value.denominator)
    if 2 * remainder >= value.denominator:
        tenths += 1
    whole, fraction = divmod(tenths, 10)
    return f"{whole},{fraction}"


def compute(values):
    ordered = sorted(x for x in values if x is not None)
    if not ordered:
        raise ValueError("Для варианта нужно хотя бы одно измерение")
    n = len(ordered)
    total = sum(ordered)
    center = Fraction(ordered[(n - 1) // 2] + ordered[n // 2], 2)
    return ordered, total, Fraction(total, n), center


def worksheet(variant):
    code = escape(variant["id"])
    context = escape(variant["context"])
    values = " · ".join("—" if x is None else str(x) for x in variant["values"])
    return f"""<section class="sheet"><header>Анализ данных · Контрольная работа · 20 минут</header>
<h1>Сколько обычно ждать?</h1><h2>Вариант {code} · {context}</h2>
<p>Имя и группа __________________________________________</p>
<p>Ниже приведено время ожидания посетителей в минутах. Ноль означает немедленное обслуживание, прочерк обозначает пропуск измерения.</p>
<div class="series">{values}</div>
<ol><li>Сколько наблюдений пригодно для расчёта? Объясните, как учли ноль и пропуск.</li>
<li>Определите среднее время. Покажите сумму, делитель и ответ в минутах.</li>
<li>Упорядочьте ряд. Покажите, как нашли медиану.</li>
<li>«Как долго я обычно буду ждать?» Ответьте посетителю и обоснуйте выбор показателя по своим данным.</li></ol>
<footer>Округлите среднее и медиану до десятых. Можно пользоваться калькулятором.</footer></section>"""


def student_html(variants):
    css = """
@page { size: A4; margin: 17mm 19mm; }
* { box-sizing: border-box; }
body { color: #181818; font: 12pt/1.43 "Source Sans 3", Arial, sans-serif; margin: 0; }
.sheet { max-width: 172mm; margin: 12mm auto; }
header, footer { font-size: 10pt; }
h1 { font: bold 26pt/1.1 Georgia, serif; margin: 5mm 0 2mm; }
h2 { font-size: 15pt; margin: 0 0 7mm; }
.series { font-size: 15pt; border-block: 1pt solid; padding: 3mm 0; }
li { padding-left: 1mm; min-height: 25mm; border-bottom: .5pt solid #aaa; margin: 2mm 0; }
footer { margin-top: 4mm; }
@media print { .sheet { margin: 0; break-after: page; } .sheet:last-child { break-after: auto; } }
"""
    return ('<!doctype html><html lang="ru"><meta charset="utf-8"><title>Контрольная по анализу данных</title>'
            f"<style>{css}</style><main>" + "\n".join(worksheet(v) for v in variants) + "</main></html>\n")


def make_key(variants):
    rows = ["# Ключ к контрольной", "", "| Вариант | n | Сумма | Среднее | Медиана |",
            "|---|---:|---:|---:|---:|"]
    comments = []
    for variant in variants:
        ordered, total, mean, median = compute(variant["values"])
        code = variant["id"].translate(MARKDOWN_TEXT)
        context = variant["context"].translate(MARKDOWN_TEXT)
        rows.append(f"| {code} | {len(ordered)} | {total} | {number(mean)} | {number(median)} |")
        if mean == median:
            explanation = f"Можно назвать любой показатель. Оба дают {number(mean)} мин."
        elif mean > median:
            explanation = (f"Я бы назвал медиану {number(median)} мин. Верхняя часть ряда достигает "
                           f"{ordered[-1]} мин, и среднее {number(mean)} мин получается выше медианы.")
        else:
            explanation = (f"Я бы назвал медиану {number(median)} мин. Самое короткое ожидание "
                           f"{ordered[0]} мин тянет среднее {number(mean)} мин вниз.")
        comments.extend(["", f"## {code} · {context}", "",
                         "Упорядоченные минуты — " + ", ".join(map(str, ordered)) + ".", "", explanation])
    return "\n".join(rows + comments) + "\n"


GUIDE = """# Как провести и проверить контрольную

Раздайте по одному листу на человека, чередуя варианты. Во всех вариантах действует одна шкала 2 + 3 + 3 + 2 балла. Калькулятор разрешён. Из 20 минут отведите 2 на чтение, 12 на вычисления, 4 на рекомендацию посетителю и 2 на проверку единиц и округления.

| Критерий | Баллы | За что выставить каждый балл |
|---|---:|---|
| Наблюдения | 2 | 1 за правильное n. Ещё 1 за объяснение, что ноль учитывают, а пропуск исключают. |
| Среднее | 3 | По 1 за верную сумму, деление суммы на размер выбранного ряда и верный ответ по исходным данным. |
| Медиана | 3 | По 1 за полный упорядоченный ряд исходных измерений, верный способ найти центр выбранного ряда и верный итог по исходным данным. |
| Рекомендация | 2 | 1 за выбранный показатель и 1 за обоснование по конкретным наблюдениям. |

## Как выставить частичный балл

Эти два ответа относятся к исходному ряду 0, 2, 4, —, 5, 7, 30 мин. Оцените каждый критерий отдельно.

| Работа | Наблюдения | Среднее | Медиана | Вывод | Итог |
|---|---:|---:|---:|---:|---:|
| Анна | 2 | 3 | 3 | 2 | 10/10 |
| Борис | 0 | 2 | 1 | 2 | 5/10 |

Анна сохранила ноль и исключила пропуск. Её расчёт 48 / 6 = 8,0 и полусумма (4 + 5) / 2 = 4,5 верны. Она объяснила, как 30 минут повлияли на среднее.

Борис вычеркнул и ноль, и пропуск. Число наблюдений и его объяснение ошибочны. Сумма 48 верна. На выбранном им ряду деление на пять выполнено правильно, итог 9,6 для исходного ряда ошибочен. Ряд неполон, но способ взять третий из пяти верен. Медиана 5 расходится с ключом. Выбор медианы и аргумент об ожидании в 30 минут заслуживают оба балла.

## Следующая группа

Скопируйте банк, поменяйте коды, названия служб и минуты. Помечайте отсутствующий замер значением null. Запустите ту же программу с путём к копии банка и новой папке вывода. Например, `python make_lesson.py --bank source/bank-next.json --out week2`. Сверьте один ряд вручную. Студентам передайте student.html, а key.md и guide.md оставьте у проверяющего.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bank", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    variants = json.loads(args.bank.read_text(encoding="utf-8"))["variants"]
    outputs = {"student.html": student_html(variants), "key.md": make_key(variants), "guide.md": GUIDE}
    args.out.mkdir(parents=True, exist_ok=True)
    for filename, content in outputs.items():
        (args.out / filename).write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
