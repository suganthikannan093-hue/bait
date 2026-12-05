# AI_SHOWCASE.md outline (bonus prize, optional) — DRAFT, do not publish

Only publish if it is true. Eligible tools: JetBrains IDEs, Junie, JetBrains Air.
There is now one genuine Junie task to describe. Air was not used. Write `AI_SHOWCASE.md` from this outline only after the repo is approved to go public.

1. Setup: PyCharm 2026.3 + Junie in a JetBrains AI Ultimate workspace (model shown as GPT-6.1 Terra Low). Before the session, *Settings > Appearance & Behavior > System Settings > Data Sharing* had error reports, usage statistics, and detailed code-related data all off (GRID licence §4(c)). Evidence: `docs/screens/ai-data-sharing-off.png`. The GRID data folder stayed outside the project; the prompt told Junie not to read it.

2. Task 1 for Junie (6 Dec 2026, about 2:51 AM IST): "Add a `--patch` filter to the bait demo CLI that limits analysis to matches on a given game patch (e.g. 9.10), using the synthetic dataset, with a pytest test covering it. Do not read or use files under `/workspace/grid-data`." Screenshot of the prompt: `docs/screens/junie-task.png`.

   - Plan / result (1m26s): added `Round.patch`; assigned deterministic fictional patches `9.10` / `9.11` per synthetic series; filtered `bait demo` with `--patch` before `build()`; added `test_demo_patch_filter`; documented usage in the README.
   - Files: `bait/cli.py`, `bait/model.py`, `bait/synthetic.py`, `tests/test_pipeline.py`, `README.md`.
   - What was kept or rejected: the diff was reviewed and kept as written. No GRID files were read. One usage note was added afterwards: a `--patch` run must use a separate `--out` (the new run configuration writes to `out/synthetic-patch-910`) so it does not replace the unfiltered `web/public/data/synthetic/bait.json`.
   - Time taken: 1m26s.

3. Task 2: not run. A second Junie task is optional later (for example a composition filter, or the same patch filter in the coach views).

4. Where Junie helped / where it was wrong (be specific).
   - Helped: scoped the change to the synthetic demo CLI, kept patches fictional and deterministic, and attached a test that covers a known patch, an unknown patch (empty result), and the unfiltered path.
   - Review notes: the feature is correct; `uv run pytest -q` scored 12 passed, as did the PyCharm `pytest (synthetic)` run (12 passed in 13.78 s). `scripts/check_no_data.sh` was OK. An unknown patch does not crash. The default `--out` path is a footgun if you still need the full synthetic web file — that is a usage issue, not a logic bug.

5. Screenshots: Junie panel with the task (`docs/screens/junie-task.png`), the 1m26s result and five-file diff (`junie-result.png`), the green PyCharm test run (`junie-tests.png`), and data-sharing off (`ai-data-sharing-off.png`).
