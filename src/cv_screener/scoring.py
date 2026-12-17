"""Rank candidates against a job spec, with a reason for every point.

Weights (out of 100) are in ``Weights`` and documented in docs/scoring.md:

* 40 must-have skills coverage - a CV that misses two of five core skills is not
  a shortlist candidate however many years it claims.
* 25 experience, capped at the requirement so a 12-year CV does not bury a
  strong 5-year one.
* 10 nice-to-have skills, 10 education, 10 languages, 5 title relevance.

Every score carries Arabic reasons a hiring manager can read and disagree with.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .extract import Candidate
from .job import JobSpec
from .normalize import arabic_digits, normalize
from .skills import BY_ID, describe

TITLE_STOPWORDS = {
    "اخصائي", "اخصائيه", "مسؤول", "مسؤوله", "منسق", "منسقه", "مدير", "مديره",
    "خبير", "متخصص", "متخصصه", "فني", "فنيه", "باحث", "سنيور", "جونيور",
    "specialist", "manager", "officer", "senior", "junior", "lead", "head",
    "في", "في", "على", "من", "و",
}


@dataclass
class Weights:
    must: float = 40.0
    experience: float = 25.0
    nice: float = 10.0
    education: float = 10.0
    languages: float = 10.0
    relevance: float = 5.0

    @property
    def total(self) -> float:
        return self.must + self.experience + self.nice + self.education + self.languages + self.relevance


@dataclass
class Assessment:
    candidate: Candidate
    score: float
    breakdown: dict[str, float]
    must_matched: list[str] = field(default_factory=list)
    must_missing: list[str] = field(default_factory=list)
    nice_matched: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    verdict: str = ""
    rank: int = 0

    @property
    def must_ratio(self) -> float:
        total = len(self.must_matched) + len(self.must_missing)
        return len(self.must_matched) / total if total else 1.0


def _relevance(candidate: Candidate, job: JobSpec) -> float:
    wanted = {
        token for token in normalize(job.title).split()
        if token not in TITLE_STOPWORDS and len(token) > 2
    }
    if not wanted:
        return 0.0
    haystack = normalize(f"{candidate.headline} {candidate.sections.get('experience', '')}")
    hits = sum(1 for token in wanted if token in haystack)
    return hits / len(wanted)


def _experience_score(candidate: Candidate, job: JobSpec, weights: Weights) -> float:
    if job.min_years <= 0:
        # No stated minimum: give credit for any real experience, capped.
        return min(1.0, candidate.years_experience / 5) * weights.experience
    ratio = min(1.0, candidate.years_experience / job.min_years)
    return ratio * weights.experience


def _language_score(candidate: Candidate, job: JobSpec, weights: Weights) -> float:
    if not job.languages:
        return weights.languages
    earned = 0.0
    for code in job.languages:
        level = candidate.languages.get(code, 0)
        earned += min(1.0, level / 4)  # "متقدم" (4) and above counts as full
    return (earned / len(job.languages)) * weights.languages


def assess(candidate: Candidate, job: JobSpec, weights: Weights | None = None) -> Assessment:
    weights = weights or Weights()
    must_matched = [s for s in job.must if s in candidate.skills]
    must_missing = [s for s in job.must if s not in candidate.skills]
    nice_matched = [s for s in job.nice if s in candidate.skills]

    breakdown = {
        "must": (len(must_matched) / len(job.must) * weights.must) if job.must else weights.must,
        "experience": _experience_score(candidate, job, weights),
        "nice": (len(nice_matched) / len(job.nice) * weights.nice) if job.nice else weights.nice * 0.5,
        "education": min(1.0, candidate.education_score / 3) * weights.education,
        "languages": _language_score(candidate, job, weights),
        "relevance": _relevance(candidate, job) * weights.relevance,
    }
    score = round(sum(breakdown.values()), 1)

    reasons: list[str] = []
    if job.must:
        reasons.append(
            f"مطابق {arabic_digits(len(must_matched))} من {arabic_digits(len(job.must))} "
            f"من المتطلبات الأساسية" + (f": {describe(must_matched)}" if must_matched else "")
        )
    if must_missing:
        reasons.append(f"ناقص: {describe(must_missing)}")
    if job.min_years:
        years = candidate.years_experience
        if years >= job.min_years:
            reasons.append(
                f"الخبرة {arabic_digits(f'{years:.1f}')} سنة مقابل {arabic_digits(int(job.min_years))} مطلوبة"
            )
        else:
            reasons.append(
                f"الخبرة {arabic_digits(f'{years:.1f}')} سنة أقل من {arabic_digits(int(job.min_years))} المطلوبة"
            )
    if nice_matched:
        reasons.append(f"مهارات مفضلة موجودة: {describe(nice_matched)}")
    if candidate.education_level:
        field_name = f" {candidate.education_field}" if candidate.education_field else ""
        reasons.append(f"المؤهل: {candidate.education_level}{field_name}")
    labels = candidate.language_labels
    language_bits = []
    if "ar" in labels:
        language_bits.append(f"العربية ({labels['ar']})")
    if "en" in labels:
        language_bits.append(f"الإنجليزية ({labels['en']})")
    elif "en" in job.languages:
        reasons.append("الإنجليزية غير مذكورة في السيرة")
    if language_bits:
        reasons.append("اللغات: " + "، ".join(language_bits))
    reasons.extend(candidate.flags)

    # Missing half or more of the core skills is a no, whatever the rest says.
    if must_missing and len(must_missing) >= max(1, (len(job.must) + 1) // 2):
        verdict = "غير مناسب"
    elif score >= 78 and not must_missing:
        verdict = "مطابق قوي"
    elif score >= 58:
        verdict = "مناسب"
    elif score >= 42:
        verdict = "حدي"
    else:
        verdict = "غير مناسب"

    return Assessment(
        candidate=candidate,
        score=score,
        breakdown={key: round(value, 1) for key, value in breakdown.items()},
        must_matched=must_matched,
        must_missing=must_missing,
        nice_matched=nice_matched,
        reasons=reasons,
        verdict=verdict,
    )


def rank(assessments: list[Assessment]) -> list[Assessment]:
    ordered = sorted(
        assessments,
        key=lambda a: (-a.score, -a.candidate.years_experience, a.candidate.name),
    )
    for position, assessment in enumerate(ordered, start=1):
        assessment.rank = position
    return ordered


def screen(candidates: list[Candidate], job: JobSpec, weights: Weights | None = None) -> list[Assessment]:
    return rank([assess(candidate, job, weights) for candidate in candidates])
