# Devpost field pack: Bait (Cloud9 x JetBrains: Sky's The Limit 2026)

Draft for Suganthi's review. Nothing here is submitted. Fields marked ⚠ need a decision or a link that does not exist yet.
Deadline: 13 Jan 2027, 12:30 AM IST (12 Jan, 11:00 AM PST).

## Project name
Bait

## Elevator pitch / tagline (≤200 chars)
Bait models how fast each VALORANT defender rotates after Cloud9 shows info elsewhere, and turns it into tested fake recipes with the evidence behind every number.

## Category
Category 1 (VAL/GC): VALORANT Tactical Scouting, Utility Placement & Operator Profiler (own pro-tier scouting innovation)

## Built with (tags)
python, numpy, zstandard, pytest, uv, typescript, vite, pycharm, junie, grid, survival-analysis, elevenlabs (video narration)

## Try it out (links)
- Code repository: https://github.com/suganthikannan093-hue/bait ⚠ must be made **public** before submitting (currently private)
- Working demo: ⚠ a public build on **synthetic data only** (GRID licence §3(a) forbids putting GRID-derived data on a website; §4(b) allows showing results to judges in the video/demo). Judges run real data locally with the README steps.
- Video: ⚠ YouTube link (public), under 3:00

## Video demo link
⚠ YouTube URL after upload (public, < 3 minutes)

## About the project (story, Markdown)

### Inspiration
Every VALORANT attack plan rests on one bet: *if we show something at A, how fast does their B player leave?* Coaches answer it by scrubbing VODs and arguing from memory. Last year's gallery was full of heatmaps and replays; nobody modelled **rotation timing** or checked whether a scouting claim holds up in later matches.

### What it does
- **Scout opponent:** pick a map and an opponent. For each defending site, Bait shows how often their anchors leave within 6 seconds after 1 utility, 2+ utility, 3+ utility, 3+ players seen or a kill at another site, against what the league would expect in the same situations, with the train and held-out sample sizes in every row.
- **Fake recipe:** choose the site you really want to hit; Bait ranks every fake by expected defenders pulled per piece of utility and writes it as one line a coach can call ("Show 1 utility at A: about 0.5 of 1.4 B anchors leave within 6 s… Then hit B.").
- **Defender cards:** anchor site, survival curves after each trigger, pooled evidence. Anything that fails the evidence rule is shown as *insufficient evidence*, not as a number.
- **Self-scout Cloud9 / Cloud9 GC:** the same cards on our own rounds plus a per-player "fakeability" score.
- **Does it hold up?:** held-out C-index, Brier score and a calibration chart per map.

Example (real GRID data): on Haven, VISA KRÜ Blaze's B anchors leave within 6 s after 2+ utility at A in **53% of rounds (17/32)** against a league-expected 27%, and the later, held-out series agree (6/13). On Lotus, Cloud9's own B anchors left **0 of 23** times after 2+ utility at A (league 24%).

### How we built it
- **Pipeline (Python, numpy):** streams the GRID VALORANT feeds (818 valid series, 40,633 rounds, 12 maps) plus the ~5 Hz ability supplement; reconstructs player positions, learns sites and hold areas from plants and density, detects info triggers, and builds censored defender exposures.
- **Model:** league Kaplan-Meier baselines and a discrete-time hazard model with distance, man-advantage, trigger order and type, plus pooled team and player terms.
- **Evidence rule** fixed before looking at held-out results (≥15 train, ≥6 held-out exposures, held-out direction must agree).
- **Front end (TypeScript, Vite):** coach views with survival curves and a density-drawn map (no Riot artwork).
- **JetBrains:** PyCharm project with shared run configurations and the pytest runner; PyCharm's inspection engine runs headless on the code (`scripts/inspect.sh`). Junie (AI Ultimate, GPT-6.1 Terra Low) added the synthetic `bait demo --patch` filter, with a pytest, in 1m26s; the diff was reviewed in the IDE. See `docs/JETBRAINS.md`.
- The GRID data never enters the repo: it is read from a local clone; `scripts/check_no_data.sh` guards every push.

### Methodology (short)
Bait treats "time until a defender leaves their site after an info trigger" as a survival problem. Rounds that end, deaths and plants censor the clock; sparse sampling makes some rotations interval-censored. A hazard model estimates P(leave ≤ 6 s) per trigger and context, partially pooled across team and player. Claims are shown only when they replicate in later, held-out series. Held out and forward in time, the model ranks who rotates first better than the league baseline on all 12 maps (exposure-weighted C-index 0.607 vs 0.555); 17 of 18 team-site "differs" claims replicate. Full write-up: `docs/METHODOLOGY.md`.

### Challenges we ran into
- 160 GB of event feeds with partial states: streaming reader, rollback handling for restarted maps, and a parallel cached loader.
- Player tendencies are less stable than they look: only 26 of 43 per-player "differs" claims replicate, so the product leads with team × site cards and labels thin cells honestly.
- Interval censoring from 1 Hz regions, fixed by merging the ability-supplement frames.

### Accomplishments that we're proud of
- A model that beats the league baseline on 12 of 12 maps, held out and forward in time.
- An evidence rule written before the results, enforced in the UI.

### What we learned
Scouting claims need a held-out check. Team habits on a site survive roster changes better than individual players' habits.

### What's next for Bait
VOD round lists for each card, composition filters, a patch filter in the coach views (the demo CLI already supports `--patch` on synthetic data), and a printable pre-match sheet.

## Hackathon questions (verify against the live form; field names not yet read)
- **Which category?** Category 1 (VAL/GC)
- **Which JetBrains tools did you use and what did each do?** PyCharm: project, run configurations (including `pytest (synthetic)` and `bait demo (synthetic, patch 9.10)`), pytest runner, headless code inspections, and data-sharing off before the AI session. Junie: added `--patch` filtering to the synthetic demo CLI (`Round.patch`, fictional 9.10/9.11 labels, `test_demo_patch_filter`) in 1m26s; 12 tests passed; diff reviewed in the IDE. Air was not used. (Full table: `docs/JETBRAINS.md`)
- **Did you use GRID data?** Yes: VALORANT series feeds and the ability supplement, read locally, never redistributed.
- **Methodology write-up:** paste "Methodology (short)" above, link `docs/METHODOLOGY.md`.
- **Bonus: Best AI-Powered Workflow Story (optional):** ⚠ link to `AI_SHOWCASE.md` in the public repo (draft in `ai-showcase-outline.md`). There is now a genuine Junie story (the `--patch` filter). Publish the showcase only after the repo is public, which still needs approval.
- **New or existing project?** New (first commit 22 Nov 2026, after the 17 Nov start).
- **Team:** individual entry.

## Uploads
- Thumbnail/gallery: screenshots of Scout opponent (Haven, VISA KRÜ Blaze), Self-scout (Lotus), Does it hold up? (Haven), PyCharm project view, and Junie/data-sharing shots in `docs/screens/` (IDE only; no GRID data). Real-data app screenshots are allowed in the submission (licence §4(b)); do not post them elsewhere.
