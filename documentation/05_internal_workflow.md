# 05. Internal workflow

What happens when you run `python -m app.run --source video.mp4`:

1. **Read arguments.** Check fault specs (a fault without its value is rejected). Open the video and read its frame rate and length.
2. **Prepare.** If a detector is used, warm it up first (its slow first call is not counted). Open the SQLite database and write a `runs` row with status `running`.
3. **Read frames.** Each frame carries an index, the source time and the arrival time.
4. **Inject faults (optional).** Frames are dropped, frozen, delayed, darkened or blurred on purpose.
5. **Run monitors on every frame.**
   - Stream monitor: checks the gap since the last frame, delay, identical frames, resolution.
   - Image monitor: measures brightness and sharpness, compares with the baseline from the first 30 frames.
   - Detector (every Nth frame): times the call; counts failures.
   - Resource sampler: CPU and memory about once per second.
6. **Watchdog.** A frame can never arrive during an outage, so a separate timer (a thread in real-time runs, virtual ticks in fast replay) asks the stream monitor "has it been silent too long?"
7. **Observations go to the incident engine.** Each is a fact such as `FROZEN_FRAMES at 22.1 s`.
8. **Engine decides.**
   - A problem must last long enough to be confirmed.
   - It opens one incident per (source, problem type) and walks it through Detected, Investigating, Recovering, Resolved.
   - A "cleared" observation starts recovery; the problem must stay away for `quiet_s + recovery_s` (6 s by default) before Resolved.
9. **Report.** When an incident opens or changes, a rule-based report is created from its facts and the measured baseline comparison.
10. **Save.** Every 5 seconds (and at the end) incidents, reports and recent log lines are written to SQLite. A storage error is counted but never stops monitoring.
11. **Finish.** Open incidents stay open if the run ends (for example "Recovering"); the run is marked `finished`.
12. **Show.** `python -m app.web` reads the database and serves the API and dashboard. The Overview refreshes every 5 seconds.

## Incident lifecycle
```
symptom seen -> DETECTED -> INVESTIGATING -> (symptom clears) -> RECOVERING -> RESOLVED
                                  ^                                  |
                                  +------ symptom returns -----------+
```

## Fast replay vs real time
- Fast replay (default): virtual time, finishes in seconds, fully repeatable.
- `--paced` or `--live`: real time, real watchdog thread, ends when the video or time limit ends.
