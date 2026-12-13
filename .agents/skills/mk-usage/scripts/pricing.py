"""API list prices per model, and what a model's tokens cost at them.

PRICING is the one place the prices live (USD per 1M tokens). Update it from:
https://platform.claude.com/docs/en/about-claude/pricing
"""

from __future__ import annotations

from collections.abc import Sequence

# USD per 1,000,000 tokens. Keyed by substring matched against the model id.
# (input, output, cache_write_5m, cache_read)
# First match wins: legacy ids must precede their generic family key.
PRICING = {
    "fable": (10.0, 50.0, 12.50, 1.00),
    "mythos": (10.0, 50.0, 12.50, 1.00),
    "opus-4-1": (15.0, 75.0, 18.75, 1.50),  # deprecated pre-4.5 pricing
    "opus": (5.0, 25.0, 6.25, 0.50),  # Opus 4.5+
    "sonnet": (3.0, 15.0, 3.75, 0.30),
    "haiku-3": (0.8, 4.0, 1.00, 0.08),
    "haiku": (1.0, 5.0, 1.25, 0.10),
}


def price_for(model: str) -> tuple[float, float, float, float] | None:
    """Find the rates of a model, or ``None`` when no key of PRICING is in its id."""
    if not model:
        return None
    m = model.lower()
    for key, rates in PRICING.items():
        if key in m:
            return rates
    return None


def cost_of(model: str, tokens: Sequence[int]) -> float:
    """Price the tokens a model used, in USD; a model without rates costs nothing.

    Args:
        model: The model id the tokens were used by.
        tokens: Its token counts, in the order the rates of PRICING are in.
    """
    rates = price_for(model)
    if not rates:
        return 0.0
    return sum(tokens[i] * rates[i] for i in range(4)) / 1_000_000
