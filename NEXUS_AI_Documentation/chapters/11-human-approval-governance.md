# Human Approval and Governance

This chapter explains how NEXUS AI keeps people in control of what agents do. It covers the action levels, the approval gateway and its payload binding, expiry, idempotency and replay protection, execution after approval, the audit history and the organization's policy settings, with concrete scenarios for email, calendar, Slack and webhook actions. It ends with the case against unrestricted autonomous action.

## Why unrestricted autonomous external actions are dangerous

An agent's decisions are produced by a language model reading text, and some of that text is not under the business's control: inbound emails, web pages, uploaded documents, CRM notes written by others, webhook payloads. Three well-documented risks follow:

1. **Indirect prompt injection.** Text inside a retrieved document or an email can carry instructions that redirect the agent [E97]. Defences that mark untrusted input reduce attack success sharply — "spotlighting" cut it from over 50% to under 2% in one study [E98] — but reduce is not eliminate.
2. **Excessive agency.** OWASP ranks giving an LLM application more functionality, permissions or autonomy than it needs as a top-ten risk (LLM06) [E91]; its 2026 list for agentic applications adds goal hijacking (ASI01) and human-agent trust exploitation (ASI09) [E93].
3. **Unreliability.** Policy-bound tool agents fail a meaningful fraction of the time even on benchmark tasks, and reliability drops further across repeated trials [E68].

An agent that can send email, post to a channel or call a webhook on its own would turn each of these into an external, often irreversible, act in the business's name — a promise to a customer, a message to the wrong person, a payload to a partner's system. Mitchell et al. argue on these grounds that fully autonomous agents should not be developed [E72]; OpenAI's governance practices recommend requiring approval for consequential actions [E70]. NEXUS AI's design takes that recommendation literally and enforces it in code.

## Action permission levels

Every tool in the registry declares a level (`ActionLevel` in `tools/registry.py`); the level, not the model, decides what happens.

Table: The three action levels

| Level | Meaning | Count | Tools | Default policy |
| --- | --- | --- | --- | --- |
| 0 — Read | Reads data; changes nothing | 28 | CRM, finance, marketing, operations, executive and knowledge reads; workspace reads; Gmail/Outlook search and read; calendar lists; Slack list/read; web search/fetch | Runs automatically if on the agent's allowlist |
| 1 — Internal | Changes the organization's own records | 4 | `crm.log_interaction`, `crm.set_follow_up`, `marketing.draft_content`, `drafts.create` | Requires approval unless the organization enables `auto_execute_level_1` |
| 2 — External | Acts outside the platform | 6 | `gmail.send`, `outlook.send_mail`, `calendar.create_event`, `outlook.create_event`, `slack.post_message`, `webhook.send` | **Always** requires approval |

Level 2 has no switch. There is no organization setting, role or agent configuration that lets an external action run without approval. As a second line of defence, every Level 2 handler refuses to run without an idempotency key, which only the approval gateway supplies — for example the Slack handler raises "Slack messages can only be posted from an approved request" and the calendar handlers "Events can only be created from an approved request" (`tools/google.py`, `tools/microsoft.py`, `tools/slack.py`, `tools/builtin.py`) — so even a programming error that called a handler directly would fail.

## The approval gateway

![The approval sequence: the worker inserts an approval with the payload, its hash and an expiry; an admin reads the card (payload, hash, who asked and why) and approves with the reviewed hash; the API recomputes the hash; if it differs, the request expired or was already decided, the answer is 409 and nothing runs; otherwise a single conditional update moves the request from pending to executing, the tool runs with the approval id as idempotency key, and the outcome is stored and audited. Source: `docs/architecture/flows.md` ("Approval gateway"), rendered unchanged.](../diagrams/svg/repo-flows-approval-gateway.svg "Approval gateway sequence")

![Approval states: `pending` becomes `executing` only when approved with a matching hash, or `rejected` by an admin, or `expired` after `expires_at`; `executing` ends `executed` or `failed`. All four end states are final. Source: `docs/architecture/flows.md`, rendered unchanged.](../diagrams/svg/repo-flows-approval-gateway-2.svg "Approval state machine")

### Approval records

An approval row (`approvals`, migration `0005`, 24 columns) stores who asked (`task_id`, `run_id`, `agent_id`, `agent_name`), what (`tool_name`, `level`, a human-readable `title` such as *Email "Quarterly update" to grace@example.com*, the task title as `context`), the **payload** (JSONB), the **payload hash**, the status, `expires_at`, and after a decision `decided_by_id`, `decided_at`, `decision_note`, `executed_at`, `execution_result` and `execution_error`.

### Payload hashing and integrity

The hash is computed by `payload_hash` in `services/approvals.py`:

```python
canonical = json.dumps({"tool": tool_name, "payload": payload},
                       sort_keys=True, separators=(",", ":"), ensure_ascii=False)
return hashlib.sha256(canonical.encode()).hexdigest()
```

Canonical JSON — sorted keys, no insignificant whitespace, Unicode preserved — means the same logical payload always produces the same hash. Including the **tool name** in the hash means the same payload cannot be replayed against a different tool.

Integrity is enforced at three levels:

1. **Database.** The application role has no `UPDATE` privilege on the payload column. Even an admin request, or a bug in a route, cannot change a stored payload (`test_database_forbids_payload_edits_even_for_admins`).
2. **Recompute.** On approval, the server recomputes the hash from the stored payload and compares it with the stored hash; a mismatch means the row was tampered with outside the application and fails with "The stored payload failed its integrity check."
3. **Reviewed hash.** The approver's request carries the hash of the payload rendered on their screen (`approval-card.tsx` sends `approval.payload_hash`, and the card shows the first twelve characters of it next to the exact JSON payload). If it differs from the stored hash, the answer is 409: "The payload changed since you reviewed it. Review the current version and approve again."

### Claiming: at most once

After the checks, a single conditional statement claims the approval:

```sql
UPDATE approvals SET status = 'executing', decided_by_id = :me, decided_at = now(), …
WHERE id = :id AND status = 'pending' AND expires_at > now() AND payload_hash = :reviewed
RETURNING id;
```

If two admins click *Approve* at the same moment, or one admin double-clicks, only one statement returns a row; the other gets 409 "This request was decided by someone else just now." The claim and an `approval.approved` audit entry (with the tool and the payload hash) commit together **before** the action runs.

### Approval expiry

Every approval expires after the organization's `approval_ttl_hours` (1–168, default 24), stored as `expires_at` when the request is created. An expired request is reported as `expired` (`_effective_status`), cannot be approved (the claim's `expires_at > now()` condition) and is excluded from the pending count. `test_expired_requests_cannot_be_approved` covers it.

### Idempotency and replay protection

The approval's id is passed to the tool as `ToolContext.idempotency_key`, and each connector uses it to make a repeat delivery harmless:

Table: How each external tool uses the approval id

| Tool | Idempotency mechanism (from the code) |
| --- | --- |
| `gmail.send` | Sets the email's `Message-ID` to `<approval-id@nexus-ai.invalid>` |
| `calendar.create_event` | Uses the approval id's hex digits as the Google event id, so a retry returns the existing event |
| `outlook.send_mail` | Looks for an already-sent message or a leftover draft tagged with the approval id before sending; returns `already_sent` if found (`test_send_is_idempotent_per_approval`) |
| `outlook.create_event` | Passes the approval id as Microsoft Graph's `transactionId` |
| `webhook.send` | Sends an `Idempotency-Key` header and the id in the signed body (`test_approving_exact_payload_executes_once_with_signature`) |
| `slack.post_message` | Relies on the gateway's single claim; Slack's API offers no idempotency key |

Replay is prevented by the combination: a decided approval can never return to `pending`; the claim requires `pending`; the hash binds the tool and payload; and the receiving system can de-duplicate on the id.

### Execution after approval

Once claimed, the gateway validates the stored payload against the tool's input model again and runs the handler **as the approver** — the `ToolContext` carries the approver's user id, the organization, the original task id and agent name, and the idempotency key. The outcome is stored (`executed` with the tool's result, or `failed` with an error message of up to 500 characters) and audited as `approval.executed` or `approval.execution_failed`.

Two design choices here are deliberate and should be understood by operators:

- **The agent run is not resumed.** The run that proposed the action finished long ago, having told the user the action was pending. The approved action executes on its own; the agent does not see its result. If follow-up work depends on the result, a person (or a later task) must start it.
- **The approver is the actor.** External systems and the audit log see the approver, not the agent and not the person who asked the agent. This puts accountability with the person who made the decision.

> **Analysis — residual risk.** The claim commits *before* the tool runs, and the result is written after. If the API process were killed between those two moments, the approval would remain in `executing` with no result, and no reaper exists for that state. The action may or may not have happened; the idempotency key makes a manual retry safe for Gmail, Outlook, calendars and webhooks, but not for Slack. A small reaper that marks long-`executing` approvals as `failed` for human review is a recommended improvement (Chapter 40).

## Organization policies

Admins configure the action policy on the Organization settings page (`components/modules/action-policy-card.tsx`; `PATCH /organizations/{id}/settings`, stored in `organizations.settings`):

Table: Organization governance settings

| Setting | Values | Effect |
| --- | --- | --- |
| `auto_execute_level_1` | off (default) / on | When on, Level 1 internal changes run without approval; Level 2 is unaffected |
| `approval_ttl_hours` | 1–168, default 24 | How long a request stays approvable |
| `require_two_factor` | off / on | Members without two-factor are refused on every organization route (Chapter 23) |

`test_level_1_follows_organization_policy` checks that the same Level 1 call becomes an approval with the setting off and runs directly with it on.

## Who decides

Only **owners and admins** may approve or reject (`AdminDep` on both routes); members and viewers can see the approvals inbox but not decide (`test_only_admins_decide_and_tenants_are_isolated`). The same test confirms that approvals of one organization are invisible to another. Rejection is final and audited with an optional note (`test_rejection_is_final`).

> **Analysis.** The current rule lets the admin who asked the agent also approve the agent's proposal. Two-person integrity — requiring "the presence of at least two authorized persons" [E88] — and GitHub's option to require approval from someone other than the last pusher [E89] are natural extensions for high-value actions. A per-tool "requires a different approver" setting is proposed in Chapter 41.

## The approvals inbox

![The Approvals page of the running application: a pending request created on 2026-12-08 when the Sales Agent's `drafts.create` call (Level 1) was held for approval during the "Hot lead follow-up" workflow. The card shows the agent, the reason, the exact JSON payload and the payload-hash fingerprint, with Approve and Reject actions for admins. Source: screenshot of `/approvals` captured from the running application.](../assets/screenshots/11-4-approvals.png "Approvals inbox")

## Audit history

Every decision and outcome is written to the append-only audit log (`services/audit.py`; the application role cannot update or delete audit rows — `test_audit_log_is_append_only_for_app_role`):

Table: Audit entries written by the gateway

| Action | When | Details recorded |
| --- | --- | --- |
| `approval.approved` | Claim succeeded | tool, payload hash, note |
| `approval.executed` | Tool succeeded | tool |
| `approval.execution_failed` | Tool failed | tool, error |
| `approval.rejected` | Admin rejected | note |

Together with the run's `approval.required` event, the tool call row (`approval_required`) and the approval row itself, this gives a complete chain: which agent version proposed what, in which task, for whom; who approved which exact payload (by hash) and when; and what happened when it ran. Chapter 21 shows the audit log page and its CSV export.

## Scenarios

The scenarios below use only implemented tools. Each Level 2 scenario requires the corresponding integration to be connected, which has not been done in this environment; the mechanics are covered by the tests cited.

### Email

![An email approval: the Sales Agent requests `gmail.send` with recipients, subject and body; the gateway stores the payload, hash and expiry and tells the agent it was not sent; an admin reads the card and approves with the hash; the gateway re-checks, claims the request with a conditional update and sends through the Gmail API with a Message-ID derived from the approval id; the result is stored and audited. Source: `services/approvals.py`, `tools/google.py`.](../diagrams/svg/new-approval-email-scenario.svg "Email approval scenario")

A Sales Agent with `gmail.send` on its allowlist drafts a follow-up to a prospect. The run records an approval titled *Email "Following up on our call" to grace@example.com* and ends by telling the user it awaits approval. The admin opens the card, reads the recipients, subject and body exactly as they will be sent, and approves. If anyone — another admin, a bug, a database edit — had changed a single character of the payload in between, the hash check would refuse with 409 and nothing would be sent. *Tests:* `test_external_action_becomes_pending_approval`, `test_mismatched_hash_never_executes`; Gmail mechanics in `integration/test_connections.py`.

### Calendar

An agent with `calendar.create_event` proposes a meeting with attendees. The payload includes the time range, attendees and a `notify_attendees` flag; approving creates the event once, with an event id derived from the approval id, so a retried call returns the existing event rather than a duplicate. The Outlook equivalent uses Graph's `transactionId`.

### Slack

An Operations Agent with `slack.post_message` proposes posting a summary of failed workflows to a channel. The card shows the channel id and the exact text. Because Slack offers no idempotency key, the gateway's single conditional claim is the only duplicate protection — sufficient for double-clicks and concurrent approvals, as described above.

### Webhook

An agent with `webhook.send` proposes delivering a JSON event to a registered endpoint (for example, a partner's order system). The endpoint must be registered by an admin in advance; targets are checked by the SSRF guard (no private, loopback, link-local or metadata addresses outside development). On approval the body is signed with HMAC-SHA256 over the timestamp and body, sent with the `Idempotency-Key` header, and the receiver can verify the signature within a 300-second tolerance. *Tests:* `test_approving_exact_payload_executes_once_with_signature`, `test_failed_delivery_is_recorded`, `test_webhook_management`.

### Internal draft (observed live)

> **Internal evidence.** On 2026-12-08, in the "Hot lead follow-up" workflow on `gemini-3.6-flash`, the Sales Agent called `drafts.create` (Level 1). With `auto_execute_level_1` off, the policy returned *require approval*; the tool call was stored as `approval_required` and the approval is still `pending` in the demo database, as shown in [[fig:11-4-approvals]].

## How this compares

> **External evidence.** Approval steps are common in current products: Microsoft Copilot Studio's multistage approvals (in preview), Zapier's "Request approval" step, n8n's human review of AI tool calls, LangGraph's `interrupt()`, LangChain's human-in-the-loop middleware and CrewAI's resume API [E14][E24][E33][E40][E41][E37]. In the documentation reviewed, these approvals attach to a paused run, thread or execution; several let the reviewer **edit** the proposed output or arguments before approving [E24][E41]; none documents binding the approval to a digest of the exact action content. The closest precedents for content binding come from outside AI: PSD2's "dynamic linking", under which "any change to the amount or the payee results in the invalidation of the authentication code" [E82], the "what you see is what you sign" principle [E86], and GitHub's dismissal of stale pull-request approvals when new commits change the diff [E89].

> **Analysis.** NEXUS AI's contribution is to apply that binding pattern to agent tool calls and enforce it in the gateway and the database rather than in the user interface. It is a narrow claim, and Chapter 26 states it carefully. The design also has a cost: an approver who wants to change one word must reject and ask again, because editing is deliberately not supported. A future "edit and approve" flow could keep the guarantee by treating the edited payload as a new request with a new hash, approved by the editor.
