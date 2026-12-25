import sys
from pathlib import Path
import pytest

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[1]                       # folder holding the original CSVs
sys.path.insert(0, str(BASE / "bot"))
sys.path.insert(0, str(BASE / "research"))


@pytest.fixture(scope="session")
def hist():
    from replay import load_history
    return load_history(ROOT)


def mk(cat="INVENTORIES", sent="negative", window="pre_open", bar="2026-12-17 08:00", ts="2026-12-17 06:10", s=0.5):
    return {"category": cat, "sentiment": sent, "strength": s, "window": window, "weekday": "Thu", "timestamp": ts,
            "tradable_from_bar": bar, "headline": f"{cat}: {sent} development"}
