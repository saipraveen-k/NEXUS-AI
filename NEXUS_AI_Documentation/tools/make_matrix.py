"""Build NEXUS_AI_Feature_and_Implementation_Matrix.xlsx from the audit sources and the book.

Every row carries an evidence path and a status. Sources: build/features.json (from
research/IMPLEMENTATION_AUDIT.md), sources/audit/*.md (generated from the code), and chapters 40-41.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

DOC = Path(__file__).resolve().parent.parent
ROOT = DOC.parent
AUD = DOC / "sources" / "audit"
OUT = DOC / "NEXUS_AI_Feature_and_Implementation_Matrix.xlsx"

NAVY = "0B1026"
VIOLET = "7C3AED"
STATUS_FILL = {
    "Implemented and verified": "DCFCE7",
    "Implemented but not independently verified": "E0F2FE",
    "Partially implemented": "FEF9C3",
    "Requires external credentials or configuration": "FFEDD5",
    "Planned": "EDE9FE",
    "Not implemented": "F1F5F9",
    "Proposed future enhancement": "FCE7F3",
}


def clean(s: str) -> str:
    s = s.replace("\\|", "|")
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = s.replace("`", "")
    for k, v in {"✅": "Verified live", "🧪": "Tested", "🔑": "Needs credentials", "🟡": "Partial", "📋": "Planned", "⬜": "Placeholder"}.items():
        s = s.replace(k, v)
    return s.strip()


def md_tables(text: str) -> list[tuple[str, list[str], list[list[str]]]]:
    """All pipe tables in a markdown text, with the nearest preceding heading."""
    out = []
    heading = ""
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("#"):
            heading = line.lstrip("#").strip()
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*:?-{3}", lines[i + 1]):
            header = split_row(line)
            rows = []
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            out.append((heading, header, rows))
            continue
        i += 1
    return out


def split_row(line: str) -> list[str]:
    cells = re.split(r"(?<!\\)\|", line.strip().strip("|"))
    return [clean(c) for c in cells]


def add_sheet(wb: Workbook, name: str, header: list[str], rows: list[list], widths: list[int], status_col: str | None = None, note: str = "") -> None:
    ws = wb.create_sheet(name)
    start = 1
    if note:
        ws.cell(1, 1, note).font = Font(italic=True, color="5B6072", size=9)
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(header))
        ws.row_dimensions[1].height = 30
        ws.cell(1, 1).alignment = Alignment(wrap_text=True, vertical="top")
        start = 2
    for j, h in enumerate(header, 1):
        c = ws.cell(start, j, h)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=NAVY)
        c.alignment = Alignment(wrap_text=True, vertical="center")
    thin = Side(style="thin", color="D9DCE5")
    si = header.index(status_col) + 1 if status_col and status_col in header else None
    for r, row in enumerate(rows, start + 1):
        for j, v in enumerate(row, 1):
            c = ws.cell(r, j, v)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = Border(bottom=thin)
            c.font = Font(size=9.5)
        if si:
            st = str(row[si - 1])
            for k, col in STATUS_FILL.items():
                if st.startswith(k):
                    ws.cell(r, si).fill = PatternFill("solid", fgColor=col)
                    break
    for j, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = ws.cell(start + 1, 1)
    ref = f"A{start}:{get_column_letter(len(header))}{start + max(len(rows), 1)}"
    tab = Table(displayName=re.sub(r"\W", "", name) + "Tbl", ref=ref)
    tab.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
    ws.add_table(tab)
    ws.sheet_view.zoomScale = 90


def main() -> None:
    feats = json.loads((DOC / "build" / "features.json").read_text(encoding="utf-8"))
    wb = Workbook()
    readme = wb.active
    readme.title = "README"

    # ---------------------------------------------------------------- features
    def basis(f):
        m = re.match(r"\*\*(.+?)\*\*\s*\((.*)\)\s*$", f["fields"].get("Status", ""))
        return m.group(2).replace("automated tests (integration tests use real PostgreSQL and Redis)", "automated tests") if m else ""

    rows = []
    for f in feats:
        fl = f["fields"]
        g = lambda k: clean(fl.get(k, "")).replace("—", "") or ""
        rows.append([f["id"], f["area"], f["title"], f["status"], basis(f), g("Purpose"), g("Frontend"), g("Backend"), g("Database"), g("APIs"), g("Agents"), g("Tools"), g("Security"), g("Tests"), g("Limitations")])
    add_sheet(wb, "Feature inventory",
              ["ID", "Area", "Feature", "Status", "Status basis", "Purpose", "Frontend evidence", "Backend evidence", "Database", "APIs", "Agents", "Tools", "Security", "Test evidence", "Limitations"],
              rows, [7, 18, 34, 24, 26, 36, 34, 44, 22, 28, 16, 22, 30, 36, 34], "Status",
              "All 98 features of research/IMPLEMENTATION_AUDIT.md (audit 2026-12-08, re-checked 2026-12-09). Paths are relative to the repository root.")

    # ---------------------------------------------------------------- frontend
    (_, hdr, trs), = [t for t in md_tables((AUD / "05-ui-pages.md").read_text(encoding="utf-8"))][:1]
    fe_rows = []
    for r in trs:
        url, file = r[0], r[1]
        rest = r[2:]
        feat = [f["id"] for f in feats if url.split("/")[1:2] and url in f["fields"].get("Frontend", "")]
        rank = list(STATUS_FILL)
        linked = [f for f in feats if f["id"] in feat]
        if url == "/research":
            st = "Planned (placeholder page; research runs as Research Agent tasks)"
        elif linked:
            st = max((f["status"] for f in linked), key=rank.index)
        else:
            st = "Implemented but not independently verified"
        fe_rows.append([url, file, *rest, ", ".join(feat), st])
    add_sheet(wb, "Frontend", hdr + ["Features", "Status"], fe_rows, [26, 50] + [44] * (len(hdr) - 2) + [16, 24], "Status",
              "Next.js App Router pages (sources/audit/05-ui-pages.md). Status: pages render in the running app and have component tests unless marked planned; see the feature inventory for per-feature status.")

    # ---------------------------------------------------------------- backend
    files = subprocess.run(["git", "ls-files", "apps/api/app"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    be_rows = []
    for p in files:
        if not p.endswith(".py"):
            continue
        n = sum(1 for _ in open(ROOT / p, encoding="utf-8"))
        rel = p.replace("apps/api/app/", "")
        short = rel
        refs = [f["id"] for f in feats if any(x in json.dumps(f["fields"]) for x in (p, rel, "/" + rel)) or (Path(rel).name != "__init__.py" and Path(rel).stem in json.dumps(f["fields"]) and Path(rel).parent.name in json.dumps(f["fields"]))]
        pkg = rel.split("/")[0] if "/" in rel else "(app root)"
        status = "Implemented (referenced by features " + ", ".join(refs[:8]) + (" …" if len(refs) > 8 else "") + ")" if refs else "Implemented (support module)"
        be_rows.append([p, pkg, n, status, ", ".join(refs)])
    add_sheet(wb, "Backend", ["File", "Package", "Lines", "Status", "Features citing it"], be_rows, [56, 14, 8, 60, 40], None,
              "Python modules of the API and worker (git ls-files apps/api/app). A module is matched to features whose evidence names it.")

    # ---------------------------------------------------------------- agents
    a_tabs = md_tables((AUD / "04-agents-integrations-workflows.md").read_text(encoding="utf-8"))
    t_tabs = md_tables((AUD / "04b-tool-registry.md").read_text(encoding="utf-8"))
    cat = next(t for t in a_tabs if t[0] == "Agent catalog")
    tmpl = {r[0].split(" (")[0]: r for r in next(t for t in t_tabs if t[0] == "Agent templates")[2]}
    ag_rows = []
    for r in cat[2]:
        name = r[0]
        key = {"Customer Success": "Customer Success Agent", "Marketing": "Marketing Agent", "Finance": "Finance Agent", "Operations": "Operations Agent",
               "Executive": "Executive Agent", "Knowledge": "Knowledge Agent", "Compliance": "Compliance Agent"}.get(name, name)
        t = tmpl.get(key) or tmpl.get(name)
        tools = t[2] if t else ""
        live = r[5]
        st = ("Implemented and verified (live run 2026-12-08)" if live.startswith("Verified live") else
              "Partially implemented" if live.startswith("Partial") else "Implemented and verified (automated tests)")
        if name == "Supervisor":
            st = "Implemented and verified (automated tests; not run live)"
        ag_rows.append([name, r[1], r[2], tools, r[4], st, live, "apps/api/app/agents/templates.py; apps/api/app/runtime/engine.py"])
    add_sheet(wb, "Agents", ["Agent", "Type", "Effort", "Tools", "Can delegate", "Status", "Evidence", "Code"], ag_rows, [18, 16, 9, 60, 14, 30, 60, 40], "Status",
              "Ten agent templates on one runtime (sources/audit/04-agents-integrations-workflows.md, 04b-tool-registry.md). Default model claude-opus-5-5; gemini-3.6-flash when only Gemini is connected.")
    tool_t = t_tabs[0]
    add_sheet(wb, "Tools", tool_t[1] + ["Status"], [r + ["Implemented and verified (automated tests)" if "google" not in r[5] and "microsoft" not in r[5] and "slack" not in r[5] and r[4] != "server" else
                                                       ("Requires external credentials or configuration" if r[4] != "server" else "Requires external credentials or configuration (Claude model)")] for r in tool_t[2]],
              [30, 16, 13, 40, 8, 40, 44, 26], "Status", "38 registered tools; delegate_to_agent is offered to the Supervisor at depth 0. Integration tools need an OAuth connection; server tools need a Claude model.")

    # ---------------------------------------------------------------- database
    db = md_tables((AUD / "03-database.md").read_text(encoding="utf-8"))
    dbt = next(t for t in db if t[1][0] == "Table")
    db_rows = [r + ["Implemented and verified (live database, migration 0020)"] for r in dbt[2]]
    add_sheet(wb, "Database", dbt[1] + ["Status"], db_rows, [28, 11, 34, 9, 8, 9, 16, 9, 6, 30], "Status",
              "Read from the live development database (PostgreSQL 17.12, migration head 0020) and matched to SQLAlchemy models (sources/audit/03-database.md).")

    # ---------------------------------------------------------------- APIs
    api_rows = []
    for heading, hdr, trs in md_tables((AUD / "02-api-routes.md").read_text(encoding="utf-8")):
        if hdr[0] != "Method":
            continue
        module = heading.split(" (")[0]
        for r in trs:
            api_rows.append([module, *r, f"apps/api/app/api/v1/routes/{module}.py", "Implemented and verified (automated tests)"])
    add_sheet(wb, "APIs", ["Module", "Method", "Path", "Handler (line)", "Access", "Summary", "Source file", "Status"], api_rows, [14, 8, 46, 26, 20, 50, 40, 30], "Status",
              f"{len(api_rows)} routes mounted at /api/v1 (sources/audit/02-api-routes.md). Route modules are covered by the API integration tests; see the Tests sheet.")

    # ---------------------------------------------------------------- integrations
    it = next(t for t in a_tabs if t[0] == "Integrations")
    it_rows = []
    for r in it[2]:
        st = ("Planned" if "planned" in r[1].lower() or "Not built" in r[-1] else
              "Implemented and verified (automated tests)" if r[0] == "Outbound webhooks" else "Requires external credentials or configuration")
        it_rows.append(r + [st, "apps/api/app/integrations/catalog.py; oauth.py"])
    add_sheet(wb, "Integrations", it[1] + ["Status", "Code"], it_rows, [18, 34, 60, 16, 24, 30, 36], "Status",
              "Integration catalog (sources/audit/04-agents-integrations-workflows.md). None of the OAuth providers has been connected in this environment.")

    # ---------------------------------------------------------------- security
    sec = md_tables((AUD / "06-security-controls.md").read_text(encoding="utf-8"))[0]
    add_sheet(wb, "Security", sec[1] + ["Status"], [r + ["Implemented and verified (automated tests)" if "test" in " ".join(r).lower() else "Implemented but not independently verified"] for r in sec[2]],
              [7, 26, 70] + [44] * (len(sec[1]) - 3) + [30], "Status", "Security controls S-01 to S-29 (sources/audit/06-security-controls.md). A code audit, not a penetration test.")

    # ---------------------------------------------------------------- tests
    t_rows = []
    cur, kind = None, None
    for line in (AUD / "07-tests.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^#{2,3} `([^`]+)`", line)
        if m:
            cur = m.group(1)
            kind = "API integration" if "/integration/" in cur else "API unit" if "/unit/" in cur else "Web (Vitest)"
            continue
        if cur and line.startswith("- "):
            t_rows.append([cur, kind, clean(line[2:]), "Passed (2026-12-08)"])
    add_sheet(wb, "Tests", ["File", "Kind", "Test", "Result"], t_rows, [60, 16, 80, 18], None,
              f"{len(t_rows)} test names listed by file (sources/audit/07-tests.md): all 341 API tests and the web test titles (parametrized web cases are listed once, so 118 titles cover 152 web tests; the 43 shared-types tests are not itemized). All 536 tests passed on 2026-12-08.")

    # ---------------------------------------------------------------- limitations
    lim = md_tables((DOC / "chapters" / "40-limitations-risks.md").read_text(encoding="utf-8"))
    l_rows = []
    for heading, hdr, trs in lim:
        for r in trs:
            if heading.startswith("Documentation discrepancies"):
                l_rows.append([r[0], "Documentation discrepancy", r[1], "", r[2], "Resolved 2026-12-08" if r[0] != "D-11" else "Accepted (unchanged)", "sources/audit/08-discrepancies.md"])
            elif hdr[0] == "#":
                kind = {"L": "Capability limitation", "T": "Code finding", "R": "Risk"}.get(r[0].split("-")[0], "Technical debt")
                if r[0].startswith("TD"):
                    kind = "Technical debt"
                st = "Resolved" if "Resolved" in " ".join(r) else "Open"
                evidence = r[2] if kind in ("Capability limitation", "Code finding") else ""
                if kind == "Risk":
                    detail = f"Likelihood: {r[2]}; impact: {r[3]}; mitigation: {r[4]}"
                elif kind == "Technical debt":
                    detail = f"Why it matters: {r[2]}; direction: {r[3]}"
                    evidence = ""
                elif kind == "Code finding":
                    detail = f"Suggested fix: {r[3]}"
                else:
                    detail = r[3]
                l_rows.append([r[0], kind, r[1], evidence, detail, st, "Chapter 40"])
    add_sheet(wb, "Known limitations", ["ID", "Kind", "Item", "Evidence", "Consequence / mitigation / fix", "Status", "Source"], l_rows, [8, 22, 60, 36, 60, 18, 26], None,
              "Limitations L-01–L-15, code findings T-*, technical debt TD-*, resolved documentation discrepancies D-01–D-15 and risks R-1–R-12 (book Chapter 40).")

    # ---------------------------------------------------------------- roadmap
    rm = md_tables((DOC / "chapters" / "41-future-roadmap.md").read_text(encoding="utf-8"))
    r_rows = []
    for heading, hdr, trs in rm:
        for r in trs:
            if heading.startswith("Planned"):
                r_rows.append(["Planned (repository roadmap)", r[0], f"Phase {r[1]}", r[2], "", "Planned", "docs/architecture/roadmap.md"])
            else:
                horizon = heading.replace(" — ", ": ")
                r_rows.append([horizon, r[0], "", r[1], r[2] if len(r) > 2 else "", "Proposed future enhancement", "Chapter 41"])
    add_sheet(wb, "Roadmap", ["Horizon", "Item", "Phase", "Addresses / why", "Effort", "Status", "Source"], r_rows, [34, 70, 10, 44, 8, 26, 30], "Status",
              "Planned items from the repository roadmap and proposals made by the book (Chapter 41). None is implemented.")

    # ---------------------------------------------------------------- README
    counts = {}
    for f in feats:
        counts[f["status"]] = counts.get(f["status"], 0) + 1
    readme["A1"] = "NEXUS AI — Feature and Implementation Matrix"
    readme["A1"].font = Font(bold=True, size=16, color=NAVY)
    readme["A2"] = "Version 1.0 · 9 December 2026 · companion to “NEXUS AI — Complete Research and Technical Documentation”"
    readme["A2"].font = Font(italic=True, color=VIOLET)
    info = [
        ("Source of truth", "The local NEXUS AI repository; application source at commit 191d821. Audit 2026-12-08, re-checked 2026-12-09."),
        ("Software status", "Pre-production: never deployed, no users. Not production-ready."),
        ("Evidence", "Every row names the file, table, route or test that supports it. Paths are relative to the repository root."),
        ("Secrets", "No credentials or environment values are included."),
    ]
    r = 4
    for k, v in info:
        readme.cell(r, 1, k).font = Font(bold=True)
        readme.cell(r, 2, v).alignment = Alignment(wrap_text=True)
        r += 1
    r += 1
    readme.cell(r, 1, "Classification").font = Font(bold=True, color="FFFFFF")
    readme.cell(r, 1).fill = PatternFill("solid", fgColor=NAVY)
    readme.cell(r, 2, "Features").font = Font(bold=True, color="FFFFFF")
    readme.cell(r, 2).fill = PatternFill("solid", fgColor=NAVY)
    for k, col in STATUS_FILL.items():
        r += 1
        readme.cell(r, 1, k).fill = PatternFill("solid", fgColor=col)
        readme.cell(r, 2, counts.get(k, 0))
    r += 1
    readme.cell(r, 1, "Total").font = Font(bold=True)
    readme.cell(r, 2, f"=SUM(B{r - len(STATUS_FILL)}:B{r - 1})").font = Font(bold=True)
    r += 2
    readme.cell(r, 1, "Sheets").font = Font(bold=True)
    for ws in wb.worksheets[1:]:
        r += 1
        readme.cell(r, 1, ws.title)
        readme.cell(r, 2, f"{ws.max_row - 2} rows").alignment = Alignment(horizontal="left")
    readme.column_dimensions["A"].width = 46
    readme.column_dimensions["B"].width = 110
    wb.save(OUT)
    print("saved", OUT.name, [ (ws.title, ws.max_row) for ws in wb.worksheets])


if __name__ == "__main__":
    main()
