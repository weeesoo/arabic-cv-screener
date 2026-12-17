import unittest

from cv_screener.skills import BY_ID, describe, find_skills


class SkillTests(unittest.TestCase):
    def test_english_and_arabic_spellings_hit_the_same_skill(self):
        for text in ("Google Ads", "جوجل ادز", "إعلانات جوجل", "حملات جوجل"):
            self.assertIn("google_ads", find_skills(text), text)

    def test_meta_is_not_confused_with_google(self):
        hits = find_skills("أدار حملات ميتا (Facebook Ads) لحملات إعادة الاستهداف")
        self.assertIn("meta_ads", hits)
        self.assertNotIn("google_ads", hits)

    def test_certification_is_a_separate_skill(self):
        hits = find_skills("شهادة جوجل في التسويق الرقمي 2022")
        self.assertIn("cert_google", hits)

    def test_evidence_line_is_returned(self):
        hits = find_skills("خبرة\n- إدارة حملات إعلانات جوجل للبحث\n- كتابة المحتوى")
        self.assertIn("جوجل", hits["google_ads"].evidence)

    def test_describe_lists_arabic_names(self):
        self.assertEqual(describe(["seo", "google_ads"]), "تحسين محركات البحث، إعلانات جوجل")
        self.assertEqual(describe(["unknown"]), "")

    def test_every_skill_has_a_unique_id(self):
        ids = [skill.id for skill in BY_ID.values()]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
