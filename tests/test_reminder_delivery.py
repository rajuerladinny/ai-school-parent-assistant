from unittest.mock import patch

import pytest

from scripts.family_reminders import deliver, run


def test_mock_transports(monkeypatch):
    for name, value in {
        "SMTP_HOST": "mail.example.invalid", "SMTP_FROM": "sender@example.invalid",
        "SMTP_USER": "sample", "SMTP_PASSWORD": "fictional", "WA_TOKEN": "fictional",
        "WA_VERSION": "v99.0", "WA_PHONE_ID": "1234", "WA_TEMPLATE": "evening_reminder",
        "WA_LANGUAGE": "en",
    }.items():
        monkeypatch.setenv("SCHOOL_" + name, value)
    with patch("smtplib.SMTP_SSL") as smtp, patch("httpx.post") as post:
        deliver("email", "family@example.invalid")
        message = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
        assert message["To"] == "family@example.invalid"
        assert "daily briefing" in message.get_content()
        post.return_value.json.return_value = {"messages": [{"id": "test"}]}
        deliver("whatsapp", "10000000000")
        payload = post.call_args.kwargs["json"]
        assert payload["template"] == {"name": "evening_reminder", "language": {"code": "en"}}
        assert payload["to"] == "10000000000"
        post.return_value.json.return_value = {}
        with pytest.raises(ValueError):
            deliver("whatsapp", "10000000000")


def test_worker_respects_production_gate(monkeypatch):
    monkeypatch.setenv("SCHOOL_ENV", "production")
    with pytest.raises(RuntimeError):
        run(None, None, {})
