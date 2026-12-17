import os
import unittest

from cv_screener.job import parse_job

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def job():
    with open(os.path.join(ROOT, "data", "samples", "job_description.txt"), encoding="utf-8") as handle:
        return parse_job(handle.read())


class JobTests(unittest.TestCase):
    def setUp(self):
        self.job = job()

    def test_header_fields(self):
        self.assertEqual(self.job.title, "أخصائي تسويق رقمي")
        self.assertEqual(self.job.company, "مجموعة أفق للتجارة")
        self.assertIn("الرياض", self.job.city)

    def test_minimum_years(self):
        self.assertEqual(self.job.min_years, 3.0)

    def test_must_and_nice_are_separated(self):
        self.assertIn("google_ads", self.job.must)
        self.assertIn("seo", self.job.must)
        self.assertNotIn("video", self.job.must)
        self.assertIn("video", self.job.nice)

    def test_required_languages(self):
        self.assertEqual(self.job.languages, ["ar", "en"])

    def test_duties_are_read(self):
        self.assertGreaterEqual(len(self.job.duties), 4)
        self.assertTrue(any("جوجل" in duty for duty in self.job.duties))

    def test_job_without_sections_still_parses(self):
        job = parse_job("مطلوب مسوق رقمي خبرة 2 سنوات\nمهارات: SEO و Google Ads")
        self.assertEqual(job.min_years, 2.0)
        self.assertIn("seo", job.must)


if __name__ == "__main__":
    unittest.main()
