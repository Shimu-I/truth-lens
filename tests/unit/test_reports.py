import pytest

from app.diagnostics.incidents import EngineConfig, IncidentEngine
from app.diagnostics.reports import RULES, generate_report
from app.monitoring.stream_health import Observation


def incident(kind, ts=10.0, clear=None, detail=None, simulated=False):
    e = IncidentEngine(EngineConfig(), simulated=simulated)
    e.ingest(Observation(kind, ts, None, detail or {}))
    if clear:
        e.advance(ts + 4)
        e.ingest(Observation(clear, ts + 4))
    e.advance(ts + 60)
    return e


BRIGHT = {"value": 22.0, "baseline": 110.0, "ratio": 0.2, "onset_ts": 9.9}


def test_report_has_all_five_sections_for_every_category():
    for kind, cat in [("STREAM_STALLED", "STREAM_UNAVAILABLE"),
                      ("FRAME_GAP", "FRAME_DELIVERY_DELAY"),
                      ("FROZEN_FRAMES", "POSSIBLE_FROZEN_STREAM"),
                      ("BRIGHTNESS_LOW", "IMAGE_BRIGHTNESS_DEGRADED"),
                      ("BLUR_SUSPECTED", "IMAGE_BLUR_SUSPECTED")]:
        e = incident(kind, detail=BRIGHT if kind in ("BRIGHTNESS_LOW", "BLUR_SUSPECTED") else None)
        r = generate_report(e.incidents[0], e.incidents)
        assert r.category == cat
        assert r.facts and r.leading_hypothesis and r.alternatives
        assert r.missing_evidence and r.next_test
        md = r.to_markdown()
        for heading in ("Observed facts", "Leading hypothesis", "Alternative explanations",
                        "Missing evidence", "Next recommended test", "Recovery"):
            assert heading in md


def test_every_engine_category_has_a_rule():
    from app.diagnostics.incidents import TRIGGERS
    assert {c for c, _, _ in TRIGGERS.values()} <= set(RULES)


def test_reports_differ_between_stream_and_image_incidents():
    a = incident("STREAM_STALLED")
    b = incident("BRIGHTNESS_LOW", detail=BRIGHT)
    ra, rb = generate_report(a.incidents[0], a.incidents), generate_report(b.incidents[0], b.incidents)
    assert ra.leading_hypothesis != rb.leading_hypothesis and ra.next_test != rb.next_test


def test_brightness_report_states_frames_kept_arriving_and_detector_unmonitored():
    e = incident("BRIGHTNESS_LOW", detail=BRIGHT)
    text = " ".join(generate_report(e.incidents[0], e.incidents).facts)
    assert "frames kept arriving" in text
    assert "NOT monitored" in text
    assert "22.0" in text and "110.0" in text


def test_overlapping_stream_incident_is_reported_for_image_incident():
    e = IncidentEngine(EngineConfig())
    e.ingest(Observation("STREAM_STALLED", 9.0))
    e.ingest(Observation("BRIGHTNESS_LOW", 10.0, None, BRIGHT))
    img = next(i for i in e.incidents if i.category == "IMAGE_BRIGHTNESS_DEGRADED")
    text = " ".join(generate_report(img, e.incidents).facts)
    assert "STREAM_UNAVAILABLE" in text and "unreliable" in text


def test_simulated_label_and_recovery_text():
    e = incident("BRIGHTNESS_LOW", clear="BRIGHTNESS_NORMAL", detail=BRIGHT, simulated=True)
    r = generate_report(e.incidents[0], e.incidents)
    assert "SIMULATED" in r.to_markdown()
    assert r.recovery.startswith("Recovery verified")


def test_unresolved_incident_is_not_claimed_recovered():
    e = incident("FROZEN_FRAMES")
    assert generate_report(e.incidents[0], e.incidents).recovery == "Not recovered."


def test_unknown_category_rejected():
    e = incident("FRAME_GAP")
    inc = e.incidents[0]
    inc.category = "MADE_UP"
    with pytest.raises(ValueError):
        generate_report(inc, e.incidents)
