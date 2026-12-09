"""Generate Appendices A-I, L and M of the NEXUS AI book from the audit sources.

Appendices J (glossary) and K (references) are written by hand / from EXTERNAL_RESEARCH.md.
Reads only documentation sources, git's file list and `.env.example` (names and comments only).
Never reads `.env`.
"""

import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

DOC = Path(__file__).resolve().parent.parent
ROOT = DOC.parent
AUD = DOC / "sources" / "audit"
OUT = DOC / "chapters"

EMOJI = {
    "✅": "Verified",
    "🧪": "Tested",
    "🔑": "Needs credentials",
    "🟡": "Partial",
    "📋": "Planned",
    "⬜": "Placeholder",
    "📷": "Screenshot",
    "🧭": "Diagram from code",
    "🎨": "Illustration",
    "📊": "Chart",
    "🔷": "Illustrative sequence",
}


def clean(text: str) -> str:
    for k, v in EMOJI.items():
        text = text.replace(k, v)
    # links to other audit files are not part of the book
    text = re.sub(r"\[([^\]]+)\]\((?!https?:)[^)]+\.md[^)]*\)", r"\1", text)
    return text


def body(name: str, drop_h1: bool = True) -> str:
    text = (AUD / name).read_text(encoding="utf-8")
    lines = text.splitlines()
    if drop_h1 and lines and lines[0].startswith("# "):
        lines = lines[1:]
    return clean("\n".join(lines)).strip() + "\n"


def caption_tables(md: str, prefix: str) -> str:
    """Add a `Table:` caption before each table that lacks one, named after the nearest heading."""
    out = []
    heading = prefix
    lines = md.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("#"):
            heading = line.lstrip("#").strip().strip("`")
        is_table_start = (
            line.startswith("|")
            and i + 1 < len(lines)
            and re.match(r"^\|\s*:?-{3}", lines[i + 1])
            and (i == 0 or not lines[i - 1].startswith("|"))
        )
        if is_table_start:
            prev = next((p for p in reversed(out) if p.strip()), "")
            if not prev.startswith("Table:"):
                title = heading if heading.lower().startswith(prefix.lower()) else f"{prefix} — {heading}"
                if out and out[-1].strip():
                    out.append("")
                out.append(f"Table: {title}")
                out.append("")
        out.append(line)
    return "\n".join(out) + "\n"


def write(fname: str, text: str) -> None:
    (OUT / fname).write_text(text, encoding="utf-8")
    print("wrote", fname, len(text.splitlines()), "lines")


# ---------------------------------------------------------------- A: structure
TOP = {
    "apps/api": "FastAPI service, background worker, migrations and Python tests",
    "apps/web": "Next.js web application and its Vitest tests",
    "packages/shared-types": "Zod schemas and TypeScript types shared by the web app",
    "packages/agent-contracts": "Placeholder (README only)",
    "services/agent-runtime": "Placeholder (README only); the runtime lives in `apps/api/app/runtime`",
    "services/workers": "Placeholder (README only); the worker lives in `apps/api/app/worker.py`",
    "docs": "Repository documentation: architecture, API, security, operations, development",
    "database": "Database notes (README)",
    "infrastructure": "Infrastructure notes (README); nothing is deployed",
    "scripts": "Backup, restore, backup drill and verification shell scripts",
    ".github": "Continuous-integration workflow",
    "NEXUS_AI_Documentation": "This book: chapters, research, diagrams, screenshots, build tools",
    "NEXUS_AI_Documentation_Source": "Audit sources prepared on 2026-12-08",
}


def appendix_a() -> None:
    files = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    head = subprocess.run(
        ["git", "log", "-1", "--format=%h %ci %s"], cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()
    app = [f for f in files if not f.startswith(("NEXUS_AI_Documentation/", "NEXUS_AI_Documentation_Source/"))]
    by_dir: dict[str, list[str]] = defaultdict(list)
    for f in app:
        d, _, n = f.rpartition("/")
        by_dir[d or "(repository root)"].append(n)
    lines = [
        "# Appendix A — Project Structure",
        "",
        "This appendix lists every file under version control in the NEXUS AI repository, grouped by directory. "
        "It excludes the documentation folders, dependency folders (`node_modules`, virtual environments), build output and "
        "git-ignored files such as `.env`, whose contents were never read for this book.",
        "",
        f"> **Internal evidence.** Generated with `git ls-files` on 2026-12-09. HEAD is `{head}`. "
        f"There are {len(app)} application and configuration files in {len(by_dir)} directories. The application source described in this book "
        "matches commit `191d821`; later commits changed only documentation.",
        "",
        "## Top-level layout",
        "",
        "Table: Top-level directories and their purpose",
        "",
        "| Directory | Purpose | Files |",
        "| --- | --- | --- |",
    ]
    for d, purpose in TOP.items():
        n = sum(1 for f in files if f.startswith(d + "/"))
        lines.append(f"| `{d}/` | {purpose} | {n} |")
    lines += ["", "## Files by directory", "", "Table: Version-controlled files by directory", "", "| Directory | Files |", "| --- | --- |"]
    for d in sorted(by_dir):
        names = ", ".join(f"`{n}`" for n in sorted(by_dir[d]))
        lines.append(f"| `{d}` | {names} |")
    write("90-appendix-a-structure.md", "\n".join(lines) + "\n")


def sections(name: str) -> dict[str, str]:
    """Split an audit file into its `## ` sections (the preamble is stored under "")."""
    out: dict[str, list[str]] = {"": []}
    key = ""
    for line in body(name).splitlines():
        if line.startswith("## "):
            key = line[3:].strip()
            out[key] = []
        out[key].append(line)
    return {k: "\n".join(v).strip() + "\n" for k, v in out.items()}


def appendix_e_f_g() -> None:
    a = sections("04-agents-integrations-workflows.md")
    t = sections("04b-tool-registry.md")
    e = "\n".join([a["How agents are built"], a["Agent catalog"], t["Agent templates"], t["Model catalog"],
                   a["Workflows"], a["Industry packs"], a["Plans"]])
    write("94-appendix-e-agents.md",
          "# Appendix E — Agent Catalog\n\nThis appendix lists the ten agent templates, their tools and live status, "
          "the model catalog, and the workflow, industry-pack and plan settings that configure agent work. "
          "Chapter 7 describes each agent and Chapter 12 the workflows.\n\n" + caption_tables(e, "Agents"))
    write("95-appendix-f-tools.md",
          "# Appendix F — Tool Catalog\n\nThis appendix lists every tool an agent can call, with its category, action level, "
          "policy, handler and the templates that include it. Chapter 11 explains the action levels; Appendix E lists the "
          "templates.\n\n" + caption_tables(t[""], "Tools"))
    write("96-appendix-g-integrations.md",
          "# Appendix G — Integration Catalog\n\nThis appendix lists every integration with its status in code, what agents "
          "can do through it, its approval rule and what it needs to run for real. Chapter 25 explains the OAuth flow, token "
          "encryption, imports and the webhook security model. None of the OAuth providers has been connected in this "
          "environment.\n\n" + caption_tables(a["Integrations"], "Integrations"))


# ---------------------------------------------------------------- B, C, H, I
def appendix_from(fname: str, title: str, src: str, intro: str, prefix: str) -> None:
    text = f"# {title}\n\n{intro}\n\n" + caption_tables(body(src), prefix)
    write(fname, text)


# ---------------------------------------------------------------- D: env names
ENV_DESC = {
    "LOG_LEVEL": "Minimum log level of the API and worker",
    "POSTGRES_USER": "Database user created by the local PostgreSQL container",
    "POSTGRES_PASSWORD": "Password of that database user (secret)",
    "POSTGRES_DB": "Database name",
    "POSTGRES_PORT": "Host port of the local PostgreSQL container",
    "REDIS_PORT": "Host port of the local Redis container",
    "REDIS_URL": "Redis connection URL (rate limits)",
    "API_PORT": "Port the API listens on",
    "PUBLIC_API_URL": "Public base URL of the API (OAuth callbacks, webhook URLs)",
    "WEB_PORT": "Port the web application listens on",
    "GEMINI_API_KEY": "Google Gemini API key (secret; optional; commented out in the template)",
    "GEMINI_BASE_URL": "Override of the Gemini API base URL (optional; commented out)",
    "ANTHROPIC_API_KEY": "Anthropic API key (secret; optional; commented out in the template)",
    "AI_REQUEST_TIMEOUT_SECONDS": "Timeout of one request to an AI provider",
    "AGENT_TEST_RUNS_PER_HOUR": "Limit on Agent Studio test runs per hour",
    "TASKS_PER_HOUR": "Limit on tasks submitted per organization per hour",
    "WORKER_CONCURRENCY": "Number of tasks one worker process runs at the same time",
    "TASK_LEASE_SECONDS": "Lease length after which an abandoned task can be reclaimed by another worker",
    "ACCESS_TOKEN_TTL_SECONDS": "Lifetime of an access token",
    "REFRESH_TOKEN_TTL_SECONDS": "Lifetime of a refresh token",
    "ALLOW_REGISTRATION": "Whether new accounts may register",
    "LOGIN_RATE_LIMIT_ATTEMPTS": "Sign-in attempts allowed per window",
    "LOGIN_RATE_LIMIT_WINDOW_SECONDS": "Length of the sign-in rate-limit window",
    "EMAIL_VERIFICATION_TTL_HOURS": "Lifetime of an email verification link",
    "PASSWORD_RESET_TTL_MINUTES": "Lifetime of a password reset link",
    "SMTP_PORT": "SMTP server port",
    "SMTP_USERNAME": "SMTP user name",
    "SMTP_PASSWORD": "SMTP password (secret)",
    "EMAIL_FROM": "Sender address of system email",
    "GOOGLE_OAUTH_CLIENT_SECRET": "Google OAuth client secret (secret)",
    "MICROSOFT_OAUTH_CLIENT_ID": "Microsoft Entra application (client) id",
    "MICROSOFT_OAUTH_CLIENT_SECRET": "Microsoft Entra client secret (secret)",
    "SLACK_CLIENT_ID": "Slack app client id",
    "SLACK_CLIENT_SECRET": "Slack app client secret (secret)",
    "HUBSPOT_CLIENT_ID": "HubSpot app client id",
    "HUBSPOT_CLIENT_SECRET": "HubSpot app client secret (secret)",
    "QUICKBOOKS_CLIENT_ID": "Intuit (QuickBooks) app client id",
    "QUICKBOOKS_CLIENT_SECRET": "Intuit app client secret (secret)",
    "GOOGLE_OAUTH_CLIENT_ID": "Google OAuth client id. Each provider needs a registered OAuth app with the redirect URI `{PUBLIC_API_URL}/api/v1/integrations/oauth/<provider>/callback`; left empty, the integration shows \"Not configured\"",
    "AI_PROVIDERS": "",
}
GROUP_NOTE = {
    "AI providers (server-side only; never exposed to the browser)": "Without any key, agents can be configured but not run. Gemini's free tier may use prompts to improve Google's products. Claude is required for the `web.search` and `web.fetch` tools.",
}


def appendix_d() -> None:
    raw = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    rows, comment, group = [], [], ""
    defined = {m.group(1) for l in raw if (m := re.match(r"^([A-Z][A-Z0-9_]*)=", l.strip()))}
    for line in raw:
        s = line.strip()
        if not s:
            comment = []
            continue
        g = re.match(r"^# --- (.+?) -+$", s)
        if g:
            group, comment = g.group(1).strip(), []
            continue
        cv = re.match(r"^#\s*([A-Z][A-Z0-9_]*)=", s)
        if cv and cv.group(1) not in defined:
            rows.append((group, cv.group(1), ENV_DESC.get(cv.group(1), "")))
            continue
        if s.startswith("#"):
            c = s.lstrip("#").strip()
            if not re.match(r"^[-=]{3,}", c) and "=" not in c and "print(" not in c and "{PUBLIC_API_URL}" not in c:
                comment.append(c)
            continue
        m = re.match(r"^([A-Z][A-Z0-9_]*)=", s)
        if m:
            name = m.group(1)
            desc = ENV_DESC.get(name) or " ".join(comment).replace("Generate a real one with:", "").strip()
            if group.startswith("AI providers") and name not in ENV_DESC:
                desc = ""
            rows.append((group, name, desc))
            comment = []
    lines = [
        "# Appendix D — Environment Variable Catalog",
        "",
        "Configuration is read from environment variables (`apps/api/app/core/config.py`, Pydantic settings). "
        "This catalog lists the variable **names** in the repository's `.env.example`, grouped as in that file. Descriptions come from the file's comments "
        "or, where it has none, from how `config.py` uses the variable. "
        "**No values are reproduced**: neither the example defaults nor the values in the git-ignored `.env`, which this book never read.",
        "",
    ]
    cur = None
    for grp, name, desc in rows:
        if grp != cur:
            cur = grp
            lines += ["", f"## {grp}", ""]
            if grp in GROUP_NOTE:
                lines += [GROUP_NOTE[grp], ""]
            lines += [f"Table: Environment variables — {grp}", "", "| Variable | Description |", "| --- | --- |"]
        lines.append(f"| `{name}` | {(desc or '—').replace('|', chr(92) + '|')} |")
    lines += [
        "",
        "> **Analysis.** Secrets in this list (signing keys, the credentials-encryption key, AI provider keys, OAuth client secrets, "
        "database and SMTP passwords) are read from the process environment. Chapter 34 recommends a secret manager or KMS before production (R-6).",
    ]
    write("93-appendix-d-environment.md", "\n".join(lines) + "\n")
    print("  env vars:", len(rows))


# ---------------------------------------------------------------- L: diagrams
def appendix_l() -> None:
    used: dict[str, list[str]] = defaultdict(list)
    pat = re.compile(r"\]\(\.\./(diagrams/svg|assets/screenshots)/([^)\s\"]+)")
    for ch in sorted(OUT.glob("*.md")):
        if ch.name.startswith("9"):
            continue
        for m in pat.finditer(ch.read_text(encoding="utf-8")):
            used[m.group(2)].append(ch.stem)
    lines = [
        "# Appendix L — Diagram Source Index",
        "",
        "Every diagram in this book is drawn from editable source text (Mermaid) kept in `NEXUS_AI_Documentation/diagrams/src/` "
        "and rendered to SVG in `diagrams/svg/` by `tools/render_diagrams.mjs`. Files prefixed `repo-` are taken from the repository's own documentation "
        "(`docs/architecture/*.md`); files prefixed `new-` were drawn for this book from the code they cite. Screenshots are in `assets/screenshots/` and were "
        "captured from the locally running application with demo data on 2026-12-08; they were not edited beyond cropping.",
        "",
        "Table: Diagram sources and where each appears",
        "",
        "| Source file | Origin | Used in |",
        "| --- | --- | --- |",
    ]
    for src in sorted((DOC / "diagrams" / "src").glob("*.mmd")):
        svg = src.stem + ".svg"
        origin = "Repository docs" if src.stem.startswith("repo-") else "Drawn for this book"
        where = ", ".join(sorted(set(used.get(svg, [])))) or "Architecture Atlas only"
        lines.append(f"| `{src.name}` | {origin} | {where} |")
    lines += ["", "Table: Screenshots and where each appears", "", "| File | Used in |", "| --- | --- |"]
    for png in sorted((DOC / "assets" / "screenshots").glob("*.png")):
        where = ", ".join(sorted(set(used.get(png.name, [])))) or "—"
        lines.append(f"| `{png.name}` | {where} |")
    write("9l-appendix-l-diagrams.md", "\n".join(lines) + "\n")


# ---------------------------------------------------------------- M: status
def appendix_m() -> None:
    feats = json.loads((DOC / "build" / "features.json").read_text(encoding="utf-8"))
    counts: dict[str, int] = defaultdict(int)
    for f in feats:
        counts[f["status"]] += 1
    lines = [
        "# Appendix M — Implementation Status Matrix",
        "",
        f"This matrix lists all {len(feats)} features of the implementation audit (`research/IMPLEMENTATION_AUDIT.md`) with their classification and the evidence behind it. "
        "Chapter 39 discusses the matrix; the workbook `NEXUS_AI_Feature_and_Implementation_Matrix.xlsx` contains the same data with filters.",
        "",
        "Table: Feature counts by classification",
        "",
        "| Classification | Features |",
        "| --- | --- |",
    ]
    order = [
        "Implemented and verified",
        "Implemented but not independently verified",
        "Partially implemented",
        "Requires external credentials or configuration",
        "Planned",
        "Not implemented",
    ]
    for k in order:
        lines.append(f"| {k} | {counts.get(k, 0)} |")
    lines.append(f"| **Total** | **{len(feats)}** |")
    area = None
    for f in feats:
        if f["area"] != area:
            area = f["area"]
            lines += ["", f"## {area}", "", f"Table: Implementation status — {area}", "", "| ID | Feature | Status | Evidence |", "| --- | --- | --- | --- |"]
        fl = f["fields"]
        ev = fl.get("Backend") or fl.get("Frontend") or ""
        if ev in ("", "\u2014", "—"):
            ev = fl.get("Frontend") or fl.get("Database") or ""
        tests = fl.get("Tests") or ""
        if tests in ("—", "\u2014"):
            tests = ""
        evidence = ev if not tests else f"{ev}; tests: {tests}"
        evidence = evidence.replace("\n", " ")
        if len(evidence) > 420:
            evidence = evidence[:417].rsplit(" ", 1)[0] + " …"
        bm = re.match(r"\*\*(.+?)\*\*\s*\((.*)\)\s*$", fl.get("Status", ""))
        basis_txt = bm.group(2) if bm else ""
        basis_txt = basis_txt.replace("automated tests (integration tests use real PostgreSQL and Redis)", "automated tests")
        basis = f" ({basis_txt})" if basis_txt else ""
        lines.append(f"| {f['id']} | {f['title']} | {f['status']}{basis} | {evidence or '—'} |")
    write("9m-appendix-m-status.md", "\n".join(lines) + "\n")


def main() -> int:
    appendix_a()
    appendix_from(
        "91-appendix-b-database.md",
        "Appendix B — Database Table Catalog",
        "03-database.md",
        "This catalog lists every table of the NEXUS AI database as read from the running development database (migration head `0020`) and matched to the SQLAlchemy models. Chapter 22 explains the data model, the row-level security policies and the database roles.",
        "Database",
    )
    appendix_from(
        "92-appendix-c-api.md",
        "Appendix C — API Endpoint Catalog",
        "02-api-routes.md",
        "This catalog lists every HTTP route of the API with its handler, source line and access level. Chapter 32 explains the API conventions (versioning, error envelope, request ids, authentication).",
        "API routes",
    )
    appendix_d()
    appendix_e_f_g()
    appendix_from(
        "97-appendix-h-security.md",
        "Appendix H — Security Control Catalog",
        "06-security-controls.md",
        "This appendix lists the security controls S-01 to S-29 with the code that implements each and the tests that exercise it. Chapters 23 and 24 discuss them.",
        "Security controls",
    )
    appendix_from(
        "98-appendix-i-tests.md",
        "Appendix I — Test Evidence Catalog",
        "07-tests.md",
        "This appendix lists every automated test by file, as collected on 2026-12-08. Chapter 33 describes the test strategy.",
        "Tests",
    )
    appendix_l()
    appendix_m()
    appendix_k()
    return 0





# ---------------------------------------------------------------- K: references
def appendix_k() -> None:
    import html

    text = (DOC / "research" / "EXTERNAL_RESEARCH.md").read_text(encoding="utf-8")
    refs = text[text.index("## References"):].splitlines()[1:]
    out = [
        "# Appendix K — Research References",
        "",
        "Citations in the form [E*n*] refer to this list. It reproduces the bibliography of the external research "
        "(`research/EXTERNAL_RESEARCH.md`). Every source was accessed on 2026-12-08. Flags mark how far each source was checked:",
        "",
        "- *search-only*: known from search-engine summaries; the primary page was not read.",
        "- *unverified*: not fetched in the research session.",
        "- *third-party*: not the vendor's own page.",
        "- *vendor*: the publisher sells in this market.",
        "",
        "\"n.d.\" means that no date is shown on the page.",
        "",
        "Internal evidence is cited by repository path throughout the book rather than in this list. The main internal sources were:",
        "",
        "- the application code under `apps/` and `packages/`;",
        "- the repository documentation under `docs/`;",
        "- the audit inventories in `NEXUS_AI_Documentation/sources/audit/`;",
        "- `research/IMPLEMENTATION_AUDIT.md` and `research/TECHNICAL_RESEARCH.md`.",
        "",
    ]
    for line in refs:
        s = line.strip()
        if not s or s.startswith("All accessed"):
            continue
        h = re.match(r"^\*\*([A-E])\. (.+)\*\*$", s)
        if h:
            out += ["", f"## {h.group(1)}. {h.group(2)}", ""]
            continue
        m = re.match(r"^(\d+)\.\s+(.*)$", s)
        if not m:
            continue
        n, body_ = m.group(1), html.escape(m.group(2), quote=False)
        body_ = re.sub(r"(https?://[^\s<]+[^\s<.,;)])", r'<a href="\1">\1</a>', body_)
        body_ = re.sub(r"\*\*\[([a-z-]+)\]\*\*|\[([a-z-]+)\]", lambda mm: f'<span class="flag">{mm.group(1) or mm.group(2)}</span>', body_)
        out.append(f'<p class="ref" id="ref-E{n}"><span class="refnum">[E{n}]</span> {body_}</p>')
    write("9k-appendix-k-references.md", "\n".join(out) + "\n")


if __name__ == "__main__":
    sys.exit(main())
