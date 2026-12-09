"""Build research/IMPLEMENTATION_AUDIT.md from the code-derived feature inventory plus enrich.py."""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from enrich import E  # noqa: E402

ROOT = pathlib.Path(r"C:/tempp/projects/NEXUS AI")
SRC = ROOT / "NEXUS_AI_Documentation_Source/audit/01-feature-inventory.md"
OUT = ROOT / "NEXUS_AI_Documentation/research/IMPLEMENTATION_AUDIT.md"

STATUS = {
    "✅": ("Implemented and verified", "live run on 2026-12-08 and automated tests"),
    "🧪": ("Implemented and verified", "automated tests (integration tests use real PostgreSQL and Redis)"),
    "🔑": ("Requires external credentials or configuration", "tested against mocked provider HTTP"),
    "🟡": ("Partially implemented", "see limitations"),
    "📋": ("Planned", "roadmap or in-app 'planned' label"),
    "⬜": ("Not implemented", "placeholder only"),
}
NOT_INDEPENDENT = {"F-92", "F-93"}  # images not built, CI results not inspected
OVERRIDE = {"F-96": ("Not implemented", "empty folders removed on 2026-12-08 (D-15)")}

rows, section, header = [], None, None
for line in SRC.read_text(encoding="utf-8").splitlines():
    if line.startswith("## ") and line[3].isdigit():
        section = line[3:].split(". ", 1)[1]
    elif line.startswith("| ID"):
        header = [c.strip() for c in line.strip().strip("|").split("|")]
    elif line.startswith("| F-"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        rows.append((section, dict(zip(header, cells))))

counts = {}
blocks = []
current = None
for section, r in rows:
    fid = r["ID"]
    name = r.get("Feature") or r.get("Integration") or r.get("Item")
    status, basis = STATUS[r["Status"]]
    if fid in NOT_INDEPENDENT:
        status, basis = "Implemented but not independently verified", "files present; not executed in this audit"
    status, basis = OVERRIDE.get(fid, (status, basis))
    counts[status] = counts.get(status, 0) + 1
    purpose, frontend, agents, tools, security, limits = E[fid]
    backend = r.get("Implementation") or r.get("Evidence") or "—"
    database = r.get("Tables") or r.get("Tables / files") or "—"
    if section != current:
        blocks.append(f"\n## {section}\n")
        current = section
    fields = [
        ("Purpose", purpose), ("Frontend", frontend), ("Backend", backend), ("Database", database),
        ("APIs", r.get("API", "—")), ("Agents", agents), ("Tools", tools), ("Security", security),
        ("Tests", r.get("Tests", "—")), ("Status", f"**{status}** ({basis})"), ("Limitations", limits),
    ]
    blocks.append(f"### {fid} {name}\n\n| Field | Evidence |\n| --- | --- |")
    blocks += [f"| {k} | {v or '—'} |" for k, v in fields]
    blocks.append("")

order = ["Implemented and verified", "Implemented but not independently verified", "Partially implemented",
         "Requires external credentials or configuration", "Planned", "Not implemented", "Proposed future enhancement"]
summary = "\n".join(f"| {s} | {counts.get(s, 0)} |" for s in order)

head = f"""# NEXUS AI implementation audit

**Verification dates:** audit performed on 2026-12-08 against the local workspace
`C:/tempp/projects/NEXUS AI`; re-checked on 2026-12-09 (164 API routes with unchanged access levels,
341 API tests collected, migration head `0020`). Only the local code was used: no remote repository
was read.

**Evidence rules.** Every row cites local files, functions, tables, routes or tests. Paths are relative
to the repository root; API handlers are in `apps/api/app/api/v1/routes/<module>.py`, and `core/`,
`services/`, `tools/`, `runtime/`, `ai/` mean `apps/api/app/<dir>`. Web components are under
`apps/web/src/components/`. The complete route, table, tool, page and test catalogs are generated from
the code in `sources/audit/` (02–07).

**Test results used here** (run on 2026-12-08, all passing): API 341 (173 unit, 168 integration,
against real PostgreSQL 17 and Redis 8), web 152, shared types 43. Live runs used Google Gemini
(`gemini-3.6-flash`); the Anthropic key was valid but the account had no credits, so no Claude run
was possible.

**Application changes after the audit.** On 2026-12-08 the documentation discrepancies D-01–D-15 were
fixed at the owner's request (documentation, labels, one docstring, one UI hint; no behaviour change).
See `sources/audit/08-discrepancies.md`.

## Classification

| Classification | Meaning |
| --- | --- |
| Implemented and verified | Code present **and** exercised: by automated tests and/or a live run (the basis is given per feature) |
| Implemented but not independently verified | Code present; not executed during this audit |
| Partially implemented | Part of the described capability exists; the gap is in Limitations |
| Requires external credentials or configuration | Code present and tested with mocked provider HTTP; a real run needs OAuth apps or keys this environment lacks |
| Planned | Not implemented; listed as planned in the roadmap or the app |
| Not implemented | Placeholder or absent |
| Proposed future enhancement | Suggested by this documentation (none are classified as features here; see the roadmap chapter) |

## Summary ({len(rows)} features)

| Classification | Features |
| --- | --- |
{summary}
"""
OUT.write_text(head + "\n".join(blocks) + "\n", encoding="utf-8")
print(len(rows), counts)
