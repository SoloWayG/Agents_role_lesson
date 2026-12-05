"""Автономные SVG-диаграммы для семестрового отчёта."""

from html import escape
from math import ceil


INK = "#172d42"
BLUE = "#215987"
TEAL = "#006b64"
MUTED = "#465b68"
GRID = "#cbd5da"


def _number(value, places=0):
    return f"{value:.{places}f}".replace(".", ",")


def _text(x, y, value, size=15, color=INK, anchor="start", weight=400):
    return (
        f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
        f'text-anchor="{anchor}" font-weight="{weight}">{escape(str(value))}</text>'
    )


def _line(x1, y1, x2, y2, color=GRID, width=1):
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
        f'stroke="{color}" stroke-width="{width}" />'
    )


def _dot(x, y, color, radius=5):
    return f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{color}" />'


def _svg(width, height, title, parts):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="100%" role="img" aria-label="{escape(title, quote=True)}" '
        f'font-family="Arial, sans-serif"><title>{escape(title)}</title>'
        f'<rect width="{width}" height="{height}" fill="white"/>'
        + "".join(parts) + "</svg>"
    )


def subject_chart(rows):
    """Сопоставить средние баллы и доли двоек на отдельных шкалах."""
    rows = sorted(rows, key=lambda row: (-row["two_rate"], row["name"]))
    height = 82 + 36 * len(rows)
    parts = [_text(12, 24, "Дисциплина", weight=700),
             _text(300, 24, "Средний балл", weight=700),
             _text(570, 24, "Доля двоек", weight=700)]
    max_percent = max((row["two_rate"] * 100 for row in rows), default=0)
    limit = max(20, 20 * ceil(max_percent / 20))
    for index in range(4):
        x = 302 + 56 * index
        parts.extend([_text(x, 52, index + 2, 12, MUTED, "middle"),
                      _line(x, 61, x, height - 10)])
    for index in range(3):
        x = 575 + 74 * index
        parts.extend([_text(x, 52, f"{limit * index // 2} %", 12, MUTED, "middle"),
                      _line(x, 61, x, height - 10)])
    for index, row in enumerate(rows):
        y = 78 + 36 * index
        percent = row["two_rate"] * 100
        parts.extend([
            _text(12, y + 5, row["name"]),
            _line(302, y, 470, y),
            _dot(302 + 56 * (row["mean"] - 2), y, BLUE),
            _text(525, y + 5, _number(row["mean"], 2), color=BLUE, anchor="end"),
            _line(575, y, 575 + 148 * percent / limit, y, TEAL, 8),
            _text(796, y + 5, _number(percent, 1) + " %", color=TEAL, anchor="end"),
        ])
    return _svg(810, height, "Дисциплины по убыванию доли двоек", parts)


def ranking_chart(faculties):
    """Соединить позиции одного факультета в двух рейтингах."""
    parts = [_text(12, 24, "Все предметы", weight=700),
             _text(652, 24, "Три общих предмета", weight=700)]
    positions = {}
    for metric in ("all_mean", "common_mean"):
        ordered = sorted(faculties, key=lambda code: (-faculties[code][metric], code))
        positions[metric] = {code: index for index, code in enumerate(ordered)}
    colors = [BLUE, TEAL, "#944700", "#674087"]
    for index, code in enumerate(sorted(faculties)):
        faculty = faculties[code]
        left = positions["all_mean"][code]
        right = positions["common_mean"][code]
        y1, y2 = 63 + 46 * left, 63 + 46 * right
        color = colors[index % len(colors)]
        parts.extend([
            _text(12, y1 + 5, f'{left + 1}. {code} · {faculty["name"]}', size=14),
            _text(423, y1 + 5, _number(faculty["all_mean"], 2), anchor="end"),
            _line(442, y1, 633, y2, color, 3),
            _dot(442, y1, color), _dot(633, y2, color),
            _text(652, y2 + 5, f"{right + 1}. {code}", color=color, weight=700),
            _text(795, y2 + 5, _number(faculty["common_mean"], 2), anchor="end"),
        ])
    return _svg(815, 49 + 46 * len(faculties), "Места факультетов по среднему баллу", parts)


def funnel_chart(counts):
    """Показать численность после каждого последовательного условия отбора."""
    labels = ["Все студенты", "Средний балл от 4,5", "Пять пятёрок по разным предметам",
              "Все 40 отметок означают отсутствие"]
    if len(counts) != len(labels):
        raise ValueError("Нужны четыре численности по этапам сверки")
    parts = [_text(12, 23, "Шаг сверки", weight=700),
             _text(655, 23, "Студентов", weight=700, anchor="end")]
    for index, (label, count) in enumerate(zip(labels, counts)):
        y = 58 + 39 * index
        parts.extend([
            _text(12, y + 5, label),
            _line(315, y, 583, y, GRID),
            _line(315, y, 315 + 268 * count / max(counts[0], 1), y, TEAL, 12),
            _text(655, y + 5, count, anchor="end", weight=700),
        ])
    return _svg(675, 200, "Число студентов на каждом шаге сверки", parts)
