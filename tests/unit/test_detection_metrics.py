import pytest

from evaluation.detection_metrics import (bootstrap_f1_ci, iou, match_image, micro_f1,
                                          parse_yolo_label, prf, split_name)

NAMES = {0: "person", 1: "bus"}


def test_iou_basic():
    assert iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert iou((0, 0, 10, 10), (20, 20, 30, 30)) == 0.0
    assert iou((0, 0, 10, 10), (5, 0, 15, 10)) == pytest.approx(50 / 150)
    assert iou((0, 0, 0, 0), (0, 0, 0, 0)) == 0.0


def test_perfect_match():
    r = match_image([("person", (0, 0, 10, 10))], [("person", 0.9, (0, 0, 10, 10))])
    assert (r.tp, r.fp, r.fn) == (1, 0, 0)


def test_missed_object_is_fn_and_spurious_detection_is_fp():
    r = match_image([("person", (0, 0, 10, 10))], [("bus", 0.8, (50, 50, 60, 60))])
    assert (r.tp, r.fp, r.fn) == (0, 1, 1)
    assert r.fp_examples == [("bus", 0.8)] and r.fn_examples == [("person",)]


def test_wrong_class_does_not_match_even_with_perfect_overlap():
    r = match_image([("person", (0, 0, 10, 10))], [("bus", 0.9, (0, 0, 10, 10))])
    assert (r.tp, r.fp, r.fn) == (0, 1, 1)


def test_duplicate_detection_of_one_object_counts_as_fp():
    r = match_image([("person", (0, 0, 10, 10))],
                    [("person", 0.9, (0, 0, 10, 10)), ("person", 0.6, (0, 0, 10, 10))])
    assert (r.tp, r.fp, r.fn) == (1, 1, 0)


def test_higher_confidence_detection_gets_the_match():
    r = match_image([("person", (0, 0, 10, 10))],
                    [("person", 0.3, (0, 0, 10, 10)), ("person", 0.9, (1, 1, 10, 10))])
    assert r.tp == 1 and r.fp_examples == [("person", 0.3)]


def test_iou_below_threshold_is_not_a_match():
    r = match_image([("person", (0, 0, 10, 10))], [("person", 0.9, (6, 0, 16, 10))])
    assert (r.tp, r.fp, r.fn) == (0, 1, 1)


def test_empty_cases():
    assert match_image([], []).tp == 0
    assert match_image([("person", (0, 0, 1, 1))], []).fn == 1
    assert match_image([], [("person", 0.9, (0, 0, 1, 1))]).fp == 1


def test_prf_and_zero_division():
    s = prf(8, 2, 4)
    assert s["precision"] == 0.8 and s["recall"] == pytest.approx(8 / 12)
    assert s["f1"] == pytest.approx(2 * 0.8 * (8 / 12) / (0.8 + 8 / 12))
    assert prf(0, 0, 0)["f1"] is None and prf(0, 3, 0)["precision"] == 0.0
    assert prf(0, 3, 2)["f1"] == 0.0


def test_micro_f1_pools_counts():
    assert micro_f1([(1, 0, 0), (0, 0, 1)]) == pytest.approx(prf(1, 0, 1)["f1"])


def test_bootstrap_is_deterministic_and_brackets_estimate():
    counts = [(3, 1, 1)] * 10 + [(2, 0, 2)] * 10
    a, b = bootstrap_f1_ci(counts, n=300), bootstrap_f1_ci(counts, n=300)
    assert a == b and a[0] <= micro_f1(counts) <= a[1]
    assert bootstrap_f1_ci([]) is None


def test_bootstrap_degenerate_data_has_zero_width():
    lo, hi = bootstrap_f1_ci([(1, 0, 0)] * 5, n=50)
    assert lo == hi == 1.0


def test_split_is_deterministic_disjoint_and_roughly_25_percent():
    names = [f"{i:012d}.jpg" for i in range(400)]
    assert [split_name(n) for n in names] == [split_name(n) for n in names]
    dev = sum(split_name(n) == "dev" for n in names)
    assert 60 < dev < 140


def test_parse_yolo_label_converts_and_skips_bad_lines():
    txt = "0 0.5 0.5 0.2 0.4\nbad line\n1 0.1 0.1 0.2 0.2\n9 0.5 0.5 0.1 0.1\n0 x 0.5 0.1 0.1\n"
    out = parse_yolo_label(txt, 200, 100, NAMES)
    assert [c for c, _ in out] == ["person", "bus"]
    assert out[0][1] == pytest.approx((80.0, 30.0, 120.0, 70.0))
