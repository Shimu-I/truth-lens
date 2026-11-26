import pytest

from evaluation.benchmark import summarize_trials
from evaluation.stats import percentile, rate, summarize


def test_percentile_nearest_rank():
    v = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert percentile(v, 50) == 5 and percentile(v, 95) == 10 and percentile(v, 100) == 10
    assert percentile(v, 0) == 1 and percentile([7], 95) == 7


def test_percentile_empty_and_invalid():
    assert percentile([], 50) is None
    with pytest.raises(ValueError):
        percentile([1], 101)


def test_summarize_and_rate():
    s = summarize([1.0, 2.0, 3.0])
    assert s["n"] == 3 and s["median"] == 2.0 and s["mean"] == 2.0 and s["max"] == 3.0
    assert summarize([])["n"] == 0
    assert rate(1, 4) == 0.25 and rate(1, 0) is None


def row(detected=True, delay=1.0, correct=True, resolved=True, rec=5.0, fa=0):
    return {"detected": detected, "delay_s": delay, "false_alarms": fa,
            "correct_incident": correct, "resolved": resolved, "recovery_s": rec}


def test_summarize_trials_counts_misses_and_ignores_their_delay():
    rows = [row(), row(delay=3.0), row(detected=False, delay=None, correct=False,
                                       resolved=False, rec=None)]
    s = summarize_trials(rows, has_end=True)
    assert s["detected"] == 2 and s["recall"] == pytest.approx(2 / 3)
    assert s["correct_single_incident"] == 2 and s["resolved"] == 2
    assert s["detection_delay_s"]["n"] == 2 and s["detection_delay_s"]["max"] == 3.0
    assert s["recovery_latency_s"]["n"] == 2


def test_summarize_trials_for_faults_that_never_end():
    s = summarize_trials([row(rec=None, resolved=False)], has_end=False)
    assert s["resolved"] is None and s["recovery_latency_s"] is None
