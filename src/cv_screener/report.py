"""Render the shortlist: a Markdown report for humans, CSV for the ATS, JSON for both."""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

from .job import JobSpec
from .normalize import arabic_digits
from .scoring import Assessment, Weights
from .skills import BY_ID, describe

LANGUAGE_NAMES = {"ar": "العربية", "en": "الإنجليزية"}


def label(assessment: Assessment, blind: bool) -> str:
    return f"مرشح {arabic_digits(assessment.rank)}" if blind else assessment.candidate.name


def summary_rows(assessments: list[Assessment], blind: bool) -> list[list[str]]:
    rows = []
    for a in assessments:
        total_must = len(a.must_matched) + len(a.must_missing)
        rows.append(
            [
                arabic_digits(a.rank),
                label(a, blind),
                f"{a.score:.1f}",
                arabic_digits(f"{a.candidate.years_experience:.1f}"),
                f"{arabic_digits(len(a.must_matched))}/{arabic_digits(total_must)}",
                a.verdict,
            ]
        )
    return rows


def render_markdown(
    job: JobSpec,
    assessments: list[Assessment],
    blind: bool = False,
    weights: Weights | None = None,
    generated_at: datetime | None = None,
    errors: list[str] | None = None,
) -> str:
    weights = weights or Weights()
    generated_at = generated_at or datetime.now()
    lines: list[str] = []
    add = lines.append

    add(f"# فرز السير الذاتية — {job.title}")
    add("")
    meta = []
    if job.company:
        meta.append(f"**الشركة:** {job.company}")
    if job.city:
        meta.append(f"**المدينة:** {job.city}")
    if job.min_years:
        meta.append(f"**الحد الأدنى للخبرة:** {arabic_digits(int(job.min_years))} سنوات")
    meta.append(f"**عدد السير:** {arabic_digits(len(assessments))}")
    meta.append(f"**تاريخ الفرز:** {generated_at:%Y-%m-%d %H:%M}")
    add(" · ".join(meta))
    add("")

    add("## المتطلبات المستخدمة")
    add("")
    add(f"**أساسية:** {describe(job.must) or 'لم تُحدد'}")
    add("")
    if job.nice:
        add(f"**مفضلة:** {describe(job.nice)}")
        add("")
    if job.languages:
        add(f"**اللغات:** {'، '.join(LANGUAGE_NAMES.get(code, code) for code in job.languages)}")
        add("")

    add("## الترتيب")
    add("")
    add("| # | المرشح | الدرجة | الخبرة (سنة) | المتطلبات الأساسية | التقييم |")
    add("|---|---|---|---|---|---|")
    for row in summary_rows(assessments, blind):
        add("| " + " | ".join(row) + " |")
    add("")

    add("## التفاصيل")
    add("")
    for a in assessments:
        candidate = a.candidate
        add(f"### {arabic_digits(a.rank)}. {label(a, blind)} — {a.score:.1f} / 100 · {a.verdict}")
        add("")
        facts = []
        if candidate.city:
            facts.append(candidate.city)
        facts.append(f"{arabic_digits(f'{candidate.years_experience:.1f}')} سنة خبرة")
        if candidate.education_level:
            field_name = f" {candidate.education_field}" if candidate.education_field else ""
            facts.append(f"{candidate.education_level}{field_name}")
        if not blind:
            if candidate.email:
                facts.append(candidate.email)
            if candidate.phone:
                facts.append(candidate.phone)
        add(" · ".join(facts))
        add("")
        add("| البند | الدرجة | من |")
        add("|---|---|---|")
        for key, name, ceiling in (
            ("must", "المتطلبات الأساسية", weights.must),
            ("experience", "الخبرة", weights.experience),
            ("nice", "المتطلبات المفضلة", weights.nice),
            ("education", "المؤهل", weights.education),
            ("languages", "اللغات", weights.languages),
            ("relevance", "ملاءمة المسمى", weights.relevance),
        ):
            add(f"| {name} | {a.breakdown.get(key, 0):.1f} | {ceiling:.0f} |")
        add("")
        add("**ليه في المركز ده:**")
        add("")
        for reason in a.reasons:
            add(f"- {reason}")
        add("")
        if a.must_matched:
            add("**أدلة من السيرة على المتطلبات الأساسية:**")
            add("")
            for skill_id in a.must_matched:
                hit = candidate.skills.get(skill_id)
                skill = BY_ID[skill_id]
                evidence = (hit.evidence if hit else "") or "مذكورة في السيرة"
                add(f"- {skill.name_ar}: «{evidence}»")
            add("")
        if a.must_missing:
            add(f"**ناقص:** {describe(a.must_missing)}")
            add("")

    if errors:
        add("## ملفات لم تُقرأ")
        add("")
        for error in errors:
            add(f"- {error}")
        add("")

    add("## المنهجية")
    add("")
    add(
        "الدرجة من ١٠٠: المتطلبات الأساسية "
        f"{arabic_digits(int(weights.must))}، الخبرة {arabic_digits(int(weights.experience))}، "
        f"المفضلة {arabic_digits(int(weights.nice))}، المؤهل {arabic_digits(int(weights.education))}، "
        f"اللغات {arabic_digits(int(weights.languages))}، ملاءمة المسمى {arabic_digits(int(weights.relevance))}."
    )
    add("")
    add(
        "لا يتم استخدام الجنسية أو النوع أو الحالة الاجتماعية أو السن أو الصورة في التقييم، "
        "ولا تُقرأ هذه البيانات أصلاً. الدرجة ترتيب أولي فقط، والقرار النهائي للمقابلة يبقى للبشر."
    )
    add("")
    if blind:
        add("> تم تشغيل وضع التعمية: الأسماء وبيانات التواصل مخفية في هذا التقرير.")
        add("")
    return "\n".join(lines)


def write_csv(path: str | Path, assessments: list[Assessment], blind: bool = False) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "rank", "name", "score", "verdict", "years_experience", "city",
                "education", "email", "phone", "must_matched", "must_missing",
                "nice_matched", "flags", "source",
            ]
        )
        for a in assessments:
            candidate = a.candidate
            writer.writerow(
                [
                    a.rank,
                    label(a, blind),
                    f"{a.score:.1f}",
                    a.verdict,
                    f"{a.candidate.years_experience:.1f}",
                    candidate.city,
                    candidate.education_level,
                    "" if blind else candidate.email,
                    "" if blind else candidate.phone,
                    "; ".join(BY_ID[s].name_ar for s in a.must_matched),
                    "; ".join(BY_ID[s].name_ar for s in a.must_missing),
                    "; ".join(BY_ID[s].name_ar for s in a.nice_matched),
                    "; ".join(candidate.flags),
                    Path(candidate.source).name if candidate.source else "",
                ]
            )
    return path


def write_json(
    path: str | Path,
    job: JobSpec,
    assessments: list[Assessment],
    blind: bool = False,
    generated_at: datetime | None = None,
) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    generated_at = generated_at or datetime.now()
    payload = {
        "generated_at": generated_at.isoformat(timespec="seconds"),
        "blind": blind,
        "job": {
            "title": job.title,
            "company": job.company,
            "city": job.city,
            "min_years": job.min_years,
            "must": job.must_names(),
            "nice": job.nice_names(),
            "languages": job.languages,
        },
        "candidates": [
            {
                "rank": a.rank,
                "name": label(a, blind),
                "score": a.score,
                "verdict": a.verdict,
                "breakdown": a.breakdown,
                "years_experience": a.candidate.years_experience,
                "years_source": a.candidate.years_source,
                "city": a.candidate.city,
                "education": a.candidate.education_level,
                "education_field": a.candidate.education_field,
                "languages": a.candidate.language_labels,
                "email": "" if blind else a.candidate.email,
                "phone": "" if blind else a.candidate.phone,
                "must_matched": [BY_ID[s].name_ar for s in a.must_matched],
                "must_missing": [BY_ID[s].name_ar for s in a.must_missing],
                "nice_matched": [BY_ID[s].name_ar for s in a.nice_matched],
                "reasons": a.reasons,
                "flags": a.candidate.flags,
                "source": Path(a.candidate.source).name if a.candidate.source else "",
            }
            for a in assessments
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
