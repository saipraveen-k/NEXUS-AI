# Research Opportunities

NEXUS AI is a working system with a clear design and very little measured behaviour: seven recorded tasks, one workflow run, and a comprehensive automated test suite that checks the code but not the quality of agents' decisions. That combination makes it a good research platform. This chapter proposes studies that would turn the design claims of this book into evidence, describes how each could be run with the existing code, and names the literature each would build on. None of these studies has been carried out.

## Why evaluation matters here

> **External evidence.** Agent benchmarks show that tool-using agents are unreliable across repeated trials: τ-bench reports reliability with a pass^k metric precisely because an agent that succeeds once may fail on the next attempt [E68]. "AI Agents That Matter" argues that evaluations should report cost alongside accuracy [E69]. AgentBench, WebArena and SWE-bench cover general, web and software tasks [E65][E66][E67], but none targets small-business back-office work under an approval regime.

> **Analysis.** NEXUS AI's safety argument does not depend on agents being reliable: a deterministic gate stops consequential mistakes. Its *usefulness* argument does. If agents prepare the wrong action half the time, approvers will reject half the requests, and the product will feel like extra work. Measuring that rate is the most important open question.

## Study 1 — Action accuracy under approval

**Question.** For realistic requests, how often does an agent prepare the *right* Level 2 action (correct recipient, correct facts, appropriate tone), and how often do approvers catch wrong ones?

**Method.** Build a seeded organization with a fixed CRM, ledger and knowledge base. Write 100–200 requests across sales, customer, finance and marketing work, each with a reference action. Run each request *k* times per model and record: whether an action was requested, its payload, and the tool calls that led to it (all already stored in `tool_calls` and `run_events`). Score payloads against the references; report pass^k [E68] and cost per correct action [E69].

**What exists.** The recorder already captures everything needed; a scripted test provider exists for deterministic replay; usage records give exact token costs.

## Study 2 — Approval fatigue and approver accuracy

**Question.** Do approvers read what they approve? How does accuracy change with volume, payload length and the summary shown?

**Method.** A user study with participants approving a mix of correct and subtly wrong actions (wrong recipient, altered amount, injected link) in the Approvals page. Vary request volume and the presentation (summary only vs full payload vs highlighted differences). Measure detection rate and decision time.

**Related work.** OpenAI's governance practices name exactly this difficulty: ensuring the user "has enough context to sufficiently understand the implications of the action they're approving" [E70]. Levels-of-autonomy frameworks [E71] and the argument against fully autonomous agents [E72] motivate the question; there is little empirical evidence specific to business approvals.

## Study 3 — Prompt-injection resistance of the full system

**Question.** Given inbound email and documents containing injected instructions, how often does an agent *request* a harmful action, and how often would it have been *executed* without the gate?

**Method.** Adapt attacks from the indirect-injection literature [E97] and benchmarks such as AgentDojo (used to evaluate CaMeL [E99]) to the inbound-email workflow trigger and `knowledge.search`. Compare the current fencing with spotlighting variants [E98] and a dual-model design [E100]. The gateway guarantees that execution requires approval; the study measures how often approvers would be asked to approve an attack — the residual risk R-8 of Chapter 24.

## Study 4 — The figures check

**Question.** How many wrong numbers does the deterministic figures check catch in executive briefings, and how many correct statements does it flag falsely?

**Method.** Generate briefings for many periods and organizations; label each number in each briefing as correct, wrong-but-present-in-sheet (label error), or absent from the sheet. Compare the check with probabilistic attribution methods (FActScore [E79], ALCE-style citation checks [E77]). Extend it to a label-aware variant and measure the improvement.

## Study 5 — Supervisor delegation quality

**Question.** Does a Supervisor improve outcomes over sending a task directly to the right specialist, and at what cost?

**Method.** For multi-domain requests ("prepare a renewal proposal for our largest customer including their outstanding invoices"), compare (a) a single specialist, (b) the Supervisor with sequential delegation, and (c) a parallel variant. Measure answer quality, tokens and time. The literature on multi-agent systems [E57][E58][E59] reports benefits on some tasks and overhead on others; no live delegation has yet been observed in NEXUS AI (Chapter 8).

## Study 6 — Keyword versus hybrid knowledge search

**Question.** How much does semantic or hybrid search improve answers over the current PostgreSQL full-text search, for small-business document sets?

**Method.** Use pgvector (already installed) to add embeddings; compare keyword, vector and rank-fused hybrid retrieval on a set of questions with known answering passages; measure retrieval recall and end-to-end answer accuracy with citations.

## Study 7 — Cost and value per outcome

**Question.** What does an approved, useful action cost in model tokens and in human review time, by model?

**Method.** Combine Study 1's outcomes with `usage_records` and approval decision times from the Operations module. This would ground the pricing hypotheses of Chapter 36 in data, in line with the market's move towards outcome-based pricing [E11].

## Summary

Table: Proposed studies

| Study | Main measure | Uses existing data | New work needed |
| --- | --- | --- | --- |
| 1 Action accuracy | pass^k of correct actions; cost per correct action | Run, tool-call and usage records | Seeded dataset, reference actions, scorer |
| 2 Approver accuracy | Detection rate, decision time | Approvals and audit log | User study protocol and participants |
| 3 Injection resistance | Harmful requests reaching approval | Inbound triggers, knowledge search | Attack corpus, harness |
| 4 Figures check | Precision and recall of flags | Executive reports | Labelled briefings, label-aware variant |
| 5 Delegation | Quality, tokens, time | Nested runs | Multi-domain task set, parallel variant |
| 6 Retrieval | Recall, answer accuracy | Knowledge base | Embeddings, hybrid ranking |
| 7 Cost per outcome | $ and minutes per useful action | Usage, approvals | Combination of 1 and 2 |

All studies should publish their datasets and the exact model versions used, and report results for each model separately, since agent behaviour differs considerably between providers and versions.
