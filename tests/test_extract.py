import os
import unittest
from datetime import date

from cv_screener.extract import (
    parse_candidate, parse_city, parse_contact, parse_education, parse_languages,
    split_sections, years_from_ranges, years_stated,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CVS = os.path.join(ROOT, "data", "samples", "cvs")


def read(name):
    with open(os.path.join(CVS, name), encoding="utf-8") as handle:
        return handle.read()


class SectionTests(unittest.TestCase):
    def test_headings_split_the_cv(self):
        sections = split_sections(read("01_sara_abdelrahman.txt"))
        self.assertIn("متجر نور", sections["experience"])
        self.assertIn("جامعة الملك سعود", sections["education"])
        self.assertIn("إعلانات جوجل", sections["skills"])


class ContactTests(unittest.TestCase):
    def test_email_and_phone(self):
        email, phone = parse_contact(read("01_sara_abdelrahman.txt"))
        self.assertEqual(email, "sara.abdelrahman@example.com")
        self.assertIn("0551234567", phone)

    def test_missing_contact_is_flagged(self):
        candidate = parse_candidate("محمد علي\nخبرة 5 سنوات في التسويق")
        self.assertTrue(any("بريد" in flag for flag in candidate.flags))

    def test_city_is_not_taken_from_the_word_experience(self):
        self.assertEqual(parse_city("الخبرة العملية\nالإسكندرية، مصر"), "الإسكندرية")

    def test_relocation_note_does_not_override_the_home_city(self):
        candidate = parse_candidate(read("02_ahmed_mustafa.txt"))
        self.assertEqual(candidate.city, "القاهرة")


class YearsTests(unittest.TestCase):
    def test_stated_years_in_arabic_words_and_digits(self):
        self.assertEqual(years_stated("خبرة 6 سنوات في التسويق"), 6.0)
        self.assertEqual(years_stated("لدي ٧ سنوات خبرة"), 7.0)
        self.assertIsNone(years_stated("لا يوجد"))

    def test_date_ranges_are_summed_and_merged(self):
        text = "2019 - 2021\n2021 - 2024"
        self.assertAlmostEqual(years_from_ranges(text, date(2024, 6, 1)), 5.0, places=1)

    def test_open_range_ends_today(self):
        years = years_from_ranges("مارس 2021 - حتى الآن", date(2026, 3, 1))
        self.assertAlmostEqual(years, 5.0, places=1)

    def test_candidate_prefers_the_longer_evidence(self):
        candidate = parse_candidate(read("01_sara_abdelrahman.txt"), today=date(2026, 12, 17))
        self.assertGreater(candidate.years_experience, 5)
        self.assertEqual(candidate.years_source, "dates")


class EducationAndLanguageTests(unittest.TestCase):
    def test_degree_level_and_field(self):
        level, score, field_name = parse_education("بكالوريوس إدارة أعمال - جامعة الملك سعود")
        self.assertEqual(level, "بكالوريوس")
        self.assertEqual(score, 3)
        self.assertIn("إدارة أعمال", field_name)

    def test_masters_outranks_bachelor(self):
        self.assertEqual(parse_education("ماجستير تسويق")[1], 4)

    def test_language_levels(self):
        scores, labels = parse_languages("العربية: اللغة الأم\nالإنجليزية: متقدم")
        self.assertEqual(scores["ar"], 5)
        self.assertEqual(labels["en"], "ممتاز")


class CandidateTests(unittest.TestCase):
    def test_full_candidate(self):
        candidate = parse_candidate(read("05_nada_fouad.txt"), today=date(2026, 12, 17))
        self.assertEqual(candidate.name, "ندى فؤاد")
        self.assertEqual(candidate.city, "دبي")
        self.assertIn("meta_ads", candidate.skills)
        self.assertIn("video", candidate.skills)

    def test_graduation_year_is_not_work_experience(self):
        candidate = parse_candidate(read("06_karim_samy.txt"), today=date(2026, 12, 17))
        self.assertEqual(candidate.years_experience, 0.0)
        self.assertIn("لا توجد خبرة عملية واضحة أو تواريخ عمل", candidate.flags)

    def test_saudi_market_skill_requires_work_history(self):
        ahmed = parse_candidate(read("02_ahmed_mustafa.txt"))
        self.assertNotIn("saudi_market", ahmed.skills)
        sara = parse_candidate(read("01_sara_abdelrahman.txt"))
        self.assertIn("saudi_market", sara.skills)

    def test_evidence_prefers_the_experience_section(self):
        sara = parse_candidate(read("01_sara_abdelrahman.txt"))
        self.assertIn("إدارة حملات", sara.skills["google_ads"].evidence)


if __name__ == "__main__":
    unittest.main()
