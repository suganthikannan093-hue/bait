# computerUse brief: record the Bait demo (1080p)

Record real screen footage on the **box desktop**, then mux it with the ElevenLabs narration that is already on disk. Never use a system voice. Do **not** upload to YouTube, make the repo public, sign in to anything, start a trial or submit on Devpost.

## Output
- Silent screen capture: `/workspace/bait-demo/bait-screen-1080p.mp4`
- Review cut: `/workspace/bait-demo/bait-demo-review-1080p.mp4` (target 2:46 with Junie, hard limit < 3:00)
- Do not commit any video or real-data screenshot to the repo.

## Assets already on disk
- Narration (Katie, ElevenLabs): `/workspace/bait-demo/bait-narration-katie-with-junie.mp3` (165.7 s). This is the preferred track; shot 7b is the real Junie `--patch` session. The shorter `/workspace/bait-demo/bait-narration-katie.mp3` (155.4 s) omits 7b.
- Per-shot clips + timings: `/workspace/bait-demo/narration/`, `/workspace/bait-demo/timeline.json`
- Title / end cards: `/workspace/bait-demo/title-card.png`, `/workspace/bait-demo/end-card.png`
- Script and shot table: `/workspace/bait/docs/submission/video-script.md`
- Junie stills (reference, not a substitute for live screen): `/workspace/bait/docs/screens/junie-task.png`, `junie-result.png`, `junie-tests.png`, `ai-data-sharing-off.png`

## Start the app (real data, local only)
```bash
cd /workspace/bait/web && npm ci && npx vite --port 5173 --strictPort
```
Real aggregates are already at `web/public/data/real/bait.json` (git-ignored). Open these URLs in Chrome at 1920×1080, zoom 110–125% so table text is readable, bookmarks bar and other tabs hidden:

| Shot | URL | Actions (slow, ~1 s padding at start and end of each beat) |
|---|---|---|
| 1 (0:04–0:21) | `http://localhost:5173/?data=real&view=opponent&map=haven` | Hold on the page; slow scroll over the map. |
| 2 (0:21–0:44) | same page; choose **VISA KRÜ Blaze** in the team dropdown (or open `?data=real&view=opponent&map=haven&team=VISA%20KR%C3%9C%20Blaze`) | Scroll to "Team-level cards" → "B anchors" table; hover the **2+ utility** row (53% ▲ / 27% / 6/13 / 17/32). Hold 6 s. |
| 3 (0:44–1:01) | same | Scroll up to "Fake recipe". Click **Real hit: B** (hold 5 s), then **Real hit: A** (hold 5 s, "league pattern" badge visible). |
| 4 (1:01–1:21) | same | Hold on the map 4 s, then scroll down to the player cards; hover a greyed "insufficient evidence" badge for its tooltip. |
| 5 (1:21–1:43) | `http://localhost:5173/?data=real&view=self&map=lotus` | Show the fakeability table (4 s), scroll to "Team-level cards on lotus" → **Cloud9: B anchors**, row **2+ utility** (0% … 0/23). Hold 6 s. |
| 6 (1:43–2:06) | `http://localhost:5173/?data=real&view=proof&map=haven` | Hold on the C-index row (0.624 vs 0.548) 6 s, then scroll to the calibration chart, hold 8 s. |
| 7 (2:06–2:25) | PyCharm: `/workspace/jetbrains-tools/pycharm-2026.3.0.2/bin/pycharm.sh /workspace/bait` | Project tree expanded (`.idea`, `bait/`, `tests/`, `docs/JETBRAINS.md`); open the run-config dropdown; run **pytest (synthetic)** → green runner "12 passed"; then open the Terminal tab and run `PYCHARM_HOME=/workspace/jetbrains-tools/pycharm-2026.3.0.2 scripts/inspect.sh /tmp/insp` for a few seconds (cut before it ends if slow). Data sharing is already off; do not turn it on. If PyCharm asks to log in, start a trial or accept data sharing: **stop and report**, do not click through. If it asks to configure the interpreter, choose the `uv` environment at `/workspace/bait/.venv`. Close an unused Trial tab if it is visible. |
| 7b (2:26–2:35) | same PyCharm window, Junie / New Session | Show the completed Junie task that added `--patch` filtering: the prompt (limit the synthetic demo CLI to a patch such as 9.10, with a pytest; do not read GRID data), the 1m26s result and five-file diff, then either the green **pytest (synthetic)** runner (12 passed) or run **bait demo (synthetic, patch 9.10)**. That run configuration writes to git-ignored `out/synthetic-patch-910`. Do **not** run `bait demo --patch 9.10` with the default `--out`, or it will replace `web/public/data/synthetic/bait.json`. |
| 8 (2:36–2:46) | end card | — |

Never show the GRID data folder (`/workspace/grid-data`), terminal tokens, Gmail, the JetBrains codes email, or any credentials. Close notifications. The Junie prompt text may mention that folder as something not to read; that is fine on screen, but do not open the folder.

## Mux
Cut the capture so each shot starts at the times in `timeline.json` under `../bait-narration-katie-with-junie.mp3` (title card covers 0:00–0:04; shot 8 / end card starts at 2:36.12). Then:
```bash
cd /workspace/bait-demo
ffmpeg -y -loop 1 -t 4 -i title-card.png -i bait-screen-1080p.mp4 -loop 1 -t 10 -i end-card.png -i bait-narration-katie-with-junie.mp3 \
  -filter_complex "[0:v]scale=1920:1080,fps=30,format=yuv420p[t];[1:v]scale=1920:1080,fps=30,format=yuv420p[s];[2:v]scale=1920:1080,fps=30,format=yuv420p[e];[t][s][e]concat=n=3:v=1:a=0[v]" \
  -map "[v]" -map 3:a -c:v libx264 -crf 18 -c:a aac -b:a 192k -shortest -movflags +faststart bait-demo-review-1080p.mp4
```
(The screen segment must be 152.12 s long so the end card lines up with narration shot 8 at 2:36.12.) Check: duration < 3:00, no black frames (`ffmpeg -i … -vf blackdetect -f null -`), the numbers on screen match the narration.
