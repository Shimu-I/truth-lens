# 12. Future improvements

## Next steps (highest value first)
1. **Run on real cameras.** Test the live source on a real RTSP camera. Record day, night, rain and a dirty lens.
2. **Tune thresholds** on that footage and measure a real false-alarm rate per hour.
3. **Held-out detector evaluation** on unseen images (COCO val2017 or your own labelled frames), with a paired bootstrap for comparing conditions.
4. **Run the Docker files** and fix what breaks.
5. **Longer overhead tests** (hours, with the detector on) to look for memory leaks.

## Planned features
- Per-incident sample count and size settings; automatic age-based deletion (today: delete or prune whole runs).
- Integration with Frigate, go2rtc and MQTT (read their pinned documentation first).
- Alerts (email, chat or MQTT) when an incident opens.
- Edit thresholds in the dashboard, with a clear record of changes.
- A "monitor is down" alert and automatic restart.
- More fault types: duplicate or delayed events, real inference-process restarts, real CPU pressure.
- Per-process CPU and memory.
- Many cameras in one run.
- Login for the dashboard so it can leave localhost.
- Zone-entry and tracking checks for the detector evaluation.
- A short demo video.

## Ideas, not promises
- Learn thresholds from a camera's own history instead of fixed values.
- Compare incidents across runs to find repeating causes.
