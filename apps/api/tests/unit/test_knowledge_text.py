import pytest

from app.services.knowledge import (
    MAX_DOCUMENT_BYTES,
    DocumentTooLargeError,
    UnsupportedDocumentError,
    chunk_text,
    decode_text,
    detect_type,
    to_plain_text,
)


def test_detect_type() -> None:
    assert detect_type("Notes.MD") == "text/markdown"
    assert detect_type("a/b/data.csv") == "text/csv"
    assert detect_type("Letter.DOCX").endswith("wordprocessingml.document")
    assert detect_type("report.PDF") == "application/pdf"
    for name in ("deck.pptx", "letter.doc", "noextension"):
        with pytest.raises(UnsupportedDocumentError):
            detect_type(name)


def test_decode_text() -> None:
    assert decode_text("﻿hello".encode()) == "hello"
    with pytest.raises(UnsupportedDocumentError):
        decode_text(b"abc\x00def")
    with pytest.raises(UnsupportedDocumentError):
        decode_text("café".encode("latin-1"))
    with pytest.raises(DocumentTooLargeError):
        decode_text(b"a" * (MAX_DOCUMENT_BYTES + 1))


def test_to_plain_text_strips_html_and_normalizes() -> None:
    html = "<style>p{}</style><p>Tom &amp; Jerry</p><script>evil()</script>"
    assert to_plain_text(html, "text/html") == "Tom & Jerry"
    assert to_plain_text("a  \r\n\r\n\r\n\r\nb", "text/plain") == "a\n\nb"


def test_chunk_text_keeps_paragraphs_and_limits_size() -> None:
    assert chunk_text("One.\n\nTwo.") == ["One.\n\nTwo."]
    long = " ".join(["word"] * 1_000)  # one paragraph with no sentence breaks
    chunks = chunk_text(long, size=200)
    assert all(len(c) <= 200 for c in chunks)
    assert " ".join(chunks).split() == long.split()
    sentences = "First sentence here. " * 30
    assert all(len(c) <= 120 for c in chunk_text(sentences, size=120))
    assert chunk_text("   \n\n  ") == []


def test_format_minor_uses_currency_exponent() -> None:
    from app.schemas.crm import format_minor

    assert format_minor(123_450, "USD") == "1234.50"
    assert format_minor(5, "EUR") == "0.05"
    assert format_minor(1500, "JPY") == "1500"
    assert format_minor(1_234_567, "KWD") == "1234.567"
