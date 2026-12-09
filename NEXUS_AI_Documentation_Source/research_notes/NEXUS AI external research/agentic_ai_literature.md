# Agentic AI Literature and Human Oversight of Agent Actions: Annotated Bibliography

Access date for all URLs: 2026-12-08.

How each item was checked:
- arXiv items: metadata (title, authors, first-submission date, author comments, DOI) came from the arXiv export API in one batch query (`export.arxiv.org/api/query?id_list=...`). All 29 IDs below resolved to the expected paper.
- Journal and conference DOIs: resolved through the Crossref API.
- Web and industry sources: fetched directly unless marked otherwise.
- Venue labels: "[venue: arXiv comment]" means the venue is stated in the authors' own arXiv comment or in a Crossref DOI record. "[venue: not re-verified]" means the venue comes from general knowledge and was NOT confirmed this session. Check those before print.

## Key Question 1: Core papers for "Agentic AI fundamentals" (agent vs chatbot, tool use, planning, memory, multi-agent delegation, reflection/recovery)

### Takeaway
The core literature was verified on arXiv. It maps onto the chapter themes as follows:
- **Reasoning and planning:** Chain-of-Thought (2022), Tree of Thoughts.
- **Interleaved reasoning and acting:** ReAct.
- **Tool use:** Toolformer, HuggingGPT.
- **Memory:** Generative Agents, MemGPT.
- **Multi-agent delegation:** AutoGen, MetaGPT, CAMEL.
- **Reflection and recovery:** Reflexion.
- **Lifelong skill library:** Voyager.

Two major surveys (Wang et al.; Xi et al.) are now formally published in journals.

### Cited Findings

**Reasoning and planning**
- **Chain-of-Thought.** Wei, J., Wang, X., Schuurmans, D., Bosma, M., et al. (9 authors). "Chain-of-Thought Prompting Elicits Reasoning in Large Language Models." arXiv:2201.11903, submitted 2022-01-28. [venue: NeurIPS 2022, not re-verified]. Shows that prompting with a few worked examples containing intermediate reasoning steps greatly improves large models on arithmetic, commonsense and symbolic reasoning. This is the base of LLM "planning" by decomposition. — [arXiv:2201.11903](https://arxiv.org/abs/2201.11903)
- **ReAct.** Yao, S., Zhao, J., Yu, D., Du, N., et al. (7 authors). "ReAct: Synergizing Reasoning and Acting in Language Models." arXiv:2210.03629, 2022-10-06. [venue: ICLR 2023; arXiv comment says "v3 is the ICLR camera ready version"]. Interleaves reasoning traces ("thoughts") with actions (e.g., Wikipedia API calls) and observations, so the model can plan, act, and update its plan from feedback. This is the canonical agent loop that separates an agent from a single-turn chatbot. — [arXiv:2210.03629](https://arxiv.org/abs/2210.03629)
- **Tree of Thoughts.** Yao, S., Yu, D., Zhao, J., Shafran, I., et al. (7 authors). "Tree of Thoughts: Deliberate Problem Solving with Large Language Models." arXiv:2305.10601, 2023-05-17. [venue: NeurIPS 2023, arXiv comment]. Generalizes CoT into a search over branching reasoning paths with self-evaluation and backtracking (deliberate planning). — [arXiv:2305.10601](https://arxiv.org/abs/2305.10601)

**Tool use**
- **Toolformer.** Schick, T., Dwivedi-Yu, J., Dessì, R., Raileanu, R., et al. (8 authors, Meta AI). "Toolformer: Language Models Can Teach Themselves to Use Tools." arXiv:2302.04761, 2023-02-09. [venue: NeurIPS 2023, not re-verified]. A model learns in a self-supervised way when and how to call external APIs (calculator, QA, search, translation, calendar), keeping only calls that reduce its prediction loss. — [arXiv:2302.04761](https://arxiv.org/abs/2302.04761)
- **HuggingGPT.** Shen, Y., Song, K., Tan, X., Li, D., et al. (6 authors). "HuggingGPT: Solving AI Tasks with ChatGPT and its Friends in Hugging Face." arXiv:2303.17580, 2023-03-30. [venue: NeurIPS 2023, not re-verified]. An LLM acts as a controller: it plans tasks, selects specialist models from Hugging Face, runs them and summarizes the results. This is an early "LLM as orchestrator of tools/models" design. — [arXiv:2303.17580](https://arxiv.org/abs/2303.17580)

**Memory**
- **Generative Agents.** Park, J. S., O'Brien, J. C., Cai, C. J., Morris, M. R., Liang, P., Bernstein, M. S. "Generative Agents: Interactive Simulacra of Human Behavior." arXiv:2304.03442, 2023-04-07. Published in UIST '23 (Proc. 36th Annual ACM Symposium on User Interface Software and Technology), DOI 10.1145/3586183.3606763 [venue: Crossref-verified]. Introduces an architecture with a memory stream (natural-language records of experience), retrieval by recency/importance/relevance, reflection into higher-level inferences, and planning. 25 agents in a sandbox town show believable behavior. — [arXiv:2304.03442](https://arxiv.org/abs/2304.03442); [DOI](https://doi.org/10.1145/3586183.3606763)
- **MemGPT** (supplementary). Packer, C., Wooders, S., Lin, K., Fang, V., et al. (7 authors). "MemGPT: Towards LLMs as Operating Systems." arXiv:2310.08560, 2023-10-12. [venue: none stated; treat as preprint]. Uses an OS-style virtual memory hierarchy: the LLM pages information between its context window and external storage, extending effective memory. — [arXiv:2310.08560](https://arxiv.org/abs/2310.08560)

**Reflection and recovery**
- **Reflexion.** Shinn, N., Cassano, F., Berman, E., Gopinath, A., et al. (6 authors). "Reflexion: Language Agents with Verbal Reinforcement Learning." arXiv:2303.11366, 2023-03-20. [venue: NeurIPS 2023, not re-verified]. After a failure, the agent writes a natural-language self-reflection that is kept in an episodic memory buffer and guides the next attempt. This gives learning from mistakes without weight updates (the reflection/recovery pattern). — [arXiv:2303.11366](https://arxiv.org/abs/2303.11366)

**Multi-agent delegation**
- **AutoGen.** Wu, Q., Bansal, G., Zhang, J., Wu, Y., et al. (14 authors, Microsoft et al.). "AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation." arXiv:2308.08155, 2023-08-16. [venue: COLM 2024, not re-verified]. An open-source framework where customizable, conversable agents (LLM-, tool- or human-backed) collaborate through multi-agent conversation. Human participation is a configurable agent mode. — [arXiv:2308.08155](https://arxiv.org/abs/2308.08155)
- **MetaGPT.** Hong, S., Zhuge, M., Chen, J., Zheng, X., et al. (15 authors). "MetaGPT: Meta Programming for A Multi-Agent Collaborative Framework." arXiv:2308.00352, 2023-08-01. [venue: ICLR 2024, not re-verified]. Encodes human Standard Operating Procedures into role-specialized agents (product manager, architect, engineer, QA) that exchange structured artifacts, reducing cascading hallucinations in software tasks. — [arXiv:2308.00352](https://arxiv.org/abs/2308.00352)
- **CAMEL.** Li, G., Hammoud, H. A. A. K., Itani, H., Khizbullin, D., Ghanem, B. "CAMEL: Communicative Agents for 'Mind' Exploration of Large Language Model Society." arXiv:2303.17760, 2023-03-31. [venue: NeurIPS 2023, arXiv comment]. "Role-playing" framework in which an AI-user and an AI-assistant agent cooperate autonomously via inception prompting. — [arXiv:2303.17760](https://arxiv.org/abs/2303.17760)

**Lifelong learning / skill library**
- **Voyager.** Wang, G., Xie, Y., Jiang, Y., Mandlekar, A., et al. (8 authors, NVIDIA/Caltech et al.). "Voyager: An Open-Ended Embodied Agent with Large Language Models." arXiv:2305.16291, 2023-05-25. [venue: TMLR, not re-verified]. A Minecraft agent with an automatic curriculum, a growing library of executable code skills, and iterative prompting that uses environment feedback, execution errors and self-verification. — [arXiv:2305.16291](https://arxiv.org/abs/2305.16291)

**Surveys**
- **Wang et al. survey.** Wang, L., Ma, C., Feng, X., Zhang, Z., et al. (13 authors). "A Survey on Large Language Model based Autonomous Agents." arXiv:2308.11432, 2023-08-22. Published in *Frontiers of Computer Science* (2024), DOI 10.1007/s11704-024-40231-1 [Crossref-verified]. Proposes a unified agent architecture (profile, memory, planning, action modules) and reviews applications and evaluation. — [arXiv:2308.11432](https://arxiv.org/abs/2308.11432); [DOI](https://doi.org/10.1007/s11704-024-40231-1)
- **Xi et al. survey.** Xi, Z., Chen, W., Guo, X., He, W., et al. (29 authors, Fudan). "The Rise and Potential of Large Language Model Based Agents: A Survey." arXiv:2309.07864, 2023-09-14. Published in *Science China Information Sciences* (2025), DOI 10.1007/s11432-024-4222-0 [Crossref-verified]. Frames agents as brain/perception/action. Covers single-agent, multi-agent and human-agent cooperation, and agent societies. — [arXiv:2309.07864](https://arxiv.org/abs/2309.07864); [DOI](https://doi.org/10.1007/s11432-024-4222-0)
- **Mialon et al. survey** (supplementary). Mialon, G., Dessì, R., Lomeli, M., Nalmpantis, C., et al. (13 authors). "Augmented Language Models: a Survey." arXiv:2302.07842, 2023-02-15. [venue: TMLR, not re-verified]. Reviews LMs augmented with reasoning skills and tools. — [arXiv:2302.07842](https://arxiv.org/abs/2302.07842)

**Agent vs. workflow vs. chatbot (industry definition)**
- **Anthropic, "Building effective agents".** Schluntz, E. and Zhang, B. (the page credits "Erik S." and Barry Zhang), published 2024-12-19.
  - Distinguishes *workflows*, where "LLMs and tools are orchestrated through predefined code paths", from *agents*, where "LLMs dynamically direct their own processes and tool usage".
  - Names five workflow patterns: prompt chaining, routing, parallelization, orchestrator-workers, evaluator-optimizer.
  - Recommends stopping conditions (e.g., max iterations), human checkpoints, and careful agent-computer interface (tool) design. — [Anthropic](https://www.anthropic.com/research/building-effective-agents)

### Inferences
- The "agent vs chatbot" distinction can be anchored in two sources:
  - ReAct's loop of thought, action and observation, where the model acts on an environment and conditions on the feedback.
  - Anthropic's distinction between workflows and agents.
- A chapter outline could follow Wang et al.'s four modules (profile, memory, planning, action), plus multi-agent work (AutoGen, MetaGPT, CAMEL) and reflection (Reflexion, Voyager's self-verification).

### Gaps
- Conference venues marked "not re-verified" were not confirmed against proceedings this session: Toolformer, Reflexion, CoT, HuggingGPT, AutoGen, MetaGPT, Voyager, Mialon.
- arXiv author lists are truncated above to the first four authors plus a total count. Get full author lists from the arXiv pages for formal references.

## Key Question 2: Agent evaluation benchmarks

### Takeaway
Four widely cited benchmarks were verified. Together they cover general multi-environment agent ability (AgentBench), realistic web tasks (WebArena), real GitHub issue resolution (SWE-bench), and tool-agent-user interaction with policy compliance (τ-bench). τ-bench is the most relevant to oversight because it scores rule-following with a human user in the loop.

### Cited Findings
- **AgentBench.** Liu, X., Yu, H., Zhang, H., Xu, Y., et al. (22 authors). "AgentBench: Evaluating LLMs as Agents." arXiv:2308.03688, 2023-08-07. [venue: ICLR 2024, arXiv comment]. A multi-environment benchmark (OS, database, knowledge graph, games, web, etc.) for LLMs acting as agents. — [arXiv:2308.03688](https://arxiv.org/abs/2308.03688)
- **WebArena.** Zhou, S., Xu, F. F., Zhu, H., Zhou, X., et al. (12 authors). "WebArena: A Realistic Web Environment for Building Autonomous Agents." arXiv:2307.13854, 2023-07-25. [venue: ICLR 2024, not re-verified]. Self-hosted, realistic websites (e-commerce, forums, GitLab, CMS) for long-horizon web tasks. — [arXiv:2307.13854](https://arxiv.org/abs/2307.13854)
- **SWE-bench.** Jimenez, C. E., Yang, J., Wettig, A., Yao, S., et al. (7 authors). "SWE-bench: Can Language Models Resolve Real-World GitHub Issues?" arXiv:2310.06770, 2023-10-10. [venue: ICLR 2024, arXiv comment]. Real GitHub issues from Python repositories. Success means generating a patch that passes the repository's tests. — [arXiv:2310.06770](https://arxiv.org/abs/2310.06770)
- **τ-bench.** Yao, S., Shinn, N., Razavi, P., Narasimhan, K. "τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains." arXiv:2406.12045, 2024-06-17. [venue: ICLR 2025, not re-verified]. An LLM-simulated user talks with a tool-using agent bound by domain policies (retail, airline). The benchmark reports reliability across repeated trials (pass^k). — [arXiv:2406.12045](https://arxiv.org/abs/2406.12045)
- **AI Agents That Matter** (critique of agent evaluation). Kapoor, S., Stroebl, B., Siegel, Z. S., Nadgir, N., Narayanan, A. arXiv:2407.01502, 2024-07-01. Argues that agent benchmarks should account for cost as well as accuracy, and criticizes reproducibility and overfitting. — [arXiv:2407.01502](https://arxiv.org/abs/2407.01502)

### Inferences
- τ-bench's pass^k (consistency across repeated trials) is a useful argument for deterministic safeguards. Agents that succeed only sometimes are the reason approval gates and deterministic checks matter.

### Gaps
- Current leaderboard figures were not collected; they change quickly.

## Key Question 3: Human-in-the-loop and human oversight of AI agent actions (approval gates, autonomy levels, industry guidance)

### Takeaway
There is solid prior art for human approval of agent actions:
- **OpenAI (Shavit et al. 2023)** explicitly recommends "Constraining the Action-Space and Requiring Approval" and names approval fatigue as the key challenge.
- **The MCP specification** says there SHOULD always be a human in the loop able to deny tool invocations. Clients SHOULD show tool inputs before calling and confirm sensitive operations.
- **Feng et al. (2025)** define five levels of autonomy by the user's role.
- **Mitchell et al. (2025)** argue against fully autonomous agents.
- **Chan et al. (FAccT 2024)** and **Ruan et al. (ToolEmu)** address visibility and risky tool calls.

None of these sources describes cryptographically or hash-binding an approval to the exact action payload. That is where the prior art in Key Question 4 comes in.

### Cited Findings
- **Shavit, Y., Agarwal, S., Brundage, M., Adler, S., O'Keefe, C., et al. (OpenAI), "Practices for Governing Agentic AI Systems," white paper, December 2023 (23 pp.).** Verified by fetching and extracting the PDF. The date is from general knowledge; the PDF text extracted here showed no date.
  - Defines agentic AI systems as "AI systems that can pursue complex goals with limited direct supervision".
  - Proposes seven practices, including:
    - §4.2 "Constraining the Action-Space and Requiring Approval"
    - §4.4 "Legibility of Agent Activity"
    - §4.5 "Automatic Monitoring"
    - §4.6 "Attributability"
    - §4.7 "Interruptibility and Maintaining Control"
  - §4.2 says that requiring a user to proactively authorize certain actions (e.g., "independently initiating an irreversible large financial transaction"), keeping a "human-in-the-loop", is a standard way to limit egregious failures.
  - It names the key challenge: ensuring the user "has enough context to sufficiently understand the implications of the action they're approving". This gets harder when many approvals must be made quickly (approval fatigue).
  - It also suggests periodic agent "time outs" until a human reauthorizes the agent, and warns that agents may route disallowed actions through other parties. — [OpenAI PDF](https://cdn.openai.com/papers/practices-for-governing-agentic-ai-systems.pdf)
- **Feng, K. J. K., McDonald, D. W., Zhang, A. X. "Levels of Autonomy for AI Agents." arXiv:2506.12469, 2025-06-14.** Published in the Knight First Amendment Institute's "AI and Democratic Freedoms" essay series (arXiv comment). Defines five escalating autonomy levels by the user's role: operator, collaborator, consultant, approver, observer. Proposes "autonomy certificates". The role names come from general knowledge of the paper; the abstract text was not re-fetched this session. — [arXiv:2506.12469](https://arxiv.org/abs/2506.12469)
- **Mitchell, M., Ghosh, A., Luccioni, A. S., Pistilli, G. (Hugging Face). "Fully Autonomous AI Agents Should Not be Developed." arXiv:2502.02649, 2025-02-04.** Argues that risk to people rises with agent autonomy, and therefore advocates keeping humans in control. — [arXiv:2502.02649](https://arxiv.org/abs/2502.02649)
- **Chan, A., Ezell, C., Kaufmann, M., Wei, K., et al. (12 authors). "Visibility into AI Agents." arXiv:2401.13138, 2024-01-23.** [venue: ACM FAccT 2024, arXiv comment]. Proposes agent identifiers, real-time monitoring and activity logging to improve oversight. — [arXiv:2401.13138](https://arxiv.org/abs/2401.13138)
- **Ruan, Y., Dong, H., Wang, A., Pitis, S., et al. (9 authors). "Identifying the Risks of LM Agents with an LM-Emulated Sandbox" (ToolEmu). arXiv:2309.15817, 2023-09-25.** [venue: ICLR 2024, not re-verified]. Uses an LM to emulate tool execution and an LM-based safety evaluator to find risky tool calls (e.g., irreversible or financial actions) before deployment. Useful prior art for classifying action risk levels. — [arXiv:2309.15817](https://arxiv.org/abs/2309.15817)
- **Model Context Protocol specification (version 2025-06-18), "Security and Trust & Safety".** Key principles state:
  - "Users must explicitly consent to and understand all data access and operations".
  - "Hosts must obtain explicit user consent before invoking any tool".
  - Implementors should "provide clear UIs for reviewing and authorizing activities".
  - The specification notes that MCP itself "cannot enforce these security principles at the protocol level". — [MCP spec](https://modelcontextprotocol.io/specification/2025-06-18)
- **MCP Tools page (2025-06-18).**
  - "there SHOULD always be a human in the loop with the ability to deny tool invocations".
  - Applications SHOULD "Present confirmation prompts to the user for operations".
  - Clients SHOULD "Show tool inputs to the user before calling the server, to avoid malicious or accidental data exfiltration" and "Log tool usage for audit purposes".
  - Clients MUST treat tool annotations as untrusted unless they come from trusted servers. — [MCP Tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)
- **Anthropic "Building effective agents" (2024-12-19).** Agents can "pause for human feedback at checkpoints or when encountering blockers". It recommends sandboxed testing, guardrails and stopping conditions. — [Anthropic](https://www.anthropic.com/research/building-effective-agents)
- **OWASP GenAI Top 10 2025, "LLM06:2025 Excessive Agency".** The page exists and was reachable (HTTP 200). Its content was not extracted this session, but it is a widely used industry reference that recommends human approval for high-impact actions. — [OWASP](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)

### Inferences
- The MCP guidance to show tool inputs before the call is the closest LLM-specific precedent for "approve the exact payload". But it is a UI recommendation. It does not ensure that what was approved is what gets executed; there is no binding or invalidation on change.
- The approval-fatigue concern in Shavit et al. supports tiering actions by risk level, so that only high-risk actions need explicit approval.

### Gaps
- The Feng et al. level names and the OWASP LLM06 recommendations were not re-read in full this session. Verify the wording before quoting.
- No peer-reviewed paper was found that specifically proposes hash-binding an LLM agent approval to the exact tool-call arguments. This is based on the sources checked, not an exhaustive search; treat it as "not found" rather than "does not exist".

## Key Question 4: Prior art for binding an approval to the exact content approved

### Takeaway
Four established, authoritative precedents bind an authorization to specific content and invalidate it when the content changes:
- **PSD2 dynamic linking:** the authentication code must be specific to the amount and payee, and any change invalidates it.
- **WYSIWYS ("what you see is what you sign"):** the signed content must be exactly what was displayed to the signer.
- **Two-person integrity:** no single person can act alone.
- **GitHub branch protection:** stale approvals are dismissed when new commits change the diff, and the most recent push can be required to be approved by someone other than the pusher.

### Cited Findings
- **PSD2 dynamic linking.** Commission Delegated Regulation (EU) 2018/389 (RTS on strong customer authentication and common and secure open standards of communication), Article 5 "Dynamic linking".
  - As reported in EBA Q&As and search excerpts of the regulation text, Article 5:
    - requires the authentication code to be "specific to the amount of the payment transaction and the payee";
    - requires that the payer be made aware of the amount and payee (Art. 5(1)(a));
    - provides that "any change to the amount or the payee results in the invalidation of the authentication code" (Art. 5(1)(d)).
  - For batch payments, the code is specific to the total batch amount and the specified payees (Art. 5(3)(b)).
  - EUR-Lex lists a consolidated version amended by Delegated Regulation (EU) 2022/2360.
  - Verification status: PARTIAL. EUR-Lex and legislation.gov.uk returned empty or bot-challenge pages to the fetcher, so the verbatim article text was not fetched directly. The wording above comes from search-result excerpts of those pages and EBA Q&A pages. Check against EUR-Lex manually before quoting.
  - Sources: [EUR-Lex ELI](https://eur-lex.europa.eu/eli/reg_del/2018/389/oj); [legislation.gov.uk Art. 5](https://www.legislation.gov.uk/eur/2018/389/article/5); [EBA Q&A 2019_4556](https://eba.europa.eu/single-rule-book-qa/qna/view/publicId/2019_4556); [EBA Q&A 2020_5133](https://www.eba.europa.eu/single-rule-book-qa/qna/view/publicId/2020_5133)
- **WYSIWYS.** Landrock, P. and Pedersen, T. P., "WYSIWYS? — What you see is what you sign?", *Information Security Technical Report* 3(2), 1998, pp. 55–61.
  - This is the conventional origin of the term. Cryptomathic describes it as the ability to show that what the signer reads on screen is authentic, i.e., the signed content matches what was displayed.
  - Verification status: the bibliographic citation is confirmed only through secondary sources (the Wikipedia reference list, via search, and Cryptomathic). The paper itself, its DOI and its abstract were NOT fetched. Mark as "secondary-verified".
  - Sources: [Wikipedia WYSIWYS](https://en.wikipedia.org/wiki/WYSIWYS); [Cryptomathic explainer](https://cryptomathic.com/blog/exploring-the-wysiwys-concept-what-you-see-is-what-you-sign)
- **Two-person integrity (TPI).** NIST CSRC Glossary, from CNSSI 4009-2022: "A system of storage and handling designed to prohibit individual access to certain material by requiring the presence of at least two authorized persons for the task to be performed". The COMSEC variant adds that each person must be "capable of detecting incorrect or unauthorized security procedures". — [NIST CSRC Glossary](https://csrc.nist.gov/glossary/term/two_person_integrity)
- **GitHub protected branches.** Documented options:
  - "Dismiss stale pull request approvals when new commits are pushed": approvals are dismissed when pushed commits "affect the diff", so a new approval is needed before merging.
  - "Require approval of the most recent reviewable push": the most recent push "must be approved by someone other than the person who pushed it". — [GitHub Docs](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

### Inferences
- Each item supplies a different element of an exact-payload approval for agents:
  - PSD2 dynamic linking gives the strongest regulatory analogue: the approval is bound to the material parameters, and any change invalidates it.
  - GitHub's stale-approval dismissal is the software-engineering analogue: the approval is tied to a specific diff.
  - WYSIWYS covers the display side: what is shown must equal what is executed.
  - TPI covers separation of duties: the proposer is not the approver.
- On this basis, an agent design that hashes the exact tool-call payload into the approval token, and rejects execution when the hash does not match, is a transfer of these established patterns to LLM agents. It is not an invention from scratch. The novelty claim should be framed as an application to agent tool calls, which the MCP spec recommends in spirit (show inputs, confirm) but does not enforce.

### Gaps
- The verbatim text of RTS Art. 5 was not fetched directly because of site bot protection.
- No DOI was found for Landrock and Pedersen (1998).

## Key Question 5: Hallucination of numbers / grounding and attribution checking

### Takeaway
Verified work on attribution and factual verification of LLM output includes ALCE (citation generation and evaluation), Liu et al. (verifiability audit of generative search engines), FActScore (atomic fact precision), RARR (post-hoc research-and-revise), and Self-RAG (retrieve and self-critique). All of them use model-based or retrieval-based checking. None was found that describes a purely deterministic check of numbers against a verified fact sheet.

### Cited Findings
- **ALCE.** Gao, T., Yen, H., Yu, J., Chen, D. "Enabling Large Language Models to Generate Text with Citations." arXiv:2305.14627, 2023-05-24. [venue: EMNLP 2023, arXiv comment]. Introduces the ALCE benchmark and automatic metrics for fluency, correctness and citation quality (citation recall and precision via NLI). — [arXiv:2305.14627](https://arxiv.org/abs/2305.14627)
- **Liu et al.** Liu, N. F., Zhang, T., Liang, P. "Evaluating Verifiability in Generative Search Engines." arXiv:2304.09848, 2023-04-19. [venue: Findings of EMNLP 2023, arXiv comment]. A human audit of generative search engines found that many generated statements are not fully supported by their citations. — [arXiv:2304.09848](https://arxiv.org/abs/2304.09848)
- **FActScore.** Min, S., Krishna, K., Lyu, X., Lewis, M., et al. (9 authors). "FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation." arXiv:2305.14251, 2023-05-23. [venue: EMNLP 2023 main, arXiv comment]. Splits output into atomic facts and scores the share supported by a knowledge source. — [arXiv:2305.14251](https://arxiv.org/abs/2305.14251)
- **RARR.** Gao, L., Dai, Z., Pasupat, P., Chen, A., et al. (11 authors). "RARR: Researching and Revising What Language Models Say, Using Language Models." arXiv:2210.08726, 2022-10-17. [venue: ACL 2023, arXiv comment]. Finds attribution for output after generation and revises unsupported content. — [arXiv:2210.08726](https://arxiv.org/abs/2210.08726)
- **Self-RAG.** Asai, A., Wu, Z., Wang, Y., Sil, A., Hajishirzi, H. "Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection." arXiv:2310.11511, 2023-10-17. [venue: ICLR 2024, not re-verified]. Trains an LM to decide when to retrieve and to critique its own output for support (reflection tokens). — [arXiv:2310.11511](https://arxiv.org/abs/2310.11511)

### Inferences
- A deterministic "figures check", meaning extract every number in generated text and flag any that is not in a verified fact sheet, can be positioned as a cheap, exact, non-probabilistic complement to the NLI- and LLM-based attribution checks above (ALCE, FActScore, RARR). Those methods are probabilistic and target claims in general, not numbers specifically.

### Gaps
- No peer-reviewed paper was found, in the sources checked, that focuses specifically on deterministic numeric-claim verification against a whitelist or fact sheet. Numeric fact-checking datasets on table-based claims exist (e.g., TabFact, FEVEROUS) but were NOT verified this session and are not cited here.
- Unverified items to check before inclusion: Shavit et al. publication month (December 2023, from general knowledge; not in the extracted PDF text) and the OWASP LLM06 content (page reachable, text not extracted).
