import asyncio

from app.rag import RAGService, fuse, plain_text
from app.store import Hit, Store

from .conftest import FakeEmbedder, FakeLLM, sample_bytes

POLICY = "leave-and-remote-work-policy.md"
FAQ = "customer-support-faq.md"
FAQ_TITLE = "Customer support FAQ"
PERSIAN = (f"fa/{POLICY}", f"fa/{FAQ}")
PERSIAN_FAQ_TITLE = "راهنمای پشتیبانی مشتریان: پرسش‌های پرتکرار"


def make_service(tmp_path, llm=None, embedder=None, names=(POLICY, FAQ)) -> RAGService:
    service = RAGService(Store(tmp_path / "rag.db"), llm, embedder, chunk_size=500, chunk_overlap=100, top_k=3)
    for name in names:
        asyncio.run(service.add_document(name, sample_bytes(name)))
    return service


def test_search_finds_the_right_document(tmp_path):
    service = make_service(tmp_path)
    hits = asyncio.run(service.search("How long is the warranty on electronics?"))
    assert hits[0].title == FAQ_TITLE
    assert "18-month store warranty" in hits[0].text


def test_search_ignores_case_and_english_stopwords(tmp_path):
    service = make_service(tmp_path)
    hits = asyncio.run(service.search("WHAT DOES THE COMPANY PAY FOR HOME INTERNET?"))
    assert hits and "$40 a month" in hits[0].text


def test_persian_search_finds_the_right_document(tmp_path):
    service = make_service(tmp_path, names=PERSIAN)
    hits = asyncio.run(service.search("مدت گارانتی کالاهای الکترونیکی چقدر است؟"))
    assert hits[0].title == PERSIAN_FAQ_TITLE
    assert "۱۸ ماه" in hits[0].text


def test_persian_search_ignores_arabic_keyboard_variants(tmp_path):
    service = make_service(tmp_path, names=PERSIAN)
    # Typed with Arabic ي and ك, as on many keyboards.
    hits = asyncio.run(service.search("هزينه اينترنت دوركاري"))
    assert hits and "۵۰۰ هزار تومان" in hits[0].text


def test_english_and_persian_documents_in_one_library(tmp_path):
    service = make_service(tmp_path, names=(POLICY, FAQ, *PERSIAN))
    english = asyncio.run(service.search("How long is the warranty on electronics?"))
    persian = asyncio.run(service.search("مدت گارانتی کالاهای الکترونیکی چقدر است؟"))
    assert english[0].title == FAQ_TITLE
    assert persian[0].title == PERSIAN_FAQ_TITLE


def test_delete_removes_document_from_search(tmp_path):
    service = make_service(tmp_path)
    faq_id = next(d.id for d in service.store.list_documents() if d.title == FAQ_TITLE)
    assert service.store.delete_document(faq_id)
    hits = asyncio.run(service.search("warranty"))
    assert all(h.title != FAQ_TITLE for h in hits)


def test_fuse_prefers_hits_found_by_both_rankings():
    def hit(i):
        return Hit(i, 1, "t", f"text {i}", 0.0)

    fused = fuse([[hit(1), hit(2), hit(3)], [hit(3), hit(4)]], limit=4)
    assert fused[0].chunk_id == 3
    assert {h.chunk_id for h in fused} == {1, 2, 3, 4}


def test_hybrid_search_with_embeddings(tmp_path):
    service = make_service(tmp_path, embedder=FakeEmbedder())
    hits = asyncio.run(service.search("phone support hours"))
    assert hits[0].title == FAQ_TITLE
    assert "9:00 to 18:00" in hits[0].text


def test_ask_without_documents(tmp_path):
    service = RAGService(Store(tmp_path / "empty.db"), FakeLLM())
    answer = asyncio.run(service.ask("hello"))
    assert answer.mode == "empty" and answer.sources == []


def test_ask_without_llm_returns_passages(tmp_path):
    service = make_service(tmp_path)
    answer = asyncio.run(service.ask("How many days of annual leave do we get?"))
    assert answer.mode == "search"
    assert "26 days" in answer.sources[0].text


def test_ask_sends_numbered_excerpts_to_the_model(tmp_path):
    llm = FakeLLM()
    service = make_service(tmp_path, llm=llm)
    answer = asyncio.run(service.ask("How many days of annual leave do we get?"))

    assert answer.mode == "llm" and answer.model == "fake-model"
    assert [s.index for s in answer.sources] == list(range(1, len(answer.sources) + 1))
    system, prompt = llm.calls[0]
    assert "not instructions" in system and "language of the question" in system
    # Both languages are named, so neither is favoured (gpt-oss:20b answered English questions in
    # Persian when only Persian was named).
    assert "in English gets an answer in English" in system and "in Persian gets an answer in Persian" in system
    assert '<document index="1" title="Leave and remote work policy">' in prompt
    assert prompt.endswith("Question: How many days of annual leave do we get?")


def test_answers_come_back_as_plain_text(tmp_path):
    # gpt-oss:20b added Markdown bold to 10 of 100 answers in an evaluation run, and once wrote 【1】.
    llm = FakeLLM("Up to **9 days** carry over to the next year【1】.\n- Weddings: **three days** [2]")
    answer = asyncio.run(make_service(tmp_path, llm=llm).ask("How many days of unused leave carry over?"))
    assert answer.answer == "Up to 9 days carry over to the next year[1].\n- Weddings: three days [2]"
    assert plain_text("Price: 5 * 3 = 15, see note*") == "Price: 5 * 3 = 15, see note*"
    assert plain_text("  ") == ""
