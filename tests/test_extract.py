from app.extract import extract
from app.text import chunk_text


def test_markdown_title_and_markup_are_removed():
    source = (
        b"# Leave policy\n\n> A sample document\n\n## 1. Annual leave\n\n"
        b"Every employee gets **26 days** of leave.\n- First item\n"
    )
    extracted = extract("policy.md", source)
    assert extracted.title == "Leave policy"
    assert "#" not in extracted.text and ">" not in extracted.text and "**" not in extracted.text
    assert "Every employee gets 26 days of leave." in extracted.text


def test_chunks_keep_line_breaks():
    [chunk] = chunk_text("Section title\nFirst sentence. Second sentence.\n- A list item", max_chars=500)
    assert chunk == "Section title\nFirst sentence. Second sentence.\n- A list item"


def test_legacy_windows_1256_persian_text_is_decoded():
    # Windows-1256 has no Persian yeh, so old files use the Arabic one; search normalizes it.
    assert extract("old.txt", "سلام دنيا".encode("cp1256")).text == "سلام دنيا"
