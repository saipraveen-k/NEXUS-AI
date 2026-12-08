"""Word text extraction on hand-built .docx files, including hostile ones."""

import io
import zipfile

import pytest

from app.services.docx_text import MAX_XML_BYTES, UnreadableDocumentError, extract_docx_text

NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def _docx(body: str, *, raw_xml: str | None = None, part: str = "word/document.xml") -> bytes:
    xml = raw_xml or f'<?xml version="1.0"?><w:document {NS}><w:body>{body}</w:body></w:document>'
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr(part, xml)
    return buffer.getvalue()


def _p(*runs: str) -> str:
    return (
        "<w:p>"
        + "".join(f"<w:r><w:t xml:space='preserve'>{r}</w:t></w:r>" for r in runs)
        + "</w:p>"
    )


def test_paragraphs_tables_tabs_and_tracked_changes() -> None:
    body = (
        _p("Refund ", "policy")
        + "<w:p><w:r><w:t>Name</w:t><w:tab/><w:t>Value</w:t><w:br/><w:t>Next line</w:t></w:r></w:p>"
        + "<w:p><w:del><w:r><w:delText>removed text</w:delText></w:r></w:del>"
        + "<w:ins><w:r><w:t>inserted text</w:t></w:r></w:ins></w:p>"
        + "<w:tbl><w:tr><w:tc>"
        + _p("Plan")
        + "</w:tc><w:tc>"
        + _p("Price")
        + "</w:tc></w:tr>"
        + "<w:tr><w:tc>"
        + _p("Pro")
        + "</w:tc><w:tc>"
        + _p("49 USD")
        + "</w:tc></w:tr></w:tbl>"
        + "<w:sdt><w:sdtContent>"
        + _p("Inside a content control")
        + "</w:sdtContent></w:sdt>"
    )
    text = extract_docx_text(_docx(body))
    assert text.splitlines() == [
        "Refund policy",
        "Name\tValue",
        "Next line",
        "inserted text",
        "Plan | Price",
        "Pro | 49 USD",
        "",
        "Inside a content control",
    ]
    assert "removed text" not in text


def test_not_a_word_file() -> None:
    with pytest.raises(UnreadableDocumentError, match=r"\.docx"):
        extract_docx_text(b"\xd0\xcf\x11\xe0 legacy .doc")
    with pytest.raises(UnreadableDocumentError, match="no Word document body"):
        extract_docx_text(_docx("", part="word/other.xml"))
    with pytest.raises(UnreadableDocumentError, match="damaged"):
        extract_docx_text(_docx("", raw_xml="<w:document"))


def test_entities_and_doctypes_are_refused() -> None:
    bomb = (
        '<?xml version="1.0"?><!DOCTYPE d [<!ENTITY a "aaaaaaaaaa">'
        '<!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]>'
        f"<w:document {NS}><w:body><w:p><w:r><w:t>&b;</w:t></w:r></w:p></w:body></w:document>"
    )
    with pytest.raises(UnreadableDocumentError, match="document type declaration"):
        extract_docx_text(_docx("", raw_xml=bomb))


def test_zip_bombs_are_refused() -> None:
    padding = "<w:p/>" * (MAX_XML_BYTES // 6 + 10)  # > 20 MB of XML, compresses to ~20 KB
    raw = _docx(padding)
    assert len(raw) < 200_000
    with pytest.raises(UnreadableDocumentError, match="too large"):
        extract_docx_text(raw)
