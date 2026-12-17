import os
import unittest
from datetime import date

from cv_screener.extract import parse_candidate
from cv_screener.job import JobSpec, parse_job
from cv_screener.scoring import Weights, assess, rank, screen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CVS = os.path.join(ROOT, "data", "samples", "cvs")
TODAY = date(2026, 12, 17)


def read(name):
    with open(os.path.join(CVS, name), encoding="utf-8") as handle:
        return parse_candidate(handle.read(), name, today=TODAY)


def job():
    with open(os.path.join(ROOT, "data", "samples", "job_description.txt"), encoding="utf-8") as handle:
        return parse_job(handle.read())


class WeightTests(unittest.TestCase):
    def test_weights_add_up_to_one_hundred(self):
        self.assertEqual(Weights().total, 100.0)


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.job = job()

    def test_score_equals_the_breakdown(self):
        assessment = assess(read("01_sara_abdelrahman.txt"), self.job)
        self.assertAlmostEqual(assessment.score, sum(assessment.breakdown.values()), places=1)

    def test_full_skills_beats_partial(self):
        sara = assess(read("01_sara_abdelrahman.txt"), self.job)
        mona = assess(read("03_mona_khaled.txt"), self.job)
        self.assertGreater(sara.score, mona.score)
        self.assertEqual(len(sara.must_missing), 0)
        self.assertGreater(len(mona.must_missing), 0)

    def test_missing_half_the_core_skills_is_not_suitable(self):
        mona = assess(read("03_mona_khaled.txt"), self.job)
        self.assertEqual(mona.verdict, "غير مناسب")

    def test_reasons_are_arabic_and_mention_the_gap(self):
        youssef = assess(read("04_youssef_ibrahim.txt"), self.job)
        joined = " ".join(youssef.reasons)
        self.assertIn("ناقص", joined)
        self.assertIn("إعلانات ميتا", joined)

    def test_experience_is_capped_at_the_requirement(self):
        senior = assess(read("02_ahmed_mustafa.txt"), self.job)
        self.assertEqual(senior.breakdown["experience"], Weights().experience)

    def test_no_minimum_years_still_scores_experience(self):
        job = JobSpec(title="أخصائي تسويق", must=["seo"], min_years=0)
        assessment = assess(read("04_youssef_ibrahim.txt"), job)
        self.assertGreater(assessment.breakdown["experience"], 0)

    def test_ranking_is_descending_and_numbered(self):
        candidates = [read(name) for name in (
            "03_mona_khaled.txt", "01_sara_abdelrahman.txt", "06_karim_samy.txt",
        )]
        ordered = screen(candidates, self.job)
        scores = [a.score for a in ordered]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual([a.rank for a in ordered], [1, 2, 3])

    def test_rank_is_stable_for_equal_scores(self):
        one = read("01_sara_abdelrahman.txt")
        two = read("01_sara_abdelrahman.txt")
        two.name = "سارة عبد الرحمن"
        ordered = rank([assess(one, self.job), assess(two, self.job)])
        self.assertEqual([a.rank for a in ordered], [1, 2])


if __name__ == "__main__":
    unittest.main()
