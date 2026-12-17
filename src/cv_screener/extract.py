"""Turn an Arabic CV into structured facts.

The parser reads what a recruiter reads: who the person is, how many years they
have actually worked (from stated totals *and* from the date ranges, because
most CVs state one and contradict the other), what they studied, which skills
they name and which languages they claim.

Deliberately not extracted: nationality, gender, marital status, age, religion,
photo.  Those attributes are not evidence of ability, and scoring on them is
both bad hiring and illegal in the Gulf labour markets this is built for.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from .normalize import contains_phrase, normalize, sentences, to_ascii_digits
from .skills import SkillHit, find_skills

SECTION_NAMES = {
    "summary": ["الملخص المهني", "الملخص", "نبذه", "نبذة", "الهدف الوظيفي", "الهدف", "عن نفسي"],
    "experience": [
        "الخبره العمليه", "الخبره", "الخبرات العمليه", "الخبرات", "المسار المهني",
        "الخبره المهنيه", "الخبرات المهنيه",
    ],
    "education": ["التعليم", "المؤهل العلمي", "المؤهلات العلميه", "الدراسه", "التحصيل العلمي"],
    "skills": ["المهارات", "المهارات التقنيه", "مهارات"],
    "languages": ["اللغات", "اللغه"],
    "certifications": ["الشهادات", "الشهادات المهنيه", "الدورات", "الدورات التدريبيه", "الشهادات والدورات"],
    "projects": ["المشاريع", "مشاريع"],
    "training": ["التدريب", "الخبره التدريبيه", "التدريب العملي"],
}

# spelling variants -> the name a recruiter expects to read
CITIES = {
    "الرياض": "الرياض", "جده": "جدة", "جدة": "جدة", "الدمام": "الدمام", "الخبر": "الخبر",
    "مكه": "مكة", "مكة": "مكة", "المدينه": "المدينة", "المدينة": "المدينة",
    "دبي": "دبي", "ابوظبي": "أبوظبي", "أبوظبي": "أبوظبي", "الشارقه": "الشارقة",
    "الشارقة": "الشارقة", "الدوحه": "الدوحة", "الدوحة": "الدوحة", "الكويت": "الكويت",
    "المنامه": "المنامة", "المنامة": "المنامة", "مسقط": "مسقط", "القاهره": "القاهرة",
    "القاهرة": "القاهرة", "الجيزه": "الجيزة", "الجيزة": "الجيزة", "الاسكندريه": "الإسكندرية",
    "الإسكندرية": "الإسكندرية", "المنصوره": "المنصورة", "المنصورة": "المنصورة",
    "طنطا": "طنطا", "اسيوط": "أسيوط", "أسيوط": "أسيوط",
}

MONTHS = {
    "يناير": 1, "فبراير": 2, "مارس": 3, "ابريل": 4, "أبريل": 4, "مايو": 5, "يونيو": 6,
    "يوليو": 7, "اغسطس": 8, "أغسطس": 8, "سبتمبر": 9, "اكتوبر": 10, "أكتوبر": 10,
    "نوفمبر": 11, "ديسمبر": 12,
}

DEGREES = [
    ("دكتوراه", 5), ("ماجستير", 4), ("بكالوريوس", 3), ("ليسانس", 3),
    ("دبلوم", 2), ("ثانويه", 1), ("ثانوية", 1),
]

LANGUAGE_LEVELS = [
    ("اللغه الام", 5), ("اللغة الأم", 5), ("لغة أم", 5), ("ممتاز", 4), ("متقدم", 4),
    ("جيد جدا", 3), ("جيد جداً", 3), ("جيد", 2), ("مقبول", 1), ("ضعيف", 0),
]

LEVEL_LABELS = {5: "اللغة الأم", 4: "ممتاز", 3: "جيد جداً", 2: "جيد", 1: "مقبول", 0: "ضعيف"}

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE = re.compile(r"\+?\d[\d\s\-()]{7,17}\d")


@dataclass
class Candidate:
    name: str
    source: str
    headline: str = ""
    email: str = ""
    phone: str = ""
    city: str = ""
    years_experience: float = 0.0
    years_source: str = ""            # stated | dates | none
    education_level: str = ""
    education_score: int = 0
    education_field: str = ""
    languages: dict[str, int] = field(default_factory=dict)
    language_labels: dict[str, str] = field(default_factory=dict)
    skills: dict[str, SkillHit] = field(default_factory=dict)
    certifications: list[str] = field(default_factory=list)
    sections: dict[str, str] = field(default_factory=dict)
    raw_text: str = ""
    flags: list[str] = field(default_factory=list)

    @property
    def has_contact(self) -> bool:
        return bool(self.email or self.phone)


def split_sections(text: str) -> dict[str, str]:
    """Split a CV into named sections using the headings Egyptian and Gulf CVs use."""
    lookup: dict[str, str] = {}
    for key, names in SECTION_NAMES.items():
        for name in names:
            lookup[normalize(name)] = key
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


def _months_between(start: tuple[int, int], end: tuple[int, int]) -> int:
    return max(0, (end[0] - start[0]) * 12 + (end[1] - start[1]))


def date_ranges(text: str, today: date) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """Every employment period written as a date range, as (year, month) pairs."""
    flat = to_ascii_digits(text)
    ranges: list[tuple[tuple[int, int], tuple[int, int]]] = []
    month_names = "|".join(MONTHS)
    open_words = r"الان|الآن|حتى الان|حتى الآن|present|now|الحالي|حاليا|حالياً"

    pattern_month = re.compile(
        rf"(?P<m1>{month_names})?\s*(?P<y1>19\d{{2}}|20\d{{2}})\s*[-–—]\s*"
        rf"(?:(?P<m2>{month_names})\s*)?(?P<y2>19\d{{2}}|20\d{{2}}|{open_words})",
        re.IGNORECASE,
    )
    for match in pattern_month.finditer(flat):
        y1 = int(match.group("y1"))
        m1 = MONTHS.get(match.group("m1") or "", 1)
        end_raw = match.group("y2")
        if re.fullmatch(open_words, end_raw, re.IGNORECASE):
            y2, m2 = today.year, today.month
        else:
            y2 = int(end_raw)
            # "2019 - 2021" with no months means two years, so the end month is
            # January: counting to December would inflate every CV by a year.
            m2 = MONTHS.get(match.group("m2") or "", 1)
        start, end = (y1, m1), (y2, m2)
        if end > start:
            ranges.append((start, end))
    return ranges


def years_from_ranges(text: str, today: date | None = None) -> float:
    today = today or date.today()
    spans = sorted(date_ranges(text, today))
    if not spans:
        return 0.0
    merged: list[list[tuple[int, int]]] = []
    for start, end in spans:
        if merged and start <= merged[-1][1]:
            if end > merged[-1][1]:
                merged[-1][1] = end
        else:
            merged.append([start, end])
    total_months = sum(_months_between(start, end) for start, end in merged)
    return round(total_months / 12, 1)


def years_stated(text: str) -> float | None:
    flat = normalize(text)
    patterns = [
        r"(?:خبره|خبرة)\s*(?:تصل الى|اكثر من|أكثر من|حوالى|حوالي|لا تقل عن)?\s*(\d{1,2})\s*(?:سنوات|سنين|سنه|سنة|عام|اعوام)",
        r"(\d{1,2})\s*(?:سنوات|سنين|سنه|سنة)\s*(?:من\s*)?(?:الخبره|الخبرة|خبره)",
    ]
    best: float | None = None
    for pattern in patterns:
        for match in re.finditer(pattern, flat):
            value = float(match.group(1))
            best = value if best is None else max(best, value)
    return best


def parse_languages(text: str) -> tuple[dict[str, int], dict[str, str]]:
    scores: dict[str, int] = {}
    labels: dict[str, str] = {}
    for line in text.splitlines():
        norm = normalize(line)
        if not norm:
            continue
        target = None
        if "العربيه" in norm:
            target = "ar"
        elif "الانجليزيه" in norm or "english" in norm:
            target = "en"
        if not target:
            continue
        score = 3
        for phrase, value in LANGUAGE_LEVELS:
            if normalize(phrase) in norm:
                score = value
                break
        if score >= scores.get(target, -1):
            scores[target] = score
            labels[target] = LEVEL_LABELS.get(score, "مذكورة")
    return scores, labels


def parse_education(text: str) -> tuple[str, int, str]:
    norm = normalize(text)
    level, score = "", 0
    for name, value in DEGREES:
        if normalize(name) in norm and value > score:
            level, score = name, value
    field_name = ""
    match = re.search(
        r"(?:بكالوريوس|ليسانس|ماجستير|دبلوم)\s+([^\n،,\-–]{2,45})", text
    )
    if match:
        field_name = match.group(1).strip()
    return level, score, field_name


def parse_certifications(sections: dict[str, str]) -> list[str]:
    block = sections.get("certifications", "")
    lines = [line.strip(" -•\t") for line in block.splitlines() if line.strip()]
    return [line for line in lines if 3 < len(line) < 120][:10]


def parse_contact(text: str) -> tuple[str, str]:
    email = ""
    phone = ""
    match = _EMAIL.search(text)
    if match:
        email = match.group()
    for candidate in _PHONE.findall(text):
        digits = re.sub(r"\D", "", candidate)
        if 9 <= len(digits) <= 15:
            # 9-15 digits is a phone number; anything shorter is a year or a budget.
            phone = candidate.strip()
            break
    return email, phone


def parse_city(text: str) -> str:
    """First city written in the header, matched on word boundaries.

    "الخبرة" must not be read as the city "الخبر", and a line like
    "مستعد للانتقال إلى الرياض" is not where the person lives.
    """
    best: tuple[int, str] | None = None
    for variant, canonical in CITIES.items():
        match = re.search(rf"(?<!\w){re.escape(normalize(variant))}(?!\w)", normalize(text))
        if match and (best is None or match.start() < best[0]):
            best = (match.start(), canonical)
    return best[1] if best else ""


def parse_name_and_headline(sections: dict[str, str]) -> tuple[str, str]:
    lines = [line.strip() for line in sections.get("header", "").splitlines() if line.strip()]
    name = ""
    headline = ""
    for line in lines[:4]:
        if not name and _looks_like_name(line):
            name = line
            continue
        if name and not headline and _looks_like_headline(line):
            headline = line
            break
    if not name:
        match = re.search(r"(?:الاسم|الاسم بالكامل)\s*[:\-]\s*(.+)", sections.get("header", ""))
        name = match.group(1).strip() if match else "غير معروف"
    return name, headline


def _looks_like_name(line: str) -> bool:
    if len(line) > 55 or any(ch.isdigit() for ch in line) or "@" in line:
        return False
    if ":" in line or "سيره" in normalize(line) or normalize(line) in {"cv", "resume"}:
        return False
    words = line.split()
    return 2 <= len(words) <= 5


def _looks_like_headline(line: str) -> bool:
    if len(line) > 70 or any(ch.isdigit() for ch in line) or "@" in line:
        return False
    if ":" in line:
        return False
    return 1 <= len(line.split()) <= 8


def best_evidence(skill, blocks: list[str]) -> str:
    """The most convincing line for a skill: work history first, then the rest."""
    for block in blocks:
        for line in sentences(block):
            for alias in (skill.name_ar, skill.name_en, *skill.aliases):
                if contains_phrase(normalize(line), normalize(alias)):
                    return line[:120]
    return ""


def parse_candidate(text: str, source: str = "", today: date | None = None) -> Candidate:
    sections = split_sections(text)
    name, headline = parse_name_and_headline(sections)
    email, phone = parse_contact(text)
    stated = years_stated(text)
    # Date ranges are read from the experience section when the CV has one, so
    # graduation years and course dates are not counted as employment.
    dated = years_from_ranges(sections.get("experience") or text, today)
    if stated is not None and stated >= dated:
        years, origin = stated, "stated"
    elif dated:
        years, origin = dated, "dates"
    else:
        years, origin = 0.0, "none"

    level, education_score, field_name = parse_education(
        sections.get("education", "") or text
    )
    languages, language_labels = parse_languages(sections.get("languages", "") or text)

    candidate = Candidate(
        name=name,
        source=source,
        headline=headline,
        email=email,
        phone=phone,
        city=parse_city(sections.get("header", "") or text[:300]),
        years_experience=years,
        years_source=origin,
        education_level=level,
        education_score=education_score,
        education_field=field_name,
        languages=languages,
        language_labels=language_labels,
        skills=find_skills(text),
        certifications=parse_certifications(sections),
        sections=sections,
        raw_text=text,
    )

    # "خبرة في السوق السعودي" counts only when it appears in the work history:
    # writing "مستعد للانتقال إلى الرياض" in the header is not experience.
    if "saudi_market" in candidate.skills:
        experience_text = normalize(candidate.sections.get("experience", ""))
        if not contains_phrase(experience_text, normalize("السوق السعودي")) and not any(
            city in experience_text for city in ("الرياض", "جده", "الدمام", "الخبر")
        ):
            candidate.skills.pop("saudi_market", None)

    # Evidence should come from the work history where possible, not from the
    # skills list at the bottom, which proves the least.
    blocks = [
        candidate.sections.get("experience", ""),
        candidate.sections.get("summary", ""),
        text,
    ]
    for hit in candidate.skills.values():
        evidence = best_evidence(hit.skill, blocks)
        if evidence:
            hit.evidence = evidence

    if not email:
        candidate.flags.append("لا يوجد بريد إلكتروني في السيرة")
    if not phone:
        candidate.flags.append("لا يوجد رقم جوال في السيرة")
    if origin == "none":
        candidate.flags.append("لا توجد خبرة عملية واضحة أو تواريخ عمل")
    if not candidate.skills:
        candidate.flags.append("لا توجد مهارات مذكورة")
    return candidate
