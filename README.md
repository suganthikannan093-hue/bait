# Bait

**When do they rotate, and what makes them?** Bait models how long each opposing VALORANT defender takes to leave their site after Cloud9 shows *information* somewhere else (utility, a kill, a spike sighting), and turns that into fake recipes a coach can run.

> "Their B anchor leaves within 6 s after 2+ utility at A Main: 70% (n=33 rounds, 95% CI 53–83%). Fake recipe: two utility at A Main, hold B for 8 s."

Built for the Cloud9 x JetBrains *Sky's The Limit* Hackathon 2026, Category 1 (VALORANT / Game Changers).

Demo video: https://youtu.be/JK4dY-r5EE4

Public demo (synthetic data only): https://bait-demo-five.vercel.app

The live site is a static build of the Vite coach UI on freshly generated synthetic matches (fictional map Synthwave, fictional teams and players). A banner on the page states: *Demo on synthetic data — real GRID data is not published (licence).* Real GRID outputs are git-ignored, stripped from production builds, and are not deployed.

## Status

Pipeline runs end to end on the real GRID VALORANT feeds (818 valid series, 40,633 rounds) and on **synthetic** matches (so the repo works without GRID data). See [`docs/DESIGN.md`](docs/DESIGN.md) and the first real-data results in [`docs/RESULTS_REAL.md`](docs/RESULTS_REAL.md).

## Quick start (synthetic data)

```bash
uv sync                       # Python 3.12+, numpy
uv run python -m bait demo    # generate synthetic matches -> fit -> validate -> cards
uv run pytest -q
cd web && npm install && npm run dev
```

`bait demo` writes aggregate JSON to `web/public/data/synthetic/`, which the web app reads.
Use `uv run python -m bait demo --patch 9.10 --out out/synthetic-patch-910` to analyze only that synthetic patch (fictional labels `9.10` and `9.11`, assigned per series). An unknown patch produces an empty analysis. Default `--out` is the same folder as a full demo, so pass a different `--out` (or re-run without `--patch`) if you still need the unfiltered synthetic file for the web app.

## Built with JetBrains

Bait is a PyCharm project: open the repo in PyCharm and use the shared run configurations (`bait demo (synthetic)`, `pytest (synthetic)`, `web: npm run dev`). PyCharm's inspections run headless with `PYCHARM_HOME=... scripts/inspect.sh`. What each JetBrains tool did: [`docs/JETBRAINS.md`](docs/JETBRAINS.md). Approach and validation: [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md).

## Using the real GRID data (after hackathon registration)

The GRID data is licensed **for this hackathon only**. Never commit it, or anything extracted from it, to this repo.

> **AI tools and the data:** the licence requires that any AI assistant or coding agent used on the data has its *opt-out from training on / retaining your inputs* switched **on** where the tool offers it (JetBrains AI Assistant / Junie data-sharing settings, and any other assistant used on this project). Check this before pointing a tool at the data folder.

```bash
# clone the data NEXT TO this repo, never inside it
git clone --filter=blob:none --sparse https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git ../grid-data
git -C ../grid-data sparse-checkout set val val-ability-supplements meta
export STL_DATA_DIR=../grid-data
uv run python -m bait real --team "Cloud9" --out out/real/full   # out/real is git-ignored; ~3 min on 6 cores
cp out/real/full/bait.json web/public/data/real/bait.json        # also git-ignored; open the app with ?data=real
```

Before every push: `git ls-files | grep -Ei '\.(zst|jsonl|parquet|sqlite|duckdb)$|stl-hackathon-2026-grid-starter'` must print nothing (`scripts/check_no_data.sh` runs this).

![Opponent view on synthetic data](docs/img/scaffold-opponent-view.png)

## Layout

| Path | What |
|---|---|
| `bait/` | Python pipeline: GRID reader, synthetic generator, zones, interpolation, triggers, survival model, validation, coach cards |
| `tests/` | pytest suite (synthetic only) |
| `web/` | Vite + TypeScript coach front end (no Riot artwork: the map is drawn from position density) |
| `AI_SHOWCASE.md` | JetBrains AI showcase (Junie `--patch` task, PyCharm, data-sharing off) |
| `docs/DESIGN.md` | Design, modelling and judging rationale |
| `docs/METHODOLOGY.md` | Methodology write-up (submission) |
| `docs/JETBRAINS.md` | JetBrains tools and what each did |
| `.idea/`, `.junie/` | JetBrains project settings and Junie guidelines (evidence) |

## Licence

Code: MIT (see `LICENSE`). GRID data is © GRID eSports GmbH / Riot Games and is not included. Not endorsed by Riot Games.
