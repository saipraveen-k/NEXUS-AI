# Tool registry

_Generated from the code on 2026-12-08. Base commit `9728c4e feat: Integrate Google Gemini AI provider and update related components` plus the uncommitted working tree._

**38 tools** registered in `apps/api/app/tools/builtin.py` (`TOOLS`). Decisions come from `evaluate_tool_call` in `apps/api/app/tools/policy.py`: unknown or non-allowlisted tools are denied; level 0 is allowed; level 1 needs approval unless `auto_execute_level_1` is on; level 2 always needs approval. `delegate_to_agent` is a runtime tool offered only to a Supervisor at depth 0 (`apps/api/app/runtime/engine.py`) and is not in the registry.

- Level 0 (read): 28 · Level 1 (internal): 4 · Level 2 (external): 6
- Server tools (run by Anthropic, Claude models only): `web.fetch`, `web.search`

| Tool                             | Category         | Level        | Policy                                            | Kind   | Handler                               | In templates                                                 |
| -------------------------------- | ---------------- | ------------ | ------------------------------------------------- | ------ | ------------------------------------- | ------------------------------------------------------------ |
| `crm.follow_ups`                 | CRM              | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/business.py:202`  | Sales, Customer Success                                      |
| `crm.get_contact`                | CRM              | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/business.py:87`   | Research, Sales, Customer Success                            |
| `crm.pipeline_summary`           | CRM              | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/business.py:144`  | Research, Sales, Executive                                   |
| `crm.referral_summary`           | CRM              | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/business.py:173`  | Sales, Executive                                             |
| `crm.search_contacts`            | CRM              | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/business.py:54`   | Research, Sales, Customer Success                            |
| `crm.log_interaction`            | CRM              | 1 · internal | approval required unless the org enables auto-run | client | `apps/api/app/tools/business.py:226`  | Sales, Customer Success                                      |
| `crm.set_follow_up`              | CRM              | 1 · internal | approval required unless the org enables auto-run | client | `apps/api/app/tools/business.py:249`  | Sales, Customer Success                                      |
| `executive.overview`             | Executive        | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/executive.py:31`  | Research, Executive                                          |
| `finance.budget_status`          | Finance          | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/finance.py:95`    | Finance                                                      |
| `finance.list_transactions`      | Finance          | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/finance.py:120`   | Finance                                                      |
| `finance.receivables`            | Finance          | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/finance.py:155`   | Finance, Executive                                           |
| `finance.summary`                | Finance          | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/finance.py:51`    | Research, Finance, Executive                                 |
| `calendar.list_events`           | Google Workspace | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/google.py:244`    | —                                                            |
| `gmail.read`                     | Google Workspace | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/google.py:168`    | —                                                            |
| `gmail.search`                   | Google Workspace | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/google.py:133`    | —                                                            |
| `calendar.create_event`          | Google Workspace | 2 · external | approval always required                          | client | `apps/api/app/tools/google.py:283`    | —                                                            |
| `gmail.send`                     | Google Workspace | 2 · external | approval always required                          | client | `apps/api/app/tools/google.py:200`    | —                                                            |
| `webhook.send`                   | Integrations     | 2 · external | approval always required                          | client | `apps/api/app/tools/builtin.py:88`    | —                                                            |
| `knowledge.search`               | Knowledge        | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/business.py:265`  | Research, Customer Success, Marketing, Operations, Knowledge |
| `marketing.campaign_performance` | Marketing        | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/marketing.py:107` | Research, Marketing                                          |
| `marketing.list_campaigns`       | Marketing        | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/marketing.py:45`  | Marketing                                                    |
| `marketing.list_content`         | Marketing        | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/marketing.py:78`  | Marketing                                                    |
| `marketing.draft_content`        | Marketing        | 1 · internal | approval required unless the org enables auto-run | client | `apps/api/app/tools/marketing.py:141` | Marketing                                                    |
| `outlook.list_events`            | Microsoft 365    | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/microsoft.py:274` | —                                                            |
| `outlook.read_mail`              | Microsoft 365    | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/microsoft.py:161` | —                                                            |
| `outlook.search_mail`            | Microsoft 365    | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/microsoft.py:136` | —                                                            |
| `outlook.create_event`           | Microsoft 365    | 2 · external | approval always required                          | client | `apps/api/app/tools/microsoft.py:323` | —                                                            |
| `outlook.send_mail`              | Microsoft 365    | 2 · external | approval always required                          | client | `apps/api/app/tools/microsoft.py:211` | —                                                            |
| `operations.overview`            | Operations       | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/operations.py:31` | Operations, Executive                                        |
| `operations.recent_failures`     | Operations       | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/operations.py:45` | Operations                                                   |
| `web.fetch`                      | Research         | 0 · read     | runs automatically if on the agent's allowlist    | server | `provider-side`                       | Research, Sales, Marketing                                   |
| `web.search`                     | Research         | 0 · read     | runs automatically if on the agent's allowlist    | server | `provider-side`                       | Research, Sales, Marketing                                   |
| `slack.list_channels`            | Slack            | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/slack.py:66`      | —                                                            |
| `slack.read_channel`             | Slack            | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/slack.py:101`     | —                                                            |
| `slack.post_message`             | Slack            | 2 · external | approval always required                          | client | `apps/api/app/tools/slack.py:125`     | —                                                            |
| `workspace.get_organization`     | Workspace        | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/builtin.py:39`    | Supervisor, Executive                                        |
| `workspace.list_members`         | Workspace        | 0 · read     | runs automatically if on the agent's allowlist    | client | `apps/api/app/tools/builtin.py:49`    | Supervisor, Operations                                       |
| `drafts.create`                  | Workspace        | 1 · internal | approval required unless the org enables auto-run | client | `apps/api/app/tools/builtin.py:64`    | Sales, Customer Success                                      |

## Agent templates

Source: `apps/api/app/agents/templates.py`. Default model for every template: `claude-opus-5-5`; when only Gemini is connected, new agents start on `gemini-3.6-flash` without Claude-only tools (`fit_template_config`, `apps/api/app/ai/router.py`).

| Template                                    | Effort | Tools                                                                                                                                                                                              | Count |
| ------------------------------------------- | ------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----- |
| Supervisor (`supervisor`)                   | high   | `workspace.get_organization`, `workspace.list_members`                                                                                                                                             | 2     |
| Research Agent (`research`)                 | high   | `web.search`, `web.fetch`, `knowledge.search`, `crm.search_contacts`, `crm.get_contact`, `crm.pipeline_summary`, `finance.summary`, `marketing.campaign_performance`, `executive.overview`         | 9     |
| Sales Agent (`sales`)                       | medium | `web.search`, `web.fetch`, `crm.search_contacts`, `crm.get_contact`, `crm.pipeline_summary`, `crm.referral_summary`, `crm.follow_ups`, `crm.log_interaction`, `crm.set_follow_up`, `drafts.create` | 10    |
| Customer Success Agent (`customer_success`) | medium | `crm.search_contacts`, `crm.get_contact`, `crm.follow_ups`, `crm.log_interaction`, `crm.set_follow_up`, `knowledge.search`, `drafts.create`                                                        | 7     |
| Marketing Agent (`marketing`)               | medium | `web.search`, `web.fetch`, `knowledge.search`, `marketing.list_campaigns`, `marketing.list_content`, `marketing.campaign_performance`, `marketing.draft_content`                                   | 7     |
| Finance Agent (`finance`)                   | medium | `finance.summary`, `finance.budget_status`, `finance.list_transactions`, `finance.receivables`                                                                                                     | 4     |
| Operations Agent (`operations`)             | medium | `workspace.list_members`, `operations.overview`, `operations.recent_failures`, `knowledge.search`                                                                                                  | 4     |
| Executive Agent (`executive`)               | high   | `workspace.get_organization`, `crm.pipeline_summary`, `crm.referral_summary`, `finance.summary`, `finance.receivables`, `operations.overview`, `executive.overview`                                | 7     |
| Knowledge Agent (`knowledge`)               | medium | `knowledge.search`                                                                                                                                                                                 | 1     |
| Compliance Agent (`compliance`)             | high   | — (none)                                                                                                                                                                                           | 0     |

## Model catalog

Source: `apps/api/app/ai/catalog.py`.

| Model                   | Provider  | Efforts                       |
| ----------------------- | --------- | ----------------------------- |
| `claude-opus-5-5`       | anthropic | low, medium, high, xhigh, max |
| `claude-sonnet-5-5`     | anthropic | low, medium, high, xhigh, max |
| `claude-haiku-5-5`      | anthropic | low, medium, high, xhigh, max |
| `claude-fable-5-2`      | anthropic | low, medium, high, xhigh, max |
| `gemini-4-hydrogen`     | gemini    | low, medium, high, xhigh      |
| `gemini-3.6-flash`      | gemini    | low, medium, high             |
| `gemini-3.5-flash-lite` | gemini    | low, medium, high             |
