# Operations Intelligence

Once agents and workflows do real work, a business needs to know whether that work is flowing: are tasks waiting for a worker, are approvals piling up, is a scheduled workflow silently not running, is one step always the slowest? The Operations module answers these questions from records the platform already keeps. Its service header sets the tone: *nothing is written and nothing is estimated — medians are SQL `percentile_cont` over recorded timestamps, and findings are fixed rules over those measurements, each carrying the evidence it was based on.*

## What is measured

`operations_overview` (`services/operations.py`) reads, through the caller's tenant session, the following measurements for a chosen period (default 30 days):

Table: Operations measurements

| Area | Measurements |
| --- | --- |
| Tasks | Counts by status; queued now and the oldest queue wait; running tasks that have passed their worker lease ("stalled"); median queue wait and median run time; most common error codes |
| Approvals | Pending now and the oldest wait; approved, rejected, expired, executed and failed counts; median decision time; statistics per tool |
| Workflows | Per workflow: runs, successes, failures, success rate (in basis points), the most common error, whether a scheduled run is late (more than 10 minutes past due, `SCHEDULE_GRACE`) |
| Steps | Median time per workflow step (waiting plus running), to find the slowest |
| Backlog | Six counts across the business (below) |

Table: The business backlog

| Backlog item | Source |
| --- | --- |
| Tasks waiting for a worker | `tasks` in `queued` |
| Approvals waiting for a decision | `approvals` in `pending` |
| Contact follow-ups past their date | `contacts.next_follow_up_on` before today |
| Open deals past their expected close | `deals` in an open stage with `expected_close_on` before today |
| Sent invoices past their due date | `finance_invoices` in `sent` with `due_date` before today |
| Marketing content awaiting review | `marketing_content` in `in_review` |

Each backlog item links to the page where it can be dealt with.

## Findings: fixed rules with evidence

Instead of asking a model to "spot problems", the service applies a small set of **fixed rules** to the measurements. Each finding has a severity, a title and an **evidence** sentence built from the numbers that triggered it.

Table: Finding rules and thresholds

| Severity | Finding | Rule |
| --- | --- | --- |
| Critical | Tasks stopped reporting progress | Any running task past its worker lease |
| Critical | "*Workflow*" missed its scheduled run | A scheduled run more than 10 minutes overdue |
| Warning | Tasks are waiting for a worker | Oldest queued task waiting more than 15 minutes (`QUEUE_WAIT_WARNING_SECONDS`) |
| Warning | "*Workflow*" fails often | Failure rate at least 25 % (`FAILURE_RATE_WARNING_BPS = 2,500`) over at least 4 finished runs (`MIN_RUNS_FOR_RATE`) |
| Warning | Repeated task failure: *code* | The same error code on at least 3 tasks (`REPEATED_ERROR_COUNT`) |
| Warning | Approvals are waiting more than a day | Oldest pending approval older than 24 hours |
| Warning | Approvals expired without a decision | Any approval expired in the period |
| Info | "*Step*" is the slowest step of "*Workflow*" | The slowest step's median is at least twice the second-slowest step's (`BOTTLENECK_FACTOR = 2`); only steps with at least 3 tasks are compared (`MIN_TASKS_FOR_BOTTLENECK`) |
| Warning / Info | Overdue business items | Open counts of overdue invoices (warning), overdue follow-ups and deals past their close date (info) |

> **Analysis.** Rule-based findings are less "intelligent" than a model's commentary, and that is their strength. They are reproducible, explainable, testable (`test_backlog_and_findings_state_their_evidence`) and cannot hallucinate a problem. The thresholds are reasonable defaults for a small team but are constants in code; making them organization settings is a small enhancement (Chapter 41).

## The Operations page

![The Operations page: findings with severity and evidence at the top; task, approval and workflow health with medians; workflow step timings; and the business backlog with links. Captured from the local development build on 2026-12-08 (dark theme). The page refreshes every 60 seconds.](../assets/screenshots/19-1-operations.png "Operations page")

The page refreshes every 60 seconds (`hooks/use-operations.ts`). Operations is **readable by viewers** — everyone in the organization can see how work is flowing (`test_operations_is_isolated_and_readable_by_viewers`) — and isolated per organization by row-level security.

## The Operations Agent

Table: Operations tools (both Level 0)

| Tool | Returns |
| --- | --- |
| `operations.overview` | Task, approval and workflow health for the last N days (default 30): counts, medians, findings and backlog |
| `operations.recent_failures` | The most recent failed tasks with their error code and message |

The Operations Agent explains the measurements and findings in plain language and suggests next steps — for example, that a workflow failing with `provider_billing` needs a funded provider account rather than a change to the workflow. It cannot change anything: there is no operations write tool. `test_operations_agent_reads_measurements` checks that the agent receives the measured figures.

> **Internal evidence.** In the demo organization on 2026-12-09 the page shows seven tasks (five succeeded, two failed with different provider errors, so no "repeated failure" finding), one pending approval (less than a day old), and one event workflow with one successful run. No critical finding is shown, which matches the records.

## Status

Table: Operations capabilities and their status

| Capability | Status |
| --- | --- |
| Task, approval, workflow and step measurements with medians | Implemented and verified (4 integration tests, live page) |
| Rule-based findings with evidence | Implemented and verified |
| Cross-module backlog | Implemented and verified |
| Read-only Operations Agent | Implemented and verified (test); live run not recorded |
| Alerts by email or Slack when a critical finding appears | Not implemented |
| Configurable thresholds, infrastructure metrics (CPU, queue depth across workers) | Proposed future enhancement |
