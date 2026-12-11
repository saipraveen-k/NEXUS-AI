"""Task Intelligence Analyzer and Complexity Classifier.

A deterministic first pass over the task text, the agent and its tools. No model is called, so
it costs nothing and the same task always scores the same.

The text is untrusted. It can move the complexity score, which only changes which permitted
model is preferred. It can also raise the privacy class. It can't grant a tool, widen the policy
or lower the privacy class below what the agent's own tools imply.
"""

import math
import re
from dataclasses import dataclass

from app.intelligence.types import (
    ComplexityBreakdown,
    ComplexityClass,
    ComplexityThresholds,
    PrivacyClass,
    TaskAnalysis,
)

WEIGHTS = {
    "reasoning": 0.25,
    "steps": 0.20,
    "domain": 0.20,
    "tools": 0.15,
    "context": 0.10,
    "output": 0.10,
}
LONG_CONTEXT_TOKENS = 100_000
# Only this much text is scanned, so a huge paste can't slow the analyzer down.
MAX_SCANNED_CHARS = 20_000


def _words(alternatives: str) -> re.Pattern[str]:
    return re.compile(rf"\b(?:{alternatives})\b", re.IGNORECASE)


# Ordered from least to most demanding: (intent, base score, pattern).
_INTENTS: tuple[tuple[str, int, re.Pattern[str]], ...] = (
    (
        "lookup",
        12,
        _words(
            r"what is|what's|who|when|where|list|show|find|translate|define|count|check|get|correct"
        ),
    ),
    (
        "produce",
        30,
        _words(
            r"write|draft|summari[sz]e|rewrite|reply|respond|classify|extract|prepare|create|format"
        ),
    ),
    (
        "analyse",
        58,
        _words(
            r"analy[sz]e|analysis|compare|evaluate|assess|review|research|investigate|reconcile|"
            r"explain why|identify|interpret|audit"
        ),
    ),
    (
        "plan",
        72,
        _words(
            r"plan|strategy|strategic|forecast|recommend|prioriti[sz]e|design|roadmap|diagnose|"
            r"root cause|propose"
        ),
    ),
    (
        "solve",
        90,
        _words(
            r"optimi[sz]e|trade-?offs?|simulate|scenarios?|negotiat\w+|restructur\w+|"
            r"due diligence|risk-adjusted|multi-year|cross-functional"
        ),
    ),
)
_CONSTRAINT = _words(
    r"must|unless|without|while|given|assuming|at least|at most|no more than|within|except|"
    r"provided that|constraints?|subject to|take into account|taking into account"
)
_SEQUENCE = _words(r"then|next|after that|finally|first|second|third|once|followed by|step|phases?")
_LIST_ITEM = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+\S", re.MULTILINE)
_LONG_OUTPUT = _words(
    r"report|proposal|document|brief(?:ing)?|presentation|guide|plan|strategy|detailed|"
    r"comprehensive|in depth|article"
)
_SHORT_OUTPUT = _words(
    r"briefly|short|one sentence|one line|yes or no|in a word|quick(?:ly)?|single"
)
# A request for JSON output, not any mention of JSON.
_JSON = re.compile(
    r"\b(?:return|respond|reply|output|answer|format|give|provide|produce|as|in|valid)\b"
    r"(?:\W+\w+){0,4}?\W+json\b",
    re.IGNORECASE,
)
_FIELDS = re.compile(
    r"\b(?:fields|keys|properties)\b(?:\s+(?:named|called|are))?\s*:?\s*([^.\n]+)", re.I
)
_WEB = _words(r"latest|news|competitors?|market|sources?|cite|citations?|search the web|online")
_COMPUTE = _words(r"calculate|compute|sum|total|average|margin|percent(?:age)?|reconcile|forecast")
_ACCURATE = _words(
    r"exact(?:ly)?|accurate(?:ly)?|precise(?:ly)?|legal|compliance|regulat\w+|contract|tax|"
    r"audit|verify"
)
_SENSITIVE = (
    re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"),  # email address
    re.compile(r"\b\d(?:[ -]?\d){12,18}\b"),  # card-like number
    re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{10,30}\b"),  # IBAN-like
    _words(
        r"salary|salaries|payroll|passwords?|passport|ssn|social security|medical|diagnosis|"
        r"bank account|confidential|api key|date of birth|termination|disciplinary"
    ),
)

_DOMAIN_BASE: dict[str, int] = {
    "compliance": 85,
    "finance": 75,
    "executive": 65,
    "operations": 40,
    "customer_success": 40,
    "sales": 35,
    "knowledge": 30,
    "research": 30,
    "supervisor": 30,
    "marketing": 25,
    "custom": 25,
}
_CATEGORY_WORDS: dict[str, re.Pattern[str]] = {
    "finance": _words(
        r"invoices?|budgets?|cash ?flow|revenue|expenses?|profit|margin|accounting|ledger|payments?"
    ),
    "compliance": _words(r"compliance|regulat\w+|gdpr|legal|contract|audit"),
    "sales": _words(r"leads?|deals?|pipeline|prospects?|quote|referrals?|sales"),
    "customer_success": _words(r"customers?|clients?|churn|support|complaint|follow-?ups?"),
    "marketing": _words(r"campaigns?|social|content|brand|newsletter|seo|ads?"),
    "operations": _words(r"workflows?|process(?:es)?|backlog|inventory|suppliers?"),
    "research": _words(r"research|competitors?|market|trends?|industry"),
    "knowledge": _words(r"documents?|policy|policies|handbook|knowledge base"),
    "executive": _words(r"board|quarter(?:ly)?|kpis?|strategy|okrs?|executive"),
}
# Tools whose results are the organization's customer, financial, inbox or document data.
_SENSITIVE_TOOL_PREFIXES = (
    "crm.",
    "finance.",
    "gmail.",
    "outlook.",
    "slack.",
    "calendar.",
    "knowledge.",
    "executive.",
    "workspace.list_members",
)


@dataclass(frozen=True, slots=True)
class AnalysisInput:
    text: str
    agent_type: str
    tools: tuple[str, ...] = ()
    # Highest action level among the agent's tools (0 read, 1 internal, 2 external).
    max_tool_level: int = 0
    can_delegate: bool = False
    # Characters sent besides the task: system prompt, tool definitions and history.
    context_chars: int = 0
    # Earlier conversation. Read only for sensitive data, never for difficulty.
    history: str = ""
    max_output_tokens: int = 8_000
    max_steps: int = 10


def estimate_tokens(chars: int) -> int:
    """Deliberately high (3 characters a token; English is nearer 4), so budgets err safely."""
    return math.ceil(chars / 3)


def _clamp(value: float) -> float:
    return max(0.0, min(100.0, value))


def _count(pattern: re.Pattern[str], text: str) -> int:
    return len(pattern.findall(text))


def _intent(text: str) -> tuple[str, float, int]:
    """(intent, base score, how many kinds of work the text asks for)."""
    matched = [(name, base) for name, base, pattern in _INTENTS if pattern.search(text)]
    if not matched:
        return "general", 25.0, 0
    name, base = matched[-1]
    return name, float(base), len(matched)


def _category(agent_type: str, text: str) -> str:
    if agent_type not in ("supervisor", "custom"):
        return agent_type
    votes = {name: _count(pattern, text) for name, pattern in _CATEGORY_WORDS.items()}
    best = max(votes, key=lambda name: votes[name])
    return best if votes[best] else "general"


def _context_score(tokens: int) -> float:
    # 1k tokens is 10, 10k is 40, 100k is 70, 1M is 100.
    return _clamp(10 + 30 * math.log10(max(tokens, 500) / 1_000))


def _required_fields(text: str) -> tuple[str, ...]:
    """Field names listed after "fields", "keys" or "properties" in a JSON request."""
    found = _FIELDS.search(text)
    if not found:
        return ()
    parts = re.split(r",|\band\b", found.group(1))
    names = [p.strip(" `\"'*:;()[]{}") for p in parts]
    return tuple(dict.fromkeys(n for n in names if re.fullmatch(r"[A-Za-z_]\w*", n)))[:20]


def classify(score: float, thresholds: ComplexityThresholds) -> ComplexityClass:
    if score >= thresholds.complex_min:
        return "complex"
    return "moderate" if score > thresholds.simple_max else "simple"


def analyze(task: AnalysisInput, thresholds: ComplexityThresholds | None = None) -> TaskAnalysis:
    thresholds = thresholds or ComplexityThresholds()
    text = task.text[:MAX_SCANNED_CHARS]
    words = len(text.split())
    constraints = _count(_CONSTRAINT, text)
    sequence = _count(_SEQUENCE, text)
    deliverables = _count(_LIST_ITEM, text) + max(0, text.count("?") - 1)

    intent, base, kinds = _intent(text)
    reasoning = base + min(20, 5 * constraints) + min(10, 5 * max(0, kinds - 2))
    if words < 12 and constraints == 0 and kinds <= 1:
        reasoning -= 10  # one short request, whatever verb it uses

    steps: float = 8 + 12 * max(0, kinds - 1) + 8 * min(sequence, 5) + 12 * min(deliverables, 6)
    steps += min(20, words / 15)
    if task.can_delegate and kinds >= 2:
        steps += 12

    category = _category(task.agent_type, text)
    sensitive_text = any(p.search(text) for p in _SENSITIVE)
    sensitive_history = any(p.search(task.history[-MAX_SCANNED_CHARS:]) for p in _SENSITIVE)
    # An agent that delegates also receives what its specialists' tools returned.
    sensitive_tools = task.can_delegate or any(
        t.startswith(_SENSITIVE_TOOL_PREFIXES) for t in task.tools
    )
    domain = float(max(_DOMAIN_BASE.get(task.agent_type, 25), _DOMAIN_BASE.get(category, 25)))
    if sensitive_text:
        domain += 15

    # An allowlist is what the agent may use, not what this task needs, so it counts for little.
    tools_score = min(40.0, 6.0 * len(task.tools)) + 10 * task.max_tool_level
    if task.tools:
        tools_score += 12 * max(0, kinds - 1)
    if task.can_delegate:
        tools_score += 15

    input_tokens = estimate_tokens(len(task.text) + task.context_chars)

    wants_json = bool(_JSON.search(text))
    output = 25.0 + 12 * min(deliverables, 4)
    if _LONG_OUTPUT.search(text):
        output += 40
    if _SHORT_OUTPUT.search(text):
        output -= 20
    if wants_json:
        output += 10
    if intent == "lookup":
        output -= 10

    breakdown = ComplexityBreakdown(
        reasoning=_clamp(reasoning),
        steps=_clamp(steps),
        domain=_clamp(domain),
        tools=_clamp(tools_score),
        context=_context_score(input_tokens),
        output=_clamp(output),
    )
    weighted = sum(getattr(breakdown, name) * w for name, w in WEIGHTS.items())
    # Hard multi-step reasoning is hard even without tools or a long context, which would
    # otherwise hold its score down.
    core = math.sqrt(breakdown.reasoning * breakdown.steps)  # high only if both are
    score = round(max(weighted, (weighted + core) / 2), 1)

    privacy: PrivacyClass = "internal"
    if (
        sensitive_text
        or sensitive_history
        or sensitive_tools
        or task.agent_type in ("finance", "compliance")
    ):
        privacy = "confidential"
    elif not task.tools and category in ("research", "marketing", "general"):
        privacy = "public"

    web_search = "web.search" in task.tools
    return TaskAnalysis(
        category=category,
        intent=intent,
        complexity_score=score,
        complexity_class=classify(score, thresholds),
        breakdown=breakdown,
        privacy_class=privacy,
        expected_steps=max(1, min(task.max_steps, 1 + round(breakdown.steps / 25))),
        estimated_input_tokens=input_tokens,
        estimated_output_tokens=min(task.max_output_tokens, round(200 + 28 * breakdown.output)),
        required_tools=task.tools,
        required_fields=_required_fields(text) if wants_json else (),
        expects_web_evidence=web_search and bool(_WEB.search(text)),
        requires_web_search=web_search,
        requires_web_fetch="web.fetch" in task.tools,
        requires_function_calling=task.can_delegate
        or any(t not in ("web.search", "web.fetch") for t in task.tools),
        requires_structured_output=wants_json,
        requires_vision=False,  # tasks can't carry images
        requires_long_context=input_tokens > LONG_CONTEXT_TOKENS,
        contains_sensitive_data=privacy == "confidential",
        requires_high_accuracy=category in ("finance", "compliance")
        or bool(_ACCURATE.search(text)),
        requires_deterministic_computation=bool(_COMPUTE.search(text))
        and any(ch.isdigit() for ch in text),
    )
