"""Compare one-provider strategies with adaptive routing.

    uv run python -m benchmarks.naie                                  # offline, free
    uv run python -m benchmarks.naie --mode live --max-spend 0.50     # real calls

Live mode spends money and sends the benchmark prompts (no customer data) to the providers whose
keys are in the environment. Reports go to benchmarks/results/.
"""

import argparse
import asyncio
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from app.ai.catalog import get_model
from app.ai.provider import ModelProvider
from app.ai.router import ProviderRouter, build_model_provider, connected_providers
from app.core.config import get_settings

from .dataset import CASES, DATASET_VERSION
from .runner import DEFAULT_STRATEGIES, Outcome, run

RESULTS = Path(__file__).resolve().parent.parent / "results"


def _usd(value: Decimal | None) -> str:
    return "unknown" if value is None else f"${value:.4f}"


def _total(values: Sequence[Decimal | None]) -> Decimal | None:
    known = [v for v in values if v is not None]
    return sum(known, Decimal(0)) if len(known) == len(values) else None


def report(
    outcomes: list[Outcome], strategies: dict[str, str | None], *, live: bool, when: str
) -> str:
    lines = [
        f"# NAIE benchmark: {'live' if live else 'routing'} mode",
        "",
        f"Run {when}. Dataset version {DATASET_VERSION}, {len(CASES)} tasks.",
        "",
    ]
    if live:
        lines += [
            "Measured from real calls, one per task and strategy. A task passes if its coded",
            "checks pass. This is a small sample from a single run: read differences of a task or",
            'two as noise. "List price" is what the tokens cost without a free tier.',
            "",
            "| Strategy | Passed | Errors | Median time | Tokens | List price | Charged |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
    else:
        lines += [
            "**No model was called.** This shows which model each strategy would use and an",
            "estimated cost at list price. It says nothing about answer quality or speed.",
            "",
            "| Strategy | Tasks routed | Estimated cost |",
            "| --- | --- | --- |",
        ]
    for name in strategies:
        rows = [o for o in outcomes if o.strategy == name]
        if live:
            times = sorted(o.seconds or 0 for o in rows)
            tokens = sum((o.input_tokens or 0) + (o.output_tokens or 0) for o in rows)
            lines.append(
                f"| {name} | {sum(bool(o.passed) for o in rows)} of {len(rows)} "
                f"| {sum(o.error is not None for o in rows)} | {times[len(times) // 2]:.1f} s "
                f"| {tokens:,} | {_usd(_total([o.list_price_usd for o in rows]))} "
                f"| {_usd(_total([o.charged_usd for o in rows]))} |"
            )
        else:
            routed = [o for o in rows if o.error is None]
            lines.append(
                f"| {name} | {len(routed)} of {len(rows)} "
                f"| {_usd(_total([o.estimated_cost_usd for o in routed]))} |"
            )
    lines += ["", "## By task", "", "| Task | Area | Difficulty | " + " | ".join(strategies) + " |"]
    lines.append("| --- | --- | --- |" + " --- |" * len(strategies))
    for case in CASES:
        rows = [o for o in outcomes if o.case == case.id]
        if not rows:
            continue
        cells = []
        for o in rows:
            model = get_model(o.model_id) if o.model_id else None
            name = model.display_name if model else "none"
            verdict = {True: ": passed", False: ": failed", None: ""}[o.passed]
            cells.append(f"{name}{verdict}" + (f" ({o.error})" if o.error else ""))
        lines.append(
            f"| {case.id} | {case.category} | {rows[0].complexity} | " + " | ".join(cells) + " |"
        )
    return "\n".join(lines) + "\n"


class Offline:
    """Stands in for both providers when nothing may be called."""

    provider_id = "offline"
    configured = True


async def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m benchmarks.naie", description=__doc__)
    parser.add_argument("--mode", choices=("routing", "live"), default="routing")
    parser.add_argument("--max-spend", help="USD; required in live mode")
    parser.add_argument("--gemini-model", default=DEFAULT_STRATEGIES["All Gemini"])
    parser.add_argument("--claude-model", default=DEFAULT_STRATEGIES["All Claude"])
    parser.add_argument("--delay", type=float, default=4, help="seconds between live tasks")
    args = parser.parse_args()
    live = args.mode == "live"
    settings = get_settings()
    strategies: dict[str, str | None] = {
        "All Gemini": args.gemini_model,
        "All Claude": args.claude_model,
        "NAIE Adaptive": None,
    }

    provider: ModelProvider
    max_spend: Decimal | None = None
    if live:
        try:
            max_spend = Decimal(args.max_spend or "")
        except InvalidOperation:
            parser.error("live mode spends money: set --max-spend, such as --max-spend 0.50")
        if max_spend <= 0:
            parser.error("--max-spend must be above 0")
        provider = build_model_provider(settings)
        missing = {"anthropic", "gemini"} - connected_providers(provider)
        if missing:
            parser.error(f"no key is set for: {', '.join(sorted(missing))}")
    else:
        stand_in: ModelProvider = Offline()  # type: ignore[assignment]  # never called
        provider = ProviderRouter({"anthropic": stand_in, "gemini": stand_in})

    try:
        outcomes = await run(
            CASES,
            strategies,
            provider=provider,
            gemini_tier=settings.gemini_billing_tier,
            live=live,
            max_spend=max_spend,
            delay=args.delay,
        )
    finally:
        if live:
            await provider.aclose()

    now = datetime.now(UTC)
    text = report(outcomes, strategies, live=live, when=f"{now:%Y-%m-%d %H:%M} UTC")
    RESULTS.mkdir(exist_ok=True)
    stem = RESULTS / f"naie-{args.mode}-{now:%Y%m%d-%H%M%S}"
    stem.with_suffix(".md").write_text(text, encoding="utf-8")
    stem.with_suffix(".json").write_text(
        json.dumps(
            {
                "mode": args.mode,
                "dataset_version": DATASET_VERSION,
                "strategies": strategies,
                "outcomes": [o.as_dict() for o in outcomes],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(text)
    print(f"Saved {stem.name}.md and .json in {RESULTS}")


if __name__ == "__main__":
    asyncio.run(main())
