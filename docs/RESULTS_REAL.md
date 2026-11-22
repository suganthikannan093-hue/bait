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
