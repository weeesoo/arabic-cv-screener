"""Command line entry point: screen a folder of Arabic CVs against a job posting."""
from __future__ import annotations

import argparse
import json
import sys
import unittest
from datetime import datetime
from pathlib import Path

from .job import parse_job
from .loaders import load_candidates, load_text
from .report import render_markdown, summary_rows, write_csv, write_json
from .scoring import Weights, screen

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_JOB = ROOT / "data" / "samples" / "job_description.txt"
DEFAULT_CVS = ROOT / "data" / "samples" / "cvs"


def _print_summary(assessments, blind: bool) -> None:
    header = ("#", "المرشح", "الدرجة", "خبرة", "أساسي", "التقييم")
    widths = [3, 20, 7, 6, 7, 12]
    print("  ".join(title.ljust(width) for title, width in zip(header, widths)))
    print("  ".join("-" * width for width in widths))
    for row in summary_rows(assessments, blind):
        print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)))


def cmd_screen(args: argparse.Namespace) -> int:
    job_path = Path(args.job or DEFAULT_JOB)
    cvs = args.cvs or [str(DEFAULT_CVS)]
    job = parse_job(load_text(job_path))
    candidates, errors = load_candidates(cvs)
    if not candidates:
        print("لم يتم العثور على سير ذاتية قابلة للقراءة.", file=sys.stderr)
        for error in errors:
            print(" -", error, file=sys.stderr)
        return 2

    weights = Weights()
    assessments = screen(candidates, job, weights)
    if args.min_score:
        assessments = [a for a in assessments if a.score >= args.min_score]

    out_dir = Path(args.out or ROOT / "out")
    out_dir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now()

    markdown = render_markdown(
        job, assessments, blind=args.blind, weights=weights, generated_at=generated_at, errors=errors
    )
    report_path = out_dir / "screening.md"
    report_path.write_text(markdown, encoding="utf-8")
    csv_path = write_csv(out_dir / "shortlist.csv", assessments, blind=args.blind)
    json_path = write_json(out_dir / "screening.json", job, assessments, blind=args.blind, generated_at=generated_at)

    if args.json:
        print(json_path.read_text(encoding="utf-8"))
    else:
        print(f"الوظيفة: {job.title}" + (f" — {job.company}" if job.company else ""))
        print(f"عدد السير: {len(assessments)}")
        print()
        _print_summary(assessments, args.blind)
        print()
        for error in errors:
            print("تحذير:", error, file=sys.stderr)
        print(f"التقرير: {report_path}")
        print(f"CSV: {csv_path}")
        print(f"JSON: {json_path}")
    return 0


def cmd_test(_: argparse.Namespace) -> int:
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cv-screener",
        description="فرز السير الذاتية العربية ومقارنتها بوصف الوظيفة (يعمل بدون أي مفتاح API).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    screen_cmd = sub.add_parser("screen", help="افحص مجلد سير ذاتية مقابل وصف وظيفة")
    screen_cmd.add_argument("--job", help="ملف وصف الوظيفة (نص)")
    screen_cmd.add_argument("--cvs", nargs="+", help="مجلد أو ملفات السير الذاتية")
    screen_cmd.add_argument("--out", help="مجلد المخرجات (الافتراضي out/)")
    screen_cmd.add_argument("--blind", action="store_true", help="إخفاء الأسماء وبيانات التواصل")
    screen_cmd.add_argument("--min-score", type=float, default=0.0, help="أقل درجة تظهر في التقرير")
    screen_cmd.add_argument("--json", action="store_true", help="اطبع نتيجة JSON كاملة")
    screen_cmd.set_defaults(func=cmd_screen)

    demo = sub.add_parser("demo", help="شغّل على السير النموذجية المرفقة")
    demo.add_argument("--blind", action="store_true")
    demo.add_argument("--out")
    demo.add_argument("--min-score", type=float, default=0.0)
    demo.add_argument("--json", action="store_true")
    demo.set_defaults(func=cmd_screen, job=None, cvs=None)

    test = sub.add_parser("test", help="شغّل الاختبارات")
    test.set_defaults(func=cmd_test)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
