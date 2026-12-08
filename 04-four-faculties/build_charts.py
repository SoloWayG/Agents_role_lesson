"""Анализ посещаемости 4 факультетов и генерация гистограмм в PDF (и HTML).
Python 3.9+, стандартная библиотека. Для PDF использует установленный Chrome или Edge.
"""

import argparse
import csv
import os
import shutil
import subprocess
import sys
from html import escape
from pathlib import Path

CASE_DIR = Path(__file__).resolve().parent
DATA_DIR = CASE_DIR / "data"
WORK_DIR = CASE_DIR / "work"


def find_browser():
    candidates = [
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("msedge"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]
    if os.name == "nt":
        for env_var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env_var)
            if not base:
                continue
            candidates.extend([
                str(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe"),
                str(Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
            ])
    for path in candidates:
        if path and Path(path).is_file():
            return path
    return None


def load_stats():
    faculties = []
    with (DATA_DIR / "faculties.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            faculties.append(row)

    stats = []
    columns = []
    for fac in faculties:
        fid = fac["faculty_id"]
        fname = fac["faculty_name"]
        csv_path = DATA_DIR / f"{fid}_semester.csv"
        rows = 0
        turnstile_yes = 0
        lec_yes = 0
        prac_yes = 0
        twos = 0
        with csv_path.open(encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if not columns:
                columns = list(reader.fieldnames or [])
            for r in reader:
                rows += 1
                turnstile_yes += int(r["turnstile_pass"])
                lec_yes += int(r["lecture_attended"])
                prac_yes += int(r["practice_attended"])
                if int(r["grade_final"]) == 2:
                    twos += 1
        short_map = {
            "F01": "ИТ-факультет",
            "F02": "Инженерный",
            "F03": "Экономический",
            "F04": "Естественных наук",
        }
        stats.append({
            "id": fid,
            "name": fname,
            "short": short_map.get(fid, fname[:20]),
            "students": int(fac["students_count"]),
            "rows": rows,
            "turnstile_pct": 100.0 * turnstile_yes / rows,
            "lecture_pct": 100.0 * lec_yes / rows,
            "practice_pct": 100.0 * prac_yes / rows,
            "class_pct": 100.0 * (lec_yes + prac_yes) / (2 * rows),
            "twos_pct": 100.0 * twos / rows,
        })
    return columns, stats


def html_to_pdf(html_path: Path, pdf_path: Path):
    browser = find_browser()
    if not browser:
        return False, "Chrome/Edge не найден в системе"
    cmd = [
        browser,
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path.resolve()}",
        html_path.resolve().as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
    if res.returncode != 0 or not pdf_path.exists() or pdf_path.stat().st_size == 0:
        return False, (res.stderr or res.stdout or "Ошибка генерации PDF").strip()
    return True, browser


def wrap_page(title, subtitle, kicker, svg_markup, summary_html):
    css = """
@page { size: A4; margin: 14mm 15mm; }
* { box-sizing: border-box; }
body {
  margin: 0;
  color: #1c2536;
  font: 10.5pt/1.45 "Inter", "Segoe UI", Arial, sans-serif;
  background: #ffffff;
}
.sheet { max-width: 176mm; margin: 0 auto; }
.kicker {
  color: #f94b00;
  font-size: 8.8pt;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  margin-bottom: 2mm;
}
h1 {
  color: #1e50a0;
  font-size: 18pt;
  line-height: 1.18;
  margin: 0 0 2mm;
}
.sub {
  color: #42546d;
  font-size: 10.2pt;
  margin: 0 0 6mm;
}
.chart-box {
  border: 1pt solid #c8d5e6;
  border-radius: 3mm;
  padding: 4mm;
  background: #fafcff;
  margin-bottom: 6mm;
}
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 9.5pt;
  margin-top: 3mm;
}
th {
  background: #1e50a0;
  color: #ffffff;
  text-align: left;
  padding: 2.2mm 3mm;
}
td {
  padding: 2mm 3mm;
  border-bottom: 0.6pt solid #ccd7e6;
}
tbody tr:nth-child(odd) td { background: #f2f6fc; }
.note {
  margin-top: 5mm;
  padding: 3mm 4mm;
  background: #fff5ea;
  border-left: 3pt solid #f94b00;
  border-radius: 1.5mm;
  font-size: 9.8pt;
}
"""
    return (
        '<!doctype html><html lang="ru"><head><meta charset="utf-8">'
        f"<title>{escape(title)}</title><style>{css}</style></head>"
        f'<body><main class="sheet">'
        f'<div class="kicker">{escape(kicker)}</div>'
        f"<h1>{escape(title)}</h1>"
        f'<p class="sub">{escape(subtitle)}</p>'
        f'<div class="chart-box">{svg_markup}</div>'
        f"{summary_html}"
        f"</main></body></html>\n"
    )


def build_university_svg(stats):
    w, h = 680, 320
    left, right, top, bottom = 58, 650, 36, 250
    plot_h = bottom - top
    parts = [
        f'<rect width="{w}" height="{h}" fill="#fafcff"/>',
    ]
    for pct in (0, 25, 50, 75, 100):
        y = bottom - plot_h * pct / 100.0
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="#d6e0ee" stroke-width="1"/>')
        parts.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#52647d">{pct}%</text>')

    slot = (right - left) / len(stats)
    bar_w = 78
    for idx, st in enumerate(stats):
        cx = left + slot * (idx + 0.5)
        bx = cx - bar_w / 2
        bh = plot_h * st["turnstile_pct"] / 100.0
        by = bottom - bh
        parts.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w}" height="{bh:.1f}" rx="5" fill="#1e50a0"/>')
        parts.append(
            f'<text x="{cx:.1f}" y="{by - 8:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="#1e50a0">'
            f'{st["turnstile_pct"]:.0f}%</text>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="{bottom + 20}" text-anchor="middle" font-size="12" font-weight="700" fill="#1c2536">'
            f'{escape(st["id"])}</text>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="{bottom + 36}" text-anchor="middle" font-size="10.2" fill="#4f617a">'
            f'{escape(st["short"][:22])}</text>'
        )

    parts.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#6c7f99" stroke-width="1.4"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" '
        f'font-family="Inter, Arial, sans-serif">{"".join(parts)}</svg>'
    )


def build_paired_svg(stats):
    w, h = 680, 355
    left, right, top, bottom = 58, 650, 56, 280
    plot_h = bottom - top
    parts = [
        f'<rect width="{w}" height="{h}" fill="#fafcff"/>',
        # Легенда
        '<rect x="58" y="14" width="14" height="14" rx="3" fill="#1e50a0"/>',
        '<text x="78" y="25" font-size="11.5" font-weight="600" fill="#1c2536">Посещение университета (турникет)</text>',
        '<rect x="330" y="14" width="14" height="14" rx="3" fill="#f94b00"/>',
        '<text x="350" y="25" font-size="11.5" font-weight="600" fill="#1c2536">Реальное посещение пар (лекции + практики)</text>',
    ]
    for pct in (0, 25, 50, 75, 100):
        y = bottom - plot_h * pct / 100.0
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="#d6e0ee" stroke-width="1"/>')
        parts.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#52647d">{pct}%</text>')

    slot = (right - left) / len(stats)
    bar_w = 48
    gap = 10
    for idx, st in enumerate(stats):
        cx = left + slot * (idx + 0.5)
        x1 = cx - bar_w - gap / 2
        x2 = cx + gap / 2

        h1 = plot_h * st["turnstile_pct"] / 100.0
        y1 = bottom - h1
        parts.append(f'<rect x="{x1:.1f}" y="{y1:.1f}" width="{bar_w}" height="{h1:.1f}" rx="4" fill="#1e50a0"/>')
        parts.append(
            f'<text x="{x1 + bar_w / 2:.1f}" y="{y1 - 7:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#1e50a0">'
            f'{st["turnstile_pct"]:.0f}%</text>'
        )

        h2 = plot_h * st["class_pct"] / 100.0
        y2 = bottom - h2
        parts.append(f'<rect x="{x2:.1f}" y="{y2:.1f}" width="{bar_w}" height="{h2:.1f}" rx="4" fill="#f94b00"/>')
        parts.append(
            f'<text x="{x2 + bar_w / 2:.1f}" y="{y2 - 7:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#d43f00">'
            f'{st["class_pct"]:.1f}%</text>'
        )

        diff = st["turnstile_pct"] - st["class_pct"]
        parts.append(
            f'<text x="{cx:.1f}" y="{bottom + 20}" text-anchor="middle" font-size="12" font-weight="700" fill="#1c2536">'
            f'{escape(st["id"])} (−{diff:.1f} п.п.)</text>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="{bottom + 36}" text-anchor="middle" font-size="10.2" fill="#4f617a">'
            f'{escape(st["short"][:24])}</text>'
        )

    parts.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#6c7f99" stroke-width="1.4"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" '
        f'font-family="Inter, Arial, sans-serif">{"".join(parts)}</svg>'
    )


def render_university(stats):
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    rows_html = "".join(
        f"<tr><td><strong>{escape(s['id'])}</strong> · {escape(s['name'])}</td>"
        f"<td>{s['students']}</td><td><strong>{s['turnstile_pct']:.1f}%</strong></td></tr>"
        for s in stats
    )
    summary = (
        "<table><thead><tr><th>Факультет</th><th>Студентов</th><th>Посещаемость (по турникету)</th></tr></thead>"
        f"<tbody>{rows_html}</tbody></table>"
        '<div class="note"><strong>Первое впечатление:</strong> по данным проходной (столбец <code>turnstile_pass</code>) '
        "посещаемость университета составляет ровно 100% на всех четырёх факультетах — будто бы жалобы преподавателей не подтверждаются.</div>"
    )
    html = wrap_page(
        "Посещаемость университета по факультетам",
        "Источник: ведомости F01–F04 (столбец turnstile_pass — фиксация входа через турникет).",
        "Кейс 4 · Первичная сводка декана",
        build_university_svg(stats),
        summary,
    )
    html_path = WORK_DIR / "chart_university_attendance.html"
    pdf_path = WORK_DIR / "chart_university_attendance.pdf"
    html_path.write_text(html, encoding="utf-8")
    ok, info = html_to_pdf(html_path, pdf_path)
    if ok:
        print(f"OK PDF: {pdf_path}")
    else:
        print(f"WARN PDF не создан ({info}), HTML: {html_path}", file=sys.stderr)


def render_paired(stats):
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    rows_html = "".join(
        f"<tr><td><strong>{escape(s['id'])}</strong> · {escape(s['name'])}</td>"
        f"<td>{s['turnstile_pct']:.0f}%</td>"
        f"<td>{s['lecture_pct']:.1f}%</td>"
        f"<td>{s['practice_pct']:.1f}%</td>"
        f"<td><strong>{s['class_pct']:.1f}%</strong></td>"
        f"<td><strong>{s['twos_pct']:.1f}%</strong></td></tr>"
        for s in stats
    )
    summary = (
        "<table><thead><tr><th>Факультет</th><th>Вход в вуз</th><th>Лекции</th><th>Практики</th><th>Пары (итого)</th><th>Доля двоек</th></tr></thead>"
        f"<tbody>{rows_html}</tbody></table>"
        '<div class="note"><strong>Вывод для декана:</strong> студенты действительно проходят через турникет в здание университета (100%), '
        "но до реальных лекций и практик доходит лишь от 48,6% (F03) до 76,3% (F01). Чем ниже реальное посещение пар, тем выше доля двоек — жалобы преподавателей полностью подтвердились.</div>"
    )
    html = wrap_page(
        "Сравнение: вход в университет vs реальное посещение пар",
        "Парная гистограмма по факультетам: проход через турникет (turnstile_pass) против отметок на лекциях и практиках (lecture_attended, practice_attended).",
        "Кейс 4 · Итоговое расследование декана",
        build_paired_svg(stats),
        summary,
    )
    html_path = WORK_DIR / "chart_paired_attendance.html"
    pdf_path = WORK_DIR / "chart_paired_attendance.pdf"
    html_path.write_text(html, encoding="utf-8")
    ok, info = html_to_pdf(html_path, pdf_path)
    if ok:
        print(f"OK PDF: {pdf_path}")
    else:
        print(f"WARN PDF не создан ({info}), HTML: {html_path}", file=sys.stderr)


def print_inspect(columns, stats):
    print("Столбцы в CSV-ведомостях (15 шт.):", ", ".join(columns))
    print("\nСтолбцы, связанные с посещаемостью и успеваемостью:")
    print("  1. turnstile_pass    — вход в здание университета через турникет (1 = прошёл)")
    print("  2. lecture_attended  — фактическое присутствие на лекции (1 = был, 0 = прогул)")
    print("  3. practice_attended — фактическое присутствие на практике (1 = был, 0 = прогул)")
    print("  4. grade_final       — итоговая оценка (2..5)")
    print("\nСводка по факультетам:")
    for s in stats:
        print(
            f"  {s['id']} ({s['name']}): турникет={s['turnstile_pct']:.1f}%, "
            f"лекции={s['lecture_pct']:.1f}%, практики={s['practice_pct']:.1f}%, "
            f"пары итого={s['class_pct']:.1f}%, двойки={s['twos_pct']:.1f}%"
        )


def load_campus_stats(stats):
    logs_dir = DATA_DIR / "campus_logs"
    files = {
        "wifi": logs_dir / "wifi_mks_bank_gamezone.csv",
        "canteen": logs_dir / "canteen_visits.csv",
        "library": logs_dir / "library_visits.csv",
        "coworking": logs_dir / "coworking_visits.csv",
    }
    counts = {k: {s["id"]: 0 for s in stats} for k in files}
    for key, path in files.items():
        if not path.exists():
            continue
        with path.open(encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                fid = r.get("faculty_id")
                if fid in counts[key]:
                    counts[key][fid] += 1

    enriched = []
    for s in stats:
        fid = s["id"]
        total_slots = s["rows"] * 2
        missed_pct = 100.0 - s["class_pct"]
        enriched.append({
            **s,
            "missed_pct": missed_pct,
            "wifi_pct": 100.0 * counts["wifi"][fid] / total_slots,
            "canteen_pct": 100.0 * counts["canteen"][fid] / total_slots,
            "library_pct": 100.0 * counts["library"][fid] / total_slots,
            "coworking_pct": 100.0 * counts["coworking"][fid] / total_slots,
        })
    return files, enriched


def build_campus_svg(enriched):
    w, h = 680, 355
    left, right, top, bottom = 58, 650, 56, 280
    plot_h = bottom - top
    max_val = 60.0
    parts = [
        f'<rect width="{w}" height="{h}" fill="#fafcff"/>',
        '<rect x="58" y="14" width="14" height="14" rx="3" fill="#64748b"/>',
        '<text x="78" y="25" font-size="11.5" font-weight="600" fill="#1c2536">Пропуск пар (% всех занятий)</text>',
        '<rect x="300" y="14" width="14" height="14" rx="3" fill="#f94b00"/>',
        '<text x="320" y="25" font-size="11.5" font-weight="600" fill="#1c2536">В Wi-Fi игровой зоны МКС-Банка во время пар</text>',
    ]
    for pct in (0, 15, 30, 45, 60):
        y = bottom - plot_h * pct / max_val
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="#d6e0ee" stroke-width="1"/>')
        parts.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#52647d">{pct}%</text>')

    slot = (right - left) / len(enriched)
    bar_w = 48
    gap = 10
    for idx, st in enumerate(enriched):
        cx = left + slot * (idx + 0.5)
        x1 = cx - bar_w - gap / 2
        x2 = cx + gap / 2

        h1 = plot_h * min(st["missed_pct"], max_val) / max_val
        y1 = bottom - h1
        parts.append(f'<rect x="{x1:.1f}" y="{y1:.1f}" width="{bar_w}" height="{h1:.1f}" rx="4" fill="#64748b"/>')
        parts.append(
            f'<text x="{x1 + bar_w / 2:.1f}" y="{y1 - 7:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#475569">'
            f'{st["missed_pct"]:.1f}%</text>'
        )

        h2 = plot_h * min(st["wifi_pct"], max_val) / max_val
        y2 = bottom - h2
        parts.append(f'<rect x="{x2:.1f}" y="{y2:.1f}" width="{bar_w}" height="{h2:.1f}" rx="4" fill="#f94b00"/>')
        parts.append(
            f'<text x="{x2 + bar_w / 2:.1f}" y="{y2 - 7:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#d43f00">'
            f'{st["wifi_pct"]:.1f}%</text>'
        )

        parts.append(
            f'<text x="{cx:.1f}" y="{bottom + 20}" text-anchor="middle" font-size="12" font-weight="700" fill="#1c2536">'
            f'{escape(st["id"])}</text>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="{bottom + 36}" text-anchor="middle" font-size="10.2" fill="#4f617a">'
            f'{escape(st["short"][:24])}</text>'
        )

    parts.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#6c7f99" stroke-width="1.4"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" '
        f'font-family="Inter, Arial, sans-serif">{"".join(parts)}</svg>'
    )


def render_campus(stats):
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    _, enriched = load_campus_stats(stats)
    rows_html = "".join(
        f"<tr><td><strong>{escape(s['id'])}</strong> · {escape(s['name'])}</td>"
        f"<td><strong>{s['missed_pct']:.1f}%</strong></td>"
        f"<td><strong>{s['wifi_pct']:.1f}%</strong></td>"
        f"<td>{s['canteen_pct']:.1f}%</td>"
        f"<td>{s['library_pct']:.1f}%</td>"
        f"<td>{s['coworking_pct']:.1f}%</td></tr>"
        for s in enriched
    )
    summary = (
        "<table><thead><tr><th>Факультет</th><th>Пропуск пар</th><th>Wi-Fi игровой зоны МКС-Банка</th><th>Столовая</th><th>Библиотека</th><th>Коворкинг</th></tr></thead>"
        f"<tbody>{rows_html}</tbody></table>"
        '<div class="note"><strong>Разгадка расследования:</strong> библиотека, столовая и коворкинг объясняют лишь 2–5% прогулов. '
        "Подавляющая часть студентов (~90% всех пропусков на каждом факультете) во время пар подключена к сети "
        "<code>MKS-Bank-GameZone-5G</code> в новой игровой зоне, которую установил семестр назад МКС-Банк!</div>"
    )
    html = wrap_page(
        "Куда пропадают студенты во время пар?",
        "Сопоставление пропусков занятий с логами кампуса: Wi-Fi игровой зоны МКС-Банка, столовая, библиотека и коворкинг.",
        "Кейс 4 · Финал расследования декана",
        build_campus_svg(enriched),
        summary,
    )
    html_path = WORK_DIR / "chart_campus_investigation.html"
    pdf_path = WORK_DIR / "chart_campus_investigation.pdf"
    html_path.write_text(html, encoding="utf-8")
    ok, info = html_to_pdf(html_path, pdf_path)
    if ok:
        print(f"OK PDF: {pdf_path}")
    else:
        print(f"WARN PDF не создан ({info}), HTML: {html_path}", file=sys.stderr)


def print_discover(stats):
    files, enriched = load_campus_stats(stats)
    print("Найдены дополнительные таблицы по кампусу в 04-four-faculties/data/campus_logs/:")
    print("  - library_visits.csv          — посещения библиотеки во время пар")
    print("  - canteen_visits.csv          — посещения столовой во время пар")
    print("  - coworking_visits.csv        — посещения коворкинга во время пар")
    print("  - wifi_mks_bank_gamezone.csv  — подключения к Wi-Fi новой игровой зоны МКС-Банка (MKS-Bank-GameZone-5G)")
    print("\nСопоставление с пропусками пар по факультетам:")
    for s in enriched:
        print(
            f"  {s['id']} ({s['name']}): пропуск пар={s['missed_pct']:.1f}% | "
            f"Wi-Fi игровой зоны МКС-Банка={s['wifi_pct']:.1f}% | "
            f"столовая={s['canteen_pct']:.1f}%, библиотека={s['library_pct']:.1f}%, коворкинг={s['coworking_pct']:.1f}%"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inspect", action="store_true", help="Показать все столбцы посещаемости и цифры")
    parser.add_argument("--discover", action="store_true", help="Найти дополнительные таблицы кампуса и сверить с прогулами")
    parser.add_argument("--mode", choices=["university", "paired", "campus"], help="Тип гистограммы (university, paired или campus)")
    args = parser.parse_args()

    columns, stats = load_stats()
    if args.inspect:
        print_inspect(columns, stats)
    if args.discover:
        print_discover(stats)
    if args.mode == "university":
        render_university(stats)
    elif args.mode == "paired":
        render_paired(stats)
    elif args.mode == "campus":
        render_campus(stats)
    if not args.inspect and not args.discover and not args.mode:
        parser.print_help()


if __name__ == "__main__":
    main()
