"""Text from PDF files with pypdf.

Uploads are untrusted, so:
* pypdf's own decompression limits apply (``LimitReachedError``), and parsing stops after
  ``MAX_PAGES`` pages or ``MAX_TEXT_CHARS`` characters;
* any parsing failure becomes a clear "can't read this PDF" error, never a 500;
* password-protected PDFs are refused unless they open with an empty password (common for
  "permissions-only" encryption);
* a PDF with no text layer (a scan) is refused with that reason. There is no OCR, so nothing is
  guessed from images.

Extraction is CPU-bound; callers run it in a worker thread.
"""

import io
import logging

from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError, LimitReachedError, PyPdfError

from app.core.errors import AppError

PDF_TYPE = "application/pdf"
MAX_PAGES = 500
MAX_TEXT_CHARS = 2_000_000


class UnreadablePdfError(AppError):
    status_code = 422
    code = "unreadable_document"


def extract_pdf_text(raw: bytes) -> str:
    if not raw.lstrip()[:5] == b"%PDF-":
        raise UnreadablePdfError("This isn't a PDF file.")
    # pypdf logs warnings for every malformed object; keep untrusted noise out of our logs.
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    try:
        reader = PdfReader(io.BytesIO(raw))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except (FileNotDecryptedError, PyPdfError, NotImplementedError) as exc:
                raise UnreadablePdfError(
                    "This PDF is password-protected. Remove the password and upload it again."
                ) from exc
        pages: list[str] = []
        total = 0
        for index, page in enumerate(reader.pages):
            if index >= MAX_PAGES:
                break
            text = page.extract_text() or ""
            pages.append(text.strip())
            total += len(text)
            if total >= MAX_TEXT_CHARS:
                break
    except UnreadablePdfError:
        raise
    except FileNotDecryptedError as exc:
        raise UnreadablePdfError(
            "This PDF is password-protected. Remove the password and upload it again."
        ) from exc
    except LimitReachedError as exc:
        raise UnreadablePdfError("This PDF is too large to read.") from exc
    except Exception as exc:  # pypdf raises many types for malformed input
        raise UnreadablePdfError(
            "This PDF is damaged or uses features that can't be read."
        ) from exc
    text = "\n\n".join(p for p in pages if p)
    if not text.strip():
        raise UnreadablePdfError(
            "This PDF has no text layer (it may be a scan). Text recognition (OCR) isn't "
            "available, so paste the text instead."
        )
    return text[:MAX_TEXT_CHARS]
