"""Проверка ведомостей и отчёт учебной части. Запускайте из любой папки."""
import argparse
import csv
import sys
from collections import defaultdict
from html import escape
from pathlib import Path

from semester_charts import funnel_chart, ranking_chart, subject_chart
from semester_data import inspect_data

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
BASES = {"all": "По всем предметам", "shared": "По общим предметам"}


def fmt(value, digits=2):
    return f"{value:.{digits}f}".replace(".", ",")


def subject_totals(data):
    totals = defaultdict(lambda: {"count": 0, "sum": 0, "twos": 0})
    for row in data["metrics"]:
        group = totals[row["subject"]]
        group["count"] += row["count"]
        group["sum"] += row["total"]
        group["twos"] += row["twos"]
    result = []
    for code, group in totals.items():
        result.append(dict(group, code=code, name=data["subjects"][code],
                           mean=group["sum"] / group["count"],
                           two_rate=group["twos"] / group["count"]))
    return sorted(result, key=lambda row: (-row["two_rate"], row["mean"], row["name"]))


def faculty_ranking(data, field):
    return sorted(data["faculties"], key=lambda code: -data["faculties"][code][field])


def subject_rows(groups):
    return [[g["name"], g["count"], g["twos"], fmt(100 * g["two_rate"], 1) + "%",
             fmt(g["mean"])] for g in groups]


SUBJECT_HEADERS = ["Дисциплина", "Оценок", "Двоек", "Доля двоек", "Средний балл"]


def inspection(data):
    c = data["counts"]
    print(f"Проверено файлов CSV — {c['files']}. Факультетов — {c['faculties']}, "
          f"дисциплин — {c['subjects']}, студентов — {c['students']}.")
    print(f"Оценок — {c['grades']}, отметок за занятия — {c['attendance']}, "
          f"проходов через турникет — {c['entries']}.")
    names = data["subjects"]
    print("Общие дисциплины — " + ", ".join(names[s] for s in data["common_subjects"]))
    for code, f in data["faculties"].items():
        print(f"{code} · {f['name']} — " + ", ".join(names[s] for s in f["profile_subjects"]))
    print("Все студенты → средний балл ≥ 4,5 → пять пятёрок → 0 посещений из 40")
    print(" → ".join(map(str, data["funnel"])))
    print("Дни входа в корпус у отобранных студентов — " + ", ".join(map(str, sorted(data["entry_days"]))))
    print("Период сверки — " + " — ".join(map(str, data["period"])))
    print("Вход в корпус фиксирует турникет. Посещение пары подтверждает журнал занятий.")
    print("Закрытая сверка для преподавателя — work/private_audit.md")


def candidate_note(data, top):
    minima = {}
    for row in data["metrics"]:
        key = row["faculty"]
        minima[key] = min(minima.get(key, row["mean"]), row["mean"])
    lowest = {r["faculty"] for r in data["metrics"]
              if r["subject"] == top["code"] and r["mean"] == minima[r["faculty"]]}
    note = (f"{top['name']}. Двоек — {top['twos']} из {top['count']} оценок "
            f"({fmt(top['two_rate'] * 100, 1)}%). Это самая высокая доля двоек.")
    if lowest == set(data["faculties"]):
        note += " На каждом факультете у этого предмета самый низкий средний балл."
    return note


def summary(data):
    groups = subject_totals(data)
    print(" | ".join(SUBJECT_HEADERS))
    for row in subject_rows(groups):
        print(" | ".join(map(str, row)))
    print(candidate_note(data, groups[0]))
    print("Факультет | Все предметы | Общие предметы")
    for code, f in data["faculties"].items():
        print(f"{code} | {fmt(f['all_mean'], 3)} | {fmt(f['common_mean'], 3)}")
    for rule, field in [("all", "all_mean"), ("shared", "common_mean")]:
        print(f"{BASES[rule]} лидирует {faculty_ranking(data, field)[0]}.")
    print("Для выбора аудитории · " + groups[0]["name"])
    for row in data["metrics"]:
        if row["subject"] == groups[0]["code"]:
            print(f"{row['faculty']} — {row['twos']} из {row['count']} "
                  f"({fmt(100 * row['two_rate'], 1)}%), средний балл {fmt(row['mean'])}.")


def table(caption, headers, rows):
    head = "".join(f'<th scope="col">{escape(h)}</th>' for h in headers)
    body = []
    for first, *rest in rows:
        cells = "".join(f"<td>{escape(str(val))}</td>" for val in rest)
        body.append(f'<tr><th scope="row">{escape(str(first))}</th>{cells}</tr>')
    return (f'<div class="scroll"><table><caption>{escape(caption)}</caption><thead><tr>{head}</tr>'
            f'</thead><tbody>{"".join(body)}</tbody></table></div>')


STYLE = """
*{box-sizing:border-box}html{color:#173b3e;background:#f2f2eb;font:16px/1.55 "Segoe UI",Arial,sans-serif}
body{max-width:1080px;margin:auto;padding:36px 24px 64px}
header,section{background:#fffefa;padding:clamp(20px,4vw,46px);border:1px solid #d7ded6;margin-bottom:18px}
header{border-top:8px solid #18695f}h1,h2{font-family:Georgia,serif;line-height:1.13;letter-spacing:-.025em}
h1{font-size:clamp(36px,5vw,60px);margin:.24em 0}h2{font-size:clamp(26px,3.5vw,38px);margin:0 0 .5em}
header small{font-weight:bold;color:#39655d}.decision{border-left:4px solid #ab5a32;background:#f6eee3;padding:12px 18px}
p{max-width:80ch}.chart,.scroll{overflow-x:auto}svg{display:block;width:100%;min-width:660px;height:auto}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:.93rem}
caption{text-align:left;font-weight:700;margin:22px 0 8px}td,th{text-align:right;padding:7px 10px;border-bottom:1px solid #d8ded8}
th:first-child{text-align:left}tbody th{font-weight:500}thead{background:#e9f0e9}tbody tr:nth-child(even){background:#f7f8f3}
@media print{html{background:white;font-size:10pt}body{padding:0}header,section{border:0;margin:0;padding:0 0 14pt}
section{break-before:page}svg{min-width:0}tr,.chart{break-inside:avoid}.scroll,.chart{overflow:visible}}
"""


def build_report(data, ranking, consultation):
    groups = subject_totals(data)
    faculties = data["faculties"]
    ranks = {field: faculty_ranking(data, field) for field in ("all_mean", "common_mean")}
    basis = BASES[ranking] if ranking else "Открытый выбор"
    if ranking:
        winner = ranks["all_mean" if ranking == "all" else "common_mean"][0]
        basis += f" · лидер {winner}"
    choice = consultation or "Предмет, аудиторию и формат выберет преподаватель."
    titles = data["subjects"]
    common = ", ".join(titles[code] for code in data["common_subjects"])
    head = (f"<header><small>Учебная часть · Итоги семестра</small><h1>Четыре факультета</h1>"
            f"<p>Какому предмету отдать единственную консультацию и по каким дисциплинам "
            f"сравнивать результаты факультетов?</p><b>{data['counts']['students']} студентов</b> · "
            f"{data['counts']['grades']} итоговых оценок · {len(groups)} дисциплин</header>")
    first = ("<section><h2>Где нужна консультация?</h2><p>" + escape(candidate_note(data, groups[0]))
             + '</p><div class="decision"><b>Одна консультация</b><br>' + escape(choice)
             + '</div><div class="chart">' + subject_chart(groups) + "</div>"
             + table("Итоги по предметам", SUBJECT_HEADERS, subject_rows(groups)))
    local = [[r["faculty"], titles[r["subject"]], r["count"], r["twos"],
              fmt(100 * r["two_rate"], 1) + "%", fmt(r["mean"])]
             for r in data["metrics"]]
    first += table("Кому адресовать занятие", ["Факультет"] + SUBJECT_HEADERS, local) + "</section>"
    second = (f"<section><h2>Почему меняется лидер?</h2><p>По полному учебному плану впереди "
              f"{ranks['all_mean'][0]}. Если взять только три общие дисциплины, первым становится "
              f"{ranks['common_mean'][0]}. В полный план входят ещё два профильных предмета у каждого "
              f"факультета. Каждый студент имеет одинаковый вес.</p><p>Общие дисциплины — "
              f"{escape(common)}.</p><div class=\"decision\"><b>Основа сравнения</b><br>{basis}</div>"
              f'<div class="chart">{ranking_chart(faculties)}</div>')
    second += table("Средние баллы факультетов", ["Факультет", "Студентов", "Все предметы", "Общие предметы"],
                    [[f"{k} · {v['name']}", v["students"], fmt(v["all_mean"], 3), fmt(v["common_mean"], 3)]
                     for k, v in faculties.items()]) + "</section>"
    days = ", ".join(map(str, sorted(data["entry_days"])))
    third = (f"<section><h2>Где разошлись журналы?</h2><p>Период сверки — "
             f"{' — '.join(map(str, data['period']))}. За это время в журналах "
             f"{data['counts']['attendance']} отметок за занятия и {data['counts']['entries']} событий входа.</p>"
             f'<div class="chart">{funnel_chart(data["funnel"])}</div>'
             f"<p>У студентов из последней группы число разных дней со входом в здание — {days}. "
             "Несколько проходов в один день считаются один раз. Турникет фиксирует вход в корпус, "
             "а журнал занятий — присутствие на конкретной паре. Учебной части стоит сверить "
             "расписание и перенос отметок с преподавателями.</p></section>")
    return (f'<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1"><title>Четыре факультета · Итоги семестра</title>'
            f"<style>{STYLE}</style></head><body><main>{head}{first}{second}{third}</main></body></html>")


def main():
    # Multitool читает перенаправленный вывод в UTF-8, в том числе в Windows.
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    for flag, help_text in [("inspect", "сверить журналы"), ("summary", "сравнить успеваемость"),
                            ("build-report", "собрать отчёт")]:
        modes.add_argument("--" + flag, action="store_true", help=help_text)
    parser.add_argument("--ranking", choices=BASES, help="все предметы (all) или общие (shared)")
    parser.add_argument("--out", type=Path, help="куда сохранить HTML")
    parser.add_argument("--consultation", help="согласованные предмет, аудитория и формат")
    args = parser.parse_args()
    if not args.build_report and any((args.ranking, args.out, args.consultation)):
        parser.error("Параметры решения и путь отчёта применяются вместе с --build-report.")
    try:
        data = inspect_data(ROOT / "data", WORK if args.inspect else None)
        if args.inspect:
            inspection(data)
        elif args.summary:
            summary(data)
        else:
            path = args.out or WORK / "semester_report.html"
            report = build_report(data, args.ranking, args.consultation)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(report, encoding="utf-8")
            print(f"Отчёт сохранён в {path}")
    except (ValueError, OSError, csv.Error) as exc:
        parser.exit(1, f"Проверка остановлена. {exc}\n")


if __name__ == "__main__":
    main()
