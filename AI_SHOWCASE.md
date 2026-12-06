# AI showcase: Junie and PyCharm in Bait

This write-up is for the Cloud9 x JetBrains *Sky's The Limit* Hackathon 2026 bonus prize, Best AI-Powered Workflow Story. Eligible tools used: PyCharm 2026.3 and Junie. JetBrains Air was not used.

Demo video: https://youtu.be/JK4dY-r5EE4 (ElevenLabs narration).

## Setup

Bait is a PyCharm 2026.3 project in a JetBrains AI Ultimate workspace. The Junie session used the model shown as GPT-6.1 Terra Low.

Before the session, *Settings > Appearance & Behavior > System Settings > Data Sharing* had all three boxes off: *Send error reports to JetBrains automatically*, *Send anonymous usage statistics*, and *Send detailed code-related data*. That matches the GRID licence requirement that AI tools opt out of training on or retaining inputs. Evidence: [`docs/screens/ai-data-sharing-off.png`](docs/screens/ai-data-sharing-off.png).

The GRID data folder stayed outside the project. The Junie prompt said not to read or use it, and the task used only the synthetic demo dataset.

## Task: `--patch` filter for the synthetic demo CLI

On 6 Dec 2026, about 2:51 AM IST, Junie was given this prompt:

> Add a `--patch` filter to the bait demo CLI that limits analysis to matches on a given game patch (e.g. 9.10), using the synthetic dataset, with a pytest test covering it. Do not read or use files under `/workspace/grid-data`.

Screenshot of the prompt: [`docs/screens/junie-task.png`](docs/screens/junie-task.png).

Junie ran for 1m26s and reported a five-file change ([`docs/screens/junie-result.png`](docs/screens/junie-result.png)):

- `bait/model.py` — added `Round.patch`
- `bait/synthetic.py` — assigned deterministic fictional patches `9.10` and `9.11` per synthetic series
- `bait/cli.py` — filtered `bait demo` with `--patch` before `build()`
- `tests/test_pipeline.py` — added `test_demo_patch_filter`
- `README.md` — documented usage

The diff was reviewed in PyCharm and kept as written. No GRID files were read.

One usage note was added afterwards: a `--patch` run must use a separate `--out` (the shared run configuration writes to `out/synthetic-patch-910`) so it does not replace the unfiltered `web/public/data/synthetic/bait.json`. That is a usage issue, not a logic bug.

## What Junie got right, and what was checked

Junie scoped the change to the synthetic demo CLI, kept patches fictional and deterministic, and attached a test that covers a known patch, an unknown patch (empty result, no crash), and the unfiltered path.

Verification after review:

- `uv run pytest -q` — 12 passed
- PyCharm run configuration `pytest (synthetic)` — 12 passed in 13.78 s ([`docs/screens/junie-tests.png`](docs/screens/junie-tests.png))
- `scripts/check_no_data.sh` — OK
- Independent re-run: `uv run pytest -q` — 12 passed in 12.24 s; `uv run python -m bait demo --patch 9.10` finished with 2,640 rounds; an unknown patch (`99.99`) produced an empty analysis and did not crash

A second Junie task (for example a composition filter, or the same patch filter in the coach views) was not run.

## Evidence

| Shot | File |
|---|---|
| Data sharing off | [`docs/screens/ai-data-sharing-off.png`](docs/screens/ai-data-sharing-off.png) |
| Junie prompt | [`docs/screens/junie-task.png`](docs/screens/junie-task.png) |
| 1m26s result and five-file diff | [`docs/screens/junie-result.png`](docs/screens/junie-result.png) |
| PyCharm test run, 12 passed | [`docs/screens/junie-tests.png`](docs/screens/junie-tests.png) |

Shared run configurations and a fuller tool table are in [`docs/JETBRAINS.md`](docs/JETBRAINS.md). The demo video walks through the coach views on synthetic data and this Junie task: https://youtu.be/JK4dY-r5EE4. Narration is ElevenLabs (Katie), not a system voice.
