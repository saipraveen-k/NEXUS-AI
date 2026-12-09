"""Build all three PDFs: two print passes (to fill page numbers) plus headers and footers.

    python tools/build_all.py [book|atlas|research ...]
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

DOC = Path(__file__).resolve().parent.parent
B = DOC / "build"
PY = sys.executable

BOOKS = {
    "book": ("NEXUS_AI_Complete_Research_and_Technical_Documentation.pdf", "NEXUS AI — Complete Research and Technical Documentation",
             "Architecture, agents, governance, modules, security, research, implementation status and roadmap of NEXUS AI"),
    "atlas": ("NEXUS_AI_Architecture_Atlas.pdf", "NEXUS AI — Architecture Atlas", "All diagrams of the NEXUS AI documentation"),
    "research": ("NEXUS_AI_Project_Research_and_References.pdf", "NEXUS AI — Project Research and References",
                 "Research method, implementation audit, technical and external research, references"),
}


def run(*args):
    subprocess.run(list(map(str, args)), check=True, cwd=DOC)


def build(kind: str, port: int):
    out_name, title, subject = BOOKS[kind]
    html = B / f"{kind}.html"
    p1, p2 = B / f"{kind}_pass1.pdf", B / f"{kind}_pass2.pdf"
    pages = B / f"{kind}_pages.json"
    run(PY, "tools/build_book.py", kind)
    run("node", "tools/print_pdf.mjs", html, p1, port)
    run(PY, "tools/finish_pdf.py", "pages", p1, pages)
    for attempt in range(3):
        run(PY, "tools/build_book.py", kind, pages)
        run("node", "tools/print_pdf.mjs", html, p2, port)
        newp = B / f"{kind}_pages2.json"
        run(PY, "tools/finish_pdf.py", "pages", p2, newp)
        a, b = json.loads(pages.read_text()), json.loads(newp.read_text())
        if a == b:
            break
        shutil.copy(newp, pages)
        print("page numbers moved; another pass")
    d = json.loads(pages.read_text())
    meta = {"title": title, "subject": subject, "author": "NEXUS AI project documentation (prepared with Claude Code)",
            "keywords": "NEXUS AI, agentic AI, multi-tenant SaaS, human approval, governance, FastAPI, PostgreSQL, Next.js",
            "footer": f"{title.split(' — ')[1]} · Version 1.0 · 9 December 2026", "first_numbered": 2}
    if kind == "book":
        meta.update(json.loads((B / "book_meta.json").read_text()))
        meta["first_numbered"] = 3
    meta["skip_pages"] = sorted({v for k, v in d.items() if k.startswith("part-") or k == "appendices"})
    if kind == "book":
        meta["units"] = json.loads((B / "book_meta.json").read_text())["units"]
    elif kind == "research":
        meta["units"] = [{"id": f"r{i}", "label": f"Part {i}", "title": t} for i, t in enumerate(
            ["Research Method", "Implementation Audit Summary", "Technical Research", "External Research", "References"], 1)]
    else:
        meta["units"] = []
    mp = B / f"{kind}_finish.json"
    mp.write_text(json.dumps(meta), encoding="utf-8")
    run(PY, "tools/finish_pdf.py", "finish", p2, DOC / out_name, mp, title.replace(" — ", " · "))


if __name__ == "__main__":
    kinds = sys.argv[1:] or ["book", "atlas", "research"]
    for i, k in enumerate(kinds):
        build(k, 9341 + i)
