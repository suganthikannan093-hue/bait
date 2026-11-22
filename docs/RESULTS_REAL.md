# First real-data run: 23 Nov 2026

Aggregate results only; no GRID data is included. Data: GRID VALORANT feeds from the hackathon starter repo, read locally by streaming. This run did **not** use the 5 Hz ability supplement.

## Coverage

| | |
|---|---|
| Valid series read | 818 of 857 (39 GRID-invalid series skipped), 0 parse errors |
| Rounds | 40,633 |
| Maps modelled | 12 (abyss, ascent, bind, breeze, corrode, fracture, haven, icebox, lotus, pearl, split, sunset) |
| Info-trigger events (unique per round, type and site, after anchors are set at 0:15) | 40,707 |
| Defender exposures (defender × trigger) | 56,248 |
| Observed rotations (any time within 30 s) | 45,970; 21,224 of these are interval-censored (the sample gap before the move was over 3 s) |
| Censored (no rotation seen) | 10,278: round end, death, or plant at their own site |
| Runtime | about 3 min on 6 cores; peak RAM about 6 GB; local cache 1.3 GB (git-ignored) |

## Held-out validation

Split by series and forward in time: the latest 25% of series per map form the test set. 13,884 exposures are in test.

| Metric | Bait model | League KM baseline |
|---|---|---|
| C-index, exposure-weighted over maps | **0.590** | 0.553 |
| Haven (n_test 4,033) | **0.609** | 0.539 |
| Lotus (n_test 3,220) | **0.585** | 0.536 |
| Brier @ 6 s, Haven | **0.210** | 0.222 (global 0.225) |
| Brier @ 6 s, Lotus | **0.174** | 0.179 (global 0.181) |

The model wins on the maps with the most data. On Breeze (0.522 vs 0.556) and Fracture (0.504 vs 0.535), where data is thin, it is worse than the baseline.

**Calibration of P(leave ≤ 6 s), held out.** Haven, by decile: predicted 0.16 / 0.22 / 0.28 / 0.36 / 0.45 / 0.53, observed 0.15 / 0.23 / 0.33 / 0.41 / 0.47 / 0.57. That is well calibrated, slightly under-predicting at the top. Lotus is within about 0.06 everywhere.

**What drives timing:** distance to the trigger site, the man-advantage, how many triggers came before it in the round, and the trigger type. League P(leave ≤ 6 s) on Haven: 1 utility 25%, 2+ utility 32%, 3+ utility 34%, 3+ players seen 37%, a kill 40%.

## Honest limitations

* **Player-level cards are thin.** The largest card has n = 36 exposures for one player on one map and trigger. Only 68 of 860 card-trigger cells could be checked on held-out data, because later series often have different rosters, and only 48% of those replicated. The confident per-player claims promised in the design aren't supported yet.
* Next steps:
  1. Pool cards across maps by the player's anchor role.
  2. Count every trigger, not just the first of each type.
  3. Add the 5 Hz supplement frames to cut interval censoring.
  4. Report team-level cards when player cells are thin.
  5. Choose the fake site per target on 3-site maps (it's currently fixed).
* The Cloud9 VALORANT team has only 19 series in the data, all in 1 Hz VCT Americas 2025, and Cloud9 GC has 9, so self-scout numbers are small.

## Example coach cards (real data, as the app shows them)

1. **Sentinels: Zellsis, Lotus**, anchors A in 71% of defence rounds. Leaves A within 6 s after 1 utility elsewhere in **17% (6/36, 95% CI 8–32%)**, against a league rate of 20%: hard to pull with a single piece of utility. Held-out: no later Lotus rounds.
2. **Nos Sweat Blossom: Vale, Haven**, anchors A (53%). After 1 utility elsewhere: **22% (6/27, CI 11–41%)**, held out 2/8 ✓. After 2+ utility: **41% (7/17, CI 22–64%)**, held out 1/4 ✓.
3. **Cloud9: neT, Lotus (self-scout)**, anchors A (46%). After 1 utility elsewhere: **4% (1/26, CI 1–19%)**, against a league rate of 20%. Very disciplined against single-utility fakes. No held-out rounds.

## Run 2 — 23 Nov 2026 (cards v2)

Changes: ability-supplement frames (~5 Hz around each cast) merged into the caster's track;
every trigger episode in a round counted (a utility *burst* is one trigger typed by its size,
8 s refractory per type and site); damped Newton with step-halving in the hazard fit (the
undamped fit could diverge); player cards pooled across maps; team × site cards as fallback;
fake recipes pick the best fake site on 3-site maps; and a pre-specified evidence rule.

**Evidence rule (set before looking at held-out results).** Per entity (player, or team × site),
the earliest 70% of its series are train and the latest 30% held out. A cell is shown only with
≥15 train and ≥6 held-out exposures (one per round and trigger family), and if the held-out
series agree: a "differs from league" claim (train 95% Wilson CI excludes the league-expected
rate for the same situations) must point the same way; a "typical" claim must have its held-out
rate inside the train CI. Everything else is labelled *insufficient evidence*. "League-expected"
comes from the hazard model without team/player terms, fitted on the earlier series per map.

| | Run 1 | Run 2 |
|---|---|---|
| Valid series / rounds | 818 / 40,633 | 818 / 40,633 |
| Defender-trigger exposures | 56,248 | 47,831 (bursts now count once) |
| Weighted held-out C-index, model vs league KM | 0.590 vs 0.553 | **0.607 vs 0.555** (n=11,631) |
| Maps where the model beats the league baseline | 10 / 12 | **12 / 12** |
| Player cells checkable, old rule (n≥8, held-out n≥3) | 68, 48.5% inside train CI | 1,064, **59.4%** |
| Player cells passing min-sample rule | — | 538, 63.8% inside train CI |
| Player "differs" claims replicated (direction) | — | 26 / 43 = **60.5%** |
| Team × site "differs" claims replicated | — | 17 / 18 = **94.4%** |
| Players with at least one shown "differs" claim | — | 24 / 803 |

Honest reading: individual players' tendencies only weakly carry into later series (direction
agreement 53% over all eligible cells, 60% for significant ones). Team × site behaviour on one map is
much more stable, so the UI leads with team-level cards and recipes and shows player cells mostly
as "typical" or "insufficient evidence". Nearly all recipes (2,298 of 2,303) rest on the league
pattern for the map because single-team cells are too thin.
