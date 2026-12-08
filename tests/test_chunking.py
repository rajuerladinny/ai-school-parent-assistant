"""Section-aware chunking and extractive answers (no model download needed)."""
from app import rag

HANDBOOK = """# Parent Handbook

## School day

Gates open at 8:00 AM, and registration starts at 8:30 AM. Lessons end at 3:30 PM.

## Library

The library is open from 8:00 AM to 4:00 PM on school days.
"""


def test_markdown_sections_become_separate_chunks_with_headings():
    chunks = rag.chunk_text(HANDBOOK)
    assert chunks == [
        "## School day\nGates open at 8:00 AM, and registration starts at 8:30 AM. Lessons end at 3:30 PM.",
        "## Library\nThe library is open from 8:00 AM to 4:00 PM on school days.",
    ]


def test_plain_title_lines_from_docx_or_pdf_start_sections_and_wrapped_lines_join():
    text = ("Absence\nIf your child is ill, phone the office\nbefore 9 AM each day.\n"
            "Transport\nBuses leave at 8 AM.")
    assert rag.chunk_text(text) == [
        "## Absence\nIf your child is ill, phone the office before 9 AM each day.",
        "## Transport\nBuses leave at 8 AM.",
    ]


def test_line_after_a_heading_is_never_taken_as_another_heading():
    chunks = rag.chunk_text("Fees\nPay by bank transfer\n")
    assert chunks == ["## Fees\nPay by bank transfer"]


def test_short_heading_like_text_is_not_dropped():
    assert rag.chunk_text("School closed Monday") == ["School closed Monday"]


def test_long_sections_split_at_sentences_and_keep_their_heading():
    body = " ".join(f"Rule number {i} applies to every student." for i in range(60))
    chunks = rag.chunk_text("## Rules\n" + body, chunk_size=300)
    assert len(chunks) > 1
    assert all(c.startswith("## Rules\n") and len(c) <= 300 for c in chunks)
    assert all(c.rstrip().endswith(".") for c in chunks)


def test_extractive_answer_quotes_the_top_section_whole(monkeypatch):
    monkeypatch.setattr(rag, "_load", lambda: False)
    passages = [{"text": c} for c in rag.chunk_text(HANDBOOK)]
    answer = rag.extractive_answer("What time does school start?", passages)
    assert answer == "Gates open at 8:00 AM, and registration starts at 8:30 AM. Lessons end at 3:30 PM."
    assert "#" not in answer and "library" not in answer.lower()


def test_extractive_answer_trims_long_sections_to_relevant_sentences_in_order(monkeypatch):
    monkeypatch.setattr(rag, "_load", lambda: False)  # keyword scoring
    filler = " ".join(f"General note number {i} is listed here for reference." for i in range(20))
    text = "## Fees\nFees are due on 10 January. " + filler + " Late fees are charged after 14 days."
    answer = rag.extractive_answer("When are late fees charged?", [{"text": text}], max_chars=200)
    assert "Late fees are charged after 14 days." in answer
    assert len(answer) < len(text)


def test_document_title_followed_by_section_heading_docx_style():
    text = ("Winter Notice\nWinter timings\nSchool starts at 9:00 AM.\n"
            "Holidays\nThe school is closed from 24 December.")
    assert rag.chunk_text(text) == [
        "## Winter timings\nSchool starts at 9:00 AM.",
        "## Holidays\nThe school is closed from 24 December.",
    ]
