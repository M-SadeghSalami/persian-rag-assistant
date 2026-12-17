import itertools

from app.text import chunk_text, normalize, query_terms, tokenize


def test_normalize_unifies_arabic_letters_digits_and_diacritics():
    assert normalize("كتاب‌هاي مُدير ۱۲۳ ٤٥") == "کتاب های مدیر 123 45"


def test_normalize_maps_pdf_presentation_forms():
    # «سلام» as some PDF extractors return it: isolated/final presentation forms.
    assert normalize("\ufeb3\ufee0\ufe8e\ufee1") == "سلام"


def test_tokenize_splits_on_punctuation_and_zwnj():
    assert tokenize("سامانه‌ی منابع‌انسانی، VPN!") == ["سامانه", "ی", "منابع", "انسانی", "vpn"]


def test_query_terms_drop_stopwords_and_duplicates():
    terms = query_terms("سقف مرخصی در سال چند روز است؟ مرخصی")
    assert terms == ["سقف", "مرخصی", "سال", "چند", "روز"]


def test_query_terms_keep_tokens_when_all_are_stopwords():
    assert query_terms("این است") == ["این", "است"]


def test_english_query_terms_are_lowercased_without_stopwords():
    assert query_terms("How many days of annual leave do I get? Annual!") == ["days", "annual", "leave"]
    # Contractions split at the apostrophe; the pieces are stopwords too.
    assert query_terms("What's the doctor's note rule?") == ["doctor", "note", "rule"]


def test_chunks_respect_size_and_overlap():
    sentences = [f"جمله‌ی شماره‌ی {i} درباره‌ی موضوعی مهم در سازمان است." for i in range(60)]
    text = " ".join(sentences)
    chunks = chunk_text(text, max_chars=300, overlap=80)

    assert len(chunks) > 5
    assert all(0 < len(c) <= 300 for c in chunks)
    for sentence in sentences:  # nothing is lost
        assert any(sentence in c for c in chunks)
    for previous, current in itertools.pairwise(chunks):  # neighbours share a sentence
        first_sentence = current.split(".")[0] + "."
        assert first_sentence in previous


def test_chunks_split_overlong_sentences_and_words():
    text = "الف " * 400 + "ب" * 1200
    chunks = chunk_text(text, max_chars=500, overlap=100)
    assert all(len(c) <= 500 for c in chunks)
    assert "".join(chunks).count("ب") >= 1200


def test_chunks_of_empty_text():
    assert chunk_text("  \n\n  ") == []
