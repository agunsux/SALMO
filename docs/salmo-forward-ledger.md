# SALMO forward ledger — November 29, 2026

The public migration was applied to the configured Supabase project. It adds only new public objects; `archive` was read, not modified. The existing quota-state counter was charged alongside the new request ledger. The implementation takes a stricter append-only approach: the initial public pick is immutable before kickoff too, and a duplicate fixture/family never overwrites it.

## Live run

- Run: `d94fa0ac-90ed-4d00-aedb-d5639664f8f0`.
- Window: `[2026-11-29 00:00 WIB, 2026-12-06 00:00 WIB)`; fixtures inside the 15-minute safety buffer at evaluation were excluded.
- Account snapshot: 46/250 used before the batches. Eight quota units booked: six HTTP 200 tournament requests and two HTTP 400 Betfair Exchange attempts. The account lookup was logged as a ninth HTTP request and zero quota units. No per-fixture odds calls or odds-provider score calls were made. Account usage was not re-probed afterward.
- Explicit book status: `pinnacle` listed and returned eligible quotes on 73 fixtures; `betfair-ex` listed but batch requests failed; `singbet`, `sbobet`, and `matchbook` listed but their quote endpoints were not tested. Executable quotes from `bet365` and `betano` were observed on 9 and 78 fixtures respectively at publication evaluation.
- Combined captured quote boards covered 89 eligible fixture identities: `I1=7, T1=8, E1=11, P1=4, B1=4, SC0=11, E0=20, SP1=10, D1=9, F1=5`. This is not a completeness claim versus the official fixture schedules.
- Selected 10 research-only fixture/market candidates and sealed **zero** public picks. The generated policy has no league-level `GO` pocket. The pooled `ML` result is not treated as league-level validation. Research-only candidates do not reserve public ledger slots.

## Historical split-line sanity check

`python -m pipelines.scanner.audit_totals` uses the existing Dixon–Coles matrix kernel and the scanner's simple historical Elo-based rate estimate. It checks refund mass and fair-price break-even, not real execution yield or a full M2/M3 walk-forward. On 206 archive fixtures sampled from March–June 2026:

| Over line | Mean refund stake, predicted | Mean refund stake, realized |
|---|---:|---:|
| 1.75 | 12.44% | 11.41% |
| 2.0 | 24.88% | 22.82% |
| 2.25 | 12.44% | 11.41% |
| 2.75 | 10.98% | 10.44% |
| 3.0 | 21.95% | 20.87% |

## Operating constraints

- Enable scheduled runs only after setting the organization/repository variable `SALMO_FORWARD_ENABLED=true` and the production environment secrets. The scanner takes the lower of its hard cap and the shared account safety limit. A missing current-month shared quota row blocks paid calls; provision rollover through the existing quota operations process. The weekday schedule is fixed, not a live matchday calendar.
- Scheduled settlement uses a 3-Tier Score Resolver with zero API-Football dependency: Tier 1 The Odds API (`/v4/sports/{sport_key}/scores/?daysFrom=3`, 2 credits/league, 450/500 monthly cap), Tier 2 Supabase `archive.matches_canonical` (0 API cost), and Tier 3 OddsPapi (`/v4/scores?fixtureId=...`, 1 unit, `< 230/250` hard cap, `>= 1.1s` sleep). Ambiguous, in-progress, or unknown results stay `PENDING`. Closing CLV is fetched via zero-quota OddsPapi `/v4/historical-odds` (`>= 5.2s` sleep).
- Exchange quotes are excluded from pricing until back/lay direction, liquidity and commission are verified. The scanner does not currently integrate The Odds API. Additional bookmaker pricing or subscriptions would not override the local `GO` requirement.
- Consensus is research-only without a direct sharp source; the fallback excludes the execution book and requires four other distinct exact-line quotes. The scanner's Elo/DC refund model is not a replacement for a validated M2/M3 release run. Quota and schedule checks do not constitute profitability guarantees.
- The dashboard does not display the requested `2,061 bets / +6.63%` historical claim because it could not be matched to an authoritative audit artifact. The API returns ledger views with the anonymous Supabase credential and does not use an external odds/results provider.