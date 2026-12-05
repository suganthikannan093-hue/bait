# Methodology: how Bait turns GRID events into fake recipes

**Category 1 (VAL/GC), own scouting innovation.** Problem: before a match, a coach wants to know which fake actually pulls a given opponent off the site Cloud9 plans to hit, and how long to wait. Today that is answered from memory and VOD scrubbing. Bait answers it with a rotation-timing model, and shows the evidence behind every claim.

## 1. From event stream to defender timelines
* The GRID VALORANT feeds (818 valid series, 40,633 rounds, 12 maps) are streamed locally from the official starter repo and never copied into this repo.
* Each event's `seriesState` gives all ten players' `{x, y}`. Between samples, positions are interpolated; the ~5 Hz ability supplement fills gaps around each cast.
* Sites and "hold areas" are learned per map from plant positions and defender density (no Riot map art is used; the map is drawn from density).
* At 0:15 of each defence round, each defender's **anchor site** is set from where they hold.

## 2. Info triggers and exposures
A **trigger** is information the attackers give away at a site other than the defender's anchor: a utility burst (1, 2+ or 3+ casts, typed by size, 8 s refractory per type and site), 3+ attackers seen, or a kill. Each (defender, trigger) pair is an **exposure**. A **rotation** is the defender leaving their hold area. Exposures end (are censored) at round end, death, or a plant at the defender's own site. Rotations seen only after a sampling gap over 3 s are **interval-censored**.

## 3. Survival model
* League Kaplan-Meier curves per map and trigger family (Greenwood CIs) are the baseline.
* A discrete-time hazard model (binomial, aggregated person-period rows, damped Newton with step-halving) adds context: distance to the trigger site, man-advantage, trigger order in the round, trigger type, plus partially pooled team and player terms.
* Output per defender and team × site: P(leave ≤ 6 s) after each trigger family, with the survival curve to 30 s.

## 4. Evidence rule (fixed before looking at held-out results)
Per entity, the earliest 70% of its series train and the latest 30% are held out. A cell is shown only with ≥15 train and ≥6 held-out exposures **and** the held-out series agree (same direction vs the league-expected rate for "differs" claims; inside the train 95% Wilson CI for "typical" claims). Everything else is labelled *insufficient evidence* in the UI instead of being shown as a number.

## 5. Fake recipes and self-scout
For a chosen real hit, every (fake site, trigger family) is scored by expected defenders pulled within 6 s per piece of utility, using the team's own evidence where it passes the rule and the league pattern otherwise (labelled either way). Self-scout runs the same cards on Cloud9 and Cloud9 GC and reports a "fakeability" score per player (left-within-6 s rate minus league expectation).

## 6. Validation (held out, forward in time)
| | Bait | League KM baseline |
|---|---|---|
| C-index, exposure-weighted over 12 maps (n=11,631) | **0.607** | 0.555 |
| Maps where Bait beats the baseline | **12 / 12** | |
| Team × site "differs" claims that replicate | **17 / 18** | |
| Player "differs" claims that replicate | 26 / 43 | |

Honest reading: team × site behaviour is stable enough to act on; individual players' tendencies carry over only weakly, so the UI leads with team-level cards and recipes. Example (Haven, VISA KRÜ Blaze, a Game Changers team): B anchors leave within 6 s after 2+ utility at A in 53% of rounds (17/32) vs a league-expected 27%; in later held-out series 6/13. Full numbers: [`RESULTS_REAL.md`](RESULTS_REAL.md).

## 7. Limits
Cloud9 has only 19 VCT series (1 Hz data) and Cloud9 GC 9, so self-scout samples are small. Most recipes (2,298 of 2,303) rest on the league pattern for the map because single-team cells are thin; the UI says so.
