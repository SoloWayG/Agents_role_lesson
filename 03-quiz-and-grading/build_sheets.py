"""Готовит раздатку и ключ из банка вариантов. Python 3.9+, стандартная библиотека."""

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


def load_bank(path):
    bank = json.loads(path.read_text(encoding="utf-8-sig"))
    variants = bank.get("variants") if isinstance(bank, dict) else None
    if not isinstance(variants, list) or not variants:
        raise ValueError("В банке нужен непустой список variants.")
    seen = set()
    for position, variant in enumerate(variants, 1):
        if not isinstance(variant, dict):
            raise ValueError(f"Запись №{position} должна быть объектом с полями id, context и values.")
        code = variant.get("id")
        if not isinstance(code, str) or not code.strip():
            raise ValueError(f"У записи №{position} отсутствует текстовый id.")
        if code.strip() in seen:
            raise ValueError(f"Код варианта «{code}» повторяется.")
        seen.add(code.strip())
        if not isinstance(variant.get("context"), str) or not variant["context"].strip():
            raise ValueError(f"У варианта «{code}» отсутствует название службы (context).")
        values = variant.get("values")
        if not isinstance(values, list) or not any(value is not None for value in values):
            raise ValueError(f"Для варианта «{code}» нужен список values хотя бы с одним измерением.")
        for index, value in enumerate(values, 1):
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError(f"Вариант «{code}», значение №{index}: укажите целые неотрицательные минуты или null.")
    return variants


def worksheet(variant):
    code = escape(variant["id"])
    context = escape(variant["context"])
    values = " · ".join("—" if x is None else str(x) for x in variant["values"])
    return f"""<section class="sheet"><header>Анализ данных · Контрольная работа · 20 минут</header>
<h1>Сколько обычно ждать?</h1><h2>Вариант {code} · {context}</h2>
<p>Имя и группа __________________________________________</p>
<p>Время ожидания указано в минутах. Если посетителя обслужили сразу, записали 0. Это наблюдение входит в расчёт. Прочерк «—» означает пропуск замера, его исключают.</p>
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
        count = len(ordered)
        middle = count // 2
        if count % 2:
            center_step = f"Центр на позиции {middle + 1}. Медиана равна {number(median)} мин."
        else:
            center_step = (f"Центр между позициями {middle} и {middle + 1}. "
                           f"Медиана ({ordered[middle - 1]} + {ordered[middle]}) / 2 = {number(median)} мин.")
        sum_step = " + ".join(str(value) for value in variant["values"] if value is not None)
        comments.extend(["", f"## {code} · {context}", "",
                         f"В расчёте {count} измерений. Сумма: {sum_step} = {total} мин.",
                         "", f"Среднее: {total} / {count}, после округления — {number(mean)} мин.",
                         "", "Упорядоченные минуты — " + ", ".join(map(str, ordered)) + ".",
                         "", center_step, "", explanation])
    return "\n".join(rows + comments) + "\n"


def main():
    case_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bank", type=Path, default=case_dir / "source" / "bank.json")
    parser.add_argument("--out", type=Path, default=case_dir / "output")
    args = parser.parse_args()
    try:
        variants = load_bank(args.bank)
    except json.JSONDecodeError as error:
        parser.exit(2, f"Ошибка в JSON: строка {error.lineno}, столбец {error.colno}.\n")
    except (OSError, ValueError) as error:
        parser.exit(2, f"Не удалось прочитать банк: {error}\n")
    outputs = {"student_sheets.html": student_html(variants), "answer_key.md": make_key(variants)}
    args.out.mkdir(parents=True, exist_ok=True)
    for filename, content in outputs.items():
        (args.out / filename).write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
