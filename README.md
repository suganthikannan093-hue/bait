# Bait

**When do they rotate, and what makes them?** Bait models how long each opposing VALORANT defender takes to leave their site after Cloud9 shows *information* somewhere else (utility, a kill, a spike sighting), and turns that into fake recipes a coach can run.

> "Their B anchor leaves within 6 s after 2+ utility at A Main: 70% (n=33 rounds, 95% CI 53–83%). Fake recipe: two utility at A Main, hold B for 8 s."

Built for the Cloud9 x JetBrains *Sky's The Limit* Hackathon 2026, Category 1 (VALORANT / Game Changers).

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
| `docs/DESIGN.md` | Design, modelling and judging rationale |

## Licence

Code: MIT (see `LICENSE`). GRID data is © GRID eSports GmbH / Riot Games and is not included. Not endorsed by Riot Games.
