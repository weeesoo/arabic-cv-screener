"""The skill vocabulary: how a skill is written on a Gulf CV, in Arabic and English.

A CV says "جوجل ادز", "Google Ads", "اعلانات جوجل" or "AdWords" for the same
thing.  Each skill carries every spelling the team has seen, so matching does
not depend on one wording.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .normalize import contains_phrase, normalize, sentences


@dataclass(frozen=True)
class Skill:
    id: str
    name_ar: str
    name_en: str
    aliases: tuple[str, ...]

    @property
    def label(self) -> str:
        return f"{self.name_ar} ({self.name_en})" if self.name_en else self.name_ar


SKILLS: tuple[Skill, ...] = (
    Skill("google_ads", "إعلانات جوجل", "Google Ads",
          ("google ads", "adwords", "google adwords", "جوجل ادز", "جوجل ادس", "اعلانات جوجل", "حملات جوجل")),
    Skill("meta_ads", "إعلانات ميتا", "Meta Ads",
          ("meta ads", "facebook ads", "instagram ads", "فيسبوك ادز", "اعلانات فيسبوك", "اعلانات ميتا", "حملات ميتا", "حملات فيسبوك", "انستجرام ادز")),
    Skill("seo", "تحسين محركات البحث", "SEO",
          ("seo", "سيو", "تحسين محركات البحث")),
    Skill("analytics", "تحليلات جوجل", "Google Analytics",
          ("google analytics", "ga4", "جوجل اناليتكس", "تحليلات جوجل", "جوجل اناليتيكس")),
    Skill("looker", "تقارير لوكر ستوديو", "Looker Studio",
          ("looker studio", "data studio", "لوكر ستوديو", "لوكر ستوديو")),
    Skill("content", "كتابة المحتوى", "Content Writing",
          ("content writing", "copywriting", "كتابه المحتوى", "كتابة المحتوى", "كوبي رايتنج")),
    Skill("email", "التسويق عبر البريد", "Email Marketing",
          ("email marketing", "mailchimp", "التسويق عبر البريد", "حملات البريد الالكتروني")),
    Skill("social", "إدارة السوشيال ميديا", "Social Media Management",
          ("social media", "سوشيال ميديا", "اداره حسابات", "حسابات التواصل", "اداره صفحات")),
    Skill("video", "تصوير ومونتاج", "Video Production",
          ("video editing", "مونتاج", "تصوير", "ريلز", "reels")),
    Skill("crm", "إدارة علاقات العملاء", "CRM",
          ("crm", "hubspot", "salesforce", "zoho")),
    Skill("leadership", "إدارة فرق", "Team Leadership",
          ("team lead", "اداره فرق", "اداره فريق", "اشراف على فريق", "قائد فريق")),
    Skill("budget", "إدارة الميزانيات الإعلانية", "Ad Budget Management",
          ("ميزانيه اعلانيه", "ميزانيات اعلانيه", "ميزانيه شهريه", "ad budget")),
    Skill("reporting", "إعداد التقارير", "Reporting",
          ("اعداد التقارير", "تقارير", "reporting", "لوحات معلومات")),
    Skill("conversion", "تحسين معدل التحويل", "Conversion Optimisation",
          ("cro", "معدل التحويل", "conversion rate", "تحسين معدل التحويل")),
    Skill("saudi_market", "السوق السعودي", "Saudi Market Experience",
          ("السوق السعودي", "السعوديه", "الرياض", "جده", "الدمام", "الخبر")),
    Skill("excel", "Excel", "Excel",
          ("excel", "اكسل", "google sheets", "جوجل شيتس")),
    Skill("design", "التصميم", "Design",
          ("canva", "فوتوشوب", "photoshop", "تصميم")),
    Skill("cert_google", "شهادة جوجل", "Google Certification",
          ("شهاده جوجل", "google ads certification", "google analytics certification", "google certified", "شهاده معتمده من جوجل")),
    Skill("cert_meta", "شهادة ميتا", "Meta Certification",
          ("meta certified", "شهاده ميتا", "meta blueprint")),
)

BY_ID = {skill.id: skill for skill in SKILLS}


@dataclass
class SkillHit:
    skill: Skill
    evidence: str = ""

    @property
    def name_ar(self) -> str:
        return self.skill.name_ar


def find_skills(text: str) -> dict[str, SkillHit]:
    """Return every skill mentioned in *text*, with one evidence line each."""
    normalized = normalize(text)
    lines = sentences(text)
    hits: dict[str, SkillHit] = {}
    for skill in SKILLS:
        for alias in (skill.name_ar, skill.name_en, *skill.aliases):
            needle = normalize(alias)
            if contains_phrase(normalized, needle):
                evidence = ""
                for line in lines:
                    if contains_phrase(normalize(line), needle):
                        evidence = line[:120]
                        break
                hits[skill.id] = SkillHit(skill=skill, evidence=evidence)
                break
    return hits


def describe(skill_ids) -> str:
    return "، ".join(BY_ID[s].name_ar for s in skill_ids if s in BY_ID)
