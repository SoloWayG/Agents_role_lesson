"""Проверка ведомостей и расчёт показателей практикума средствами Python 3.9+."""

import csv
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean


HEADERS = {
    "faculties": "faculty_id faculty_name",
    "subjects": "subject_id subject_name",
    "students": "student_id first_name last_name age faculty_id",
    "grades": "student_id subject_id grade",
    "attendance": "student_id subject_id class_date present",
    "entries": "student_id entry_at building",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = HEADERS[path.stem].split()
        require(set(reader.fieldnames or []) == set(fields)
                and len(reader.fieldnames) == len(fields),
                f"{path.name}: неверный заголовок")
        for row in reader:
            require(None not in row and all(v and v.strip() for v in row.values()),
                    f"{path.name}, строка {reader.line_num}: пропущено или лишнее поле")
            yield row


def catalog(root, table):
    key, label = HEADERS[table].split()
    result = {}
    for row in rows(root / (table + ".csv")):
        require(row[key] not in result, f"{table}.csv: повтор ключа справочника")
        result[row[key]] = row[label]
    return result


def parse_day(value, timestamp=False):
    try:
        if timestamp:
            require("T" in value or " " in value, "entries.csv: отсутствует время входа")
            return datetime.fromisoformat(value).date()
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError("Некорректная дата или время в журнале") from None


def inspect_data(data_dir, private_dir=None):
    """Возвращает обезличенную сводку. По запросу записывает закрытую сверку отдельно."""
    root = Path(data_dir)
    faculty_ids = ["F01", "F02", "F03", "F04"]
    expected = {"entries.csv", "subjects.csv", "faculties.csv"}
    expected.update(f"{f}/{table}.csv" for f in faculty_ids
                    for table in ("students", "grades", "attendance"))
    require({p.relative_to(root).as_posix() for p in root.rglob("*.csv")} == expected,
            "Ожидаются три общих справочных файла и по три ведомости четырёх факультетов")
    names = catalog(root, "faculties")
    subjects = catalog(root, "subjects")
    require(set(names) == set(faculty_ids), "Неполный справочник факультетов")
    people = {}
    grades = defaultdict(dict)
    lessons = defaultdict(dict)
    cohorts = defaultdict(list)
    curricula = {}
    for faculty in faculty_ids:
        folder = root / faculty
        for row in rows(folder / "students.csv"):
            sid = row["student_id"]
            require(sid not in people and row["faculty_id"] == faculty,
                    f"{faculty}/students.csv: повтор ключа или неверный факультет")
            require(row["age"] in {str(x) for x in range(18, 29)},
                    f"{faculty}/students.csv: возраст вне диапазона 18–28")
            people[sid] = row
            cohorts[faculty].append(sid)
        require(cohorts[faculty], f"{faculty}: пустой список студентов")
        for table in ("grades", "attendance"):
            for row in rows(folder / (table + ".csv")):
                sid, subject = row["student_id"], row["subject_id"]
                require(people.get(sid, {}).get("faculty_id") == faculty and subject in subjects,
                        f"{faculty}/{table}.csv: неверная ссылка на студента или предмет")
                if table == "grades":
                    require(subject not in grades[sid] and row["grade"] in ("2", "3", "4", "5"),
                            f"{faculty}: повтор оценки или балл вне диапазона 2–5")
                    grades[sid][subject] = int(row["grade"])
                else:
                    day = parse_day(row["class_date"])
                    log = lessons[sid, subject]
                    require(day not in log and row["present"] in ("0", "1"),
                            f"{faculty}: повтор занятия или неверная отметка присутствия")
                    log[day] = int(row["present"])
        curriculum = set(grades[cohorts[faculty][0]])
        require(len(curriculum) == 5, f"{faculty}: ожидаются пять дисциплин")
        curricula[faculty] = curriculum
        for sid in cohorts[faculty]:
            require(set(grades[sid]) == curriculum, f"{faculty}: неполный набор оценок")
            require(all(len(lessons[sid, s]) == 8 for s in curriculum),
                    f"{faculty}: ожидаются восемь занятий по каждой дисциплине")
    require(all(s in grades[sid] for sid, s in lessons),
            "Обнаружены занятия по предмету вне программы студента")
    common = set.intersection(*curricula.values())
    require(len(common) == 3 and set.union(*curricula.values()) == set(subjects),
            "Расхождение между справочником и программами факультетов")
    first = min(min(log) for log in lessons.values())
    start = first - timedelta(days=first.weekday())
    end = start + timedelta(days=55)
    for log in lessons.values():
        require({(d-start).days // 7 for d in log} == set(range(8)),
                "Расписание не охватывает восемь учебных недель")

    entry_days = defaultdict(set)
    events = set()
    for row in rows(root / "entries.csv"):
        sid = row["student_id"]
        require(sid in people, "entries.csv: неизвестный студент")
        event = (sid, row["entry_at"], row["building"])
        require(event not in events, "entries.csv: точный повтор события")
        events.add(event)
        day = parse_day(row["entry_at"], timestamp=True)
        if start <= day <= end:
            entry_days[sid].add(day)

    faculties, metrics = {}, []
    for faculty, ids in cohorts.items():
        faculties[faculty] = {
            "name": names[faculty], "students": len(ids),
            "all_mean": mean(mean(grades[sid].values()) for sid in ids),
            "common_mean": mean(mean(grades[sid][s] for s in common) for sid in ids),
            "profile_subjects": sorted(curricula[faculty] - common),
            "ages": dict(sorted(Counter(int(people[sid]["age"]) for sid in ids).items())),
        }
        for subject in sorted(curricula[faculty]):
            marks = [grades[sid][subject] for sid in ids]
            present = sum(sum(lessons[sid, subject].values()) for sid in ids)
            n_lessons = sum(len(lessons[sid, subject]) for sid in ids)
            metrics.append(dict(faculty=faculty, subject=subject, count=len(marks),
                                total=sum(marks), mean=mean(marks), twos=marks.count(2),
                                two_rate=marks.count(2)/len(marks), attendance_count=n_lessons,
                                present=present, attendance_rate=present/n_lessons))
    high = [sid for sid in people if mean(grades[sid].values()) >= 4.5]
    excellent = [sid for sid in high if all(v == 5 for v in grades[sid].values())]
    selected = [sid for sid in excellent if
                sum(sum(lessons[sid, s].values()) for s in grades[sid]) == 0]
    if private_dir is not None:
        directory = Path(private_dir)
        directory.mkdir(parents=True, exist_ok=True)
        lines = ["# Закрытая сверка для преподавателя", "",
                 f"Период входов с {start} по {end} включительно.",
                 "Один день может содержать несколько входов. Вход относится к корпусу.",
                 "Сверьте даты занятий, перенос отметок и тип события в журнале.", "",
                 "| Студент | ID | Оценки | Присутствие | Разных дней входа | Даты входа |",
                 "|---|---|---|---|---:|---|"]
        for sid in selected:
            person = people[sid]
            marks = ", ".join(f"{s} {v}" for s, v in grades[sid].items())
            days = sorted(entry_days[sid])
            lines.append(f"| {person['last_name']} {person['first_name']} | {sid} | {marks} "
                         f"| 0 из 40 | {len(days)} | {', '.join(map(str, days)) or 'нет'} |")
        lines.extend(["", "## Выборочная сверка исходных строк", ""])
        for sid in selected:
            faculty = people[sid]["faculty_id"]
            subject = sorted(grades[sid])[0]
            day, present = min(lessons[sid, subject].items())
            lines.append(f"- {faculty}/grades.csv — {sid}, {subject}, {grades[sid][subject]}. "
                         f"{faculty}/attendance.csv — {sid}, {subject}, {day}, {present}.")
            if entry_days[sid]:
                first_day = min(entry_days[sid])
                event = min(e for e in events if e[0] == sid and
                            parse_day(e[1], timestamp=True) == first_day)
                lines.append(f"- entries.csv — {', '.join(event)}.")
        (directory / "private_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    counts = dict(files=len(expected), faculties=len(faculties), subjects=len(subjects),
                  students=len(people), grades=sum(map(len, grades.values())),
                  attendance=sum(map(len, lessons.values())), entries=len(events))
    return dict(counts=counts, period=[start.isoformat(), end.isoformat()],
                common_subjects=sorted(common), subjects=subjects, faculties=faculties,
                metrics=metrics, entry_days=sorted(len(entry_days[sid]) for sid in selected),
                funnel=[len(people), len(high), len(excellent), len(selected)])
