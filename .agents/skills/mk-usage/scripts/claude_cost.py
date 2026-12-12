#!/usr/bin/env python3
"""Compare Claude Code token usage cost (API list prices) vs. a flat Max subscription.

Reads ~/.claude/projects/**/*.jsonl, sums tokens per model for a time window,
prices them at current Anthropic API list rates, and compares to the plan cost.

Prices live in PRICING below (USD per 1M tokens). Update from:
https://platform.claude.com/docs/en/about-claude/pricing
"""

from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import sys
from collections import defaultdict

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

DEFAULT_PLAN_COST = 100.0  # Max 5x, USD/mo


def price_for(model: str):
    if not model:
        return None
    m = model.lower()
    for key, rates in PRICING.items():
        if key in m:
            return rates
    return None


def parse_ts(s: str):
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def window_bounds(window: str):
    now = dt.datetime.now(dt.UTC)
    if window == "month":
        return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0), None
    if window == "last30":
        return now - dt.timedelta(days=30), None
    return None, None  # all


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", choices=["month", "last30", "all"], default="month")
    ap.add_argument("--plan-cost", type=float, default=DEFAULT_PLAN_COST)
    ap.add_argument("--projects-dir", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-color", action="store_true")
    args = ap.parse_args()

    start, end = window_bounds(args.window)

    # per-model token sums; per-month for the breakdown
    tot = defaultdict(lambda: [0, 0, 0, 0])  # model -> [in, out, cwrite, cread]
    months = defaultdict(lambda: [0, 0, 0, 0])
    seen = set()
    unpriced = set()

    files = glob.glob(os.path.join(args.projects_dir, "**", "*.jsonl"), recursive=True)
    for path in files:
        try:
            fh = open(path, encoding="utf-8")
        except OSError:
            continue
        with fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except json.JSONDecodeError:
                    continue
                msg = o.get("message") or {}
                usage = msg.get("usage")
                if not usage:
                    continue
                # dedup on message/request id (same response can be logged twice)
                rid = msg.get("id") or o.get("requestId") or o.get("uuid")
                if rid:
                    if rid in seen:
                        continue
                    seen.add(rid)
                ts = parse_ts(o.get("timestamp"))
                if start and (ts is None or ts < start):
                    continue
                if end and ts and ts >= end:
                    continue
                model = msg.get("model") or ""
                if model in ("<synthetic>", ""):
                    continue
                rates = price_for(model)
                if rates is None:
                    unpriced.add(model)
                vals = [
                    usage.get("input_tokens", 0) or 0,
                    usage.get("output_tokens", 0) or 0,
                    usage.get("cache_creation_input_tokens", 0) or 0,
                    usage.get("cache_read_input_tokens", 0) or 0,
                ]
                t = tot[model]
                for i in range(4):
                    t[i] += vals[i]
                if ts:
                    mk = f"{ts.year}-{ts.month:02d}"
                    mm = months[mk]
                    for i in range(4):
                        mm[i] += vals[i]

    def cost_of(model, v):
        rates = price_for(model)
        if not rates:
            return 0.0
        return sum(v[i] * rates[i] for i in range(4)) / 1_000_000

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
