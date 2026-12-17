"""Read CV files from disk: .txt, .md, .docx and .pdf.

No third-party parser is needed.  A .docx is a zip with one XML part, and a
.pdf is handled by ``pdftotext`` when the host has poppler installed, which is
the same binary the rest of the toolchain uses.  When it is missing the loader
says so plainly instead of failing with a stack trace.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import zipfile
from pathlib import Path

from .extract import Candidate, parse_candidate

SUPPORTED = {".txt", ".md", ".docx", ".pdf"}


class LoaderError(RuntimeError):
    pass


def _docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        try:
            xml = archive.read("word/document.xml").decode("utf-8", errors="replace")
        except KeyError as exc:  # pragma: no cover - malformed file
            raise LoaderError(f"{path.name}: ليست ملف وورد صالح") from exc
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab[^>]*/>", "\t", xml)
    text = re.sub(r"<[^>]+>", "", xml)
    return (
        text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
    )


def _pdf_text(path: Path) -> str:
    binary = shutil.which("pdftotext")
    if not binary:
        raise LoaderError(
            f"{path.name}: قراءة PDF تحتاج أداة pdftotext (poppler). حوّل الملف إلى .docx أو .txt أو ثبّت poppler."
        )
    result = subprocess.run(
        [binary, "-layout", "-enc", "UTF-8", str(path), "-"],
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise LoaderError(f"{path.name}: تعذّرت قراءة PDF ({result.stderr.decode('utf-8', 'ignore')[:120]})")
    return result.stdout.decode("utf-8", errors="replace")


def load_text(path: str | Path) -> str:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md"}:
        return path.read_text(encoding="utf-8", errors="replace")
    if suffix == ".docx":
        return _docx_text(path)
    if suffix == ".pdf":
        return _pdf_text(path)
    raise LoaderError(f"{path.name}: صيغة غير مدعومة ({suffix or 'بدون امتداد'})")


def find_files(paths: list[str], recursive: bool = True) -> list[Path]:
    found: list[Path] = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            pattern = "**/*" if recursive else "*"
            found.extend(sorted(p for p in path.glob(pattern) if p.suffix.lower() in SUPPORTED))
        elif path.is_file():
            found.append(path)
    return sorted(set(found))


def load_candidates(paths: list[str]) -> tuple[list[Candidate], list[str]]:
    """Return the parsed CVs plus a list of human-readable load errors."""
    candidates: list[Candidate] = []
    errors: list[str] = []
    for path in find_files(paths):
        try:
            text = load_text(path)
        except LoaderError as exc:
            errors.append(str(exc))
            continue
        if len(text.strip()) < 40:
            errors.append(f"{path.name}: الملف فاضي أو نصه غير مقروء")
            continue
        candidates.append(parse_candidate(text, source=str(path)))
    return candidates, errors
