"""Offline language checks. No live model or microphone required."""
import json
from unittest.mock import patch

import pytest

from app.circular_extract import review_draft, suggestions


@pytest.mark.parametrize("language,line", [
    ("Hindi", "पानी की बोतल लाएँ।"),
    ("Telugu", "నీటి సీసా తీసుకురండి."),
    ("Kannada", "ನೀರಿನ ಬಾಟಲಿ ತನ್ನಿ."),
])
def test_action_and_translation(language, line, monkeypatch):
    source = "Bring water on 12/01/2027. Pay ₹500."
    assert suggestions("Notice\n" + line + "\n" + line)["tasks"] == [line]
    monkeypatch.setenv("SCHOOL_CIRCULAR_OLLAMA", "1")
    with patch("httpx.post") as post:
        def preview(candidate):
            post.return_value.json.return_value = {"response": json.dumps({
                "translation": candidate, "tasks": [source, "Invented"]})}
            return review_draft(source, language)
        good = line + " 12/01/2027 ₹500"
        assert preview(good)["translation"] == language + "\n" + good
        for bad in [source, line, good.replace("500", "5000"), good.replace("12/01", "01/12")]:
            draft = preview(bad)
            assert draft["translation"] == ""
            assert draft["translation_warning"]
            assert draft["tasks"] == [source]
            assert draft["source"] == source


def test_local_digits():
    from app.circular_extract import translation_issue
    assert not translation_issue("Pay ₹500", "Hindi", "₹५०० जमा करें")
    assert translation_issue("Pay ₹500", "Hindi", "₹५०१ जमा करें")
