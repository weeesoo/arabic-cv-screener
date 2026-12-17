import csv
import json
import os
import tempfile
import unittest
from datetime import date, datetime

from cv_screener.extract import parse_candidate
from cv_screener.job import parse_job
from cv_screener.report import render_markdown, write_csv, write_json
from cv_screener.scoring import screen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CVS = os.path.join(ROOT, "data", "samples", "cvs")
GENERATED = datetime(2026, 12, 17, 18, 0)


def load():
    with open(os.path.join(ROOT, "data", "samples", "job_description.txt"), encoding="utf-8") as handle:
        job = parse_job(handle.read())
    candidates = []
    for name in sorted(os.listdir(CVS)):
        with open(os.path.join(CVS, name), encoding="utf-8") as handle:
            candidates.append(parse_candidate(handle.read(), name, today=date(2026, 12, 17)))
    return job, screen(candidates, job)


class MarkdownTests(unittest.TestCase):
    def setUp(self):
        self.job, self.assessments = load()
        self.text = render_markdown(self.job, self.assessments, generated_at=GENERATED)

    def test_title_and_summary_table(self):
        self.assertIn("فرز السير الذاتية", self.text)
        self.assertIn("| # | المرشح | الدرجة |", self.text)

    def test_every_candidate_has_a_section(self):
        for assessment in self.assessments:
            self.assertIn(assessment.candidate.name, self.text)

    def test_methodology_and_fairness_note(self):
        self.assertIn("المنهجية", self.text)
        self.assertIn("الجنسية", self.text)

    def test_arabic_digits_are_used_in_the_table(self):
        self.assertIn("| ١ |", self.text)

    def test_blind_mode_hides_names_and_contacts(self):
        blind = render_markdown(self.job, self.assessments, blind=True, generated_at=GENERATED)
        self.assertNotIn("سارة عبد الرحمن", blind)
        self.assertNotIn("sara.abdelrahman@example.com", blind)
        self.assertIn("مرشح ١", blind)


class FileTests(unittest.TestCase):
    def setUp(self):
        self.job, self.assessments = load()
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_csv_has_a_bom_and_one_row_per_candidate(self):
        path = write_csv(os.path.join(self.tmp.name, "shortlist.csv"), self.assessments)
        raw = open(path, "rb").read()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        with open(path, encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), len(self.assessments))
        self.assertEqual(rows[0]["rank"], "1")
        self.assertTrue(rows[0]["must_matched"])

    def test_csv_blind_hides_contacts(self):
        path = write_csv(os.path.join(self.tmp.name, "blind.csv"), self.assessments, blind=True)
        with open(path, encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertTrue(all(row["email"] == "" for row in rows))
        self.assertTrue(all(row["name"].startswith("مرشح") for row in rows))

    def test_json_round_trips(self):
        path = write_json(
            os.path.join(self.tmp.name, "screening.json"), self.job, self.assessments, generated_at=GENERATED
        )
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(payload["job"]["title"], "أخصائي تسويق رقمي")
        self.assertEqual(len(payload["candidates"]), len(self.assessments))
        self.assertIn("reasons", payload["candidates"][0])
        self.assertEqual(payload["generated_at"], GENERATED.isoformat(timespec="seconds"))


if __name__ == "__main__":
    unittest.main()
