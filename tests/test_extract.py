from app.extract import extract
from app.text import chunk_text


def test_markdown_title_and_markup_are_removed():
    source = "# آیین‌نامه\n\n> سند نمونه\n\n## ۱. مرخصی\n\nهر کارمند **۲۶ روز** مرخصی دارد.\n- مورد اول\n".encode()
    extracted = extract("policy.md", source)
    assert extracted.title == "آیین‌نامه"
    assert "#" not in extracted.text and ">" not in extracted.text and "**" not in extracted.text
    assert "هر کارمند ۲۶ روز مرخصی دارد." in extracted.text


def test_chunks_keep_line_breaks():
    [chunk] = chunk_text("عنوان بخش\nجمله‌ی اول. جمله‌ی دوم.\n- مورد فهرست", max_chars=500)
    assert chunk == "عنوان بخش\nجمله‌ی اول. جمله‌ی دوم.\n- مورد فهرست"


def test_legacy_windows_1256_text_is_decoded():
    # Windows-1256 has no Persian yeh, so old files use the Arabic one; search normalizes it.
    assert extract("old.txt", "سلام دنيا".encode("cp1256")).text == "سلام دنيا"
