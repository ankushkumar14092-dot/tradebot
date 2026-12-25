from conftest import mk
from news_processor import digest, dedupe, norm_bar, valid_headline

BAR = "2026-12-17 08:00"
D = lambda items: digest(items, BAR, "pre_open", "INVENTORIES", "negative")


def test_norm_bar():
    assert norm_bar("2026-12-17 08:00") == BAR
    assert norm_bar("2026-12-17T08:00:00") == BAR
    for bad in ("", None, 5, "2026-12-17 08:30", "garbage"):
        assert norm_bar(bad) == ""


def test_hit_and_absence():
    assert D([mk(), mk("ENERGY_COSTS", "positive")]).hit
    d = D([mk("ENERGY_COSTS", "positive")])
    assert not d.hit and d.complete                    # absence is inferable only with a non-empty pre_open batch


def test_empty_or_wrong_window_is_incomplete():
    assert not D([]).complete
    assert not D([mk(window="after_close")]).complete   # only after_close news -> cannot infer absence of pre_open news
    assert not D([mk(bar="2026-12-18 08:00")]).complete  # news for another bar is ignored


def test_wrong_sentiment_is_not_hit():
    assert not D([mk(sent="positive")]).hit


def test_conflict_counts_as_hit_and_flagged():
    d = D([mk(sent="negative"), mk(sent="positive", ts="2026-12-17 06:11")])
    assert d.hit and d.conflict


def test_duplicates_and_invalid_dropped():
    u, bad, dup = dedupe([mk(), mk(), {"category": "X"}, None, mk(s=float("nan")), mk(s=1.5), mk(sent="up")])
    assert len(u) == 1 and dup == 1 and bad == 5
    assert D([mk(), mk()]).duplicates == 1


def test_valid_headline_rejects_bool_strength():
    h = mk(); h["strength"] = True
    assert not valid_headline(h)
