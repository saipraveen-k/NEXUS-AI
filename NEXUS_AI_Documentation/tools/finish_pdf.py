"""Post-process a printed book PDF.

    python tools/finish_pdf.py pages  in.pdf pages.json
        Write {element id: page number} from the PDF's named destinations.
    python tools/finish_pdf.py finish in.pdf out.pdf meta.json "Running title"
        Add running headers (current chapter) and footers (page numbers), set metadata.

Headers and footers are drawn with reportlab and merged onto each page with pypdf, so the
links, bookmarks and tagged structure produced by Chrome are kept.
"""

from __future__ import annotations

import io
import json
import re
import sys

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


NAVY = HexColor("#0B1026")
MUTED = HexColor("#6B7085")
VIOLET = HexColor("#7C3AED")
LINE = HexColor("#D9DCE5")
MM = 72 / 25.4


def dest_pages(reader: PdfReader) -> dict[str, int]:
    out = {}
    for name, dest in reader.named_destinations.items():
        try:
            out[name.lstrip("/")] = reader.get_destination_page_number(dest) + 1
        except Exception:
            pass
    return out


def draw_furniture(c, w: float, h: float, left: str, right: str, num: int, foot_left: str) -> None:
    margin = 19 * MM if w < h else 16 * MM
    c.setStrokeColor(LINE)
    c.setLineWidth(0.6)
    c.line(margin, h - 14 * MM, w - margin, h - 14 * MM)
    c.setFont("Helvetica-Bold", 7.6)
    c.setFillColor(NAVY)
    c.drawString(margin, h - 12.2 * MM, left)
    c.setFont("Helvetica", 7.6)
    c.setFillColor(MUTED)
    if right:
        c.drawRightString(w - margin, h - 12.2 * MM, right)
    c.line(margin, 13.5 * MM, w - margin, 13.5 * MM)
    c.setFont("Helvetica", 7.4)
    c.drawString(margin, 9.5 * MM, foot_left)
    c.setFont("Helvetica-Bold", 8.4)
    c.setFillColor(VIOLET)
    c.drawRightString(w - margin, 9.3 * MM, str(num))


def stamp(writer: PdfWriter, ov: PdfReader, plan: list[int]) -> None:
    """Append each overlay page's drawing as an extra content stream.

    The page's own (compressed) content streams are left untouched, so the file does not grow the
    way pypdf's merge_page makes it grow. The overlay uses base-14 fonts, added once as /NX* names.
    """
    fonts: dict[str, object] = {}
    for i in plan:
        ovp = ov.pages[i - 1]
        data = ovp.get_contents().get_data()
        for name, fref in ovp["/Resources"]["/Font"].items():
            f = fref.get_object()
            base = str(f["/BaseFont"])
            new = "/NX" + base.strip("/").replace("-", "")
            if new not in fonts:
                fd = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                                       NameObject("/BaseFont"): NameObject(base), NameObject("/Encoding"): NameObject("/WinAnsiEncoding")})
                fonts[new] = writer._add_object(fd)
            data = re.sub(re.escape(name.encode()) + rb"(?=\s)", new.encode(), data)
        page = writer.pages[i - 1]
        head = DecodedStreamObject()
        head.set_data(b"q\n")
        tail = DecodedStreamObject()
        tail.set_data(b"\nQ\n" + data)
        head_ref = writer._add_object(head.flate_encode())
        tail_ref = writer._add_object(tail.flate_encode())
        raw = page.raw_get("/Contents")
        resolved = raw.get_object()
        items = list(resolved) if isinstance(resolved, ArrayObject) else [raw]
        page[NameObject("/Contents")] = ArrayObject([head_ref] + items + [tail_ref])
        res = page["/Resources"].get_object()
        if "/Font" not in res:
            res[NameObject("/Font")] = DictionaryObject()
        fdict = res["/Font"].get_object()
        for k, ref in fonts.items():
            fdict[NameObject(k)] = ref


def finish(inp: str, out: str, meta_path: str, running: str) -> None:
    reader = PdfReader(inp)
    meta = json.loads(open(meta_path, encoding="utf-8").read())
    pages = dest_pages(reader)
    n = len(reader.pages)
    # starts of units -> label/title for the running header
    starts = []
    for u in meta.get("units", []):
        p = pages.get(u["id"])
        if p:
            starts.append((p, u))
    starts.sort(key=lambda x: x[0])
    first_numbered = meta.get("first_numbered", 3)
    skip = set(meta.get("skip_pages", []))
    unit_first = {p for p, _ in starts}
    # one overlay document for all pages, so the header font is embedded once
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    plan = []
    for i, page in enumerate(reader.pages, start=1):
        w, h = float(page.mediabox.width), float(page.mediabox.height)
        c.setPageSize((w, h))
        if i >= first_numbered and i not in skip:
            cur = None
            for p, u in starts:
                if p <= i:
                    cur = u
            right = "" if i in unit_first else (f'{cur["label"]} · {cur["title"]}' if cur else "")
            draw_furniture(c, w, h, running, right, i, meta.get("footer", ""))
            plan.append(i)
        c.showPage()
    c.save()
    buf.seek(0)
    ov = PdfReader(buf)
    writer = PdfWriter(clone_from=reader)
    stamp(writer, ov, plan)
    writer.add_metadata({
        "/Title": meta.get("title", running),
        "/Author": meta.get("author", "NEXUS AI documentation"),
        "/Subject": meta.get("subject", ""),
        "/Keywords": meta.get("keywords", ""),
        "/Creator": "NEXUS AI documentation build (Chrome + pypdf)",
    })
    writer.page_mode = "/UseOutlines"
    with open(out, "wb") as fh:
        writer.write(fh)
    print("finished", out, n, "pages")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "pages":
        r = PdfReader(sys.argv[2])
        d = dest_pages(r)
        d["_total"] = len(r.pages)
        open(sys.argv[3], "w", encoding="utf-8").write(json.dumps(d, indent=0))
        print(len(d) - 1, "destinations;", len(r.pages), "pages")
    elif cmd == "finish":
        finish(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
