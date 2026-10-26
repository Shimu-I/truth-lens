"""Rule-based diagnostic reports.

Every report separates: observed facts, leading hypothesis, alternatives,
missing evidence, next recommended test. Hypotheses are explicit rules over
structured evidence, never free-form claims. The report states what is NOT yet
monitored (e.g. the detector) rather than implying it was checked.
"""
from dataclasses import dataclass

from app.diagnostics.incidents import Incident, State

STREAM_CATEGORIES = {"STREAM_UNAVAILABLE", "FRAME_DELIVERY_DELAY", "POSSIBLE_FROZEN_STREAM"}
IMAGE_CATEGORIES = {"IMAGE_BRIGHTNESS_DEGRADED", "IMAGE_BLUR_SUSPECTED"}

# category -> (leading hypothesis, alternatives, missing evidence, next test)
RULES: dict[str, tuple[str, list[str], list[str], str]] = {
    "STREAM_UNAVAILABLE": (
        "The source stopped delivering frames (camera, network or capture process).",
        ["Capture process hung while the camera is fine.",
         "Network congestion or a dropped RTSP session.",
         "Source file or device ended or was disconnected on purpose."],
        ["Camera or network logs.", "Whether the capture process itself was alive."],
        "Check the capture process is running, then ping/probe the camera and "
        "re-open the stream manually."),
    "FRAME_DELIVERY_DELAY": (
        "Frames are arriving late or irregularly (transport or processing backlog).",
        ["Network jitter or congestion.", "Processing too slow, so frames queue up.",
         "Clock offset between camera and monitor inflating measured latency."],
        ["Whether source and monitor clocks are synchronised.",
         "CPU load at the time (resource monitoring not built yet)."],
        "Compare receive timestamps against processing time, and check CPU load."),
    "POSSIBLE_FROZEN_STREAM": (
        "The stream is repeating the same frame (stuck capture or encoder).",
        ["A static scene with a denoising encoder that produces identical frames.",
         "Decoder returning a cached frame after an error."],
        ["Whether the camera's own timestamp or overlay clock kept advancing.",
         "Whether the scene was legitimately static."],
        "Compare the camera's on-screen clock across frames, or move something in front of it."),
    "IMAGE_BRIGHTNESS_DEGRADED": (
        "Image brightness fell well below this camera's warm-up baseline "
        "(lighting loss, exposure change or lens covered).",
        ["A legitimate change such as night, lights switched off, or a closed shutter.",
         "Camera auto-exposure or IR-cut change.",
         "Baseline captured under unusual lighting."],
        ["Whether the detector's output actually changed (inference not monitored yet).",
         "Independent labels showing objects were present during the incident."],
        "Replay this period through the detector with ground-truth labels, and "
        "view saved frames from before and during."),
    "IMAGE_BLUR_SUSPECTED": (
        "Image sharpness dropped well below the warm-up baseline "
        "(defocus, lens contamination or motion blur).",
        ["A less-textured scene; Laplacian variance depends on scene content.",
         "Heavy compression or lower stream bitrate.",
         "Baseline captured on an unusually sharp or noisy scene."],
        ["Whether the detector's output actually changed (inference not monitored yet).",
         "A human check of saved frames."],
        "Compare saved frames before and during the incident, and check lens and focus."),
}


@dataclass(frozen=True)
class DiagnosticReport:
    incident_id: str
    category: str
    simulated: bool
    facts: list[str]
    leading_hypothesis: str
    alternatives: list[str]
    missing_evidence: list[str]
    next_test: str
    recovery: str

    def to_markdown(self) -> str:
        bullets = lambda xs: "\n".join(f"- {x}" for x in xs)  # noqa: E731
        label = "  *(SIMULATED fault, not a real incident)*" if self.simulated else ""
        return (f"# {self.incident_id}: {self.category}{label}\n\n"
                f"## Observed facts\n{bullets(self.facts)}\n\n"
                f"## Leading hypothesis\n{self.leading_hypothesis}\n\n"
                f"## Alternative explanations\n{bullets(self.alternatives)}\n\n"
                f"## Missing evidence\n{bullets(self.missing_evidence)}\n\n"
                f"## Next recommended test\n{self.next_test}\n\n"
                f"## Recovery\n{self.recovery}\n")


def _overlaps(a: Incident, b: Incident) -> bool:
    a_end = a.end_ts if a.end_ts is not None else float("inf")
    b_end = b.end_ts if b.end_ts is not None else float("inf")
    return a.start_ts <= b_end and b.start_ts <= a_end


def generate_report(incident: Incident, all_incidents: list[Incident]) -> DiagnosticReport:
    if incident.category not in RULES:
        raise ValueError(f"no diagnostic rule for category {incident.category}")
    hyp, alts, missing, nxt = RULES[incident.category]

    facts = [f"Incident started at t={incident.start_ts:.2f}s on {incident.source} "
             f"(severity {incident.severity})."]
    if incident.end_ts is not None:
        facts.append(f"Condition ended at t={incident.end_ts:.2f}s "
                     f"(duration {incident.end_ts - incident.start_ts:.2f}s).")
    else:
        facts.append("Condition has not ended yet.")
    facts.append(f"{len(incident.symptoms)} supporting observation(s): "
                 f"{', '.join(sorted({s.kind for s in incident.symptoms}))}.")

    first = incident.symptoms[0] if incident.symptoms else None
    if first is not None and "baseline" in first.detail:
        facts.append(f"Measured {first.detail['value']} against a warm-up baseline of "
                     f"{first.detail['baseline']} (ratio {first.detail['ratio']}); "
                     f"change began near t={first.detail['onset_ts']}s.")
    if first is not None and "interval_s" in first.detail:
        facts.append(f"Largest recorded frame interval: "
                     f"{max(s.detail.get('interval_s', 0) for s in incident.symptoms)}s.")

    others = [o for o in all_incidents if o is not incident and _overlaps(incident, o)]
    stream_others = [o for o in others if o.category in STREAM_CATEGORIES]
    image_others = [o for o in others if o.category in IMAGE_CATEGORIES]
    if incident.category in IMAGE_CATEGORIES:
        if stream_others:
            facts.append("Stream-delivery problems overlapped this incident "
                         f"({', '.join(o.category for o in stream_others)}); "
                         "quality values may be unreliable.")
        else:
            facts.append("No stream-delivery incident overlapped: frames kept arriving, "
                         "so this is an input-quality issue, not a connectivity issue.")
    else:
        facts.append("Overlapping image-quality incidents: "
                     + (", ".join(o.category for o in image_others) if image_others else "none")
                     + ".")

    facts.append("Inference health and detections were NOT monitored; nothing here "
                 "shows whether detection accuracy changed.")

    if incident.state is State.RESOLVED:
        recovery = (f"Recovery verified at t={incident.resolved_ts:.2f}s: no outstanding "
                    f"condition and no new trigger for the verification window.")
    elif incident.state is State.RECOVERING:
        recovery = "Condition cleared; verification window still running."
    else:
        recovery = "Not recovered."
    if incident.simulated:
        facts.insert(0, "This incident comes from an injected (simulated) fault.")
    return DiagnosticReport(incident.id, incident.category, incident.simulated, facts,
                            hyp, list(alts), list(missing), nxt, recovery)
