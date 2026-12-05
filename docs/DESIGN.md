# Bait — design

*Cloud9 x JetBrains: Sky's The Limit 2026 · Category 1 (VALORANT / Game Changers) · deadline 13 Jan 2027, 12:30 AM IST*

## 1. The coaching question

Every VALORANT attack plan rests on one bet: **if we show something at A, how fast does their B player leave?** Coaches answer it today by scrubbing VODs and arguing from memory. Bait answers it with a model of *rotation timing*. For each opposing defender it estimates how long they take to leave their post after Cloud9 gives off **information** (an info trigger), and which kinds of trigger move them fastest. It then turns that into **fake recipes**: the cheapest trigger that pulls a given defender off the real target, together with how long to wait before hitting it.

What Bait is not: a heatmap, a round replay, or a pick/ban table. All of those were built last year. It also isn't either of the organisers' blueprints (utility placement or the Operator profiler). The output is a *timing model with evidence*, which nobody in the 2025 gallery attempted.

## 2. Data (GRID, hackathon licence)

* 857 VALORANT series / 2,081 maps (2025–26: VCT Americas, Masters, Game Changers regions).
* Each feed event carries a (partial) `seriesState`; most combat and utility events carry **all ten players' `{x, y}` positions**. Full states arrive at round start/end, freeze time and plants.
* The ability supplement adds caster position, aim and velocity at each cast (about 5 Hz movement frames; about 1 Hz in VCT Americas 2025).
* There is **no map geometry and no ability landing point**, so Bait uses only positions, timing and event types.
* Licence: hackathon use only; raw or extracted data is never committed (`.gitignore`, `scripts/check_no_data.sh`). Only aggregate outputs (curves, cards) go into the web app.

## 3. Pipeline

```
GRID feed (.jsonl.zst, streamed)  ──► round tracks (per-player position samples, events, plants, deaths)
                                         │
                       site zones ◄──────┤ (cluster spike-plant positions per map)
                                         │
                interpolated tracks ◄────┤ (linear between samples, gap-capped)
                                         │
                    info triggers ◄──────┤ (utility / kill / sighting in a site zone)
                                         │
     time-to-rotate records (+censoring) ◄┘
                                         │
       survival model (KM + discrete-time hazard, pooled by team/map) ──► held-out validation
                                         │
                         coach cards, fake recipes, self-scout ──► web app (aggregates only)
```

Module map: `bait/grid_reader.py`, `bait/synthetic.py`, `bait/zones.py`, `bait/interp.py`, `bait/triggers.py`, `bait/survival.py`, `bait/validate.py`, `bait/cards.py`, `bait/cli.py`.

### 3.1 Site zones from clustering spike plants

Bait does not hand-draw sites or use Riot minimap art. Spike plants are labelled by site in the game, and every plant has a position. So, per map:

1. Collect all `player-completed-plantBomb` positions.
2. Cluster with k-means, using k = 2 or 3 (Haven and Lotus have 3 sites). Choose k by silhouette score, and seed it with the map's known site count when that's available.
3. Each site zone is a disc centred on the cluster: the radius is the 90th-percentile distance of that cluster's plants, plus a margin (default 600 cm). A convex hull of the plant points is kept for drawing.
4. Defender **anchor** = the site zone a defender occupies (or is nearest to) at a reference time early in the round (default: 15 s after barriers drop), provided they've been there at least 5 s.

The same clusters, together with position density, draw the map outline in the web app (§6). It's original art made only from data.

### 3.2 Interpolating positions between events

Positions arrive only when an event fires, so sampling is irregular: dense in fights, sparse in quiet stretches.

* Between consecutive samples for a player, position is linearly interpolated, but **only if the gap is ≤ `max_gap_s` (default 3 s)**. Longer gaps are marked *unknown* rather than invented.
* A rotation counts as observed only when a real sample confirms it (the player is seen outside the anchor zone, or inside another zone). The interpolated crossing time then estimates *when* it happened, and the uncertainty (half the bracketing gap) is stored. If the bracketing gap is longer than `max_gap_s`, the record is **interval-censored**: the event is known to fall between the two samples, and the survival likelihood handles it as an interval.
* Supplement frames (5 Hz, caster only) are merged in whenever the caster is a defender, which tightens the timing of their own movements.

### 3.3 Info triggers

A trigger is a moment when the attackers *reveal information at a site the defender is not anchoring*. Types:

| Type | Definition (defaults) |
|---|---|
| `util_k` | ≥ k attacker utility casts (k = 1, 2, 3) whose caster is inside or near a non-anchor site zone within a 4 s window |
| `kill` | an attacker gets a kill inside a non-anchor site zone |
| `sight` | ≥ 3 attackers present in a non-anchor site zone (from positions) |
| `spike` | the spike carrier is seen in a non-anchor site zone (when the inventory shows it) |

The **first** trigger of each type in a round starts a record for each living defender anchored elsewhere. Covariates come along with it: trigger type and strength, round time, score and economy state, alive counts, defender agent role, map, and side-of-half.

### 3.4 Time-to-rotate, and rounds where nobody rotates (censoring)

For each (defender, trigger):

* **Event:** the defender leaves the anchor zone *towards* the trigger site (their distance to the trigger site falls by ≥ 1,500 cm, or they enter the trigger zone). Duration T = time of the event minus time of the trigger.
* **Right-censored**, with no rotation observed, when the round ends, the defender dies, the spike is planted at the anchor site (the real hit came their way), or the trigger is superseded by a stronger trigger at the anchor site. Censored rounds are *data*, not drops: "they held for 20 s and the round ended" is evidence of discipline.
* **Interval-censored:** see §3.2.

### 3.5 Survival model

Two layers, each chosen to stay honest when samples are small:

1. **Kaplan–Meier per (team, defender role or player, map, trigger type)**, with Greenwood confidence bands. This is the evidence layer the coach sees ("n = 33 rounds, 23 rotated").
2. **Discrete-time hazard model** (0.5 s bins up to 30 s) fitted as an L2-regularised logistic regression on person-period data. Interval-censored records spread their likelihood over the bins between the bracketing samples.
   * Covariates: trigger type and strength, round clock, man-advantage, economy, agent role, map.
   * **Partial pooling:** team-specific and player-specific offsets get stronger L2 shrinkage towards the league (region) baseline, so a team with 8 relevant rounds borrows strength while a team with 80 rounds speaks for itself. This is empirical-Bayes shrinkage, not a single global average.
3. **Rotation-trigger sensitivity:** for a defender, P(rotate within t | trigger type) for t = 4, 6, 8, 10 s. The fake planner ranks triggers by *lift over baseline* (rotation without any trigger) per unit of utility spent.

Implementation: numpy only (Newton / IRLS on the person-period design), so the analysis runs anywhere without heavy dependencies.

### 3.6 Held-out validation

Every claim the coach sees has been tested on matches the model never saw:

* **Split by series** (never by round, to avoid leakage across a match) and **forward in time**: train on earlier events, test on the latest stage of each team's season.
* Metrics:
  * **Harrell's C-index** (does the model rank faster rotators correctly?).
  * **Integrated Brier score** against a KM-only baseline and a "league average" baseline.
  * **Calibration of P(rotate ≤ 6 s)** in deciles (reliability plot).
* Every coach card states whether its pattern **held on held-out matches** (the observed held-out rate falls inside the predicted interval). Patterns that fail are shown greyed out with "did not replicate".
* Minimum evidence to show a card: n ≥ 8 trigger exposures, with Wilson intervals shown. Below that the card reads "not enough rounds".

## 4. Coach-card UX

Built for a coach who has 10 minutes before a scrim, not for a data scientist.

* **Opponent → Map → Defender** picker; filters for side half, patch window and event.
* **Defender card** (one per opposing player):
  * *Anchor:* "B site (71% of defence rounds)".
  * *Rotation clock:* a small survival curve, "% still on B" against seconds after the trigger, one line per trigger type, with the 6 s mark highlighted.
  * *Most effective trigger:* "2+ utility at A Main → leaves within 6 s in 70% (23/33), held-out ✓".
  * *Discipline:* "Ignores a single A Main kill: still on B after 10 s in 82% (n=17)".
* **Fake recipe** (the anti-strat output): pick the real target site, and Bait proposes the trigger set and timing that empties it fastest across the whole defence, e.g. "Show 2 utility at A Main at 0:55 → B goes 2→1 within 6 s in 64% of rounds; hit B at 0:48." Each step lists its evidence.
* **Evidence first:** every number shows n, its interval, and whether it held out. Hovering a number lists the rounds it came from (series, map, round number) so a coach can pull the VOD.
* **No Riot artwork.** The map outline is a density rendering of observed player positions, with the site zones from §3.1 overlaid.

## 5. Self-scout view (Cloud9 as defenders)

The same model is run with Cloud9 (and Cloud9 GC) as the *defenders*. It shows:

* which Cloud9 player rotates fastest, and to which trigger;
* a "**fakeability**" score per player and map: lift in rotation probability within 6 s caused by a cheap (1–2 utility) trigger;
* a list of the rounds where an early rotation lost the round, so the coach can review them.

This is the organisers' "self-scouting" next-level item, done with the same validated machinery.

## 6. Web front end

`web/`: Vite + TypeScript, static, deployable to Vercel. It reads only aggregate JSON produced by the pipeline: survival curves, cards and zone outlines, with no raw events. The scaffold ships with synthetic aggregates, so judges can run it without the data. For the real demo, aggregates built from GRID data are shown to the judges as charts and results, which the licence allows; the hosted build is kept up only for judging.

## 7. JetBrains tool use (required)

> Status 6 Dec 2026: the PyCharm project (`.idea/`, run configurations, inspection profile) and headless inspections are in place; Junie/Air work starts once the hackathon codes are redeemed. Current, factual list: [`JETBRAINS.md`](JETBRAINS.md). The bullets below are the plan.

* **PyCharm** for the analysis pipeline: debugger on the state reconstruction, the scientific/Jupyter view for survival plots, and the test runner for `tests/`.
* **WebStorm** for the web front end.
* **Junie** (JetBrains' AI coding agent) and **AI Assistant** inside the IDEs: Junie implements well-scoped tasks (GRID reader edge cases such as `!`-rollback events, the person-period expansion, the KM/Greenwood code, UI components) from a written task and its test, while I review diffs in the IDE. AI Assistant is used for in-editor explanations and test generation.
* **JetBrains Air** (if available with the trial) to run and review coding-agent tasks alongside the IDE.
* The `.idea/` (shared settings), `.junie/` and `.air/` folders are committed as evidence (per-user workspace files excluded).
* The **Bonus: Best AI-Powered Workflow Story** entry will be a short case study in `docs/AI_WORKFLOW.md`: tasks given to Junie, what it got right or wrong, and time saved, with screenshots.

Gate: the JetBrains trial codes arrive within 5 business days *after Devpost registration*. Until then the scaffold is built with general tooling, and the JetBrains-specific work (IDE project, Junie tasks) starts as soon as the codes are redeemed.

## 8. Judging: criterion-by-criterion rationale (five equally weighted criteria, ties broken in this order)

| Criterion | Target | Why Bait scores here | Main risk → mitigation |
|---|---|---|---|
| **Technological Implementation** (JetBrains use + non-trivial working build) | 17/20 | State reconstruction from a 160 GB event stream; censoring-aware survival model with partial pooling; interval censoring from irregular sampling; held-out validation. Junie/AI Assistant use documented with `.junie/` evidence. | JetBrains use looks token-level → real Junie task log, IDE screenshots in the video and case study. |
| **Design** (complete product, not a PoC) | 15/20 | One coach flow: opponent → defender cards → fake recipe → VOD round list; plain-language cards with evidence badges. | Dense statistics scare coaches → progressive disclosure: sentence first, curve second, numbers on hover. |
| **Potential Impact** (real problem, real audience) | 17/20 | Fake timing is a core VALORANT prep question; output is a directly runnable anti-strat with sample sizes, as the organisers ask. Self-scout covers the "our own predictability" item. | No VALORANT coach on the panel → frame impact around the organisers' own "anti-strat" and "self-scouting" asks, with concrete numbers. |
| **Quality of the Idea** (creative, different from existing) | 18/20 | 2025 gallery (~178 projects): heatmaps, replays, draft tools, LLM reports. None modelled rotation timing or validated predictions. Not one of the 2026 blueprints. | Someone builds "rotation heatmaps" → ours is a causal-trigger timing model with held-out proof. |
| **Presentation** (video shows end-to-end; clear pitch) | 16/20 | 3-min video: the coach question (10 s) → live fake recipe for a real opponent → evidence and held-out check → self-scout → JetBrains workflow (20 s). | Too technical → script the video around one opponent and one recipe. |
| **Total** | **≈ 83/100** | | |

## 9. Plan (to 13 Jan 2027, 12:30 AM IST)

| Week | Milestone |
|---|---|
| 23–29 Nov | Scaffold on synthetic data (this commit); registration pending Suganthi's OK |
| 30 Nov–6 Dec | JetBrains setup (codes), GRID reader on real feeds, zones per map, interpolation checks |
| 7–13 Dec | Triggers + censoring, KM + hazard model, first held-out numbers |
| 14–20 Dec | Coach cards, fake planner, self-scout; web UI on real aggregates |
| 21–31 Dec | Polish, calibration plots, usability pass |
| 1–8 Jan | Video, methodology write-up, tooling write-up, AI-workflow case study |
| 9–12 Jan | Buffer; Suganthi approves public repo + submission |

## 10. Real-data status

First full run on 818 real series: see [`RESULTS_REAL.md`](RESULTS_REAL.md). Model-level timing beats the league baseline held out (C 0.59 vs 0.55), and calibration is good on the big maps. Player-level cards need pooling before they can carry confident claims.

## 11. Risks

* **Sparse samples in quiet periods** → interval censoring; `max_gap_s` sensitivity analysis reported.
* **Noisy anchor labels** (players who roam) → minimum dwell time; roamers become their own "role" group.
* **Low-rate series (1 Hz)** → flagged; excluded from the timing evaluation or modelled with wider intervals.
* **Data volume** (about 160 GB uncompressed) → streamed, one series at a time, caching only per-round compact tracks locally (git-ignored).
* **Licence** → no data in git; pre-push check; hosted demo shows aggregates only.

## 12. Cards v2 and the evidence rule (23 Nov 2026)

Player cards are pooled across maps; team × site cards are the fallback; recipes choose the
fake site and trigger with the most expected leavers per utility, preferring team evidence and
falling back to the league pattern for the map. No number reaches the UI unless its cell passes
the evidence rule in `bait/cards.py` (min train/held-out exposures plus held-out agreement); all
other cells read "insufficient evidence". Results: `docs/RESULTS_REAL.md`, run 2.
