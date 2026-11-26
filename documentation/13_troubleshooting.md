# 13. Troubleshooting

| Problem | Likely cause | Fix |
|---|---|---|
| `No module named scripts.x` | Run from the wrong folder or without `-m` | Run from the project root: `python -m scripts.x` |
| `pip install -e .` fails | Old packaging file | Use the current `pyproject.toml` (it lists the packages) |
| `No module named psutil` or `fastapi` | Missing extras | `pip install -e ".[web,test]"` |
| Dashboard says it cannot find the database | No run has been saved yet | Run `python -m app.run ...` first, then start the dashboard |
| "Can't reach the data" in the dashboard | Dashboard process stopped or the database was removed | Restart `python -m app.web --db FILE` |
| Yellow bar "No update for over 30 seconds" | The monitor stopped or crashed | Look at the terminal where it ran; start a new run |
| `--inject` rejected | Blur, darken or delay without a value | Add one, e.g. `blur:18:23:9`, `darken:10:15:0.2` |
| `--inject` with `--live` rejected | Faults are for recorded files only | Remove `--inject` |
| `cannot open stream` | Wrong URL, network, or login | Test the URL in VLC; check the password; try `--fps` |
| `stream does not report a usable fps` | The camera does not report its frame rate | Add `--fps 15` (your real value) |
| YOLO tests are skipped | No model or sample image | Download `models/yolo11n.pt` and `data/bus.jpg` |
| First detector call is slow | Model loading | Normal; the monitor warms up first and ignores it |
| A real-time test fails on timing | Computer is very busy | Close other programs and rerun |
| Incident times differ from the video's time | Processing fell behind real time | Use `--detect-every` with a bigger number, or a lighter model |
| Incident stays "Recovering" | The run ended before the recovery time (6 s) passed | Normal; run longer |
| A layer says "Not monitored in this run" | No detector or sampler ran | Add `--detector yolo` if you want that layer |
| Blur or brightness is never reported | Camera looked bad from the start (bad baseline) or the change is small | Start from a healthy view; see thresholds on the Configuration page |
| Page looks unstyled | Static files not served | Start the dashboard with `python -m app.web`, not by opening the HTML file |
| Docker dashboard exits at start | Database not created yet | Compose retries; check that `./data/video.mp4` exists |
| Port already in use | Another dashboard running | `--port 8001` |

## Still stuck?
Check `PROGRESS.md` for known problems and run `pytest -q` to see whether the install is healthy.
