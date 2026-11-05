# UI/UX specification

Written before the interface was built. The UI is a **read-only investigation tool** over the SQLite
database written by `python -m app.run`. It does not start or stop runs and does not edit configuration (see "Not in this version").

## Audience and job

An engineer who maintains a camera-based AI application and has just been told something looks wrong.
The interface must answer, in this order: *Is something wrong right now? Which layer? Why did the system say so? Is it fixed?*

## Information hierarchy

1. Which layers are healthy: **stream**, **image**, **inference**, **resources**. Predictions are never shown as healthy: the UI says they are *not evaluated live*.
2. Active incidents, newest first.
3. For one incident: the five-part diagnosis (facts, hypothesis, alternatives, missing evidence, next test), then recovery, then raw evidence.
4. Benchmark and evaluation results, always labelled as such and kept apart from live run data.

## Design tokens

| Token | Value | Use |
|---|---|---|
| paper | `#EEF1F3` | page background |
| surface | `#FAFBFB` | content areas (separated by rules, not shadows) |
| ink | `#16222E` | text |
| ink-muted | `#4E5C68` | secondary text (contrast about 6:1 on paper) |
| rule | `#C9D1D7` | dividers |
| stream | `#1F6F8B` | stream lane |
| image | `#9A5B00` | image lane |
| inference | `#6B4C9A` | inference lane |
| resource | `#56646C` | resource lane |
| alert | `#A3262A` | ongoing / error text and marks |
| ok | `#2F6B3B` | recovery verified |

Type: UI in the system sans stack; diagnostic prose in a serif stack (`Iowan Old Style`, `Palatino`, `Georgia`) at 1.6 line height, measure about 68 characters; log excerpts in monospace. Scale 13 / 15 / 18 / 24 / 32 px. Numbers use tabular figures. Sentence case everywhere.

Severity is never colour-only: a glyph (filled, half, outline circle) plus the word High, Medium or Low. Ongoing vs resolved is a word plus a solid vs hollow marker.
No shadows, gradients or decorative animation. The only motion is expanding a section the user clicked.

## Navigation and pages

Left rail (becomes a top bar below 820 px): Overview, Incidents, Performance, Configuration. A run selector sits at the top of the content area; the newest run is the default.

### Overview

```
Run 7e25f43b  video file demo_40s.mp4  SIMULATED faults   updated 12:53:02
-------------------------------------------------------------------------
Stream      Image       Inference    Resources     Predictions
healthy     1 ongoing   healthy      healthy       not evaluated live
-------------------------------------------------------------------------
Active incidents                       (empty state: "No active incidents.")
  [lane colour] Image brightness degraded   Medium   ongoing   since 10.0 s
Recent incidents (resolved)
```

### Incidents

Filters: run, category, severity, state, simulated/real, time range. Above the list, a **lane timeline**: one horizontal lane per layer, a bar per incident (open right edge with an arrow if ongoing), click to open. Below, the filtered list.

### Incident investigation

Header (id, category, severity, state, SIMULATED banner if applicable). Lane timeline of this incident with markers for first symptom, state transitions and recovery verification. Then, as a single reading column: **What we observed**, **Leading hypothesis**, **Other explanations**, **What we don't know yet**, **Next test**, **Recovery**. Then a measurements block (baseline versus measured, when available), the symptom table, log excerpts, and an **Export report** button (markdown). If no image samples were saved: "No image samples were saved for this incident."

### Performance

Two clearly separated sections. **Benchmark results** (simulated faults on synthetic frames, plus real overhead timing) and **Detector evaluation** (with the leakage warning always visible), both read from `evaluation/results/`. **Live runs**: a table of runs with frames, wall time, and inference latency mean/p95 when a detector ran.

### Configuration

Read-only table of the thresholds and windows currently used by default, with units, and the sentence "Change these with command-line options or in code; editing here is not available yet."

## States

| State | Behaviour |
|---|---|
| Loading | "Loading…" in place of the content, no spinner animation |
| Empty (no runs) | "No runs yet. Start one with `python -m app.run --source <video>`." |
| Empty (filter) | "No incidents match these filters." with a Clear filters action |
| Error / service unreachable | Banner: what failed ("Can't reach the API"), what to check ("Is `python -m app.web` still running?"), a Retry button. Page content is not replaced with a blank screen |
| Stale | If a run is still `running` but has not updated in 30 s: "Last update 2 min ago. The runner may have stopped." |
| Recovery | Resolved incidents show "Recovery verified at t = X s" and the criteria; unverified ones say "Not recovered" |

## Responsive behaviour

Below 820 px the rail becomes a top bar, tables turn into stacked rows, and lane timelines scale to the screen width (SVG viewBox). Minimum supported width 360 px. Keyboard: every control reachable, visible 2 px focus ring; `prefers-reduced-motion` respected.

## Honesty rules for the interface

- Simulated runs and incidents are labelled SIMULATED wherever they appear.
- Benchmark numbers are never shown next to live numbers without their label.
- Anything not measured says so ("Not evaluated live", "No image samples were saved") instead of showing a placeholder value.
- Times are on the run's own timeline in seconds (receive clock), not wall-clock dates; the run's wall-clock start is shown separately.

## Not in this version

Editing configuration, starting or stopping runs, authentication, image samples, retention controls, live push updates (the page refreshes by polling every 5 s on Overview), multi-camera views.
