# Junie guidelines for Bait

- Python 3.12, `uv`. Run `uv run pytest -q` after every change; tests use synthetic data only.
- Web: `cd web && npm run build` must pass (`tsc --noEmit` + Vite).
- NEVER read, copy, print or commit GRID data. It lives outside this repo (`STL_DATA_DIR`). Do not add data files, caches or extracts; `scripts/check_no_data.sh` must print OK.
- The evidence rule (docs/METHODOLOGY.md §4) is fixed. Do not loosen thresholds to make more cells show.
- No Riot artwork, logos or map images. Maps are drawn from position density.
- Keep UI copy plain-language for coaches: sentence first, numbers second, sample sizes always visible.
