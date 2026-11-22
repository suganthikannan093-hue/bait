# Bait

**When do they rotate, and what makes them?** Bait models how long each opposing VALORANT defender takes to leave their site after Cloud9 shows *information* somewhere else (utility, a kill, a spike sighting), and turns that into fake recipes a coach can run.

> "Their B anchor leaves within 6 s after 2+ utility at A Main: 70% (n=33 rounds, 95% CI 53–83%). Fake recipe: two utility at A Main, hold B for 8 s."

Built for the Cloud9 x JetBrains *Sky's The Limit* Hackathon 2026, Category 1 (VALORANT / Game Changers).

## Status

Scaffold. Everything runs end to end on **synthetic** matches, so the repo works without GRID data. See [`docs/DESIGN.md`](docs/DESIGN.md).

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

```bash
# clone the data NEXT TO this repo, never inside it
git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git ../stl-hackathon-2026-grid-starter
export STL_DATA_DIR=../stl-hackathon-2026-grid-starter
uv run python -m bait real --team "Cloud9" --out out/real   # out/real is git-ignored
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
