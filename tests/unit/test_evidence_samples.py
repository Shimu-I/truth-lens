"""Image samples: encoding, storage, retention and capture by the pipeline."""
import cv2
import numpy as np
import pytest

from app.evidence import encode_jpeg
from app.monitoring.faults import FaultSpec
from app.runner import MonitoringPipeline, run_source
from app.storage import IncidentStore
from tests.helpers import FakeSource, FlatSampler


def _decode(b):
    return cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_COLOR)


def test_encode_shrinks_large_and_keeps_small_images():
    big = encode_jpeg(np.full((1080, 1920, 3), 120, np.uint8))
    assert _decode(big).shape[:2] == (360, 640)
    small = encode_jpeg(np.full((48, 64, 3), 120, np.uint8))
    assert _decode(small).shape[:2] == (48, 64)           # never enlarged
    assert len(big) < 60_000


@pytest.mark.parametrize("bad", [None, np.zeros((0, 0, 3), np.uint8)])
def test_encode_rejects_empty_images(bad):
    with pytest.raises(ValueError):
        encode_jpeg(bad)


def test_store_roundtrip_replace_and_delete():
    store = IncidentStore()
    store.save_run("r", name="c", source="s", fps=10.0, duration_s=1.0, mode="m", detector="none", simulated=False)
    store.save_samples("r", "INC-0001", [("a", 1.0, b"x1"), ("b", None, b"x2")])
    assert [(s["index"], s["label"], s["ts"]) for s in store.list_samples("r", "INC-0001")] == [(0, "a", 1.0), (1, "b", None)]
    assert store.get_sample("r", "INC-0001", 1) == b"x2" and store.get_sample("r", "INC-0001", 5) is None
    store.save_samples("r", "INC-0001", [("only", 2.0, b"y")])            # replaces, no duplicates
    assert len(store.list_samples("r", "INC-0001")) == 1
    store.delete_run("r")
    assert store.list_samples("r", "INC-0001") == []                       # retention removes images too


def _run(faults, **kw):
    store = IncidentStore()
    pipe = MonitoringPipeline(15.0, store=store, source_name="c", sampler=FlatSampler(),
                              run_meta={"source": "x", "fps": 15.0, "duration_s": 40.0, "mode": "unpaced", "detector": "none"}, **kw)
    run_source(FakeSource(), pipe, paced=False, faults=faults)
    return store, pipe


def test_pipeline_saves_reference_and_last_frame_per_incident():
    store, pipe = _run([FaultSpec("darken", 10, 15, 0.2), FaultSpec("stop", 30)])
    incs = {i.category: i for i in store.list_incidents()}
    assert set(incs) == {"IMAGE_BRIGHTNESS_DEGRADED", "STREAM_UNAVAILABLE"}
    for inc in incs.values():
        samples = store.list_samples(pipe.run_id, inc.id)
        assert [s["label"][:9] for s in samples] == ["Reference", "Last fram"]
    dark = incs["IMAGE_BRIGHTNESS_DEGRADED"]
    ref, last = (_decode(store.get_sample(pipe.run_id, dark.id, i)) for i in (0, 1))
    assert last.mean() < ref.mean() * 0.5          # the saved evidence really shows the darkening


def test_samples_can_be_turned_off_and_need_a_store():
    store, pipe = _run([FaultSpec("stop", 30)], save_samples=False)
    assert store.list_samples(pipe.run_id, "INC-0001") == []
    pipe2 = MonitoringPipeline(15.0, store=None, sampler=FlatSampler())
    assert pipe2.save_samples is False
