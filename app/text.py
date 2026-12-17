"""Text handling: normalization, tokenization and chunking, for English and Persian.

English needs little more than lowercasing. Persian text written on different keyboards
mixes Arabic and Persian code points (ي/ی, ك/ک), Persian, Arabic and Latin digits,
diacritics and the zero-width non-joiner. The same normalization runs on documents and on
questions, so that search matches regardless of how either was typed.
"""

from __future__ import annotations

import re
import unicodedata

_CHAR_MAP = str.maketrans(
    {
        "\u064a": "\u06cc",  # Arabic yeh -> Persian yeh
        "\u0649": "\u06cc",  # Alef maksura -> Persian yeh
        "\u0643": "\u06a9",  # Arabic kaf -> Persian kaf
        "\u0629": "\u0647",  # Teh marbuta -> heh
        "\u0623": "\u0627",  # Alef with hamza above -> alef
        "\u0625": "\u0627",  # Alef with hamza below -> alef
        "\u0671": "\u0627",  # Alef wasla -> alef
        "\u06c0": "\u0647",  # Heh with yeh above -> heh
        **{chr(0x06F0 + i): str(i) for i in range(10)},  # Persian digits
        **{chr(0x0660 + i): str(i) for i in range(10)},  # Arabic-Indic digits
    }
)

# Harakat, tanwin, superscript alef and tatweel carry no meaning for search.
_DIACRITICS = re.compile("[\u064b-\u065f\u0670\u0640]")
_ZWNJ = "\u200c"
_PRESENTATION_FORMS = re.compile("[\ufb50-\ufdff\ufe70-\ufeff]")
_WHITESPACE = re.compile(r"[ \t\u00a0\u200f\u200e]+")
_TOKEN = re.compile(r"[^\W_]+")

# High-frequency function words removed from questions before search, in Persian and English.
# English contractions are split by the tokenizer, so their pieces (s, t, ll, ...) are listed too.
_PERSIAN_STOPWORDS = """
    و در به از که این آن را با برای تا یا هم نیز اما ولی اگر چه چی
    است هست هستند بود بودند شد شده شود می نمی ها های ای یک دیگر خود
    ما من تو شما او آنها ایشان همه هر کدام کجا کی چرا چطور چگونه آیا
    باید نباید میشه میشود کرد کند کنم کنیم کنید شود بر روی پس دارد دارند
"""
_ENGLISH_STOPWORDS = """
    a about above after again against all am an and any are as at be because been before being
    below between both but by can could did do does doing down during each few for from further
    get gets got had has have having he her here hers herself him himself his how i if in into is
    it its itself just many may me might more most much must my myself no nor not now of off on
    once only or other our ours ourselves out over own same shall she should so some such than
    that the their theirs them themselves then there these they this those through to too under
    until up very was we were what when where which while who whom why will with would you your
    yours yourself yourselves s t d ll m re ve
"""
STOPWORDS = frozenset((_PERSIAN_STOPWORDS + _ENGLISH_STOPWORDS).split())


def fix_presentation_forms(text: str) -> str:
    """Map Arabic presentation forms (common in text extracted from PDFs) to base letters."""
    if _PRESENTATION_FORMS.search(text):
        return unicodedata.normalize("NFKC", text)
    return text


def normalize(text: str) -> str:
    """Normalize text for indexing and search (not for display)."""
    text = fix_presentation_forms(text)
    text = text.translate(_CHAR_MAP)
    text = _DIACRITICS.sub("", text)
    # Split on the zero-width non-joiner so that «کتاب‌ها» also matches «کتاب».
    text = text.replace(_ZWNJ, " ")
    text = _WHITESPACE.sub(" ", text)
    return text.lower().strip()


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(normalize(text))


def query_terms(question: str) -> list[str]:
    """Search terms for a question: normalized tokens without stopwords, deduplicated."""
    tokens = tokenize(question)
    terms = [t for t in tokens if t not in STOPWORDS]
    if not terms:
        terms = tokens
    return list(dict.fromkeys(terms))


def clean_for_display(text: str) -> str:
    """Light cleanup that keeps the text readable: presentation forms, stray spaces, blank runs."""
    text = fix_presentation_forms(text).replace("\r\n", "\n").replace("\r", "\n")
    lines = [_WHITESPACE.sub(" ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


_SENTENCE_END = re.compile(r"(?<=[.!?؟؛])\s+")


def _sentences(line: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_END.split(line) if s and s.strip()]


def _hard_split(sentence: str, max_chars: int) -> list[str]:
    """Split an overlong sentence on word boundaries."""
    pieces, current = [], ""
    for word in sentence.split():
        while len(word) > max_chars:  # a single "word" longer than a chunk
            if current:
                pieces.append(current)
                current = ""
            pieces.append(word[:max_chars])
            word = word[max_chars:]
        candidate = f"{current} {word}".strip()
        if len(candidate) > max_chars and current:
            pieces.append(current)
            current = word
        else:
            current = candidate
    if current:
        pieces.append(current)
    return pieces


def chunk_text(text: str, max_chars: int = 900, overlap: int = 150) -> list[str]:
    """Split text into chunks of at most ``max_chars`` characters on sentence boundaries.

    Each chunk after the first starts with the last sentences of the previous one
    (up to ``overlap`` characters), so an answer that spans a boundary is still
    found in one piece.
    """
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    overlap = max(0, min(overlap, max_chars // 2))

    # Units are sentences (or pieces of overlong ones), each marked with whether it
    # starts a line, so chunks keep the document's line breaks: headings, list items.
    units: list[tuple[str, bool]] = []
    for line in clean_for_display(text).split("\n"):
        starts_line = True
        for sentence in _sentences(line):
            for piece in _hard_split(sentence, max_chars) if len(sentence) > max_chars else [sentence]:
                units.append((piece, starts_line))
                starts_line = False

    def join(group: list[tuple[str, bool]]) -> str:
        return "".join(t if i == 0 else ("\n" if new_line else " ") + t for i, (t, new_line) in enumerate(group))

    chunks: list[str] = []
    current: list[tuple[str, bool]] = []
    for unit in units:
        if current and len(join([*current, unit])) > max_chars:
            chunks.append(join(current))
            tail: list[tuple[str, bool]] = []
            for previous in reversed(current):
                if len(join([previous, *tail])) > overlap:
                    break
                tail.insert(0, previous)
            current = tail if len(join([*tail, unit])) <= max_chars else []
        current.append(unit)
    if current:
        chunks.append(join(current))
    return chunks
