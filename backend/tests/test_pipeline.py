"""Unit tests for PaperCheck Local backend pipeline (without downloading weights)."""

from fastapi.testclient import TestClient

from app.chunker import aggregate_chunk_probabilities, build_scoring_plan, chunk_text
from app.cleaner import clean_document, strip_references_section
from app.detector import classify_probability
from app.main import app, detector
from app.parser import parse_document


def test_clean_document_normalizes_and_strips_references():
    raw = (
        "Introduction\n"
        "This is a hyphen-\nated word with ﬁlters and “curly quotes.”\n"
        "We compare English-\nto-German models and sequence-\naligned representations "
        "across multiple disciplines and methodologies.\n\n"
        "Acknowledgements\n"
        "We thank our colleagues.\n\n"
        "References\n"
        "[1] Smith, J. (2021). Example paper.\n"
    )
    cleaned, stripped = clean_document(raw, strip_references=True)
    assert stripped is True
    assert "hyphenated" in cleaned
    assert "English-to-German" in cleaned
    assert "sequence-aligned" in cleaned
    assert "filters" in cleaned
    assert '"curly quotes."' in cleaned
    assert "We thank our colleagues." not in cleaned
    assert "Smith, J." not in cleaned


def test_strip_references_ignores_early_mention():
    raw = "References to prior work are common.\n\n" + ("word " * 80)
    _, stripped = strip_references_section(raw)
    assert stripped is False


def test_chunk_text_targets_220_to_300_words_and_skips_short():
    long_para = " ".join(
        f"Sentence number {i} provides empirical evidence for our hypothesis in this study."
        for i in range(1, 55)
    )
    chunks = chunk_text(long_para)
    assert len(chunks) >= 2
    assert all(not c.is_skipped for c in chunks[:-1])

    short_chunks = chunk_text("Too short to score reliably.")
    assert len(short_chunks) == 1
    assert short_chunks[0].is_skipped is True


def test_section_aware_overlapping_windows():
    text = (
        "1 Introduction\n\n"
        + " ".join(
            f"Intro sentence {i} establishes motivation for the transformer architecture."
            for i in range(1, 35)
        )
        + "\n\n2 Background\n\n"
        + " ".join(
            f"Background sentence {i} surveys convolutional and recurrent neural networks."
            for i in range(1, 35)
        )
    )
    plan = build_scoring_plan(text)
    assert len(plan.chunks) >= 2
    assert plan.chunks[0].section == "1 Introduction"
    assert plan.chunks[-1].section == "2 Background"
    assert len(plan.windows) >= len(plan.chunks)

    probs = [0.85 for _ in plan.windows]
    agg = aggregate_chunk_probabilities(plan, probs)
    assert all(abs(agg[c.id] - 0.85) < 1e-4 for c in plan.chunks if not c.is_skipped)


def test_classify_probability_tiers():
    assert classify_probability(0.42, 0.90) == "low_signal"
    assert classify_probability(0.75, 0.90) == "inconclusive"
    assert classify_probability(0.90, 0.90) == "review_recommended"


def test_parse_txt():
    content = b"Sample academic abstract for testing."
    assert parse_document(content, "draft.txt") == "Sample academic abstract for testing."


def test_api_analyze_and_analyze_text_with_mocked_detector(monkeypatch):
    monkeypatch.setattr(detector, "tokenizer", object())
    monkeypatch.setattr(detector, "model", object())
    monkeypatch.setattr(
        detector,
        "predict_probabilities",
        lambda texts, max_len=768: [0.94 for _ in texts],
    )

    body = " ".join(
        f"This empirical study examines statistical pattern {i} in academic prose."
        for i in range(1, 30)
    )
    client = TestClient(app)

    resp = client.post(
        "/api/analyze",
        files={"file": ("paper.txt", body.encode("utf-8"), "text/plain")},
        data={"threshold": "0.90", "strip_references": "true"},
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["filename"] == "paper.txt"
    assert payload["flagged_word_percentage"] == 100.0
    assert payload["chunks"][0]["status"] == "review_recommended"
    assert "PaperCheck Local" in payload["markdown_report"]

    text_resp = client.post(
        "/api/analyze-text",
        json={
            "text": body,
            "title": "Draft Section",
            "threshold": 0.90,
            "strip_references": True,
        },
    )
    assert text_resp.status_code == 200
    assert text_resp.json()["filename"] == "Draft Section"
