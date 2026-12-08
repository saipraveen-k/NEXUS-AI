"""PDF text extraction on generated PDFs, including scans, encrypted and broken files."""

import io

import pytest
from pypdf import PdfReader, PdfWriter

from app.services.pdf_text import UnreadablePdfError, extract_pdf_text
from tests.pdf_builder import blank_pdf, text_pdf


def test_text_from_every_page() -> None:
    text = extract_pdf_text(text_pdf("Refund policy (2026)", "Refunds take 14 days."))
    assert text.splitlines()[0] == "Refund policy (2026)"
    assert "Refunds take 14 days." in text


def test_scans_without_text_are_refused_honestly() -> None:
    with pytest.raises(UnreadablePdfError, match="no text layer"):
        extract_pdf_text(blank_pdf())


def test_not_a_pdf_and_damaged_pdfs() -> None:
    with pytest.raises(UnreadablePdfError, match="isn't a PDF"):
        extract_pdf_text(b"hello")
    with pytest.raises(UnreadablePdfError):
        extract_pdf_text(b"%PDF-1.7\n1 0 obj << /Type /Catalog /Pages 9 0 R >> garbage")


def _encrypted(user_password: str) -> bytes:
    writer = PdfWriter()
    for page in PdfReader(io.BytesIO(text_pdf("Top secret plan"))).pages:
        writer.add_page(page)
    writer.encrypt(user_password=user_password, owner_password="owner", algorithm="AES-128")
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_password_protected_pdfs() -> None:
    with pytest.raises(UnreadablePdfError, match="password-protected"):
        extract_pdf_text(_encrypted("secret"))
    # Encrypted only to restrict permissions (empty open password): readable.
    assert "Top secret plan" in extract_pdf_text(_encrypted(""))
