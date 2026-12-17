import os
import tempfile
import unittest
import zipfile

from cv_screener.loaders import LoaderError, find_files, load_candidates, load_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CVS = os.path.join(ROOT, "data", "samples", "cvs")


def make_docx(path: str, paragraphs: list[str]) -> None:
    body = "".join(f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>" for text in paragraphs)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="x"><w:body>{body}</w:body></w:document>'
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", xml)


class LoaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_find_files_expands_a_directory(self):
        files = find_files([CVS])
        self.assertEqual(len(files), 6)
        self.assertTrue(all(path.suffix == ".txt" for path in files))

    def test_txt_is_read_as_utf8(self):
        text = load_text(os.path.join(CVS, "01_sara_abdelrahman.txt"))
        self.assertIn("سارة عبد الرحمن", text)

    def test_docx_is_read_without_third_party_packages(self):
        path = os.path.join(self.tmp.name, "cv.docx")
        make_docx(path, ["منى خالد", "خبرة 4 سنوات في التسويق", "البريد: mona@example.com"])
        text = load_text(path)
        self.assertIn("منى خالد", text)
        self.assertIn("mona@example.com", text)

    def test_unsupported_format_says_so(self):
        path = os.path.join(self.tmp.name, "cv.pages")
        open(path, "w").close()
        with self.assertRaises(LoaderError):
            load_text(path)

    def test_load_candidates_collects_errors_instead_of_crashing(self):
        bad = os.path.join(self.tmp.name, "cv.rtf")
        with open(bad, "w", encoding="utf-8") as handle:
            handle.write("{\\rtf1}")
        candidates, errors = load_candidates([CVS, bad])
        self.assertEqual(len(candidates), 6)
        self.assertEqual(len(errors), 1)
        self.assertIn("cv.rtf", errors[0])


if __name__ == "__main__":
    unittest.main()
