"""Build the NEXUS AI books as print-ready HTML (then printed to PDF by tools/print_pdf.mjs).

Usage:
    python tools/build_book.py book      [pages.json]   -> build/book.html
    python tools/build_book.py atlas     [pages.json]   -> build/atlas.html
    python tools/build_book.py research  [pages.json]   -> build/research.html

pages.json (optional) maps element ids to page numbers, produced by tools/finish_pdf.py from a
first print. It fills the page numbers of the table of contents and the lists of figures/tables.

Markup conventions in chapters/*.md:
  ![Caption. Source: ...](../diagrams/svg/NAME.svg "Short title")   figure (standalone line)
  [[fig:NAME]] / [[fignum:NAME]]                                    figure cross-reference
  Table: Title                                                      caption of the next table
  [E12] [E1–E42] [E1-E4]                                            citations to Appendix K
  > **Internal evidence.** / **External evidence.** / **Analysis...**   callouts
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

import mistune

DOC = Path(__file__).resolve().parent.parent
CH = DOC / "chapters"
BUILD = DOC / "build"
BUILD.mkdir(exist_ok=True)

VERSION = "1.0"
DATE = "9 December 2026"
ISO_DATE = "2026-12-09"
BOOK_TITLE = "NEXUS AI"
BOOK_SUB = "Complete Research and Technical Documentation"

PARTS = [
    ("I", "Introduction and Vision", [1, 2, 3]),
    ("II", "System Architecture", [4, 5]),
    ("III", "The Agentic AI System", [6, 7, 8, 9]),
    ("IV", "Autonomous Work and Governance", [10, 11, 12]),
    ("V", "Business Modules", [13, 14, 15, 16, 17, 18, 19, 20, 21]),
    ("VI", "Data", [22]),
    ("VII", "Security", [23, 24]),
    ("VIII", "Integrations", [25]),
    ("IX", "Innovation and Research", [26, 27, 28]),
    ("X", "Applications", [29, 30]),
    ("XI", "Technology and Implementation", [31, 32, 33]),
    ("XII", "Deployment and Operations", [34, 35]),
    ("XIII", "Business", [36, 37, 38]),
    ("XIV", "Status and Roadmap", [39, 40, 41]),
    ("XV", "Case Studies and Conclusion", [42, 43]),
]
PART_OF = {n: p for p in PARTS for n in p[2]}

LANDSCAPE_MIN_W, LANDSCAPE_MIN_R = 1700, 1.4

md = mistune.create_markdown(escape=False, plugins=["table", "strikethrough"])


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def inline(s: str) -> str:
    """Render a short markdown fragment (captions) to inline HTML."""
    out = md(s).strip()
    if out.startswith("<p>") and out.endswith("</p>"):
        out = out[3:-4]
    return out


def strip_tags(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s))


def svg_size(path: Path) -> tuple[float, float]:
    t = path.read_text(encoding="utf-8", errors="ignore")[:4000]
    m = re.search(r'viewBox="[\d.\-]+ [\d.\-]+ ([\d.]+) ([\d.]+)"', t)
    return (float(m.group(1)), float(m.group(2))) if m else (800.0, 600.0)


# ----------------------------------------------------------------------------- model
class Unit:
    """A chapter or appendix."""

    def __init__(self, path: Path):
        self.path = path
        self.text = path.read_text(encoding="utf-8")
        first = self.text.splitlines()[0]
        self.raw_title = first.lstrip("# ").strip()
        stem = path.stem
        if stem[0] == "9":
            letter = re.match(r"9[0-9a-z]-appendix-([a-z])", stem).group(1).upper()
            self.kind, self.key = "appendix", letter
            self.title = re.sub(r"^Appendix [A-Z] — ", "", self.raw_title)
            self.id = f"app-{letter}"
            self.label = f"Appendix {letter}"
        else:
            n = int(stem[:2])
            self.kind, self.key = "chapter", str(n)
            self.title = self.raw_title
            self.id = f"ch-{n}"
            self.label = f"Chapter {n}"
        self.figures: list[dict] = []
        self.tables: list[dict] = []
        self.sections: list[dict] = []


def load_units() -> list[Unit]:
    files = sorted(p for p in CH.glob("*.md"))
    units = [Unit(p) for p in files]
    chapters = [u for u in units if u.kind == "chapter"]
    apps = sorted([u for u in units if u.kind == "appendix"], key=lambda u: u.key)
    return chapters + apps


FIG_RE = re.compile(r'^!\[(.+)\]\((\.\./(?:diagrams/svg|assets/screenshots)/([^)\s]+?))(?:\s+"([^"]*)")?\)\s*$')
CITE_RE = re.compile(r"\[E(\d+)(?:\s*[–-]\s*E?(\d+))?\]")


def register(units: list[Unit]) -> dict[str, dict]:
    """First pass: number figures, tables and sections so cross-references resolve anywhere."""
    figs: dict[str, dict] = {}
    for u in units:
        fn = tn = sn = 0
        for line in u.text.splitlines():
            m = FIG_RE.match(line)
            if m:
                name = Path(m.group(3)).stem
                if name in figs:
                    raise SystemExit(f"Duplicate figure {name} in {u.path.name} (first in {figs[name]['unit'].path.name})")
                fn += 1
                cap = m.group(1)
                f = {
                    "name": name,
                    "num": f"{u.key}.{fn}",
                    "id": f"fig-{name}",
                    "src": m.group(2),
                    "file": m.group(3),
                    "caption": cap,
                    "title": m.group(4) or re.split(r"(?<=[.:])\s", cap)[0],
                    "unit": u,
                }
                figs[name] = f
                u.figures.append(f)
            elif line.startswith("Table: "):
                tn += 1
                u.tables.append({"num": f"{u.key}.{tn}", "id": f"tab-{u.key}-{tn}", "title": line[7:].strip()})
            elif line.startswith("## "):
                sn += 1
                u.sections.append({"num": f"{u.key}.{sn}", "id": f"sec-{u.key}-{sn}", "title": line[3:].strip()})
    return figs


# ----------------------------------------------------------------------------- rendering
def print_copy(path: Path) -> Path:
    """A print-sized JPEG copy of a screenshot (originals stay untouched); ~260 dpi at full text width."""
    from PIL import Image

    out = BUILD / "shots" / (path.stem + ".jpg")
    if not out.exists() or out.stat().st_mtime < path.stat().st_mtime:
        out.parent.mkdir(exist_ok=True)
        im = Image.open(path).convert("RGB")
        if im.width > 1800:
            im = im.resize((1800, round(im.height * 1800 / im.width)), Image.LANCZOS)
        im.save(out, quality=86, optimize=True)
    return out

def figure_html(f: dict, base: Path) -> str:
    path = (base / f["src"]).resolve()
    cap = f["caption"]
    source = ""
    m = re.search(r"\s(Source:.*)$", cap)
    if m:
        cap, source = cap[: m.start()].strip(), m.group(1)
    cls = "fig"
    style = ""
    if path.suffix == ".svg":
        w, h = svg_size(path)
        if w >= LANDSCAPE_MIN_W and w / h >= LANDSCAPE_MIN_R:
            cls += " wide"
        else:
            # never upscale small diagrams by more than ~15 %
            style = f"width:min(100%, {w * 1.15:.0f}px);"
    else:
        cls += " shot"
        path = print_copy(path)
    uri = path.as_uri()
    src_html = f'<span class="src">{inline(source)}</span>' if source else ""
    return (
        f'<figure class="{cls}" id="{f["id"]}"><div class="imgwrap"><img src="{uri}" style="{style}" alt="{esc(f["title"])}"></div>'
        f'<figcaption><span class="fnum">Figure {f["num"]}</span> {inline(cap)} {src_html}</figcaption></figure>'
    )


def cite_html(m: re.Match) -> str:
    a, b = m.group(1), m.group(2)
    label = f"E{a}" + (f"–E{b}" if b else "")
    return f'<a class="cite" href="#ref-E{a}">[{label}]</a>'


def render_unit(u: Unit, figs: dict[str, dict], cite: bool = True) -> str:
    lines = u.text.splitlines()[1:]  # drop H1
    out: list[str] = []
    ti = 0
    for line in lines:
        m = FIG_RE.match(line)
        if m:
            f = figs[Path(m.group(3)).stem]
            out += ["", figure_html(f, CH), ""]
            continue
        if line.startswith("Table: "):
            t = u.tables[ti]
            ti += 1
            out += ["", f'<div class="tcap" id="{t["id"]}"><span class="tnum">Table {t["num"]}</span> {inline(t["title"])}</div>', ""]
            continue
        out.append(line)
    text = "\n".join(out)

    def figref(mm: re.Match) -> str:
        kind, name = mm.group(1), mm.group(2)
        f = figs.get(name)
        if not f:
            raise SystemExit(f"Unknown figure reference {name} in {u.path.name}")
        return f'<a class="xref" href="#{f["id"]}">{"Figure " if kind == "fig" else ""}{f["num"]}</a>'

    text = re.sub(r"\[\[(fig|fignum):([\w.-]+)\]\]", figref, text)
    if cite:
        text = CITE_RE.sub(cite_html, text)
    body = md(text)

    # section numbering and ids
    si = iter(u.sections)

    def h2(mm: re.Match) -> str:
        s = next(si)
        return f'<h2 id="{s["id"]}"><span class="snum">{s["num"]}</span> {mm.group(1)}</h2>'

    body = re.sub(r"<h2>(.*?)</h2>", h2, body)
    # callouts
    def callout(mm: re.Match) -> str:
        kind = mm.group(1)
        cls = "internal" if kind.startswith("Internal") else "external" if kind.startswith("External") else "analysis"
        return f'<blockquote class="callout {cls}">\n<p><strong>{kind}'

    body = re.sub(r"<blockquote>\s*<p><strong>((?:Internal evidence|External evidence|Analysis)[^<]*)", callout, body)
    # wrap tables for styling
    body = body.replace("<table>", '<div class="tablewrap"><table>').replace("</table>", "</table></div>")
    return body


def link_refs(body: str, units: list[Unit]) -> str:
    """Turn 'Chapter 12' and 'Appendix M' in running text into links (outside tags and links)."""
    ids = {u.label: u.id for u in units}
    parts = re.split(r"(<a\b[^>]*>.*?</a>|<[^>]+>)", body, flags=re.S)
    for i, p in enumerate(parts):
        if p.startswith("<"):
            continue
        parts[i] = re.sub(
            r"\b(Chapters?|Appendix) (\d{1,2}|[A-M])\b",
            lambda m: (
                f'<a class="xref" href="#{ids[m.group(1).rstrip("s") + " " + m.group(2)]}">{m.group(0)}</a>'
                if (m.group(1).rstrip("s") + " " + m.group(2)) in ids
                else m.group(0)
            ),
            p,
        )
    return "".join(parts)


# ----------------------------------------------------------------------------- page furniture
def pg(pages: dict, ident: str) -> str:
    return str(pages.get(ident, "")) if pages else ""


def toc_html(units: list[Unit], pages: dict) -> str:
    rows = ['<section class="front toc" id="toc"><h1 class="fronth">Contents</h1>']
    rows.append(f'<div class="toc-row lvl0"><a href="#front-info"><span class="t">Project information, version and status</span><span class="pg">{pg(pages, "front-info")}</span></a></div>')
    rows.append(f'<div class="toc-row lvl0"><a href="#lof"><span class="t">List of figures</span><span class="pg">{pg(pages, "lof")}</span></a></div>')
    rows.append(f'<div class="toc-row lvl0"><a href="#lot"><span class="t">List of tables</span><span class="pg">{pg(pages, "lot")}</span></a></div>')
    cur_part = None
    app_header = False
    for u in units:
        if u.kind == "chapter":
            p = PART_OF.get(int(u.key))
            if p and p != cur_part:
                cur_part = p
                rows.append(f'<div class="toc-part"><a href="#part-{p[0]}">Part {p[0]} · {esc(p[1])}</a></div>')
            label = f'<span class="n">{u.key}</span>'
        else:
            if not app_header:
                app_header = True
                rows.append('<div class="toc-part"><a href="#appendices">Appendices</a></div>')
            label = f'<span class="n">{u.key}</span>'
        rows.append(f'<div class="toc-row lvl1"><a href="#{u.id}">{label}<span class="t">{esc(u.title)}</span><span class="pg">{pg(pages, u.id)}</span></a></div>')
        if u.kind == "chapter":
            for s in u.sections:
                rows.append(
                    f'<div class="toc-row lvl2"><a href="#{s["id"]}"><span class="n">{s["num"]}</span><span class="t">{inline(s["title"])}</span><span class="pg">{pg(pages, s["id"])}</span></a></div>'
                )
    rows.append("</section>")
    return "\n".join(rows)


def lof_html(units: list[Unit], pages: dict) -> str:
    rows = ['<section class="front lists" id="lof"><h1 class="fronth">List of Figures</h1>']
    for u in units:
        for f in u.figures:
            rows.append(f'<div class="toc-row lvl2"><a href="#{f["id"]}"><span class="n">{f["num"]}</span><span class="t">{inline(f["title"])}</span><span class="pg">{pg(pages, f["id"])}</span></a></div>')
    rows.append("</section>")
    return "\n".join(rows)


def lot_html(units: list[Unit], pages: dict) -> str:
    rows = ['<section class="front lists" id="lot"><h1 class="fronth">List of Tables</h1>']
    for u in units:
        for t in u.tables:
            rows.append(f'<div class="toc-row lvl2"><a href="#{t["id"]}"><span class="n">{t["num"]}</span><span class="t">{inline(t["title"])}</span><span class="pg">{pg(pages, t["id"])}</span></a></div>')
    rows.append("</section>")
    return "\n".join(rows)


COVER_ART = """<svg class="cover-art" viewBox="0 0 800 800" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
<defs><radialGradient id="g1" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#8B5CF6" stop-opacity=".55"/><stop offset="1" stop-color="#8B5CF6" stop-opacity="0"/></radialGradient>
<linearGradient id="l1" x1="0" x2="1"><stop offset="0" stop-color="#60A5FA" stop-opacity=".0"/><stop offset=".5" stop-color="#A78BFA" stop-opacity=".9"/><stop offset="1" stop-color="#60A5FA" stop-opacity="0"/></linearGradient></defs>
<circle cx="400" cy="400" r="380" fill="url(#g1)"/>
<g fill="none" stroke="#A78BFA" stroke-opacity=".35">
<circle cx="400" cy="400" r="120"/><circle cx="400" cy="400" r="200"/><circle cx="400" cy="400" r="280" stroke-dasharray="4 10"/><circle cx="400" cy="400" r="350" stroke-opacity=".18"/></g>
<g stroke="url(#l1)" stroke-width="1.4">
<line x1="400" y1="400" x2="400" y2="120"/><line x1="400" y1="400" x2="642" y2="260"/><line x1="400" y1="400" x2="642" y2="540"/>
<line x1="400" y1="400" x2="400" y2="680"/><line x1="400" y1="400" x2="158" y2="540"/><line x1="400" y1="400" x2="158" y2="260"/></g>
<g fill="#0B1026" stroke="#C4B5FD" stroke-width="2">
<circle cx="400" cy="120" r="14"/><circle cx="642" cy="260" r="14"/><circle cx="642" cy="540" r="14"/>
<circle cx="400" cy="680" r="14"/><circle cx="158" cy="540" r="14"/><circle cx="158" cy="260" r="14"/></g>
<g fill="#C4B5FD"><circle cx="400" cy="120" r="4"/><circle cx="642" cy="260" r="4"/><circle cx="642" cy="540" r="4"/><circle cx="400" cy="680" r="4"/><circle cx="158" cy="540" r="4"/><circle cx="158" cy="260" r="4"/></g>
<rect x="352" y="352" width="96" height="96" rx="22" fill="#111735" stroke="#A78BFA" stroke-width="2.5"/>
<path d="M382 418 v-36 l36 36 v-36" fill="none" stroke="#E9E5FF" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""


def cover_html(title: str, sub: str, tagline: str) -> str:
    return f"""<section class="cover">
<div class="cover-top"><span class="brand">NEXUS AI</span><span class="kind">Technical monograph · Version {VERSION}</span></div>
{COVER_ART}
<div class="cover-text"><div class="eyebrow">{esc(title)}</div><h1 class="cover-title">{esc(sub)}</h1>
<p class="tagline">{esc(tagline)}</p></div>
<div class="cover-foot"><span>{DATE}</span><span>Evidence base: local repository, audit of 2026-12-08</span></div>
</section>"""


def title_page(sub: str) -> str:
    return f"""<section class="front titlepage">
<div class="tp-brand">NEXUS AI</div>
<div class="tp-title">{esc(sub)}</div>
<div class="tp-rule"></div>
<p class="tp-desc">Architecture, agent system, governance, business modules, security, integrations, research, implementation status and roadmap of the NEXUS AI platform — documented from its source code.</p>
<div class="tp-meta"><div><b>Version</b> {VERSION}</div><div><b>Date</b> {DATE}</div><div><b>Status</b> Complete — first edition</div></div>
<p class="tp-small">Prepared with Claude Code (Anthropic) from the local NEXUS AI repository. Every statement about the software cites the code, tests or recorded runs that support it.</p>
</section>"""


def info_page() -> str:
    return f"""<section class="front info" id="front-info"><h1 class="fronth">Project Information</h1>
<div class="tablewrap"><table class="kv">
<tr><th>Project</th><td>NEXUS AI — self-described as "the Autonomous Business Operating System"; documented here as a governed agent runtime on a shared business record for small and medium-sized businesses</td></tr>
<tr><th>Source of truth</th><td>The local NEXUS AI repository (working copy on the author's workstation). No remote repository was consulted.</td></tr>
<tr><th>Code version described</th><td>Application source at commit <code>191d821</code> (2026-12-08). Later commits up to <code>08321a3</code> changed documentation only.</td></tr>
<tr><th>Evidence dates</th><td>Implementation audit and live runs 2026-12-08; re-checked 2026-12-09. External sources accessed 2026-12-08.</td></tr>
<tr><th>Software status</th><td><b>Pre-production.</b> Never deployed beyond a developer workstation; no users, customers or revenue. Not production-ready.</td></tr>
<tr><th>Test evidence</th><td>536 automated tests (API 341, web 152, shared types 43), all passing on 2026-12-08</td></tr>
<tr><th>Navigation</th><td><a href="#toc">Contents</a> · <a href="#lof">List of figures</a> · <a href="#lot">List of tables</a> · <a href="#app-K">References</a> · <a href="#app-J">Glossary</a></td></tr>
<tr><th>Companion files</th><td>Architecture Atlas (PDF), Project Research and References (PDF), Feature and Implementation Matrix (XLSX), QA report (Markdown)</td></tr>
</table></div>
<h2 class="fronth2">Document version and status</h2>
<div class="tablewrap"><table class="kv">
<tr><th>Document</th><td>{esc(BOOK_TITLE)} — {esc(BOOK_SUB)}</td></tr>
<tr><th>Version</th><td>{VERSION} ({ISO_DATE})</td></tr>
<tr><th>Status</th><td>Complete — first edition. Describes the software as it is, including limitations.</td></tr>
<tr><th>Change history</th><td>1.0 — first complete edition: 43 chapters, 13 appendices</td></tr>
</table></div>
<h2 class="fronth2">How to read the evidence</h2>
<blockquote class="callout internal"><p><strong>Internal evidence.</strong> What the NEXUS AI code, database, tests or recorded runs show, with file paths.</p></blockquote>
<blockquote class="callout external"><p><strong>External evidence.</strong> What outside sources say, cited as [E<i>n</i>] and listed in Appendix K.</p></blockquote>
<blockquote class="callout analysis"><p><strong>Analysis.</strong> The author's interpretation, judgement or proposal.</p></blockquote>
<p>Implementation status uses seven classifications: <i>Implemented and verified</i>, <i>Implemented but not independently verified</i>, <i>Partially implemented</i>, <i>Requires external credentials or configuration</i>, <i>Planned</i>, <i>Not implemented</i> and <i>Proposed future enhancement</i>. Screenshots show demo data in a local environment. Diagrams labelled illustrative show flows that were not captured from a live run.</p>
</section>"""


def part_page(p: tuple, units: list[Unit]) -> str:
    items = "".join(f"<li><span>{u.key}</span>{esc(u.title)}</li>" for u in units if u.kind == "chapter" and int(u.key) in p[2])
    return f'<section class="partpage" id="part-{p[0]}"><div class="part-num">Part {p[0]}</div><h1 class="part-title">{esc(p[1])}</h1><ul class="part-list">{items}</ul></section>'


def unit_html(u: Unit, figs: dict, units: list[Unit], cite: bool = True) -> str:
    body = link_refs(render_unit(u, figs, cite=cite), units)
    if u.kind == "chapter":
        p = PART_OF.get(int(u.key))
        kicker = f"Part {p[0]} · {esc(p[1])}" if p else ""
        num = u.key
    else:
        kicker = "Appendix"
        num = u.key
    return (
        f'<section class="unit {u.kind}" data-label="{esc(u.label)}" data-title="{esc(u.title)}">'
        f'<header class="opener"><div class="kicker">{kicker}</div><div class="bignum">{num}</div>'
        f'<h1 id="{u.id}">{esc(u.title)}</h1><div class="rule"></div></header>\n{body}\n</section>'
    )


def page(title: str, body: str) -> str:
    css = (DOC / "tools" / "book.css").read_text(encoding="utf-8")
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{esc(title)}</title><style>{css}</style></head><body>{body}</body></html>'


# ----------------------------------------------------------------------------- builds
def build_book(pages: dict) -> None:
    units = load_units()
    figs = register(units)
    parts_done = set()
    out = [
        cover_html(BOOK_TITLE, BOOK_SUB, "A governed agent runtime for small and medium-sized businesses — architecture, implementation evidence, research and roadmap."),
        title_page(BOOK_SUB),
        info_page(),
    ]
    exec_summary = units[0]
    out.append(unit_html(exec_summary, figs, units))
    out += [toc_html(units, pages), lof_html(units, pages), lot_html(units, pages)]
    app_started = False
    for u in units[1:]:
        if u.kind == "chapter":
            p = PART_OF.get(int(u.key))
            if p and p[0] not in parts_done:
                parts_done.add(p[0])
                out.append(part_page(p, units))
        elif not app_started:
            app_started = True
            out.append('<section class="partpage" id="appendices"><div class="part-num">Back matter</div><h1 class="part-title">Appendices</h1><ul class="part-list">'
                       + "".join(f"<li><span>{u2.key}</span>{esc(u2.title)}</li>" for u2 in units if u2.kind == "appendix") + "</ul></section>")
        out.append(unit_html(u, figs, units, cite=(u.key != "K")))
    # Part I opener sits before Chapter 1? Chapter 1 is placed before the contents (front matter order).
    html_ = page(f"{BOOK_TITLE} — {BOOK_SUB}", "\n".join(out))
    (BUILD / "book.html").write_text(html_, encoding="utf-8")
    front = [
        {"id": "front-info", "label": "Front matter", "title": "Project information", "kind": "front"},
        {"id": "toc", "label": "Front matter", "title": "Contents", "kind": "front"},
        {"id": "lof", "label": "Front matter", "title": "List of Figures", "kind": "front"},
        {"id": "lot", "label": "Front matter", "title": "List of Tables", "kind": "front"},
    ]
    meta = {
        "units": front + [{"id": u.id, "label": u.label, "title": u.title, "kind": u.kind} for u in units],
        "figures": len(figs),
        "tables": sum(len(u.tables) for u in units),
    }
    (BUILD / "book_meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print("book.html:", len(units), "units,", meta["figures"], "figures,", meta["tables"], "tables")


def build_atlas(pages: dict) -> None:
    units = load_units()
    figs = register(units)
    src_dir = DOC / "diagrams" / "svg"
    by_unit: dict[str, list] = {}
    entries = []
    for svg in sorted(src_dir.glob("*.svg")):
        f = figs.get(svg.stem)
        if f:
            entries.append((f["unit"], f["num"], svg, f["caption"], f["title"]))
        else:
            entries.append((None, "", svg, svg.stem.replace("-", " "), svg.stem))
    # order by book order
    order = {u.id: i for i, u in enumerate(units)}
    entries.sort(key=lambda e: (order.get(e[0].id, 999) if e[0] else 999, [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", e[1])]))
    out = [cover_html("NEXUS AI", "Architecture Atlas", "Every architecture, data-model, flow and scenario diagram of the NEXUS AI documentation, one per page, with its source.")]
    rows = ['<section class="front lists" id="lof"><h1 class="fronth">Diagrams in this Atlas</h1>']
    for i, (u, num, svg, cap, title) in enumerate(entries, 1):
        rows.append(f'<div class="toc-row lvl2"><a href="#atlas-{i}"><span class="n">A{i}</span><span class="t">{inline(title)}</span><span class="pg">{pg(pages, f"atlas-{i}")}</span></a></div>')
    rows.append("</section>")
    intro = f"""<section class="front info"><h1 class="fronth">About this Atlas</h1>
<p>This atlas collects the {len(entries)} diagrams of <i>{esc(BOOK_TITLE)} — {esc(BOOK_SUB)}</i> (version {VERSION}, {DATE}) at full page size. Diagrams prefixed <code>repo-</code> are rendered from the Mermaid sources in the repository's own documentation (<code>docs/architecture/</code>); diagrams prefixed <code>new-</code> were drawn for the book from the code they cite. Each page names the book figure it corresponds to and the Mermaid source file in <code>NEXUS_AI_Documentation/diagrams/src/</code>.</p>
<p>Diagrams labelled <i>illustrative</i> show flows that need external credentials and were not captured from a live run. No diagram shows a feature that does not exist; planned items are labelled as planned.</p></section>"""
    out += [intro, "\n".join(rows)]
    for i, (u, num, svg, cap, title) in enumerate(entries, 1):
        w, h = svg_size(svg)
        wide = w / h >= 1.25
        source = ""
        m = re.search(r"\s(Source:.*)$", cap)
        if m:
            cap, source = cap[: m.start()].strip(), m.group(1)
        where = f"Book figure {num} · {u.label}: {esc(u.title)}" if u else "Not used in the book"
        out.append(
            f'<section class="atlas {"wide" if wide else ""}"><h1 class="atlas-h" id="atlas-{i}"><span class="snum">A{i}</span> {inline(title)}</h1>'
            f'<div class="atlas-img"><img src="{svg.resolve().as_uri()}" alt="{esc(title)}"></div>'
            f'<div class="atlas-cap">{inline(cap)} {"<span class=src>" + inline(source) + "</span>" if source else ""}<div class="atlas-meta">{where} · Source file <code>diagrams/src/{svg.stem}.mmd</code></div></div></section>'
        )
    (BUILD / "atlas.html").write_text(page("NEXUS AI — Architecture Atlas", "\n".join(out)), encoding="utf-8")
    print("atlas.html:", len(entries), "diagrams")


def build_research(pages: dict) -> None:
    units = load_units()
    register(units)
    refs_unit = next(u for u in units if u.kind == "appendix" and u.key == "K")
    research = DOC / "research"
    ext = (research / "EXTERNAL_RESEARCH.md").read_text(encoding="utf-8")
    ext = ext[: ext.index("## References")]
    tech = (research / "TECHNICAL_RESEARCH.md").read_text(encoding="utf-8")
    audit = (research / "IMPLEMENTATION_AUDIT.md").read_text(encoding="utf-8")
    audit = audit[: audit.index("## Identity and tenancy")]

    def section(num: int, title: str, text: str, external_numbers: bool = False) -> tuple[str, list]:
        lines = [l for l in text.splitlines() if not l.startswith("# ")]
        text = "\n".join(lines)
        if external_numbers:
            text = re.sub(r"\[(\d+)\](?!\()", lambda m: f'<a class="cite" href="#ref-E{m.group(1)}">[E{m.group(1)}]</a>', text)
        else:
            text = CITE_RE.sub(cite_html, text)
        text = re.sub(r"^### ", "#### ", text, flags=re.M)
        body = md(text)
        heads = []
        k = 0

        def h2(mm):
            nonlocal k
            k += 1
            heads.append((f"r{num}-{k}", f"{num}.{k}", strip_tags(mm.group(1))))
            return f'<h2 id="r{num}-{k}"><span class="snum">{num}.{k}</span> {mm.group(1)}</h2>'

        body = re.sub(r"<h2>(.*?)</h2>", h2, body)
        body = re.sub(r"<blockquote>\s*<p><strong>((?:Internal evidence|External evidence|Analysis)[^<]*)",
                      lambda mm: f'<blockquote class="callout {"internal" if mm.group(1).startswith("Internal") else "external" if mm.group(1).startswith("External") else "analysis"}">\n<p><strong>{mm.group(1)}', body)
        body = body.replace("<table>", '<div class="tablewrap"><table>').replace("</table>", "</table></div>")
        return (f'<section class="unit chapter" data-label="Part {num}" data-title="{esc(title)}"><header class="opener"><div class="kicker">Research report</div>'
                f'<div class="bignum">{num}</div><h1 id="r{num}">{esc(title)}</h1><div class="rule"></div></header>{body}</section>'), heads

    method = """This volume collects the research behind the NEXUS AI book. It keeps three kinds of evidence apart, as the book does.

- **Internal evidence.** What the local repository, database, tests and live runs show. Parts 2 and 3 present it: the implementation audit summary and the technical research notes.
- **External evidence.** What outside sources say about competitors, model prices, the research literature, security and governance standards, and SMB adoption. Part 4 presents it. Its sources are numbered [E1]–[E150] in Part 5.
- **Analysis.** The interpretation drawn from both.

**Method.** The repository was audited on 2026-12-08 and re-checked on 2026-12-09. The audit covered every route, table, tool, page and test, generated from the code itself. Live runs used Google Gemini; Claude could not be run because the account had no credits.

External research was carried out on 2026-12-08 by parallel web research on five topics:

- competitors;
- model pricing;
- agent literature and approval precedents;
- security and governance;
- SMB adoption.

Every factual claim names its source. Sources known only from search summaries are flagged *search-only*, and statistics that could not be confirmed at the primary source are listed in Part 4's section on unverified items.

**Limits.** This is desk research and code audit. There were no interviews, no user studies, no load or penetration tests, and no measurements of agent quality. No customers, revenue or traction exist, and none are claimed."""
    parts = [
        (1, "Research Method", method, False),
        (2, "Implementation Audit Summary", audit, False),
        (3, "Technical Research", tech, False),
        (4, "External Research: Competitors, Costs, Literature, Standards and Adoption", ext, True),
    ]
    rendered, heads = [], []
    for num, title, text, extn in parts:
        h, hs = section(num, title, text, extn)
        rendered.append(h)
        heads.append((num, title, hs))
    refs_body = render_unit(refs_unit, {}, cite=False).replace('<span class="snum">K.', '<span class="snum">5.')
    refs_html = (f'<section class="unit chapter" data-label="Part 5" data-title="References"><header class="opener"><div class="kicker">Research report</div>'
                 f'<div class="bignum">5</div><h1 id="r5">References</h1><div class="rule"></div></header>{refs_body}</section>')
    toc = ['<section class="front toc" id="toc"><h1 class="fronth">Contents</h1>']
    for num, title, hs in heads + [(5, "References", [])]:
        toc.append(f'<div class="toc-row lvl1"><a href="#r{num}"><span class="n">{num}</span><span class="t">{esc(title)}</span><span class="pg">{pg(pages, f"r{num}")}</span></a></div>')
        for hid, hnum, ht in hs:
            toc.append(f'<div class="toc-row lvl2"><a href="#{hid}"><span class="n">{hnum}</span><span class="t">{esc(ht)}</span><span class="pg">{pg(pages, hid)}</span></a></div>')
    toc.append("</section>")
    out = [cover_html("NEXUS AI", "Project Research and References", "Research method, implementation audit, technical findings, external evidence and the full bibliography behind the NEXUS AI documentation.")]
    out += ["\n".join(toc)] + rendered + [refs_html]
    (BUILD / "research.html").write_text(page("NEXUS AI — Project Research and References", "\n".join(out)), encoding="utf-8")
    print("research.html built")


if __name__ == "__main__":
    which = sys.argv[1]
    pages = json.loads(Path(sys.argv[2]).read_text()) if len(sys.argv) > 2 else {}
    {"book": build_book, "atlas": build_atlas, "research": build_research}[which](pages)
