# JetBrains tools in Bait

| Tool | What it did | Evidence in repo |
|---|---|---|
| **PyCharm 2026.3** | Project for the Python pipeline and the pytest suite: source/test roots, interpreter, shared run configurations (`bait demo (synthetic)`, `pytest (synthetic)`, `web: npm run dev`) | `.idea/` (shared settings only) |
| **PyCharm code inspections (headless)** | `scripts/inspect.sh` runs PyCharm's inspection engine from the command line with the committed project profile; findings are fixed before commits | `.idea/inspectionProfiles/Project_Default.xml`, `scripts/inspect.sh` |
| **Junie** (AI coding agent) | _To fill in after the Junie session: tasks given, what it changed, what was reviewed/rejected_ | `.junie/guidelines.md` (+ task log) |
| **JetBrains Air** | _Optional: to fill in if Air is used to run/review agent tasks_ | `.air/` |

Open the repo in PyCharm (File > Open > the repo folder), let it create the `uv` interpreter from `pyproject.toml`, then use the run configurations in the toolbar.

**Data safety with AI tools:** the GRID licence requires the "exclude my inputs from training / retention" option to be on in every AI tool used on the data. In JetBrains AI (Junie, AI Assistant) set *Settings > Tools > AI Assistant > Data Sharing* to off before opening the data folder. Junie tasks in this repo only touch code and the synthetic generator; the GRID data folder lives outside the project.
