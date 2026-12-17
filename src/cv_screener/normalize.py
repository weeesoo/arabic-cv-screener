"""Arabic normalisation shared by the CV parser, the job parser and the matcher.

HR teams receive the same word in a dozen shapes: "إعلانات" / "اعلانات",
"جوجل" / "Google", "التسويق" / "تسويق", Arabic-Indic or Latin digits.  Every
comparison goes through ``normalize`` so one rule covers all of them.
"""
from __future__ import annotations

import re

_DIGITS = str.maketrans(
    "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"
    "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9",
    "01234567890123456789",
)
_MARKS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
_PUNCT = re.compile(r"[^\w\s]")
_SPACES = re.compile(r"\s+")

_LETTER_MAP = (
    ("\u0623", "\u0627"),  # أ
    ("\u0625", "\u0627"),  # إ
    ("\u0622", "\u0627"),  # آ
    ("\u0649", "\u064a"),  # ى
    ("\u0629", "\u0647"),  # ة
    ("\u0624", "\u0648"),  # ؤ
    ("\u0626", "\u064a"),  # ئ
)


def to_ascii_digits(text: str) -> str:
    return text.translate(_DIGITS)


def normalize(text: str) -> str:
    if not text:
        return ""
    out = to_ascii_digits(text)
    out = _MARKS.sub("", out)
    out = _PUNCT.sub(" ", out)
    for src, dst in _LETTER_MAP:
        out = out.replace(src, dst)
    return _SPACES.sub(" ", out).strip().lower()


def arabic_digits(value: int | str) -> str:
    return str(value).translate(
        str.maketrans("0123456789", "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")
    )


def contains_phrase(haystack_normalized: str, needle_normalized: str) -> bool:
    """Phrase match that tolerates the Arabic article on the first word."""
    if not needle_normalized:
        return False
    if len(needle_normalized) <= 4:
        # Short tokens ("seo", "crm") must stand alone, or "seoul" matches "seo".
        return re.search(rf"(?<!\w){re.escape(needle_normalized)}(?!\w)", haystack_normalized) is not None
    return re.search(rf"(?<!\w)(?:ال)?{re.escape(needle_normalized)}(?!\w)", haystack_normalized) is not None


def sentences(text: str) -> list[str]:
    parts = re.split(r"[\n.؛;]", text)
    return [p.strip() for p in parts if p.strip()]
