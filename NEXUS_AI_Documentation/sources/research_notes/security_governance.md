# Security and Governance References for NEXUS AI

All URLs accessed 2026-12-08 unless marked otherwise. Items marked **[UNVERIFIED]** were not fetched from a primary source in this session.

NEXUS AI controls referenced below: (C1) PostgreSQL RLS per organization; (C2) approval gateway for external actions; (C3) prompt-injection boundary marking tool output and inbound email/Slack/webhook content as data; (C4) SSRF guard on webhooks; (C5) encrypted OAuth tokens; (C6) append-only audit log; plus TOTP 2FA, password hashing and OAuth flows.

## OWASP Top 10 for LLM Applications (2025) and OWASP Agentic guidance

### Takeaway
The current OWASP LLM list is the 2025 edition (LLM01 to LLM10). In December 2025 OWASP published a separate Top 10 for Agentic Applications (2026), ASI01 to ASI10, together with an updated Agentic AI Threats and Mitigations guide (v1.1). NEXUS AI's controls map most directly to LLM01, LLM06, LLM02 and ASI01, ASI02, ASI03 and ASI09.

### Cited Findings
- OWASP Top 10 for LLM Applications 2025: LLM01:2025 Prompt Injection; LLM02:2025 Sensitive Information Disclosure; LLM03:2025 Supply Chain; LLM04:2025 Data and Model Poisoning; LLM05:2025 Improper Output Handling; LLM06:2025 Excessive Agency; LLM07:2025 System Prompt Leakage; LLM08:2025 Vector and Embedding Weaknesses; LLM09:2025 Misinformation; LLM10:2025 Unbounded Consumption. — [OWASP GenAI, LLM Top 10](https://genai.owasp.org/llm-top-10/)
- The same OWASP page links an "LLM Top 10 for 2026", but the page does not describe its contents. Treat 2025 as the current published list unless a 2026 list is verified. — [OWASP GenAI, LLM Top 10](https://genai.owasp.org/llm-top-10/)
- OWASP Top 10 for Agentic Applications for 2026 was released 9 December 2025. — [OWASP resource page](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026)
- The ten agentic items are: ASI01 Agent Goal Hijack; ASI02 Tool Misuse; ASI03 Identity & Privilege Abuse; ASI04 Agentic Supply Chain Vulnerabilities; ASI05 Unexpected Code Execution; ASI06 Memory & Context Poisoning; ASI07 Insecure Inter-Agent Communication; ASI08 Cascading Failures; ASI09 Human-Agent Trust Exploitation; ASI10 Rogue Agents. — [OWASP GenAI announcement, 2025-12-09](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/)
- The announcement says a minor update to the "Agentic AI Threats & Mitigations" guide, version 1.1, was released with the Top 10 to keep the two aligned. It calls the guide "the first of its kind". — [OWASP GenAI announcement](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/)
- OWASP's Agentic Security Initiative home page. — [OWASP ASI](https://genai.owasp.org/initiatives/agentic-security-initiative/)
- Secondary summaries describe ASI01 as malicious content in prompts, emails, documents or tool outputs redirecting an agent's goals or decision path. They also describe a principle of "least agency", meaning agents get only the minimum autonomy needed. — [WebSearch summary of OWASP/TechRepublic/HUMAN coverage](https://www.techrepublic.com/article/news-owasp-ai-agent-risk-list/). **[UNVERIFIED against the OWASP PDF: the "least agency" wording did not appear on the two OWASP pages fetched.]**

### Inferences
- How the items map to NEXUS AI controls (author's mapping, not OWASP's):
  - LLM01 and ASI01: C3, the prompt-injection boundary that treats email, Slack and webhook content and tool output as data.
  - LLM06 and ASI02: C2, the approval gateway that keeps a human in the loop for external actions.
  - ASI03 and LLM02: C1, per-org RLS, and C5, encrypted OAuth tokens.
  - ASI09: the approval UI design, which must avoid rubber-stamping.
  - ASI10 and ASI08: C6, the append-only audit log, which supports detection and forensics.
  - LLM05: output handling before tool execution.
  - LLM10: rate and budget limits.
  - C4, the SSRF guard, maps most closely to ASI02 and ASI05 and to classic OWASP web risks.

### Gaps
- The per-item descriptions and mitigations of ASI01 to ASI10 are in the downloadable PDF, which was not read.
- Whether an "OWASP LLM Top 10 2026" has actually been published could not be confirmed.

## Prompt injection research and defenses (arXiv IDs)

### Takeaway
The foundational papers are Perez & Ribeiro 2022 (direct injection: goal hijacking and prompt leaking, arXiv:2211.09527) and Greshake et al. 2023 (indirect injection through retrieved data, arXiv:2302.12173). The main defenses are spotlighting (provenance marking, arXiv:2403.14720), Willison's Dual LLM pattern (2023) and CaMeL (arXiv:2503.18813). CaMeL builds on Dual LLM and adds control-flow and data-flow separation plus capabilities.

### Cited Findings
- **Perez & Ribeiro, "Ignore Previous Prompt: Attack Techniques For Language Models", arXiv:2211.09527.** Submitted 17 Nov 2022 (cs.CL) and presented at the NeurIPS 2022 ML Safety Workshop. It proposes the PromptInject framework and studies two attacks on GPT-3: goal hijacking and prompt leaking. — [arXiv:2211.09527](https://arxiv.org/abs/2211.09527)
- **Greshake et al., "Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection", arXiv:2302.12173.** Submitted 23 Feb 2023; the current title dates from v2 (5 May 2023). It introduces indirect prompt injection: instructions planted in external data that the application retrieves. The authors demonstrate it against Bing's GPT-4 Chat and code-completion tools. — [arXiv:2302.12173](https://arxiv.org/abs/2302.12173)
- **Hines, Lopez, Hall, Zarfati, Zunger, Kiciman, "Defending Against Indirect Prompt Injection Attacks With Spotlighting", arXiv:2403.14720.** Submitted 20 Mar 2024 (cs.CR). Spotlighting is a family of prompt-engineering transformations that mark the provenance of inputs. The authors report that with GPT-family models it cut attack success rate from more than 50% to below 2%, with minimal impact on task performance. — [arXiv:2403.14720](https://arxiv.org/abs/2403.14720)
- **Debenedetti et al. (Google DeepMind / ETH Zurich), "Defeating Prompt Injections by Design" (CaMeL), arXiv:2503.18813.** Submitted 24 Mar 2025. CaMeL extracts control flow and data flow from the trusted query, so untrusted data cannot change program flow. It also uses capabilities to block exfiltration of private data over unauthorized flows. On AgentDojo, v1 solved 67% of tasks with provable security; v2 (June 2025) solved 77%, against 84% for an undefended system. Code: github.com/google-research/camel-prompt-injection. — [arXiv:2503.18813](https://arxiv.org/abs/2503.18813)
- **Simon Willison, "The Dual LLM pattern for building AI assistants that can resist prompt injection", 25 Apr 2023** (updated 11 Apr 2025). The pattern has three parts:
  - A Privileged LLM that has tool access and sees only trusted input.
  - A Quarantined LLM that processes untrusted content and has no tool access.
  - A non-LLM Controller that stores untrusted results as variables ($VAR1, $VAR2), so the Privileged LLM sees only variable names.
  Willison's caveats: unfiltered quarantined output must never reach the privileged LLM, users can be socially engineered into copying data across, and the design adds complexity. He calls it "pretty bad". His 2025 update notes that CaMeL found a flaw in the pattern and improves on it. — [simonwillison.net](https://simonwillison.net/2023/Apr/25/dual-llm-pattern/)
- Willison's commentary on CaMeL. — [simonwillison.net, 2025-04-11](https://simonwillison.net/2025/Apr/11/camel/)

### Inferences
- NEXUS AI's control C3, which marks tool output and inbound email, Slack and webhook content as data, is a spotlighting-style (delimiting/datamarking) defense. The research presents this as probabilistic risk reduction, not a guarantee. That is why C2, the approval gateway, is needed as a deterministic backstop for side-effecting actions. This matches CaMeL's argument that system design, not prompting alone, should constrain what untrusted data can trigger.

### Gaps
- The names of the three specific spotlighting techniques were not verified from the paper text in this session. They are believed to be delimiting, datamarking and encoding. **[UNVERIFIED]**
- The full author list for CaMeL was not captured. Debenedetti is the first author per the assignment and the search results.

## NIST AI RMF 1.0 and NIST AI 600-1 Generative AI Profile

### Takeaway
AI RMF 1.0 (NIST AI 100-1, January 2023) is organized around four functions: GOVERN, MAP, MEASURE and MANAGE. NIST AI 600-1 (July 2024) is a cross-sector Generative AI profile of the RMF. It names 12 risks that are unique to or made worse by generative AI and gives suggested actions coded GV, MP, MS and MG.

### Cited Findings
- AI RMF functions: GOVERN (oversight and accountability), MAP (context and risk identification), MEASURE (metrics and assessment), MANAGE (risk treatment). Suggested actions in 600-1 use the codes GV, MP, MS and MG. — [NIST AI 600-1 publication page](https://www.nist.gov/publications/artificial-intelligence-risk-management-framework-generative-artificial-intelligence); [NIST AI 600-1 PDF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf)
- NIST AI 600-1, "Artificial Intelligence Risk Management Framework: Generative Artificial Intelligence Profile", is dated July 2024, DOI 10.6028/NIST.AI.600-1. — [NIST AI 600-1 PDF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf), cover page text extracted.
- The 12 GAI risks, extracted from the PDF:
  1. CBRN Information or Capabilities (item 1 was not captured by the extraction regex; name **[UNVERIFIED]** but standard)
  2. Confabulation
  3. Dangerous, Violent, or Hateful Content
  4. Data Privacy
  5. Environmental Impacts
  6. Harmful Bias or Homogenization
  7. Human-AI Configuration
  8. Information Integrity
  9. Information Security
  10. Intellectual Property
  11. Obscene, Degrading, and/or Abusive Content
  12. Value Chain and Component Integration
  — [NIST AI 600-1 PDF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf)
- Definitions extracted from the PDF:
  - Human-AI Configuration covers interactions that can lead to anthropomorphizing, algorithmic aversion or automation bias.
  - Information Security covers lowered barriers to offensive cyber capabilities, among other things.
  - Value Chain and Component Integration covers non-transparent or untraceable integration of upstream third-party components.
  — [NIST AI 600-1 PDF](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf)
- A secondary search result says NIST is revising AI RMF 1.0 under the July 2025 AI Action Plan. — search summary, **[UNVERIFIED on nist.gov]**

### Inferences
- How the risks map to NEXUS AI controls:
  - Human-AI Configuration (automation bias) maps to approval gateway (C2) UX.
  - Information Security maps to C3 and C4.
  - Data Privacy maps to C1 and C5.
  - Value Chain maps to third-party LLM providers and OAuth integrations.
  - GOVERN and MANAGE evidence is supported by the audit log (C6).

### Gaps
- The AI RMF 1.0 document (NIST AI 100-1, https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) was not fetched directly. The four-function structure is confirmed through secondary and 600-1 references.
- No current AI RMF revision status was verified.

## EU AI Act (Regulation (EU) 2024/1689): Art. 14, Art. 50, and the timeline including the Digital Omnibus

### Takeaway
Article 14 requires high-risk systems to be designed for effective human oversight. This includes understanding limits, awareness of automation bias, the ability to override, and a "stop" button. Article 50 sets transparency duties: AI interaction disclosure, machine-readable marking of synthetic content, and deepfake and public-interest text disclosure.

The Digital Omnibus on AI, reported as Regulation (EU) 2026/1744 and in force from 27 July 2026, moved the deadlines:
- Annex III high-risk obligations: from 2 Aug 2026 to 2 Dec 2027.
- Annex I high-risk obligations: from 2 Aug 2027 to 2 Aug 2028.

Article 50 and the prohibitions keep their dates. A grace period to 2 Dec 2026 applies to Art. 50(2) for systems already on the market.

### Cited Findings
- **Art. 14(1)** High-risk AI systems must be designed so they can be "effectively overseen by natural persons" during use, including through human-machine interface tools. — [AI Act Explorer, Art. 14](https://artificialintelligenceact.eu/article/14/)
- **Art. 14(2)** The aim of oversight is to prevent or minimise risks to health, safety and fundamental rights, including from "reasonably foreseeable misuse". — [Art. 14](https://artificialintelligenceact.eu/article/14/)
- **Art. 14(3)** Oversight measures must be "commensurate with the risks, level of autonomy and context of use". They may be built in by the provider, identified by the provider for the deployer to implement, or both. — [Art. 14](https://artificialintelligenceact.eu/article/14/)
- **Art. 14(4)** Overseers must be enabled to:
  - (a) understand capacities and limitations and detect "anomalies, dysfunctions and unexpected performance";
  - (b) remain aware of "automation bias";
  - (c) correctly interpret output;
  - (d) decide not to use the system, or override or reverse its output;
  - (e) intervene or interrupt it via a "'stop' button or a similar procedure" that brings it to a safe state.
  — [Art. 14](https://artificialintelligenceact.eu/article/14/)
- **Art. 14(5)** For Annex III point 1(a) remote biometric identification, the result must be "separately verified and confirmed by at least two natural persons". Law-enforcement, migration, border and asylum exceptions apply. — [Art. 14](https://artificialintelligenceact.eu/article/14/)
- **Art. 50 transparency obligations:**
  - (1) Providers must make sure people know they are interacting with an AI system, unless this is obvious.
  - (2) Providers of systems generating synthetic audio, image, video or text must mark outputs in a machine-readable, detectable way.
  - (3) Deployers of emotion recognition or biometric categorisation must inform the people exposed.
  - (4) Deployers must disclose deepfakes, and AI-generated text published to inform the public on matters of public interest, unless it is under human editorial review and responsibility.
  - (5) Information must be given no later than the first interaction.
  - (6) The article is without prejudice to Chapter III.
  - (7) The Commission must facilitate codes of practice. The page shows an "amended" variant of para 7.
  — [AI Act Explorer, Art. 50](https://artificialintelligenceact.eu/article/50/)
- **Digital Omnibus on AI** is Regulation (EU) 2026/1744. The regulation is dated 8 July 2026 and the summary gives entry into force as 27 July 2026. The new deadlines are:
  - Art. 113(c)(i): "2 December 2027 as regards AI systems classified as high-risk pursuant to Article 6(2) and Annex III".
  - Art. 113(c)(ii): "2 August 2028 as regards AI systems classified as high-risk pursuant to Article 6(1) and Annex I".
  - Art. 111(4): providers of systems placed on the market before 2 Aug 2026 have until "2 December 2026" to comply with Art. 50(2).
  - New prohibitions in Art. 5(1)(ba)/(bb), covering AI-generated non-consensual intimate material and CSAM, apply from 2 Dec 2026.
  - The amended Art. 4 on AI literacy becomes a duty to support AI literacy rather than to ensure a level of literacy.
  — [AI Act Explorer, Digital Omnibus](https://artificialintelligenceact.eu/ai-act-explorer/digital-omnibus/)
- Secondary sources give these dates for the Omnibus:
  - Parliament endorsed it on 16 June 2026 and the Council adopted it on 29 June 2026.
  - It was published in the OJ on 24 July 2026 and entered into force on 27 July 2026.
  - Prohibitions, AI literacy and Art. 50 transparency keep their original dates.
  — [Usercentrics](https://usercentrics.com/knowledge-hub/eu-ai-act-high-risk-delay-article-50-transparency-consent/); [Gibson Dunn](https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes/); [Technology.org, 2026-10-13](https://www.technology.org/2026/10/13/eu-ai-act-deadlines-after-the-digital-omnibus-what-applies-from-december-2026-to-august-2028/)
- Sources conflict on whether 2 Dec 2027 is a fixed date or a fallback tied to the availability of standards. — search summary of the sources above
- Original Reg. 2024/1689 timeline (Art. 113), **[UNVERIFIED in this session; well established]**:
  - Entry into force: 1 Aug 2024.
  - Chapters I–II (definitions, AI literacy, prohibitions): 2 Feb 2025.
  - GPAI obligations, governance and penalties: 2 Aug 2025.
  - General application, including Art. 50: 2 Aug 2026.
  - Art. 6(1)/Annex I high-risk: 2 Aug 2027.
  - Primary text: [EUR-Lex 32024R1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj)

### Inferences
- A general-purpose business OS like NEXUS AI is probably not high-risk unless it is deployed for Annex III uses such as employment or credit decisions. If it is, Art. 14 applies from 2 Dec 2027.
- The approval gateway (C2) and the audit log (C6) are natural ways to evidence Art. 14(4)(d)–(e), the override and stop capabilities.
- Art. 50(1) (disclosing AI interaction) and 50(2) (marking AI-generated text) are the more likely near-term obligations, applicable from 2 Aug 2026. Outbound AI-drafted emails sent on a user's behalf need analysis under Art. 50.

### Gaps
- The Omnibus text and dates were not verified on EUR-Lex directly. The regulation number 2026/1744 comes from artificialintelligenceact.eu and secondary sources.
- There are inconsistent "adoption" dates: Council 29 June 2026 versus the regulation dated 8 July 2026, which is likely the signature date.
- It is unclear whether the GPAI dates changed. No amendment was seen.

## PostgreSQL row-level security

### Takeaway
RLS is enabled per table with ALTER TABLE ... ENABLE ROW LEVEL SECURITY. With no policy in place, access is default-deny. Superusers and BYPASSRLS roles always bypass RLS. Table owners bypass it unless ALTER TABLE ... FORCE ROW LEVEL SECURITY is set. AWS prescriptive guidance treats RLS as required for the pooled multi-tenant model, using a session setting such as `app.current_tenant`.

### Cited Findings
- Quote: "When row security is enabled on a table (with ALTER TABLE ... ENABLE ROW LEVEL SECURITY), all normal access to the table for selecting rows or modifying rows must be allowed by a row security policy... If no policy exists for the table, a default-deny policy is used." — [PostgreSQL docs, 5.10 Row Security Policies (current = v19)](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- Quote: "Superusers and roles with the BYPASSRLS attribute always bypass the row security system when accessing a table. Table owners normally bypass row security as well, though a table owner can choose to be subject to row security with ALTER TABLE ... FORCE ROW LEVEL SECURITY." — [PostgreSQL docs](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- The docs label "Current" as PostgreSQL 19. — [PostgreSQL docs](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- CREATE POLICY reference page: [sql-createpolicy](https://www.postgresql.org/docs/current/sql-createpolicy.html). ALTER TABLE reference page: [sql-altertable](https://www.postgresql.org/docs/current/sql-altertable.html). **[Pages not fetched; the USING / WITH CHECK semantics are not quoted here]**
- AWS Prescriptive Guidance, "Implementing managed PostgreSQL for multi-tenant SaaS applications on AWS":
  - RLS is required to maintain tenant isolation in the pool model, and it centralizes enforcement in the database.
  - Example policy: `CREATE POLICY tenant_isolation_policy ON tenant USING (tenant_id = current_setting('app.current_tenant')::UUID)`.
  — [AWS RLS recommendations](https://docs.aws.amazon.com/prescriptive-guidance/latest/saas-multitenant-managed-postgresql/rls.html); [AWS decision matrix](https://docs.aws.amazon.com/prescriptive-guidance/latest/saas-multitenant-managed-postgresql/matrix.html)
- The AWS Database Blog notes that the table owner bypasses RLS unless FORCE ROW LEVEL SECURITY is set. — [AWS Database Blog: Multi-tenant data isolation with PostgreSQL RLS](https://aws.amazon.com/blogs/database/multi-tenant-data-isolation-with-postgresql-row-level-security/)
- AWS warns that "consideration must be given to a proper connection management strategy" with RLS in multi-tenant apps. — [AWS Database Blog: RLS with RDS Data API](https://aws.amazon.com/blogs/database/enforce-row-level-security-with-the-rds-data-api)

### Inferences
- For C1, the book should recommend three things:
  - Connect the app with a non-owner, non-superuser, NOBYPASSRLS role, or use FORCE RLS.
  - Set the org context per transaction with `SET LOCAL` / `set_config(..., true)` so it does not leak across pooled connections.
  - Use both USING and WITH CHECK so a tenant cannot write rows into another org.

### Gaps
- The exact CREATE POLICY text (USING vs WITH CHECK, PERMISSIVE vs RESTRICTIVE) was not fetched this session.
- The Crunchy Data guide was not reviewed.

## OWASP SSRF and Password Storage cheat sheets; RFC 6238, RFC 7636, RFC 9700

### Takeaway
- OWASP SSRF guidance for user-supplied URLs such as webhooks: block private, loopback, link-local and metadata ranges after canonicalizing the address; validate resolved IPs and pin connections to them to defeat DNS rebinding; disable redirects; add network-layer egress controls.
- OWASP password storage: Argon2id with a minimum of 19 MiB memory, t=2, p=1.
- RFC 9700 (BCP 240, Jan 2025): PKCE with S256 is mandatory for public clients; no implicit grant; ROPC is forbidden; exact redirect URI matching is required.

### Cited Findings
- **SSRF.** Source for all points below: [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
  - When destinations are user-supplied (for example webhooks), allowlists are often impractical and a blocklist is acceptable. The sheet warns it "is not an impenetrable wall" and that "Deny-lists are bypass-prone. Prefer allow-lists."
  - Ranges to block:
    - 127.0.0.0/8 and ::1/128 (loopback)
    - RFC1918 private ranges
    - 169.254.0.0/16 (IPv4 link-local)
    - fc00::/7 (IPv6 unique local)
    - fe80::/10 (IPv6 link-local)
    - 224.0.0.0/4 and ff00::/8 (multicast)
  - Canonicalize IPv4-mapped (::ffff:0:0/96) and NAT64 (64:ff9b::/96) addresses before comparing them.
  - "Domain allowlisting alone does not prevent DNS rebinding". Validate the resolved IPs and connect only to those addresses, keeping the Host header and SNI. Apply the same checks to retries.
  - Disable automatic redirect following.
  - Block 169.254.169.254, metadata.google.internal and fd00:ec2::254, and use AWS IMDSv2.
  - Use firewall and network segmentation.
  - Compare domains by exact match, not by substring or suffix.
- **Password Storage.** "Use Argon2id with a minimum configuration of 19 MiB of memory, an iteration count of 2, and 1 degree of parallelism." The sheet lists equivalent alternatives:
  - m=47104 (46 MiB), t=1, p=1
  - m=19456 (19 MiB), t=2, p=1
  - m=12288, t=3
  - m=9216, t=4
  - m=7168, t=5
  Fallbacks:
  - scrypt: N=2^17, r=8, p=1.
  - bcrypt: legacy only; work factor of at least 10, 72-byte limit.
  - PBKDF2-HMAC-SHA256: 600,000 iterations, when FIPS-140 is required.
  — [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- **RFC 9700, "Best Current Practice for OAuth 2.0 Security", BCP 240, January 2025.** It updates RFC 6749, 6750 and 6819. Source for all points below: [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html)
  - PKCE: public clients MUST use it, confidential clients SHOULD, and authorization servers MUST support it. Use S256.
  - The implicit grant SHOULD NOT be used. ROPC MUST NOT be used.
  - Redirect URIs require exact string matching.
  - Public-client refresh tokens must be sender-constrained or rotated.
  - Access tokens SHOULD be audience-restricted and least-privilege. Sender-constraining via mTLS (RFC 8705) or DPoP (RFC 9449) is recommended.
  - Clients must prevent CSRF.
  - Clients using multiple authorization servers need mix-up defense via `iss` (RFC 9207).
- **RFC 6238, "TOTP: Time-Based One-Time Password Algorithm"** (M'Raihi et al., May 2011). TOTP extends HOTP (RFC 4226) using T = floor((Current Unix time − T0) / X). The default time step X is 30 seconds. It recommends at most one time step of network-delay allowance and that verifiers not accept the same OTP twice. — [RFC 6238](https://www.rfc-editor.org/rfc/rfc6238.html) **[UNVERIFIED: not fetched this session]**
- **RFC 7636, "Proof Key for Code Exchange by OAuth Public Clients"** (Sakimura, Bradley, Agarwal, September 2015).
  - code_verifier: a high-entropy random string of 43–128 characters.
  - code_challenge = BASE64URL(SHA256(code_verifier)) for method S256, or "plain".
  - The challenge is sent on the authorization request and the verifier on the token request.
  — [RFC 7636](https://www.rfc-editor.org/rfc/rfc7636.html) **[UNVERIFIED: not fetched this session]**

### Inferences
- C4 (SSRF guard on webhooks): the guard should resolve DNS once, check every resolved address against the blocked ranges after canonicalization, connect to the pinned IP, disable redirects (or re-validate each hop), and restrict egress at the network layer.
- C5 (encrypted OAuth tokens): RFC 9700's least-privilege scopes and refresh-token protections are the right framing. Encryption at rest is complementary and is not specified by RFC 9700.
- TOTP: the 2FA chapter should cite RFC 6238's 30-second step and the no-replay recommendation.

### Gaps
- RFC 6238 and RFC 7636 were not re-fetched this session. The details above are from well-established knowledge and should be spot-checked.
- RFC 9700 was read only up to roughly 70% of the text by the fetch tool.
- No authoritative standard was researched for the append-only audit log (C6). OWASP Logging Cheat Sheet or NIST SP 800-92 are candidates; not researched.
