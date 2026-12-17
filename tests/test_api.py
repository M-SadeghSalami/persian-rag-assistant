import io

from docx import Document as DocxDocument

from app.llm import LLMError

from .conftest import FakeLLM, sample_bytes

POLICY = "leave-and-remote-work-policy.md"


def upload(client, name=POLICY, data=None, headers=None):
    data = data if data is not None else sample_bytes(name)
    return client.post("/api/documents", files={"file": (name, data)}, headers=headers or {})


def test_health_reports_configuration(make_client):
    body = make_client(llm=FakeLLM()).get("/api/health").json()
    assert body["status"] == "ok" and body["model"] == "fake-model" and body["hybrid_search"] is False


def test_upload_list_ask_and_delete(make_client, fake_llm):
    client = make_client(llm=fake_llm)

    created = upload(client)
    assert created.status_code == 201
    doc = created.json()
    assert doc["title"] == "Leave and remote work policy" and doc["chunks"] > 1

    assert [d["id"] for d in client.get("/api/documents").json()] == [doc["id"]]

    answer = client.post("/api/ask", json={"question": "How many days of annual leave do I get?"}).json()
    assert answer["answer"] == fake_llm.reply
    assert answer["sources"][0]["index"] == 1
    assert answer["sources"][0]["doc_id"] == doc["id"]

    assert client.delete(f"/api/documents/{doc['id']}").status_code == 204
    assert client.delete(f"/api/documents/{doc['id']}").status_code == 404
    assert client.get("/api/documents").json() == []


def test_upload_docx(make_client):
    document = DocxDocument()
    document.add_paragraph("Employees may work remotely up to two days a week.")
    buffer = io.BytesIO()
    document.save(buffer)

    client = make_client()
    assert upload(client, "policy.docx", buffer.getvalue()).status_code == 201
    answer = client.post("/api/ask", json={"question": "remote work"}).json()
    assert "two days a week" in answer["sources"][0]["text"]


def test_upload_rejects_bad_files(make_client):
    client = make_client(max_upload_mb=1)
    assert upload(client, "image.png", b"\x89PNG").status_code == 415
    assert upload(client, "empty.txt", b"   ").status_code == 422
    assert upload(client, "big.txt", b"a " * 600_000).status_code == 413


def test_api_key_protects_everything_but_health(make_client):
    client = make_client(api_key="s3cret")
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/documents", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/api/documents", headers={"X-API-Key": "s3cret"}).status_code == 200
    assert upload(client).status_code == 401


def test_question_validation(make_client):
    client = make_client()
    assert client.post("/api/ask", json={"question": ""}).status_code == 422
    assert client.post("/api/ask", json={"question": "x" * 2001}).status_code == 422


def test_model_errors_become_502(make_client):
    class BrokenLLM(FakeLLM):
        async def complete(self, system, user):
            raise LLMError("The language model service returned an error. Try again.")

    client = make_client(llm=BrokenLLM())
    upload(client)
    response = client.post("/api/ask", json={"question": "annual leave"})
    assert response.status_code == 502
    assert "language model" in response.json()["detail"]


def test_answers_are_posted_to_the_outbound_webhook(make_client, fake_llm, recorder):
    client = make_client(
        llm=fake_llm, outbound_webhook_url="https://n8n.example.com/webhook/qa", outbound_webhook_secret="hook"
    )
    upload(client)
    client.post("/api/ask", json={"question": "How many days of annual leave do I get?"})

    [event] = recorder.bodies("n8n.example.com")
    assert event["event"] == "question.answered" and event["channel"] == "api"
    assert event["question"] == "How many days of annual leave do I get?" and event["answer"] == fake_llm.reply
    assert recorder.requests[-1].headers["X-Webhook-Secret"] == "hook"


def test_web_ui_is_served(make_client):
    page = make_client().get("/")
    assert page.status_code == 200
    assert '<html lang="en" dir="ltr">' in page.text and "Document assistant" in page.text


def test_damaged_office_files_are_rejected_cleanly(make_client):
    client = make_client()
    assert upload(client, "broken.docx", b"not a zip file").status_code == 422
    assert upload(client, "broken.pdf", b"%PDF-1.7 garbage").status_code == 422
