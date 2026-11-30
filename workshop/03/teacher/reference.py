#!/usr/bin/env python3
"""Reference analysis for the four-faculties exercise (teacher only)."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def distinguish_bars(ax):
    """Use monochrome fills and hatches that remain legible in print."""
    patterns = ("", "///", "\\\\\\", "xx", "..", "++")
    for i, container in enumerate(ax.containers):
        for bar in container:
            bar.set_facecolor(str(0.35 + 0.1 * (i % 5)))
            bar.set_edgecolor("black")
            bar.set_hatch(patterns[i % len(patterns)])
    if ax.get_legend() is not None:
        ax.legend()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="directory containing the 15 CSV files")
    parser.add_argument("--out", type=Path, required=True, help="teacher-only output directory")
    args = parser.parse_args()
    data, out = args.data, args.out
    out.mkdir(parents=True, exist_ok=True)
    private = out / "private"
    private.mkdir(exist_ok=True)
    faculties = pd.read_csv(data / "faculties.csv")
    subjects = pd.read_csv(data / "subjects.csv")
    entries = pd.read_csv(data / "entries.csv", parse_dates=["entry_at"])
    frames = {}
    for name in ("students", "grades", "attendance"):
        frames[name] = pd.concat(
            [pd.read_csv(data / faculty / f"{name}.csv") for faculty in faculties.faculty_id],
            ignore_index=True,
        )
    students, grades, attendance = (frames[x] for x in ("students", "grades", "attendance"))
    attendance["class_date"] = pd.to_datetime(attendance.class_date)

    # Report quality separately; fail rather than silently multiplying or dropping rows.
    issues = []
    for label, frame, keys in (
        ("faculties", faculties, ["faculty_id"]), ("subjects", subjects, ["subject_id"]),
        ("students", students, ["student_id"]), ("grades", grades, ["student_id", "subject_id"]),
        ("attendance", attendance, ["student_id", "subject_id", "class_date"]),
    ):
        issues.append((label, len(frame), int(frame.duplicated(keys).sum()), int(frame.isna().sum().sum())))
    issues.append(("entries", len(entries), int(entries.duplicated().sum()), int(entries.isna().sum().sum())))
    quality = pd.DataFrame(issues, columns=["table", "rows", "duplicate_keys", "missing_cells"])
    quality.to_csv(out / "quality.csv", index=False)
    if quality[["duplicate_keys", "missing_cells"]].to_numpy().any():
        raise ValueError("Duplicate keys or missing cells; inspect quality.csv")
    for frame in (grades, attendance, entries):
        if not frame.student_id.isin(students.student_id).all():
            raise ValueError("Unknown student ID")
    for frame in (grades, attendance):
        if not frame.subject_id.isin(subjects.subject_id).all():
            raise ValueError("Unknown subject ID")
    if not students.faculty_id.isin(faculties.faculty_id).all():
        raise ValueError("Unknown faculty ID")
    if not grades.grade.isin([2, 3, 4, 5]).all() or not attendance.present.isin([0, 1]).all():
        raise ValueError("Invalid grade or attendance value")
    joined = grades.merge(students[["student_id", "faculty_id"]], on="student_id", validate="many_to_one")

    # 1: counts by age and faculty.
    age = students.groupby(["age", "faculty_id"]).size().unstack(fill_value=0)
    age.to_csv(out / "01_age_faculty.csv")
    ax = age.plot.bar(figsize=(11, 5), xlabel="Возраст", ylabel="Число студентов", title="Студенты по возрасту и факультету")
    distinguish_bars(ax)
    ax.figure.tight_layout(); ax.figure.savefig(out / "01_age.png", dpi=150); plt.close(ax.figure)

    # 2: group by actual observations; missing faculty-subject combinations stay empty.
    subject_summary = joined.groupby(["faculty_id", "subject_id"]).grade.agg(
        count="size", mean="mean", twos=lambda s: s.eq(2).sum()
    ).reset_index()
    subject_summary["twos_percent"] = subject_summary.twos / subject_summary["count"] * 100
    subject_summary = subject_summary.merge(subjects, on="subject_id", validate="many_to_one")
    subject_summary.to_csv(out / "02_subject_summary.csv", index=False)
    mean_matrix = subject_summary.pivot(index="faculty_id", columns="subject_id", values="mean")
    share_matrix = subject_summary.pivot(index="faculty_id", columns="subject_id", values="twos_percent")
    mean_matrix.to_csv(out / "02_mean_matrix.csv"); share_matrix.to_csv(out / "02_twos_percent_matrix.csv")
    fig, axes = plt.subplots(1, 2, figsize=(13, 4), constrained_layout=True)
    for ax, matrix, title in zip(axes, (mean_matrix, share_matrix), ("Средняя оценка", "Доля двоек, %")):
        im = ax.imshow(matrix.to_numpy(), aspect="auto", cmap="Greys")
        ax.set_xticks(range(len(matrix.columns)), matrix.columns, rotation=45, ha="right")
        ax.set_yticks(range(len(matrix.index)), matrix.index); ax.set_title(title)
        fig.colorbar(im, ax=ax)
    fig.savefig(out / "02_subjects.png", dpi=150); plt.close(fig)

    # 3: first average per student, then weight each student equally within a faculty.
    common = joined.groupby("subject_id").faculty_id.nunique()
    common_ids = common[common == len(faculties)].index
    all_per_student = joined.groupby(["faculty_id", "student_id"]).grade.mean()
    common_per_student = joined[joined.subject_id.isin(common_ids)].groupby(["faculty_id", "student_id"]).grade.mean()
    comparison = pd.concat([
        all_per_student.groupby("faculty_id").agg(["size", "mean"]).rename(
            columns={"size": "all_students", "mean": "all_subjects"}),
        common_per_student.groupby("faculty_id").agg(["size", "mean"]).rename(
            columns={"size": "common_students", "mean": "common_subjects"}),
    ], axis=1)
    comparison.to_csv(out / "03_faculty_comparison.csv")
    ax = comparison[["all_subjects", "common_subjects"]].plot.bar(figsize=(8, 5), ylabel="Средняя оценка", title="Средние с равным весом студента")
    distinguish_bars(ax)
    ax.figure.tight_layout(); ax.figure.savefig(out / "03_comparison.png", dpi=150); plt.close(ax.figure)

    # 4: do not merge raw entry and attendance logs; count distinct calendar days.
    avg = grades.groupby("student_id").grade.mean()
    fives = grades.groupby("student_id").grade.agg(lambda s: s.eq(5).sum())
    attend = attendance.groupby("student_id").present.agg(["size", "sum"])
    a = set(avg[avg >= 4.5].index)
    b = a & set(fives[fives == 5].index)
    c = b & set(attend[(attend["size"] == 40) & (attend["sum"] == 0)].index)
    filters = pd.DataFrame({"stage": ["mean >= 4.5", "five grades of 5", "zero of 40 classes"], "students": [len(a), len(b), len(c)]})
    filters.to_csv(out / "04_filter_counts.csv", index=False)
    start = attendance.class_date.min().normalize()
    start -= pd.Timedelta(days=start.weekday())
    end = start + pd.Timedelta(weeks=8)
    selected_entries = entries[(entries.entry_at >= start) & (entries.entry_at < end)].copy()
    selected_entries["day"] = selected_entries.entry_at.dt.normalize()
    days = selected_entries.groupby("student_id").day.nunique().rename("entry_days")
    selected = students[students.student_id.isin(c)].merge(days, left_on="student_id", right_index=True, how="left")
    selected["entry_days"] = selected.entry_days.fillna(0).astype(int)
    selected = selected.merge(
        grades.pivot(index="student_id", columns="subject_id", values="grade").add_prefix("grade_"),
        left_on="student_id", right_index=True, validate="one_to_one",
    ).merge(
        attend.rename(columns={"size": "class_count", "sum": "classes_attended"}),
        left_on="student_id", right_index=True, validate="one_to_one",
    )
    selected.to_csv(private / "04_selected.csv", index=False)
    ax = filters.plot.bar(x="stage", y="students", legend=False, figsize=(8, 5), ylabel="Студентов", title="Последовательные фильтры")
    distinguish_bars(ax)
    ax.tick_params(axis="x", rotation=15); ax.figure.tight_layout(); ax.figure.savefig(out / "04_filters.png", dpi=150); plt.close(ax.figure)

    # 5: produce an inspectable evidence summary and a subject-level chart.
    total = subject_summary.groupby(["subject_id", "subject_name"])[["count", "twos"]].sum().reset_index()
    total["twos_percent"] = total.twos / total["count"] * 100
    total.to_csv(out / "05_subject_totals.csv", index=False)
    ax = total.set_index("subject_id").twos_percent.sort_values().plot.barh(figsize=(9, 5), xlabel="Доля двоек, %", title="Двойки по предметам")
    distinguish_bars(ax)
    ax.figure.tight_layout(); ax.figure.savefig(out / "05_recommendation.png", dpi=150); plt.close(ax.figure)
    (out / "05_recommendation.md").write_text(
        "# Рекомендация преподавателю\n\nМатематический анализ — кандидат на консультацию для всех четырёх факультетов: "
        "сверьте число и долю двоек в 02_subject_summary.csv и 05_subject_totals.csv. "
        "Доля относится к оценкам по предмету, а не доказывает причину трудностей. "
        "Далее проверьте журналы и обсудите поддержку с преподавателями.\n\n"
        f"Общие предметы: {', '.join(common_ids)}. Период входов: {start:%Y-%m-%d} — {(end - pd.Timedelta(days=1)):%Y-%m-%d} включительно. "
        "Вход в здание не подтверждает присутствие на занятии. Индивидуальные результаты находятся в private/.\n", encoding="utf-8")
    print(f"Wrote results to {out.resolve()}; private data in {private.resolve()}")


if __name__ == "__main__":
    main()
