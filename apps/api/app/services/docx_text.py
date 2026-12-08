"""Text from Word (.docx) files, using only the standard library.

A .docx is a zip of XML parts; the body text is in ``word/document.xml``. Uploads are
untrusted, so:
* the file must be a real zip with that part, and the part's declared and actual size are
  capped (no zip bombs);
* the XML is parsed with expat, which never fetches external entities and limits entity
  expansion; a document type declaration (DTD) is refused outright;
* only text is kept: paragraphs become lines, table cells are separated by `` | ``, tabs and
  line breaks are kept. Images, macros, comments and tracked deletions are ignored.
"""

import io
import zipfile
from xml.etree import ElementTree

from app.core.errors import AppError

DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX_XML_BYTES = 20 * 1024 * 1024
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class UnreadableDocumentError(AppError):
    status_code = 422
    code = "unreadable_document"


def _read_body_xml(raw: bytes) -> bytes:
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise UnreadableDocumentError(
            "This isn't a valid Word file. Older .doc files need saving as .docx first."
        ) from exc
    with archive:
        try:
            info = archive.getinfo("word/document.xml")
        except KeyError as exc:
            raise UnreadableDocumentError("This file has no Word document body.") from exc
        if info.file_size > MAX_XML_BYTES:
            raise UnreadableDocumentError("This Word file's text is too large to read.")
        try:
            with archive.open(info) as part:
                data = part.read(MAX_XML_BYTES + 1)  # don't trust the declared size
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError) as exc:
            # RuntimeError: encrypted; NotImplementedError: unsupported compression.
            raise UnreadableDocumentError(
                "This Word file couldn't be opened (it may be password-protected)."
            ) from exc
    if len(data) > MAX_XML_BYTES:
        raise UnreadableDocumentError("This Word file's text is too large to read.")
    return data


def _paragraph_text(paragraph: ElementTree.Element) -> str:
    parts: list[str] = []
    for node in paragraph.iter():
        if node.tag == f"{_W}delText":  # tracked deletion: not part of the current text
            continue
        if node.tag == f"{_W}t" and node.text:
            parts.append(node.text)
        elif node.tag == f"{_W}tab":
            parts.append("\t")
        elif node.tag in (f"{_W}br", f"{_W}cr"):
            parts.append("\n")
    return "".join(parts)


def _block_text(element: ElementTree.Element, lines: list[str]) -> None:
    for child in element:
        if child.tag == f"{_W}p":
            lines.append(_paragraph_text(child))
        elif child.tag == f"{_W}tbl":
            for row in child.iter(f"{_W}tr"):
                cells = []
                for cell in row.findall(f"{_W}tc"):
                    cell_lines: list[str] = []
                    _block_text(cell, cell_lines)
                    cells.append(" ".join(line for line in cell_lines if line.strip()))
                lines.append(" | ".join(cells))
            lines.append("")
        elif child.tag in (f"{_W}sdt", f"{_W}sdtContent", f"{_W}customXml"):
            _block_text(child, lines)  # content controls wrap ordinary paragraphs


def extract_docx_text(raw: bytes) -> str:
    data = _read_body_xml(raw)
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:  # XML keywords are case-sensitive
        raise UnreadableDocumentError("This Word file contains a document type declaration.")
    try:
        root = ElementTree.fromstring(data)  # noqa: S314 - DTDs refused above; expat, no fetch
    except ElementTree.ParseError as exc:
        raise UnreadableDocumentError("This Word file is damaged.") from exc
    body = root.find(f"{_W}body")
    if body is None:
        raise UnreadableDocumentError("This file has no Word document body.")
    lines: list[str] = []
    _block_text(body, lines)
    return "\n".join(lines)
