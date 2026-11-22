# 15. Contributors and license

## Contributors
- **Project owner:** the person who wrote the brief and runs the project (add your name here).
- **Implementation and documentation:** Claude (Anthropic), working in a cloud workspace under the owner's direction.

## License
**No license has been chosen yet.** Without one, others have no automatic right to copy, change or share the code. The owner should pick one before sharing the project. Common choices: MIT (very open), Apache-2.0 (open, with a patent clause), GPL-3.0 (changes must stay open).

Third-party tools keep their own licenses. In particular, **Ultralytics YOLO is released under AGPL-3.0** (with a paid enterprise option). If you use YOLO in a product, check that license first. It is an optional extra here, not a core dependency.

## How to contribute
1. Run `pytest -q` before and after your change. All tests must pass.
2. Add a test for anything you change or add.
3. Keep the honesty rules:
   - Label simulated faults, synthetic video and leaky data wherever results appear.
   - Do not report a result you did not run.
   - Update `PROGRESS.md`: what was run, by whom, what is pending.
4. Keep monitors producing observations only. Incident decisions belong in `app/diagnostics/incidents.py`.
5. Keep text in the dashboard at 15 px or larger, in plain language.
6. Write a protocol before running a new benchmark.
