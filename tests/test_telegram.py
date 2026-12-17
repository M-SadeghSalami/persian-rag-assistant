from app.integrations import WELCOME

from .conftest import sample_bytes

TELEGRAM = {"telegram_bot_token": "123:abc", "telegram_webhook_secret": "hook-secret"}


def update(text, update_id=1):
    return {
        "update_id": update_id,
        "message": {"message_id": 10, "chat": {"id": 42}, "from": {"username": "ali"}, "text": text},
    }


def test_webhook_rejects_wrong_secret(make_client):
    client = make_client(**TELEGRAM)
    assert client.post("/telegram/webhook/wrong", json=update("hello")).status_code == 404


def test_webhook_is_off_without_a_bot(make_client):
    client = make_client(telegram_webhook_secret="hook-secret")
    assert client.post("/telegram/webhook/hook-secret", json=update("hello")).status_code == 404


def test_start_command_gets_welcome(make_client, recorder):
    client = make_client(**TELEGRAM)
    assert client.post("/telegram/webhook/hook-secret", json=update("/start")).json() == {"ok": True}
    [sent] = recorder.bodies("/bot123:abc/sendMessage")
    assert sent == {"chat_id": 42, "text": WELCOME}


def test_question_gets_answer_with_sources(make_client, fake_llm, recorder):
    client = make_client(llm=fake_llm, telegram_api_base="https://tapi.bale.ai", **TELEGRAM)
    client.post("/api/documents", files={"file": ("policy.md", sample_bytes("leave-and-remote-work-policy.md"))})
    client.post("/telegram/webhook/hook-secret", json=update("How many days of annual leave do I get?"))

    [sent] = recorder.bodies("tapi.bale.ai/bot123:abc/sendMessage")
    assert sent["chat_id"] == 42 and sent["reply_to_message_id"] == 10
    assert sent["text"].startswith(fake_llm.reply)
    assert "Sources:" in sent["text"] and "[1] Leave and remote work policy" in sent["text"]
