# Phase 11 — pre-committed v2 governance

Committed policy date: 2026-12-23. This policy never changes cohort v1, its
production pricing formula, existing sealed records, or production thresholds.

## Data and publication boundary

- Radar stores SALMO-derived ML/AH prices only from `the-odds-api`, with a valid
  Pinnacle reference, for E0/E1/E2/E3/I1/I2/D1/T1. `RADAR_ALLOW_ODDSPAPI = False`
  is deliberately not environment-overridable. SQL also rejects OddsPapi.
- Research records may originate from either provider and never enter public
  SSR, public proof, MCP, Telegram, or the production candidate list.
- Existing seven-league SHADOW sealing remains unchanged (`is_published=false`).
  Phase 11 observations, including negative and marginal EV, are separate rows
  in the research table, never arguments to `insert_pick`.
- No raw bookmaker table is added to Radar. Last update is the actual scan time.
- The Odds API permits derived calculations in its terms dated 2026-08-31.
  Official reference: https://the-odds-api.com/terms-and-conditions.html
  OddsPapi public product permission remains unconfirmed; no public Radar data
  is sourced from it. https://oddspapi.io/us/legal/terms

## Observation and settlement

Candidates are immutable scan-time observations. Settlements are separate
append-only evidence rows, unique by `(candidate_id, benchmark_source)`.
UPDATE, DELETE, and TRUNCATE are forbidden by new research-only triggers.
All tables have RLS. The derived-only Radar table grants public SELECT to
`anon`/`authenticated` and SELECT/INSERT/UPDATE to `service_role`; internal
research denies all public roles and permits service_role SELECT/INSERT only.
Radar permits service_role UPDATE for latest snapshots. The legacy ledger and
its triggers are untouched.

The zero-credit settlement CLI consumes `archive.matches_canonical` or local
already-downloaded CSV files. It performs no HTTP requests. ML BFE uses
BFECH/BFECD/BFECA; ML PIN uses PSCH/PSCD/PSCA. Ambiguous dates/teams, invalid
scores/prices, and outlier closes create no evidence. AH BFE is explicitly
`unsupported_bfe_ah`. AH PIN remains unsupported pending a valid push-aware
closing comparison; no model-derived substitute is fabricated.

Canonical archive queries use `pin_close_h`, `pin_close_d`, `pin_close_a` and
`bfech`, `bfecd`, `bfeca`; the uppercase names above are local CSV headers only.
A unique local date/team match with identical final scores may supply a wholly
missing provider close triplet. Existing or partially populated archive closes
are never replaced or assembled from mixed sources. The evidence records the
source of the particular benchmark triplet, not merely the fixture source.

Each scanner write has an explicit SAVEPOINT. A failed research/Radar write
rolls back to and releases that savepoint, preserving the sealing transaction.
Rollback failure is fatal rather than pretending an aborted transaction is safe.
Collection is entirely from in-memory boards; scanner budgets and cadence are
unchanged. A dry-run scanner invocation does not persist telemetry.

## Buckets (unrounded EV, percentage points)

EV intervals: LT_0 `<0`; EV_0_05 `[0,0.5)`; EV_05_10 `[0.5,1)`;
EV_10_15 `[1,1.5)`; EV_15_20 `[1.5,2)`; EV_20_30 `[2,3)`;
EV_30_50 `[3,5)`; EV_GT_50 `[5,infinity)` (legacy requested name includes 5).

Timing: GT_72H `>72h` (H-4+); H48_72 `[48,72]` (H-3);
H24_48 `[24,48)` (H-2); LT_24H `(0,24)` (H-1/matchday).
`scan_slot_day` is the observed UTC calendar date, not an inferred scan slot.
No unsampled timing bucket is imputed. The existing cadence may leave some
timing strata underpowered indefinitely; report that honestly.

## Independent-model attribution

- `archive_dc_elo`: archive Elo plus Dixon-Coles grid, independently available.
- `sharp_grid_fallback`: grid calibrated from the same sharp market; **not** an
  independent Dixon-Coles+Elo forecast.
- `unavailable`: no valid probability, left NULL (never a default probability).

A grid with unknown provenance also leaves model probability and derived model
EV/difference fields NULL; its presence alone does not establish model evidence.

Only archive_dc_elo enters independent agreement/disagreement comparisons.
Agreement is pre-defined as matching positive-EV signs for the identical retail
quote under the model and pure sharp probability. Other sources stay separate.
Asian cover probabilities and EV are effective per-unit-at-risk measures, not
unconditional win probabilities or exact flat-stake return forecasts.

## Sample and promotion gate

Only EV_10_15 or EV_15_20 can be considered for a **new cohort v2** after:

1. At least **200 unique settled fixtures**, not 200 repeated scan rows.
2. Mean CLV **>= +1.5%**, benchmark PIN and BFE evaluated separately.
3. Lower bound of a **95% fixture-clustered bootstrap CI > 0%**.
4. Separate review of H-3/H-2/H-1 and archive_dc_elo agreement/disagreement,
   including the joint EV/timing/model strata, coverage, and missingness.

The analyzer retains the earliest observation per unique
`(fixture_key, market, selection, line_key)` per benchmark; timing reports also
retain one per timing bucket. Matching league, UTC kickoff and team identity
deduplicates the same fixture arriving through two providers. Cluster means
give every unique fixture equal weight across its selections. Resampling uses
whole fixture clusters (2,000 draws, fixed seed), never independent side rows.
Headline `n` is the number of unique fixtures. Pooled means cannot override a
failing or undersampled timing/model stratum. The report never authorizes an
automatic promotion, even when a marginal numerical gate passes.

No threshold tuning, retrospective cohort rewriting, or promotion based on ROI
is permitted. Changing this policy requires a separately versioned proposal and
new out-of-sample evidence. v1 remains unchanged at its existing stricter pocket
floors, with a global minimum of +2% and current PLAYABLE controls.
