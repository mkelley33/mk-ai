"""The tokens each model used, summed from local usage logs for a window of time.

A usage log is a ``*.jsonl`` file. Each of its lines that records a model
response carries the tokens that response used, and a response logged twice
is counted once.
"""

from __future__ import annotations

import datetime as dt
import glob
import json
import os
from collections import defaultdict

from pricing import price_for


def parse_ts(s: str | None) -> dt.datetime | None:
    """Read an ISO 8601 timestamp, or give ``None`` for one that cannot be read."""
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def window_bounds(window: str) -> tuple[dt.datetime | None, dt.datetime | None]:
    """Give the start and the end of a named window; ``None`` leaves a side open."""
    now = dt.datetime.now(dt.UTC)
    if window == "month":
        return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0), None
    if window == "last30":
        return now - dt.timedelta(days=30), None
    return None, None  # all


def read_usage(
    projects_dir: str, start: dt.datetime | None, end: dt.datetime | None
) -> tuple[dict[str, list[int]], set[str]]:
    """Sum the tokens each model used inside a window, from every log in a folder.

    Args:
        projects_dir: The folder whose ``*.jsonl`` files are read, at any depth.
        start: Leaves out responses before it, and undated ones; ``None`` for
            no start.
        end: Leaves out responses at or after it; ``None`` for no end.

    Returns:
        The token counts of each model, as ``[in, out, cwrite, cread]``, and
        the models among them that have no price.
    """
    tot = defaultdict(lambda: [0, 0, 0, 0])  # model -> [in, out, cwrite, cread]
    seen = set()
    unpriced = set()

    files = glob.glob(os.path.join(projects_dir, "**", "*.jsonl"), recursive=True)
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
    # A plain dict, so that looking a model up never adds one to the report.
    return dict(tot), unpriced
