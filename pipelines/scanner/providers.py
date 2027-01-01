"""Quota-guarded external API transport and Supabase DB connectivity for SALMO scanner."""
from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, timezone
import os
import re
from math import isfinite

import httpx
from dotenv import load_dotenv

from pipelines.archive.config import REPO_ROOT
from pipelines.archive.db import get_connection
from pipelines.scanner.admin_alert import send_admin_alert
from pipelines.scanner.league_registry import (
    ALL_SCAN_LEAGUES,
    BASELINE_10_LEAGUES,
    EXPANSION_WAVE1_CODES,
    EXPANSION_WAVE2_CODES,
    HIGH_DISPARITY,
    LEAGUES,
)

ODDSPAPI_ALLOWED_ENDPOINTS = frozenset(
    {"/account", "/tournaments", "/odds-by-tournaments", "/historical-odds", "/scores"}
)
ODDSPAPI_ZERO_COST_ENDPOINTS = frozenset({"/account", "/historical-odds"})
ODDSPAPI_MONTHLY_LIMIT = 250
ODDSPAPI_SCANNER_MONTHLY_CAP = 200
ODDSPAPI_SAFE_MONTHLY_CAP = 212

THE_ODDS_API_SCORES_RE = re.compile(r"^/sports/[a-z0-9_]+/scores/?$")
THE_ODDS_API_EVENTS_RE = re.compile(r"^/sports/[a-z0-9_]+/events/?$")
THE_ODDS_API_ZERO_COST_ENDPOINTS = frozenset({"/sports"})
THE_ODDS_API_ODDS_ENDPOINTS = frozenset(f"/sports/{league.sport_key}/odds" for league in LEAGUES.values())
THE_ODDS_API_ODDS_PARAMS = {"regions": "eu", "markets": "h2h", "oddsFormat": "decimal"}
THE_ODDS_API_MIN_REMAINING = 15
THE_ODDS_API_MONTHLY_LIMIT = 500
THE_ODDS_API_BOOSTER_MONTHLY_CAP = 400
THE_ODDS_API_SAFE_MONTHLY_CAP = 425
DEFAULT_SCANNER_HARD_STOP_PCT = 80
DEFAULT_QUOTA_HARD_STOP_PCT = 85

# Scheduled scan weekdays in UTC (Monday=0 .. Sunday=6), mirroring salmo-prematch-scan-and-settle.yml
# Phase 10.8B 15-slot Free Tier: OddsPapi full 2x/wk (Fri 08:17 UTC, Sat 05:17 UTC, max 18 req);
# The Odds API ml-booster 3x/wk (Tue, Thu, Sun 09:17 UTC, max 8 credits, 8 published leagues prioritized).
ODDSPAPI_SCHEDULED_WEEKDAYS = frozenset({4, 5})  # Fri, Sat
PAID_STAGE1_MIN_BUDGET = 10000
PAID_STAGE1_ODDSPAPI_SCHEDULED_WEEKDAYS = frozenset({1, 2, 3, 4, 5, 6})  # Tue..Sun (6x/wk)
PAID_STAGE1_MAX_CALLS_PER_RUN = 30
THE_ODDS_API_SCHEDULED_WEEKDAYS = frozenset({1, 3, 4, 5, 6})  # Tue, Thu, Fri, Sat, Sun
# Published league priority tiers for throttling (Core GO + Public Pilot before Shadow)
_PUBLISHED_HIGH_DISPARITY = frozenset({"I1", "T1", "E1", "I2", "E2", "E3"})
_PUBLISHED_POPULAR = frozenset({"E0", "D1"})


def recommended_scan_days(weekday_utc: int) -> int:
    """
    Optimal prematch kickoff horizon by UTC weekday (0=Mon..6=Sun):
      - Midweek (Tue/Wed) & Sun booster: 3 days (72h).
      - Weekend openers & main slates (Thu/Fri/Sat): 4 days (96h).
    """
    if weekday_utc in (3, 4, 5):  # Thu, Fri, Sat
        return 4
    return 3


def count_remaining_scheduled_runs(
    today_utc: date,
    provider: str,
    *,
    env: dict[str, str] | None = None,
) -> int:
    """Count remaining scheduled scanner run dates in today_utc's calendar month (inclusive of today)."""
    if provider == "oddspapi":
        weekdays = (
            PAID_STAGE1_ODDSPAPI_SCHEDULED_WEEKDAYS
            if resolve_expansion_shadow_policy(env).active
            else ODDSPAPI_SCHEDULED_WEEKDAYS
        )
    else:
        weekdays = THE_ODDS_API_SCHEDULED_WEEKDAYS
    days_in_month = monthrange(today_utc.year, today_utc.month)[1]
    remaining = 0
    for day_num in range(today_utc.day, days_in_month + 1):
        if date(today_utc.year, today_utc.month, day_num).weekday() in weekdays:
            remaining += 1
    return max(1, remaining)


@dataclass(frozen=True)
class ExpansionShadowPolicy:
    enabled_flag: bool
    wave: str  # none | wave1 | wave2
    active: bool
    oddspapi_budget: int
    account_limit: int | None
    expansion_leagues: tuple[str, ...]
    target_leagues: tuple[str, ...]
    oddspapi_batches: int
    recommended_max_calls: int
    oddspapi_runs_per_week: int
    reason: str


def resolve_expansion_shadow_policy(
    env: dict[str, str] | None = None,
    *,
    account_limit: int | None = None,
) -> ExpansionShadowPolicy:
    """
    Hard Paid Stage #1 interlock for Phase 9H 15-20 league SHADOW expansion.
    Expansion batches activate ONLY when EXPANSION_SHADOW_ENABLED=true AND
    ODDSPAPI_MONTHLY_BUDGET >= 10000 AND (if probed) live /account limit >= 10000.
    """
    source = os.environ if env is None else env
    enabled_flag = (source.get("EXPANSION_SHADOW_ENABLED") or "false").strip().lower() in (
        "true", "1", "yes", "on",
    )
    raw_wave = (source.get("EXPANSION_SHADOW_WAVE") or "").strip().lower()
    if not enabled_flag:
        wave = "none"
    elif raw_wave in ("none", "off", "0", "false"):
        wave = "none"
    elif raw_wave in ("wave1", "1", "15", "15l"):
        wave = "wave1"
    else:
        wave = "wave2"

    quota_policy = resolve_quota_policy(source)
    budget_ok = quota_policy.oddspapi_budget >= PAID_STAGE1_MIN_BUDGET
    account_ok = (account_limit is None) or (account_limit >= PAID_STAGE1_MIN_BUDGET)
    active = enabled_flag and wave != "none" and budget_ok and account_ok

    if not enabled_flag:
        reason = "EXPANSION_SHADOW_DISABLED"
    elif wave == "none":
        reason = "EXPANSION_WAVE_NONE"
    elif not budget_ok:
        reason = "INTERLOCK_BLOCKED_BUDGET_LT_10000"
    elif not account_ok:
        reason = "INTERLOCK_BLOCKED_ACCOUNT_LIMIT_LT_10000"
    else:
        reason = f"ACTIVE_PAID_STAGE1_{wave.upper()}"

    if active:
        if wave == "wave1":
            return ExpansionShadowPolicy(
                enabled_flag=enabled_flag,
                wave=wave,
                active=True,
                oddspapi_budget=quota_policy.oddspapi_budget,
                account_limit=account_limit,
                expansion_leagues=EXPANSION_WAVE1_CODES,
                target_leagues=(*BASELINE_10_LEAGUES, *EXPANSION_WAVE1_CODES),
                oddspapi_batches=3,
                recommended_max_calls=18,
                oddspapi_runs_per_week=6,
                reason=reason,
            )
        return ExpansionShadowPolicy(
            enabled_flag=enabled_flag,
            wave=wave,
            active=True,
            oddspapi_budget=quota_policy.oddspapi_budget,
            account_limit=account_limit,
            expansion_leagues=(*EXPANSION_WAVE1_CODES, *EXPANSION_WAVE2_CODES),
            target_leagues=(*BASELINE_10_LEAGUES, *EXPANSION_WAVE1_CODES, *EXPANSION_WAVE2_CODES),
            oddspapi_batches=4,
            recommended_max_calls=24,
            oddspapi_runs_per_week=6,
            reason=reason,
        )

    return ExpansionShadowPolicy(
        enabled_flag=enabled_flag,
        wave=wave,
        active=False,
        oddspapi_budget=quota_policy.oddspapi_budget,
        account_limit=account_limit,
        expansion_leagues=(),
        target_leagues=BASELINE_10_LEAGUES,
        oddspapi_batches=2,
        recommended_max_calls=12,
        oddspapi_runs_per_week=2,
        reason=reason,
    )


@dataclass(frozen=True)
class DynamicQuotaPolicy:
    oddspapi_budget: int
    the_odds_api_budget: int
    hard_stop_pct: int
    oddspapi_scanner_cap: int
    oddspapi_settlement_cap: int
    the_odds_api_scanner_cap: int
    the_odds_api_settlement_cap: int
    dynamic_env_active: bool
    scanner_hard_stop_pct: int = DEFAULT_SCANNER_HARD_STOP_PCT


@dataclass(frozen=True)
class ThrottlePlan:
    provider: str
    mode: str  # normal | throttled_light | throttled_eco | hard_stop
    skip_scan: bool
    used: int
    budget: int
    scanner_cap: int
    used_pct: float
    days_remaining: int
    burn_ratio: float
    effective_max_calls: int
    selected_leagues: tuple[str, ...]
    reason: str
    remaining_runs_this_month: int = 1
    safe_budget_per_run: int = 0


def _parse_positive_int_env(env: dict[str, str], name: str, default: int, *, min_val: int = 1) -> tuple[int, bool]:
    raw = (env.get(name) or "").strip()
    if not raw:
        return default, False
    try:
        parsed = int(raw)
        if parsed >= min_val:
            return parsed, True
    except ValueError:
        pass
    return default, False


def resolve_quota_policy(env: dict[str, str] | None = None) -> DynamicQuotaPolicy:
    """
    Resolve dynamic monthly budgets & scanner (80%) vs settlement (85%) hard ceilings.
    Defaults guarantee >= 15% safety buffer untouched until month-end:
      - OddsPapi (250): scanner <= 200 (80%), settlement <= 212 (85%), buffer >= 38 req (15.2%).
      - The Odds API (500): scanner <= 400 (80%), settlement <= 425 (85%), buffer >= 75 credits (15.0%).
    """
    source = os.environ if env is None else env
    op_budget, op_set = _parse_positive_int_env(source, "ODDSPAPI_MONTHLY_BUDGET", ODDSPAPI_MONTHLY_LIMIT, min_val=20)
    toa_budget, toa_set = _parse_positive_int_env(
        source, "THE_ODDS_API_MONTHLY_BUDGET", THE_ODDS_API_MONTHLY_LIMIT, min_val=50
    )
    pct_raw, pct_set = _parse_positive_int_env(source, "QUOTA_HARD_STOP_PCT", DEFAULT_QUOTA_HARD_STOP_PCT, min_val=50)
    hard_stop_pct = min(95, max(50, pct_raw))

    scan_pct_raw, scan_pct_set = _parse_positive_int_env(
        source, "SCANNER_HARD_STOP_PCT", DEFAULT_SCANNER_HARD_STOP_PCT, min_val=40
    )
    # Keep scanner ceiling strictly at or below overall hard_stop_pct (if QUOTA_HARD_STOP_PCT < 80, follow it cleanly)
    scanner_hard_stop_pct = min(hard_stop_pct, max(40, scan_pct_raw))

    op_scanner_cap = (op_budget * scanner_hard_stop_pct) // 100
    op_settlement_cap = max(op_scanner_cap, (op_budget * hard_stop_pct) // 100)

    toa_scanner_cap = (toa_budget * scanner_hard_stop_pct) // 100
    toa_settlement_cap = max(toa_scanner_cap, (toa_budget * hard_stop_pct) // 100)

    return DynamicQuotaPolicy(
        oddspapi_budget=op_budget,
        the_odds_api_budget=toa_budget,
        hard_stop_pct=hard_stop_pct,
        scanner_hard_stop_pct=scanner_hard_stop_pct,
        oddspapi_scanner_cap=op_scanner_cap,
        oddspapi_settlement_cap=op_settlement_cap,
        the_odds_api_scanner_cap=toa_scanner_cap,
        the_odds_api_settlement_cap=toa_settlement_cap,
        dynamic_env_active=op_set or toa_set or pct_set or scan_pct_set,
    )


def prioritize_leagues_for_throttle(leagues: list[str], limit: int) -> tuple[str, ...]:
    """Keep Published High-Disparity (Batch 1 + E3), then Published Core Popular, strictly ahead of Shadow leagues."""
    def _rank(code: str) -> tuple[int, int]:
        if code in _PUBLISHED_HIGH_DISPARITY:
            tier = 0
        elif code in _PUBLISHED_POPULAR:
            tier = 1
        elif code in ALL_SCAN_LEAGUES and ALL_SCAN_LEAGUES[code].group == HIGH_DISPARITY:
            tier = 2
        else:
            tier = 3
        return (tier, leagues.index(code))

    ordered = sorted(leagues, key=_rank)
    return tuple(ordered[:limit])


_prioritize_leagues_for_throttle = prioritize_leagues_for_throttle


def compute_throttle_plan(
    used: int,
    budget: int,
    hard_stop_pct: int = DEFAULT_SCANNER_HARD_STOP_PCT,
    *,
    provider: str = "oddspapi",
    scanner_cap: int | None = None,
    scanner_hard_stop_pct: int | None = None,
    today_utc: date | None = None,
    base_max_calls: int = 12,
    leagues: list[str] | None = None,
    env: dict[str, str] | None = None,
) -> ThrottlePlan:
    """Compute 30-day calendar-paced auto-throttling & 80% scanner hard-stop plan (preserving >=15% total buffer)."""
    today = today_utc or datetime.now(timezone.utc).date()
    days_in_month = monthrange(today.year, today.month)[1]
    days_remaining = max(1, days_in_month - today.day + 1)
    elapsed_pct = (today.day / days_in_month) * 100.0

    safe_budget = max(1, int(budget))
    # Leave room for tennis and settlement in five-weekend months. The new
    # Fri/Sat boosters use all eight public slots at low usage, seven after 15%.
    if provider == "the_odds_api" and safe_budget <= 500 and used >= safe_budget * 0.15 and today.weekday() in (4, 5):
        base_max_calls = min(base_max_calls, 7)
    effective_stop_pct = scanner_hard_stop_pct if scanner_hard_stop_pct is not None else hard_stop_pct
    effective_scanner_cap = (
        scanner_cap if scanner_cap is not None else (safe_budget * effective_stop_pct) // 100
    )
    used_pct = round((used / safe_budget) * 100.0, 2)
    burn_ratio = round(used_pct / max(elapsed_pct, 10.0), 3)
    league_list = list(leagues) if leagues is not None else list(LEAGUES.keys())
    remaining_runs = count_remaining_scheduled_runs(today, provider, env=env)
    remaining_before_cap = max(0, effective_scanner_cap - used)
    safe_budget_per_run = remaining_before_cap // remaining_runs

    if used >= effective_scanner_cap or used_pct >= float(effective_stop_pct):
        return ThrottlePlan(
            provider=provider,
            mode="hard_stop",
            skip_scan=True,
            used=used,
            budget=safe_budget,
            scanner_cap=effective_scanner_cap,
            used_pct=used_pct,
            days_remaining=days_remaining,
            burn_ratio=burn_ratio,
            effective_max_calls=0,
            selected_leagues=(),
            remaining_runs_this_month=remaining_runs,
            safe_budget_per_run=0,
            reason=(
                f"{provider} scanner hard-stop reached ({used}/{safe_budget} = {used_pct:.1f}% >= {effective_stop_pct}%); "
                "skipping scanner gracefully to preserve settlement slot & >=15% buffer"
            ),
        )

    # Eco throttle: >= 70% monthly budget used OR fast burn rate (> 62% with >= 6 days left)
    # OR 30-day pacing indicates safe_budget_per_run can no longer sustain full multi-batch/all-league runs.
    eco_min_run_calls = 24 if safe_budget >= PAID_STAGE1_MIN_BUDGET else 12
    eco_pacing_triggered = (
        (provider == "oddspapi" and safe_budget_per_run < min(base_max_calls, eco_min_run_calls))
        or (provider != "oddspapi" and safe_budget_per_run <= 5)
    )
    if used_pct >= 70.0 or (used_pct >= 62.0 and burn_ratio >= 1.25 and days_remaining >= 6) or eco_pacing_triggered:
        if provider == "oddspapi":
            eco_calls = min(base_max_calls, 6, remaining_before_cap)
            eco_leagues = _prioritize_leagues_for_throttle(league_list, 5)
        else:
            paced_limit = max(1, min(5, safe_budget_per_run)) if safe_budget_per_run > 0 else min(5, remaining_before_cap)
            eco_calls = min(base_max_calls, paced_limit, remaining_before_cap)
            eco_leagues = _prioritize_leagues_for_throttle(league_list, max(1, eco_calls))
        return ThrottlePlan(
            provider=provider,
            mode="throttled_eco",
            skip_scan=eco_calls <= 0,
            used=used,
            budget=safe_budget,
            scanner_cap=effective_scanner_cap,
            used_pct=used_pct,
            days_remaining=days_remaining,
            burn_ratio=burn_ratio,
            effective_max_calls=eco_calls,
            selected_leagues=eco_leagues,
            remaining_runs_this_month=remaining_runs,
            safe_budget_per_run=safe_budget_per_run,
            reason=(
                f"{provider} eco-throttle active ({used}/{safe_budget} = {used_pct:.1f}%, "
                f"{remaining_runs} runs / {days_remaining}d left, pace={safe_budget_per_run}/run): "
                f"capping run to {eco_calls} calls across top {len(eco_leagues)} leagues"
            ),
        )

    # Light throttle: >= 55% used with burn rate >= 1.15x early/mid-month OR TOA pacing < base_max_calls
    light_pacing_triggered = provider != "oddspapi" and safe_budget_per_run < base_max_calls
    if (used_pct >= 55.0 and burn_ratio >= 1.15 and days_remaining >= 8) or light_pacing_triggered:
        if provider == "oddspapi":
            light_calls = min(base_max_calls, 8, remaining_before_cap)
            light_leagues = tuple(league_list)
        else:
            light_target = min(7, safe_budget_per_run) if light_pacing_triggered else 7
            light_calls = min(base_max_calls, max(1, light_target), remaining_before_cap)
            light_leagues = _prioritize_leagues_for_throttle(league_list, max(1, light_calls))
        return ThrottlePlan(
            provider=provider,
            mode="throttled_light",
            skip_scan=light_calls <= 0,
            used=used,
            budget=safe_budget,
            scanner_cap=effective_scanner_cap,
            used_pct=used_pct,
            days_remaining=days_remaining,
            burn_ratio=burn_ratio,
            effective_max_calls=light_calls,
            selected_leagues=light_leagues,
            remaining_runs_this_month=remaining_runs,
            safe_budget_per_run=safe_budget_per_run,
            reason=(
                f"{provider} light-throttle active ({used}/{safe_budget} = {used_pct:.1f}%, "
                f"burn_ratio={burn_ratio:.2f}x, pace={safe_budget_per_run}/run): capping run to {light_calls} calls"
            ),
        )

    normal_calls = min(base_max_calls, remaining_before_cap)
    return ThrottlePlan(
        provider=provider,
        mode="normal",
        skip_scan=normal_calls <= 0,
        used=used,
        budget=safe_budget,
        scanner_cap=effective_scanner_cap,
        used_pct=used_pct,
        days_remaining=days_remaining,
        burn_ratio=burn_ratio,
        effective_max_calls=normal_calls,
        selected_leagues=tuple(league_list),
        remaining_runs_this_month=remaining_runs,
        safe_budget_per_run=safe_budget_per_run,
        reason=(
            f"{provider} quota healthy ({used}/{safe_budget} = {used_pct:.1f}%, "
            f"{remaining_runs} runs left, pace={safe_budget_per_run}/run)"
        ),
    )


def configure() -> None:
    load_dotenv(REPO_ROOT / ".env.local", override=False)
    load_dotenv(REPO_ROOT / ".env", override=False)


def connect():
    return get_connection(os.environ["SUPABASE_DB_URL"])


def odds_key() -> str:
    if any(
        os.getenv(name, "false").lower() not in ("false", "0", "")
        for name in ("ODDSPAPI_PAUSED", "PAUSE_ODDSPAPI", "ODDS_PAPI_PAUSED")
    ):
        raise RuntimeError("OddsPapi is paused")
    key = os.getenv("ODDSPAPI_API_KEY") or os.getenv("ODDS_PAPI_KEY")
    if not key:
        raise RuntimeError("OddsPapi key not configured")
    return key


def the_odds_api_key() -> str | None:
    """Return configured The Odds API key if present, else None (never hard-fails)."""
    key = (os.getenv("THE_ODDS_API_KEY") or "").strip()
    return key or None


class OddsPapiQuotaStop(RuntimeError):
    """Billable OddsPapi work stopped by the monthly guard."""


class OddsPapiUnavailable(RuntimeError):
    """OddsPapi cannot serve the requested scan (safe to fall back)."""


class TheOddsApiQuotaStop(RuntimeError):
    """The Odds API quota or request guard stopped further requests."""


def odds_papi_quota_alert(used, limit):
    if used * 100 >= limit * 80:
        level = "hard stop" if used * 100 >= limit * 85 else "warning"
        send_admin_alert(f"OddsPapi monthly quota {level}", f"Recorded/projected usage: {used} / {limit}.")


def quota_available(
    usage,
    since,
    consumed,
    held,
    monthly,
    limit,
    safe_limit,
    cost,
    *,
    is_settlement: bool = False,
) -> bool:
    """Hard monthly guard enforcing 80% scanner stop & 85% settlement hard ceiling (>=15% buffer intact)."""
    policy = resolve_quota_policy()
    if is_settlement:
        policy_cap = policy.oddspapi_settlement_cap
        limit_cap = (limit * policy.hard_stop_pct) // 100 if limit > 0 else policy_cap
        hard_cap = min(policy_cap, limit, limit_cap if limit == policy.oddspapi_budget else limit)
    else:
        policy_cap = policy.oddspapi_scanner_cap
        limit_cap = (limit * policy.scanner_hard_stop_pct) // 100 if limit > 0 else policy_cap
        hard_cap = min(policy_cap, limit_cap, safe_limit)
    return max(usage + since + held, consumed + held, monthly) + cost <= hard_cap


def check_local_oddspapi_quota(conn, *, is_settlement: bool = False) -> tuple[int, int]:
    """Skip even /account if the current local ledger already blocks billable work; return (used, budget)."""
    policy = resolve_quota_policy()
    with conn.transaction():
        monthly, limit, usage, since, consumed, held, safe_limit = conn.execute(
            """WITH utc AS (SELECT (statement_timestamp() AT TIME ZONE 'UTC')::date AS today),
                      ledger AS (SELECT endpoint, cost_units, reported_count, reported_limit, created_at
                                 FROM public.api_quota_ledger, utc
                                 WHERE provider='oddspapi' AND month_key=date_trunc('month', today)::date),
                      account AS (SELECT reported_count, reported_limit, created_at FROM ledger
                                  WHERE endpoint='/account' AND reported_count IS NOT NULL AND reported_limit > 0
                                  ORDER BY created_at DESC LIMIT 1)
               SELECT COALESCE((SELECT SUM(cost_units) FROM ledger), 0),
                      COALESCE((SELECT reported_limit FROM account), 250),
                      COALESCE((SELECT reported_count FROM account), 0),
                      COALESCE((SELECT SUM(cost_units) FROM ledger, account
                                WHERE ledger.created_at >= account.created_at), 0),
                      COALESCE(q.consumed, 0), COALESCE(q.reserved, 0), COALESCE(q.safe_limit, 230)
               FROM utc LEFT JOIN LATERAL (
                   SELECT consumed, reserved, safe_limit FROM public.quota_state
                   WHERE provider='oddspapi' AND quota_type='MONTHLY' AND today BETWEEN period_start AND period_end
                   ORDER BY period_start DESC LIMIT 1
               ) q ON true"""
        ).fetchone()
    effective_limit = policy.oddspapi_budget if policy.dynamic_env_active else int(limit)
    effective_safe_limit = (
        max(int(safe_limit), policy.oddspapi_scanner_cap)
        if policy.dynamic_env_active and policy.oddspapi_budget > ODDSPAPI_MONTHLY_LIMIT
        else int(safe_limit)
    )
    effective_used = int(max(usage + since + held, monthly, consumed + held))
    if not quota_available(
        usage, since, consumed, held, monthly, effective_limit, effective_safe_limit, 1, is_settlement=is_settlement
    ):
        raise OddsPapiQuotaStop(
            f"OddsPapi local monthly safety cap reached ({effective_used}/{effective_limit})",
            effective_used,
            effective_limit,
        )
    return effective_used, effective_limit


def the_odds_api_quota_available(
    monthly_used: int,
    reported_used: int,
    cost: int = 2,
    *,
    monthly_cap: int | None = None,
) -> bool:
    """Hard monthly guard: refuse The Odds API calls past monthly_cap."""
    cap = monthly_cap if monthly_cap is not None else resolve_quota_policy().the_odds_api_settlement_cap
    return max(monthly_used, reported_used) + cost <= cap


def the_odds_api_booster_quota_available(monthly_used: int, reported_used: int, cost: int = 1) -> bool:
    """ML booster guard: allow /odds only within scanner cap (preserving settlement reserve)."""
    return the_odds_api_quota_available(
        monthly_used, reported_used, cost, monthly_cap=resolve_quota_policy().the_odds_api_scanner_cap
    )


def check_local_the_odds_api_quota(
    conn,
    *,
    monthly_cap: int | None = None,
    cost: int = 1,
    is_settlement: bool = False,
) -> tuple[int, int]:
    """Check UTC YYYY-MM The Odds API usage before any network calls; raise TheOddsApiQuotaStop if capped."""
    policy = resolve_quota_policy()
    effective_cap = (
        monthly_cap
        if monthly_cap is not None
        else (policy.the_odds_api_settlement_cap if is_settlement else policy.the_odds_api_scanner_cap)
    )
    with conn.transaction():
        row = conn.execute(
            """WITH utc AS (SELECT (statement_timestamp() AT TIME ZONE 'UTC')::date AS today),
                    ledger AS (SELECT cost_units, reported_count, reported_limit, created_at
                               FROM public.api_quota_ledger, utc
                               WHERE provider='the_odds_api' AND month_key=date_trunc('month', today)::date),
                    latest AS (SELECT reported_count, reported_limit FROM ledger
                               WHERE reported_count IS NOT NULL
                               ORDER BY created_at DESC LIMIT 1)
               SELECT COALESCE((SELECT SUM(cost_units) FROM ledger), 0),
                      COALESCE((SELECT reported_count FROM latest), 0),
                      (SELECT reported_limit FROM latest)"""
        ).fetchone()
    monthly_used, reported_used, reported_limit = int(row[0]), int(row[1]), row[2]
    budget_limit = policy.the_odds_api_budget if policy.dynamic_env_active else (
        int(reported_limit) if reported_limit is not None else THE_ODDS_API_MONTHLY_LIMIT
    )
    if reported_limit is not None and (int(reported_limit) - reported_used < THE_ODDS_API_MIN_REMAINING):
        raise TheOddsApiQuotaStop("The Odds API remaining credits below 15")
    if not the_odds_api_quota_available(monthly_used, reported_used, cost, monthly_cap=effective_cap):
        raise TheOddsApiQuotaStop(
            f"The Odds API monthly safety cap reached ({effective_cap}/{budget_limit})"
        )
    return monthly_used, reported_used


def reserve(conn, provider: str, endpoint: str, run, cap: int, cost: int = 1, *, monthly_cap: int | None = None):
    """Atomically reserve quota in `public.api_quota_ledger` (and `public.quota_state`) before dispatch."""
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("salmo-forward:" + provider,))
        now = conn.execute("SELECT clock_timestamp() AT TIME ZONE 'UTC'").fetchone()[0]
        month = now.date().replace(day=1)

        if provider == "oddspapi":
            if cost > 0:
                policy = resolve_quota_policy()
                per_run_ceiling = PAID_STAGE1_MAX_CALLS_PER_RUN if policy.oddspapi_budget >= PAID_STAGE1_MIN_BUDGET else 18
                billable_calls = conn.execute(
                    """SELECT COUNT(*) FROM public.api_quota_ledger
                       WHERE provider=%s AND scan_id=%s AND cost_units > 0""",
                    (provider, run),
                ).fetchone()[0]
                if billable_calls >= min(cap, per_run_ceiling):
                    raise RuntimeError("Per-run request cap reached")

                snapshot = conn.execute(
                    """SELECT reported_count, reported_limit, created_at
                       FROM public.api_quota_ledger
                       WHERE provider=%s AND scan_id=%s AND endpoint=%s AND reported_count IS NOT NULL
                       ORDER BY created_at DESC LIMIT 1""",
                    (provider, run, "/account"),
                ).fetchone()
                if not snapshot:
                    raise RuntimeError("No provider quota snapshot in this scan")
                usage, limit, timestamp = snapshot

                legacy = conn.execute(
                    """SELECT consumed, reserved, safe_limit FROM public.quota_state
                       WHERE provider=%s AND quota_type='MONTHLY' AND %s BETWEEN period_start AND period_end
                       ORDER BY period_start DESC LIMIT 1 FOR UPDATE""",
                    (provider, now.date()),
                ).fetchone()
                if legacy:
                    consumed, held, safe_limit = legacy
                else:
                    consumed, held, safe_limit = 0, 0, 230

                since = conn.execute(
                    """SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger
                       WHERE provider=%s AND created_at >= %s""",
                    (provider, timestamp),
                ).fetchone()[0]
                monthly = conn.execute(
                    """SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger
                       WHERE provider=%s AND month_key=%s""",
                    (provider, month),
                ).fetchone()[0]

                is_settlement_call = endpoint == "/scores"
                effective_limit = (
                    min(policy.oddspapi_budget, int(limit))
                    if (policy.dynamic_env_active and int(limit) > 0)
                    else (policy.oddspapi_budget if policy.dynamic_env_active else int(limit))
                )
                effective_safe_limit = (
                    max(int(safe_limit), (effective_limit * policy.scanner_hard_stop_pct) // 100)
                    if policy.dynamic_env_active and effective_limit > ODDSPAPI_MONTHLY_LIMIT
                    else int(safe_limit)
                )
                if not quota_available(
                    usage, since, consumed, held, monthly, effective_limit, effective_safe_limit, cost,
                    is_settlement=is_settlement_call,
                ):
                    effective_used = max(usage + since + held, consumed + held, monthly)
                    raise OddsPapiQuotaStop("OddsPapi monthly safety cap reached", effective_used, effective_limit)

                if legacy:
                    conn.execute(
                        """UPDATE public.quota_state
                           SET consumed = GREATEST(consumed, %s) + %s, updated_at = clock_timestamp()
                           WHERE provider=%s AND quota_type='MONTHLY'
                             AND period_start = (
                               SELECT MAX(period_start) FROM public.quota_state
                               WHERE provider=%s AND quota_type='MONTHLY' AND %s BETWEEN period_start AND period_end
                             )""",
                        (usage + since, cost, provider, provider, now.date()),
                    )
        elif provider == "the_odds_api":
            policy = resolve_quota_policy()
            effective_cap = (
                monthly_cap
                if monthly_cap is not None
                else (
                    policy.the_odds_api_scanner_cap
                    if endpoint in THE_ODDS_API_ODDS_ENDPOINTS
                    else policy.the_odds_api_settlement_cap
                )
            )
            budget_limit = policy.the_odds_api_budget if policy.dynamic_env_active else THE_ODDS_API_MONTHLY_LIMIT
            if cost > 0:
                calls = conn.execute(
                    "SELECT COUNT(*) FROM public.api_quota_ledger WHERE provider=%s AND scan_id=%s AND cost_units > 0",
                    (provider, run),
                ).fetchone()[0]
                if calls >= cap:
                    raise TheOddsApiQuotaStop("The Odds API per-run request cap reached")

                monthly_used = conn.execute(
                    """SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger
                       WHERE provider=%s AND month_key=%s""",
                    (provider, month),
                ).fetchone()[0]
                latest_reported = conn.execute(
                    """SELECT reported_count, reported_limit FROM public.api_quota_ledger
                       WHERE provider=%s AND month_key=%s AND reported_count IS NOT NULL
                       ORDER BY created_at DESC LIMIT 1""",
                    (provider, month),
                ).fetchone()
                reported_used = int(latest_reported[0]) if latest_reported else 0

                if latest_reported and latest_reported[1] is not None and (
                    latest_reported[1] - reported_used < THE_ODDS_API_MIN_REMAINING
                ):
                    raise TheOddsApiQuotaStop("The Odds API remaining credits below 15")
                if not the_odds_api_quota_available(int(monthly_used), reported_used, cost, monthly_cap=effective_cap):
                    raise TheOddsApiQuotaStop(
                        f"The Odds API monthly safety cap reached ({effective_cap}/{budget_limit})"
                    )
        else:
            raise ValueError(f"Unsupported provider: {provider}")

        reservation = conn.execute(
            """INSERT INTO public.api_quota_ledger(provider, endpoint, month_key, scan_id, cost_units)
               VALUES (%s, %s, %s, %s, %s) RETURNING id""",
            (provider, endpoint, month, run, cost),
        ).fetchone()[0]
    if provider == "oddspapi" and cost > 0:
        before = max(usage + since + held, consumed + held, monthly)
        after = before + cost
        if any(before * 100 < limit * threshold <= after * 100 for threshold in (80, 85)):
            odds_papi_quota_alert(after, limit)
    return reservation


def _redact_error_body(text: str) -> str:
    cleaned = re.sub(r"apiKey=[^&\s\"']+", "apiKey=REDACTED", text or "")
    return cleaned[:220]


def _parse_int_header(headers: httpx.Headers, name: str) -> int | None:
    raw = headers.get(name)
    if raw is None:
        return None
    try:
        val = int(str(raw).strip())
        return val if val >= 0 else None
    except ValueError:
        return None


def request(
    conn,
    provider: str,
    endpoint: str,
    run,
    cap: int,
    params: dict,
    key: str,
    *,
    include_remaining=False,
    monthly_cap: int | None = None,
):
    if provider == "oddspapi":
        if endpoint not in ODDSPAPI_ALLOWED_ENDPOINTS:
            raise ValueError(f"OddsPapi endpoint is not permitted: {endpoint}")
        base, headers = "https://api.oddspapi.io/v4", {"Accept": "application/json"}
        req_params = {**params, "apiKey": key}
        cost = 0 if endpoint in ODDSPAPI_ZERO_COST_ENDPOINTS else 1
    elif provider == "the_odds_api" and endpoint in THE_ODDS_API_ODDS_ENDPOINTS:
        if params != THE_ODDS_API_ODDS_PARAMS:
            raise ValueError("The Odds API scanner requires one EU h2h market in decimal format")
        base, headers = "https://api.the-odds-api.com/v4", {"Accept": "application/json"}
        req_params = {**params, "apiKey": key}
        cost = 1
    elif provider == "the_odds_api" and THE_ODDS_API_SCORES_RE.fullmatch(endpoint):
        base, headers = "https://api.the-odds-api.com/v4", {"Accept": "application/json"}
        req_params = {**params, "apiKey": key}
        cost = 2
    elif provider == "the_odds_api" and (
        endpoint in THE_ODDS_API_ZERO_COST_ENDPOINTS or THE_ODDS_API_EVENTS_RE.fullmatch(endpoint)
    ):
        base, headers = "https://api.the-odds-api.com/v4", {"Accept": "application/json"}
        req_params = {**params, "apiKey": key}
        cost = 0
    else:
        raise ValueError(f"Provider endpoint is not permitted: {provider} {endpoint}")

    try:
        reservation = reserve(conn, provider, endpoint, run, cap, cost, monthly_cap=monthly_cap)
    except OddsPapiQuotaStop as exc:
        odds_papi_quota_alert(*exc.args[1:])
        raise
    try:
        response = httpx.get(
            base + endpoint,
            params=req_params,
            headers=headers,
            timeout=httpx.Timeout(45, connect=8),
            follow_redirects=False,
        )
    except httpx.HTTPError:
        raise RuntimeError(f"{provider} {endpoint} transport failure; reservation retained") from None

    reported_count = None
    reported_limit = None
    rem_hdr = None
    if provider == "the_odds_api":
        used_hdr = _parse_int_header(response.headers, "x-requests-used")
        rem_hdr = _parse_int_header(response.headers, "x-requests-remaining")
        if rem_hdr is not None:
            # Persist a remaining-only response too, so subsequent jobs share the buffer.
            reported_count = used_hdr if used_hdr is not None else max(0, THE_ODDS_API_MONTHLY_LIMIT - rem_hdr)
            reported_limit = reported_count + rem_hdr or None
            if reported_limit is None:  # Both headers can be zero on an exhausted account.
                reported_count = reported_limit = THE_ODDS_API_MONTHLY_LIMIT
        elif used_hdr is not None:
            reported_count, reported_limit = used_hdr, THE_ODDS_API_MONTHLY_LIMIT

    with conn.transaction():
        if reported_count is not None and reported_limit is not None:
            conn.execute(
                """UPDATE public.api_quota_ledger
                   SET http_status=%s, reported_count=%s, reported_limit=%s
                   WHERE id=%s""",
                (response.status_code, reported_count, reported_limit, reservation),
            )
        else:
            conn.execute(
                "UPDATE public.api_quota_ledger SET http_status=%s WHERE id=%s",
                (response.status_code, reservation),
            )
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if provider == "oddspapi":
        error = response.text.casefold() if response.status_code != 200 or isinstance(payload, dict) else ""
        if response.status_code in (402, 429) or re.search(
            r"request_limit_exceeded|(?:quota|request.limit).{0,40}(?:exceed|exhaust|reach)|(?:exhaust|exceed).{0,20}quota",
            error,
        ):
            raise OddsPapiUnavailable(f"OddsPapi quota/rate limit response (HTTP {response.status_code})")
        if endpoint == "/odds-by-tournaments" and response.status_code in (400, 422):
            raise OddsPapiUnavailable(f"OddsPapi rejected the configured tournament batch (HTTP {response.status_code})")
    if provider == "the_odds_api" and (response.status_code in (402, 429) or (
        isinstance(payload, dict) and payload.get("error_code") == "OUT_OF_USAGE_CREDITS"
    )):
        raise TheOddsApiQuotaStop(f"The Odds API quota/rate limit response (HTTP {response.status_code})")
    if response.status_code != 200:
        snippet = _redact_error_body(response.text)
        raise RuntimeError(f"{provider} {endpoint} HTTP {response.status_code}: {snippet}")
    if payload is None:
        raise RuntimeError(f"{provider} {endpoint} returned invalid JSON") from None
    return (payload, reservation, rem_hdr) if include_remaining else (payload, reservation)


class TheOddsApiProvider:
    """Adapt v4 EU h2h to the scanner's existing fixture and raw quote schema."""

    def __init__(self, key):
        self.key = key
        self.remaining = None

    def active_sport_keys(self, conn, run, cap) -> set[str] | None:
        """Zero-credit GET /v4/sports lookup to skip off-season / inactive leagues before spending credits."""
        payload, _ = request(conn, "the_odds_api", "/sports", run, cap, {}, self.key)
        if not isinstance(payload, list):
            return None
        return {
            item["key"]
            for item in payload
            if isinstance(item, dict) and item.get("active") is True and isinstance(item.get("key"), str)
        }

    def upcoming_events(
        self,
        conn,
        code: str,
        run,
        cap: int,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> list[dict]:
        """Zero-credit GET /v4/sports/{sport_key}/events returning in-window events for empty & dedup checks."""
        payload, _ = request(
            conn, "the_odds_api", f"/sports/{LEAGUES[code].sport_key}/events", run, cap, {}, self.key
        )
        if not isinstance(payload, list) or not payload:
            return []
        if start is None and end is None:
            return [e for e in payload if isinstance(e, dict)]
        matched: list[dict] = []
        for event in payload:
            if not isinstance(event, dict):
                continue
            raw_ts = event.get("commence_time")
            if not isinstance(raw_ts, str):
                continue
            try:
                ko = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
                if ko.tzinfo is None:
                    ko = ko.replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if (start is None or ko >= start) and (end is None or ko < end):
                matched.append(event)
        return matched

    def has_upcoming_events(
        self,
        conn,
        code: str,
        run,
        cap: int,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> bool:
        """Zero-credit GET /v4/sports/{sport_key}/events check to avoid spending 1 credit on idle leagues."""
        return len(self.upcoming_events(conn, code, run, cap, start=start, end=end)) > 0

    def fetch(self, conn, code, run, cap):
        if self.buffer_reached:
            raise TheOddsApiQuotaStop("The Odds API remaining credits below 15")
        payload, _, self.remaining = request(
            conn, "the_odds_api", f"/sports/{LEAGUES[code].sport_key}/odds", run, cap,
            THE_ODDS_API_ODDS_PARAMS, self.key, include_remaining=True,
            monthly_cap=resolve_quota_policy().the_odds_api_scanner_cap,
        )
        return self.normalize(code, payload)

    @property
    def buffer_reached(self):
        return self.remaining is not None and self.remaining < THE_ODDS_API_MIN_REMAINING

    @staticmethod
    def normalize(code, payload):
        if not isinstance(payload, list):
            raise RuntimeError("Unexpected The Odds API odds schema (expected list of fixtures)")
        league = LEAGUES[code]
        fixtures = []
        for event in payload:
            if not isinstance(event, dict) or event.get("sport_key") != league.sport_key:
                continue
            fid, start, home, away = (event.get(k) for k in ("id", "commence_time", "home_team", "away_team"))
            if not all(isinstance(v, str) and v.strip() for v in (fid, start, home, away)):
                continue
            sides = (home, "Draw", away)  # ML outcome IDs 101, 102, 103
            books = {}
            for book in event.get("bookmakers") or []:
                if not isinstance(book, dict):
                    continue
                raw_key = book.get("key")
                if not isinstance(raw_key, str) or not re.fullmatch(r"[a-z0-9_-]+", raw_key):
                    continue
                key = "betfair_exchange" if raw_key in ("betfair_ex_eu", "betfair_ex_uk") else raw_key
                for market in book.get("markets") or []:
                    if not isinstance(market, dict) or market.get("key") != "h2h":  # Never ingest lay odds.
                        continue
                    outcomes = {}
                    updated = market.get("last_update") or book.get("last_update")
                    for outcome in market.get("outcomes") or []:
                        if not isinstance(outcome, dict):
                            continue
                        name, price = outcome.get("name"), outcome.get("price")
                        if name not in sides or type(price) not in (int, float) or not isfinite(price) or price <= 1:
                            continue
                        outcomes[str(101 + sides.index(name))] = {"players": {"0": {
                            "price": price, "active": True, "bookmakerChangedAt": updated,
                        }}}
                    if outcomes:
                        books[key] = {"bookmakerIsActive": True, "suspended": False, "markets": {
                            "101": {"marketActive": True, "outcomes": outcomes},
                        }}
            fixtures.append(dict(fixtureId=fid, startTime=start, participant1Name=home, participant2Name=away,
                                 sportId=10, tournamentId=league.tournament, statusId=0, bookmakerOdds=books))
        return fixtures
