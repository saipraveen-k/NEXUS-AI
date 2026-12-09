# Final Documentation QA — NEXUS AI Project Book

QA date: 2026-12-09 · Book version 1.0

Source of truth: the local repository. The application source is at commit `191d821`; HEAD `08321a3` adds documentation only. No application source, schema, migration, configuration or deployment file was changed by this documentation project.

## 1. Deliverables

| Deliverable | Result |
| --- | --- |
| `NEXUS_AI_Complete_Research_and_Technical_Documentation.pdf` | 373 A4 pages (5 landscape pages for wide ER diagrams), 16.8 MB |
| `NEXUS_AI_Architecture_Atlas.pdf` | 66 pages (19 landscape), 52 diagrams, 1.0 MB |
| `NEXUS_AI_Project_Research_and_References.pdf` | 32 pages, 1.3 MB |
| `NEXUS_AI_Feature_and_Implementation_Matrix.xlsx` | 13 sheets (details below) |
| `FINAL_DOCUMENTATION_QA.md` | This file |
| Sources | `chapters/` (43 chapters and 13 appendices), `research/`, `diagrams/src` (52 Mermaid files), `diagrams/svg` (52), `assets/screenshots` (26), `sources/audit`, `tools/` |

The workbook has these sheets:

- README
- Feature inventory (98)
- Frontend (33)
- Backend (143 modules)
- Agents (10)
- Tools (38)
- Database (40)
- APIs (164)
- Integrations (8)
- Security (29)
- Tests (459 named tests)
- Known limitations (56)
- Roadmap (42)

Every row has an evidence path and a status.

## 2. Book structure

The book follows the order in the brief:

1. Cover
2. Title page
3. Project information, document version and status, and how to read the evidence
4. Chapter 1, the executive summary
5. Contents
6. List of figures (78)
7. List of tables (221)
8. Fifteen part divider pages
9. Chapters 1–41
10. Chapter 42, case studies (eight studies, each covering the eleven required attributes, with an evidence label: recorded, tested or hypothetical)
11. Chapter 43, conclusion
12. Appendices A–M

The appendices are:

| Appendix | Contents |
| --- | --- |
| A | Project structure |
| B | Database tables |
| C | API endpoints |
| D | Environment variables (names only) |
| E | Agents |
| F | Tools |
| G | Integrations |
| H | Security controls |
| I | Tests |
| J | Glossary |
| K | References (150) |
| L | Diagram source index |
| M | Implementation status matrix |

## 3. Automated checks

| Check | Method | Result |
| --- | --- | --- |
| All 41 required chapters present | File count | 43 chapters (41 + case studies + conclusion) and 13 appendices |
| Internal links resolve | HTML: every `href="#…"` has a target. PDF: every link annotation resolves to a named destination | Book: 1,264 internal links, 0 broken. Atlas: 52, 0 broken. Research volume: 223, 0 broken |
| External links | Link annotations with URIs | Book 197; research volume 285 |
| PDF bookmarks | Document outline | Book 575, Atlas 55, research volume 49 |
| Contents page numbers | Two-pass build; the numbers are read from the PDF's named destinations and the build repeats until stable | Spot checks match: chapters 12 and 42, Appendix M, section 22.3, table 38.2, figure 13.1 |
| Overflow and clipping | Print layout at text width: no table, code block, paragraph, figure or heading exceeds its column | 0 overflowing elements in all three volumes |
| Broken images | Every image loads | 0 broken. 28 diagram SVGs were not valid standalone XML (unclosed `<br>` in Mermaid labels); they were fixed and the renderer now writes valid XML |
| Duplicate figures | The build refuses a figure that is used twice; screenshot SHA-256 comparison | 78 figures, each used once (52 diagrams and 26 screenshots). Chapter 42 refers to the Chapter 29 figure by cross-reference |
| Duplicate HTML ids | DOM scan | None |
| Unrendered markup | Searched the output for `[[`, `![`, `Table:`, `](../`, `**` | None |
| Blank pages | Body-area pixel variance on every page | None after the code-block page-break fix. Part divider pages are intentionally full-bleed |
| Fonts | PDF font resources | Body fonts (Segoe UI, Consolas) are embedded as subsets. Headings use Bahnschrift, which Chrome embeds as Type 3. Running headers and footers use base-14 Helvetica, which is not embedded |
| Secrets | Compared every deliverable (3 PDFs, XLSX, chapters, research, HTML) with the values in the git-ignored `.env` (read only for this comparison and never printed), and with patterns for Google and Anthropic keys, private keys, JWTs, Fernet-like keys and password assignments | 0 hits |
| Personal data | Searched for the owner's email, the demo account and `@gmail.com` | None. Only fictional `@example.com` addresses appear, in examples |
| Environment catalog | Appendix D is generated from `.env.example` names and comments | Names and descriptions only, with no values. Command lines and example values in comments were filtered out |
| Leftover processes | Headless Chrome with `nexus-cdp-*` profiles | None running; 38 temporary profiles removed |

## 4. Content accuracy checks done during writing

These corrections were made while writing and are kept in the chapters:

- **`drafts.create`** is a Level 1 (internal) tool, not Level 2. Chapters 12, 14 and 15 were corrected.
- **The live workflow run of 2026-12-08** is now described as it actually happened, in Chapters 12 and 14. Step 1 concluded that no lead could be marked "HOT". The substring condition still matched (D-12), and step 2's `drafts.create` became a pending approval.
- **Earlier chapter corrections:**
  - Chapter 12: a citation was corrected (E91 → E97).
  - Chapter 13: the health components and checklist were corrected.
  - Chapter 14: the append-only rules for interactions and the HubSpot "never overwrites" rule were corrected.
  - Chapter 15: the follow-up windows were corrected.
  - Chapter 19: the operations rules were corrected.
  - Chapter 20: scheduled briefings are now classified as partially implemented.
  - Chapter 21: invitations are not emailed, and there is no industry field.
  - Chapter 22: the real RLS policy expressions are now shown.
  - Chapter 23: a duplicated figure was removed.
  - Chapter 24: the precise SSRF residual risk is now stated.
  - Chapter 27: the licence is now described as absent.
  - Chapters 30–32: wording was corrected.
  - Chapter 43: the claim about RLS and system sessions was corrected (system sessions run as the connecting role).
- **TD-07** (uncommitted working tree) is now marked resolved. The 13 files were committed as `191d821` on 2026-12-08, and the roadmap item was removed.
- **Code-level inconsistencies** were reported in Chapter 40 (T-01–T-10), not fixed, because the brief forbids changing source.
- **Status counts** match everywhere: 98 features, of which 71 are implemented and verified, 2 are implemented but not independently verified, 5 are partial, 10 need credentials, 8 are planned and 2 are not implemented. The chapters also agree on 164 routes, 39 tables, 112 policies, 536 tests, 72 role-checked routes and 38 tools.
- **"Production-ready"** appears only as a negative or as a claim to avoid.

## 5. Known limitations of the documentation

- **Reference coverage.** Appendix K lists all 150 sources gathered in the external research. 92 are cited individually in the book. Others are cited through ranges, such as [E82–E87], which link to the first source of the range, or are used only in the research volume.
- **Flagged sources.** Sources marked *search-only* or *unverified* were not read at the primary page. The flag is shown in Appendix K, and the book does not rely on them alone for key numbers.
- **What was not verified.** CI runs on GitHub, Docker image builds, OAuth providers, Claude models, live Supervisor delegation, performance, and real users were not verified (Chapter 40).
- **Test catalog.** The Tests sheet and Appendix I list test names. Parametrized web cases are listed once (118 titles cover 152 web tests). The 43 shared-types tests are counted but not itemized.
- **Screenshots.** They show the local demo organization on 2026-12-08. The book copy is resized for print (1800 px JPEG); the originals in `assets/screenshots/` are unchanged.
- **Cost figures.** Chapter 38 uses list prices accessed on 2026-12-08 and one measured run. Gemini 3.6 Flash prices change on 2027-01-01.

## 6. How to rebuild

```powershell
python tools/extract_features.py
python tools/make_appendices.py
python tools/build_all.py
python tools/make_matrix.py
```

Requirements:

- Python 3.10 with mistune, pypdf, reportlab, openpyxl, Pillow and pypdfium2 (pypdfium2 is used only for QA thumbnails).
- Node 22 and Google Chrome.
- `tools/render_diagrams.mjs` re-renders the diagrams. It needs internet access to load Mermaid 11 from a CDN.
