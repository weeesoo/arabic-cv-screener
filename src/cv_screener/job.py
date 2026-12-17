"""Read the job description the same way the CVs are read.

The screening only makes sense against a spec, so the tool parses the posting
instead of asking the recruiter to retype the requirements: the skills in
"المتطلبات الأساسية" become the must-have list, "المتطلبات المفضلة" becomes the
nice-to-have list, and "خبرة 3 سنوات" becomes the minimum.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .normalize import normalize
from .skills import BY_ID, find_skills

JOB_SECTIONS = {
    "about": ["نبذه عن الدور", "عن الوظيفة", "نبذة عن الوظيفة"],
    "duties": ["المهام الوظيفية", "المهام", "المسؤوليات", "المهام والمسؤوليات"],
    "must": ["المتطلبات الاساسيه", "المتطلبات", "المؤهلات المطلوبه", "الشروط"],
    "nice": ["المتطلبات المفضله", "مزايا اضافيه", "مهارات مفضله", "يفضل"],
}

LANGUAGE_WORDS = {"ar": ("العربيه",), "en": ("الانجليزيه", "english")}


@dataclass
class JobSpec:
    title: str
    company: str = ""
    city: str = ""
    min_years: float = 0.0
    must: list[str] = field(default_factory=list)        # skill ids
    nice: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)
    duties: list[str] = field(default_factory=list)
    raw_text: str = ""

    def must_names(self) -> list[str]:
        return [BY_ID[s].name_ar for s in self.must]

    def nice_names(self) -> list[str]:
        return [BY_ID[s].name_ar for s in self.nice]


def split_job_sections(text: str) -> dict[str, str]:
    lookup = {normalize(name): key for key, names in JOB_SECTIONS.items() for name in names}
    buckets: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in text.splitlines():
        stripped = line.strip()
        norm = normalize(stripped)
        if stripped and len(norm) <= 40 and norm in lookup:
            current = lookup[norm]
            buckets.setdefault(current, [])
            continue
        buckets.setdefault(current, []).append(line)
    return {key: "\n".join(lines).strip() for key, lines in buckets.items()}


TITLE_KEYS = {"اعلان وظيفه", "الوظيفه", "المسمى الوظيفي", "العنوان الوظيفي"}
COMPANY_KEYS = {"الشركه", "جهة العمل", "جهه العمل", "اسم الشركه"}
CITY_KEYS = {"المدينه", "الموقع", "المكان", "المدينه والبلد"}


def _first_line(header: str) -> str:
    for line in header.splitlines():
        if line.strip():
            return line.strip()
    return ""


def _header_fields(header: str) -> dict[str, str]:
    """Read the "الشركة: ..." style lines at the top of a posting."""
    out: dict[str, str] = {}
    for line in header.splitlines():
        if ":" not in line and "：" not in line:
            continue
        key, value = re.split(r"[:：]", line, maxsplit=1)
        key_norm = normalize(key)
        value = value.strip()
        if not value:
            continue
        if key_norm in TITLE_KEYS:
            out["title"] = value
        elif key_norm in COMPANY_KEYS:
            out["company"] = value
        elif key_norm in CITY_KEYS:
            out["city"] = value
    return out


def parse_job(text: str) -> JobSpec:
    sections = split_job_sections(text)
    header = sections.get("header", "")
    fields = _header_fields(header)
    title = (
        fields.get("title")
        or _first_line(header)
        or "وظيفة"
    )
    company = fields.get("company", "")
    city = fields.get("city", "")

    must_text = sections.get("must", "") or text
    nice_text = sections.get("nice", "")
    must = list(find_skills(must_text).keys())
    nice = [skill for skill in find_skills(nice_text) if skill not in must]

    min_years = 0.0
    match = re.search(
        r"(?:خبره|خبرة)\s*(?:لا تقل عن|على الاقل|على الأقل|اكثر من|أكثر من)?\s*(\d{1,2})\s*(?:سنوات|سنين|سنه|سنة|عام)",
        normalize(must_text),
    )
    if match:
        min_years = float(match.group(1))

    languages = []
    for code, words in LANGUAGE_WORDS.items():
        if any(word in normalize(must_text) for word in words):
            languages.append(code)

    duties = [
        line.strip(" -•\t")
        for line in sections.get("duties", "").splitlines()
        if line.strip(" -•\t")
    ]

    return JobSpec(
        title=title,
        company=company,
        city=city,
        min_years=min_years,
        must=must,
        nice=nice,
        languages=languages,
        duties=duties,
        raw_text=text,
    )
