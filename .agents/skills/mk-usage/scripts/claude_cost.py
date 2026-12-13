#!/usr/bin/env python3
"""Compare Claude Code token usage cost (API list prices) vs. a flat Max subscription.

Reads ~/.claude/projects/**/*.jsonl, sums tokens per model for a time window,
prices them at current Anthropic API list rates, and compares to the plan cost.

Prices live in PRICING, in pricing.py (USD per 1M tokens). Update from:
https://platform.claude.com/docs/en/about-claude/pricing
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# Python can be told to keep a script's folder off its import path (-P, or
# PYTHONSAFEPATH), which would hide the two modules beside this script.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pricing import cost_of  # noqa: E402
from usage_logs import read_usage, window_bounds  # noqa: E402

DEFAULT_PLAN_COST = 100.0  # Max 5x, USD/mo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", choices=["month", "last30", "all"], default="month")
    ap.add_argument("--plan-cost", type=float, default=DEFAULT_PLAN_COST)
    ap.add_argument("--projects-dir", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-color", action="store_true")
    args = ap.parse_args()

    start, end = window_bounds(args.window)
    tot, unpriced = read_usage(args.projects_dir, start, end)

    total_cost = sum(cost_of(m, v) for m, v in tot.items())
    grand = [sum(tot[m][i] for m in tot) for i in range(4)]

    if args.json:
        print(
            json.dumps(
                {
                    "window": args.window,
                    "plan_cost": args.plan_cost,
                    "api_cost": round(total_cost, 2),
                    "tokens": {
                        "input": grand[0],
                        "output": grand[1],
                        "cache_write": grand[2],
                        "cache_read": grand[3],
                    },
                    "by_model": {
                        m: {
                            "cost": round(cost_of(m, v), 2),
                            "input": v[0],
                            "output": v[1],
                            "cache_write": v[2],
                            "cache_read": v[3],
                        }
                        for m, v in tot.items()
                    },
                    "unpriced_models": sorted(unpriced),
                },
                indent=2,
            )
        )
        return

    use_color = sys.stdout.isatty() and not args.no_color

    def c(s, code):
        return f"\033[{code}m{s}\033[0m" if use_color else s

    label = {
        "month": "current calendar month",
        "last30": "last 30 days",
        "all": "all time",
    }[args.window]

    print()
    print(c(f"  Claude Code usage — {label}", "1;36"))
    print("  " + "-" * 52)
    print(f"  {'tokens':<16}{'count':>18}")
    print(f"  {'input':<16}{grand[0]:>18,}")
    print(f"  {'output':<16}{grand[1]:>18,}")
    print(f"  {'cache write':<16}{grand[2]:>18,}")
    print(f"  {'cache read':<16}{grand[3]:>18,}")
    print("  " + "-" * 52)
    print()
    print(c("  By model (API list price)", "1"))
    for m in sorted(tot, key=lambda k: -cost_of(k, tot[k])):
        print(f"    {m:<28}{'$' + format(cost_of(m, tot[m]), ',.2f'):>14}")
    print("  " + "-" * 52)

    api = total_cost
    plan = args.plan_cost
    print(f"  {'API list-price cost':<28}{'$' + format(api, ',.2f'):>14}")
    print(f"  {'Max subscription':<28}{'$' + format(plan, ',.2f'):>14}")
    print("  " + "-" * 52)

    if api >= plan:
        mult = api / plan if plan else float("inf")
        verdict = (
            f"  Subscription WINS: API would cost "
            f"{c('$' + format(api, ',.2f'), '1;32')} — "
            f"{c(format(mult, '.1f') + 'x', '1;32')} your ${plan:.0f} plan."
        )
    else:
        frac = api / plan if plan else 0
        verdict = (
            f"  Subscription underused: API would cost only "
            f"{c('$' + format(api, ',.2f'), '1;33')} "
            f"({frac * 100:.0f}% of ${plan:.0f} break-even)."
        )
    print(verdict)
    if unpriced:
        print(c(f"  note: unpriced model(s): {', '.join(sorted(unpriced))}", "2"))
    print()
    print(
        c(
            "  Estimate only: Claude Code logs, list prices, standard cache "
            "multipliers.",
            "2",
        )
    )
    print()


if __name__ == "__main__":
    main()
