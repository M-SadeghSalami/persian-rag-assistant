"""Extract plain text, and a title when the file has one, from uploaded files."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path

SUPPORTED_EXTENSIONS = (".txt", ".md", ".pdf", ".docx")

_MD_HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_MD_QUOTE = re.compile(r"^\s*>\s?")


class UnsupportedFileError(ValueError):
    pass


class UnreadableFileError(ValueError):
    pass


@dataclass(frozen=True)
class Extracted:
    text: str
    title: str | None = None


def _decode(data: bytes) -> str:
    # UTF-8 first; Windows-1256 is the legacy encoding of many Persian text files.
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1256", errors="replace")


def _markdown(text: str) -> Extracted:
    """Drop Markdown markup that means nothing to a reader; the first H1 becomes the title."""
    title, lines = None, []
    for line in text.splitlines():
        heading = _MD_HEADING.match(line)
        if heading:
            if title is None and len(heading.group(1)) == 1:
                title = heading.group(2)
            line = heading.group(2)
        line = _MD_QUOTE.sub("", line).replace("**", "").replace("__", "")
        lines.append(line)
    return Extracted("\n".join(lines), title)


def _pdf(data: bytes) -> Extracted:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return Extracted("\n\n".join(page.extract_text() or "" for page in reader.pages))


def _docx(data: bytes) -> Extracted:
    from docx import Document

    document = Document(io.BytesIO(data))
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text.strip() for cell in row.cells))
    return Extracted("\n\n".join(parts), document.core_properties.title or None)


def extract(filename: str, data: bytes) -> Extracted:
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileError(
            f"Unsupported file type {extension or '(none)'}; use one of {', '.join(SUPPORTED_EXTENSIONS)}"
        )
    if extension == ".txt":
        return Extracted(_decode(data))
    if extension == ".md":
        return _markdown(_decode(data))
    try:
        return _pdf(data) if extension == ".pdf" else _docx(data)
    except Exception as e:  # parsers raise many kinds of errors on damaged files
        raise UnreadableFileError(f"Could not read this {extension} file: {e}") from e
