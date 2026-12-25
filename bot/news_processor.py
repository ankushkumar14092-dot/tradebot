"""Module 2 - news interpretation. Pure functions, no I/O.
Turns raw headline dicts into a structured digest for ONE target bar, with validation, de-duplication and
conflict handling. Only headlines delivered through the tick feed are ever passed in (no look-ahead possible here)."""
from __future__ import annotations

import math
from dataclasses import dataclass

SENTIMENTS = ("positive", "negative")
WINDOWS = ("pre_open", "intraday", "after_close")


def norm_bar(v) -> str:
    """'YYYY-MM-DD HH:00' or '' when not a valid bar stamp."""
    if not isinstance(v, str):
        return ""
    v = v.replace("T", " ")
    ok = len(v) >= 16 and v[10] == " " and v[14:16] == "00" and (len(v) == 16 or v[16:] == ":00")
    return v[:16] if ok else ""


def valid_headline(n) -> bool:
    if not isinstance(n, dict):
        return False
    s = n.get("strength")
    if isinstance(s, bool) or not isinstance(s, (int, float)) or not math.isfinite(s) or not 0 <= s <= 1:
        return False
    return (n.get("sentiment") in SENTIMENTS and n.get("window") in WINDOWS and isinstance(n.get("category"), str)
            and bool(n.get("category")) and bool(norm_bar(n.get("tradable_from_bar"))))


def dedupe(items) -> tuple[list[dict], int, int]:
    """(unique valid headlines, n_invalid, n_duplicates). Identity = (timestamp, category, sentiment, strength, window, news_id)."""
    seen, out, bad, dup = set(), [], 0, 0
    for n in items or []:
        if not valid_headline(n):
            bad += 1
            continue
        k = (n.get("timestamp"), n["category"], n["sentiment"], n["strength"], n["window"], n.get("news_id"))
        if k in seen:
            dup += 1
            continue
        seen.add(k)
        out.append(n)
    return out, bad, dup


@dataclass(frozen=True)
class Digest:
    bar: str          # bar the digest is for (headlines tradable from this bar's open)
    n_total: int      # valid, unique headlines tradable from `bar`
    n_window: int     # of those, in the signal window (pre_open)
    hit: bool         # a headline with the signal category AND sentiment exists in the signal window
    conflict: bool    # both sentiments of the signal category in the signal window
    invalid: int
    duplicates: int
    complete: bool    # >=1 headline in the signal window: trustworthy enough to infer ABSENCE


def digest(items, bar: str, window: str, category: str, sentiment: str) -> Digest:
    uniq, bad, dup = dedupe(items)
    mine = [n for n in uniq if norm_bar(n["tradable_from_bar"]) == bar]
    inwin = [n for n in mine if n["window"] == window]
    cat = [n for n in inwin if n["category"] == category]
    hit = any(n["sentiment"] == sentiment for n in cat)
    conflict = len({n["sentiment"] for n in cat}) == 2
    # History has >=1 pre_open headline on every day, so an empty window means a missing/late batch, not 'no news'.
    return Digest(bar, len(mine), len(inwin), hit, conflict, bad, dup, complete=len(inwin) >= 1)
