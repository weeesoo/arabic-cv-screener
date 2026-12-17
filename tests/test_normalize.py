import unittest

from cv_screener.normalize import arabic_digits, contains_phrase, normalize


class NormalizeTests(unittest.TestCase):
    def test_alef_taa_and_yaa_variants_match(self):
        self.assertEqual(normalize("إعلانات"), normalize("اعلانات"))
        self.assertEqual(normalize("أخصائية"), normalize("اخصائيه"))
        self.assertEqual(normalize("مصطفى"), normalize("مصطفي"))

    def test_arabic_indic_digits(self):
        self.assertEqual(normalize("خبرة ٣ سنوات"), "خبره 3 سنوات")
        self.assertEqual(arabic_digits(2026), "٢٠٢٦")

    def test_short_tokens_need_a_word_boundary(self):
        self.assertFalse(contains_phrase(normalize("Seoul office"), normalize("seo")))
        self.assertTrue(contains_phrase(normalize("خبرة في SEO و SEM"), normalize("seo")))

    def test_article_is_tolerated_on_phrases(self):
        self.assertTrue(contains_phrase(normalize("إدارة التنظيف"), normalize("تنظيف")))

    def test_punctuation_is_ignored(self):
        self.assertEqual(normalize("جوجل، ادز!"), "جوجل ادز")


if __name__ == "__main__":
    unittest.main()
