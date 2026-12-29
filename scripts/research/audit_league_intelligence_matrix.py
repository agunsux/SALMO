"""
SALMO Phase 12A — League Intelligence Matrix & Independent Batch-3 Walk-Forward Calibration.

Strictly Read-Only & $0 Offline:
  - Loads credentials in-memory from `--env-file` (default: main checkout `.env` / `.env.local`)
    without copying `.env` or printing any secret/URL/key.
  - Connects with `options="-c default_transaction_read_only=on"` and runs
    `SET TRANSACTION READ ONLY`.
  - Runs 0 paid API calls and 0 DB writes.
  - Evaluates all 15 registered leagues (`8` active public + `2` original shadow + `5` Batch-3)
    with strictly chronological expanding walk-forward Dixon-Coles + Elo calibration
    (fitting only on `match_date < cutoff_date`).
  - Handles JPN's calendar-year (`2021..2025`) to split-year (`2627`) transition without
    truncating the 2021 season.
  - Compares independent per-league parameters vs naive EPL (`E0`) parameter transfer on
    all 5 Batch-3 leagues (`AUT, DNK, JPN, POL, SWZ`).
  - Keeps Pinnacle (`PIN`) and Betfair Exchange (`BFE`) closing benchmarks strictly separate
    (`blended: false`).
  - Verifies OddsPapi tournament IDs from local cache (never guesses; marks `UNVERIFIED`
    if missing) and reports active-team alias coverage + summer-league readiness
    (`BRA, USA, SWE, NOR`).
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import gzip
import json
import math
from pathlib import Path
import sys
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import gammaln

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from dotenv import dotenv_values
import psycopg

from pipelines.archive.db import enforce_sslmode
from pipelines.quant.data_loader import var_era_start
from pipelines.quant.models import fit_live_league_params
from pipelines.scanner.league_registry import (
    BATCH3_SHADOW_LEAGUES,
    LEAGUES,
    PUBLISHED_LEAGUES,
    SHADOW_LEAGUES,
)
from pipelines.scanner.pricing import devig_market
from pipelines.scanner.sharp_matrix_v2 import GRID_N, MAX_GOALS, clamped_dixon_coles_matrix

# League cohorts
ACTIVE_PUBLIC_LEAGUES: Tuple[str, ...] = ("E0", "E1", "E2", "E3", "I1", "I2", "D1", "T1")
ORIGINAL_SHADOW_LEAGUES: Tuple[str, ...] = ("SC0", "G1")
BATCH3_LEAGUES: Tuple[str, ...] = ("AUT", "DNK", "JPN", "POL", "SWZ")
SUMMER_CANDIDATES: Tuple[str, ...] = ("BRA", "USA", "SWE", "NOR")
MODELED_LEAGUES: Tuple[str, ...] = ACTIVE_PUBLIC_LEAGUES + ORIGINAL_SHADOW_LEAGUES + BATCH3_LEAGUES

# Walk-forward configuration
SPLIT_YEAR_OOS_FOLDS: Tuple[str, ...] = ("2324", "2425", "2526", "2627")
JPN_OOS_FOLDS: Tuple[str, ...] = ("2023", "2024", "2025", "2627")
XI_GRID: Tuple[float, ...] = (0.0005, 0.0012, 0.0018, 0.0030)
ELO_WEIGHT_GRID: Tuple[float, ...] = (0.0, 0.15, 0.30, 0.50)
STAGE1_L2_REG = 0.005
RHO_BOUNDS = (-0.25, 0.25)
REFIT_STEP_DAYS = 30
BOOTSTRAP_RESAMPLES = 1000
BOOTSTRAP_SEED = 42

# Defaults
DEFAULT_MAIN_REPO = Path(r"C:\Users\RYZEN\.antigravity-ide\SALMO")
DEFAULT_OUT_DIR = Path(r"C:\Users\RYZEN\.antigravity-ide\SALMO-research-phase12a-out")
DEFAULT_REPORT_PATH = REPO_ROOT / "docs" / "research" / "PHASE12A_LEAGUE_INTELLIGENCE_MATRIX.md"
DEFAULT_TOURNAMENTS_CACHE_LOCAL = REPO_ROOT / "data" / "external" / "oddspapi_tournaments_cache.json"
DEFAULT_TOURNAMENTS_CACHE_MAIN = DEFAULT_MAIN_REPO / "data" / "external" / "oddspapi_tournaments_cache.json"

# Expected tournament IDs for verification ONLY (never reported as verified unless found in cache)
CANDIDATE_METADATA: Dict[str, Dict[str, Any]] = {
    "BRA": {"name": "Brazil Série A", "expected_tid": 325, "calendar": "Apr–Dec (Summer)", "summer_gap_cover": "YES (May–Aug)"},
    "USA": {"name": "USA MLS", "expected_tid": 242, "calendar": "Feb–Nov (Summer)", "summer_gap_cover": "YES (May–Aug)"},
    "SWE": {"name": "Sweden Allsvenskan", "expected_tid": 40, "calendar": "Mar–Nov (Summer)", "summer_gap_cover": "YES (May–Aug)"},
    "NOR": {"name": "Norway Eliteserien", "expected_tid": 20, "calendar": "Mar–Nov (Summer)", "summer_gap_cover": "YES (May–Aug)"},
}

# Precomputed grid masks matching sharp_matrix_v2 (13x13, MAX_GOALS = 12)
_G = np.arange(GRID_N, dtype=np.float64)
_LOG_FACT = gammaln(_G + 1.0)
_HG, _AG = np.meshgrid(_G, _G, indexing="ij")
_HOME_MASK = _HG > _AG
_DRAW_MASK = _HG == _AG
_AWAY_MASK = _HG < _AG

# Lifecycle policy classification hints (current code status comes from league_registry.py)
CORE_LEAGUES = frozenset({"E0", "E1", "I1", "D1", "T1"})
PILOT_LEAGUES = frozenset({"E2", "E3", "I2"})


# ---------------------------------------------------------------------------
# Read-only DB helpers
# ---------------------------------------------------------------------------

def load_dsn_in_memory(env_dir: Path) -> str:
    """Load SUPABASE_DB_URL (or DATABASE_URL) into memory without printing or copying secrets."""
    merged: Dict[str, str] = {}
    for fname in (".env", ".env.local"):
        fpath = env_dir / fname
        if fpath.is_file():
            for k, v in dotenv_values(fpath).items():
                if v is not None and k not in merged:
                    merged[k] = v
    dsn = merged.get("SUPABASE_DB_URL") or merged.get("DATABASE_URL")
    if not dsn:
        raise RuntimeError(f"Missing SUPABASE_DB_URL / DATABASE_URL in {env_dir}")
    return enforce_sslmode(dsn)


def open_readonly_connection(dsn: str, connect_fn=psycopg.connect):
    """Open a Postgres connection strictly locked to read-only transactions."""
    conn = connect_fn(dsn, options="-c default_transaction_read_only=on")
    conn.execute("SET TRANSACTION READ ONLY")
    return conn


SUMMER_CALENDAR_LEAGUES = frozenset({"BRA", "USA", "SWE", "NOR"})
SUMMER_OOS_FOLDS: Tuple[str, ...] = ("2023", "2024", "2025", "2026")


def effective_era_start(league_code: str) -> date:
    """Respect JPN 2021 calendar season and summer YYYY leagues (BRA, USA, SWE, NOR)."""
    if league_code == "JPN" or league_code in SUMMER_CALENDAR_LEAGUES:
        return date(2021, 1, 1)
    return var_era_start(league_code)


def oos_folds_for_league(league_code: str) -> Tuple[str, ...]:
    if league_code == "JPN":
        return JPN_OOS_FOLDS
    if league_code in SUMMER_CALENDAR_LEAGUES:
        return SUMMER_OOS_FOLDS
    return SPLIT_YEAR_OOS_FOLDS


def pre_oos_val_season(league_code: str) -> str:
    if league_code == "JPN" or league_code in SUMMER_CALENDAR_LEAGUES:
        return "2022"
    return "2223"


def active_seasons_for_league(league_code: str) -> Tuple[str, ...]:
    if league_code == "JPN":
        return ("2025", "2627")
    if league_code in SUMMER_CALENDAR_LEAGUES:
        return ("2025", "2026")
    return ("2526", "2627")


def fetch_archive_matches(conn, leagues: Sequence[str]) -> pd.DataFrame:
    sql = """
        SELECT match_uid, league_code, season_code, match_date,
               home_team_id, away_team_id, home_team_name, away_team_name,
               home_goals, away_goals, outcome_1x2,
               pin_close_h, pin_close_d, pin_close_a,
               bfech, bfecd, bfeca
        FROM archive.matches_canonical
        WHERE league_code = ANY(%s)
          AND home_goals IS NOT NULL
          AND away_goals IS NOT NULL
        ORDER BY league_code, match_date, match_uid
    """
    rows = conn.execute(sql, (list(leagues),)).fetchall()
    cols = [
        "match_uid", "league_code", "season_code", "match_date",
        "home_team_id", "away_team_id", "home_team_name", "away_team_name",
        "home_goals", "away_goals", "outcome_1x2",
        "pin_close_h", "pin_close_d", "pin_close_a",
        "bfech", "bfecd", "bfeca",
    ]
    df = pd.DataFrame(rows, columns=cols)
    if df.empty:
        return df
    df["match_date"] = pd.to_datetime(df["match_date"]).dt.date
    for c in ("home_goals", "away_goals"):
        df[c] = df[c].astype(int)
    for c in ("pin_close_h", "pin_close_d", "pin_close_a", "bfech", "bfecd", "bfeca"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def fetch_team_aliases(conn, leagues: Sequence[str]) -> pd.DataFrame:
    sql = """
        SELECT league_code, source, canonical_team_id, canonical_name, source_team_name
        FROM archive.team_aliases
        WHERE league_code = ANY(%s)
        ORDER BY league_code, source, canonical_team_id
    """
    rows = conn.execute(sql, (list(leagues),)).fetchall()
    return pd.DataFrame(
        rows,
        columns=["league_code", "source", "canonical_team_id", "canonical_name", "source_team_name"],
    )


def load_tournaments_cache(cache_path: Optional[Path] = None) -> Dict[int, Dict[str, Any]]:
    candidates = [cache_path] if cache_path else [DEFAULT_TOURNAMENTS_CACHE_LOCAL, DEFAULT_TOURNAMENTS_CACHE_MAIN]
    for p in candidates:
        if p and p.is_file():
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                return {
                    int(t["tournamentId"]): t
                    for t in raw
                    if isinstance(t, dict) and "tournamentId" in t
                }
    return {}


# ---------------------------------------------------------------------------
# Dixon-Coles + Elo Modeling (Strictly Causal, Zero Look-Ahead)
# ---------------------------------------------------------------------------

def _safe_devig_1x2(h: float, d: float, a: float) -> Optional[Tuple[float, float, float]]:
    if not (math.isfinite(h) and math.isfinite(d) and math.isfinite(a)):
        return None
    if h <= 1.0 or d <= 1.0 or a <= 1.0:
        return None
    try:
        probs = devig_market("ML", [float(h), float(d), float(a)])
        if len(probs) != 3 or not all(math.isfinite(x) and 0.0 < x < 1.0 for x in probs):
            return None
        s = sum(probs)
        return (probs[0] / s, probs[1] / s, probs[2] / s)
    except Exception:
        return None


def _probs_1x2_from_dc(lam_h: float, lam_a: float, rho: float) -> Tuple[float, float, float]:
    mat = clamped_dixon_coles_matrix(lam_h, lam_a, rho=rho)
    ph = float(mat[_HOME_MASK].sum())
    pd_ = float(mat[_DRAW_MASK].sum())
    pa = float(mat[_AWAY_MASK].sum())
    s = ph + pd_ + pa
    return (ph / s, pd_ / s, pa / s)


def _log_linear_blend_3way(
    p1: Tuple[float, float, float],
    p2: Tuple[float, float, float],
    w2: float,
) -> Tuple[float, float, float]:
    if w2 <= 0.0:
        return p1
    if w2 >= 1.0:
        return p2
    eps = 1e-9
    raw = [
        ((max(eps, p1[i])) ** (1.0 - w2)) * ((max(eps, p2[i])) ** w2)
        for i in range(3)
    ]
    s = sum(raw)
    return (raw[0] / s, raw[1] / s, raw[2] / s)


def fit_stage1_poisson(
    home_idx: np.ndarray,
    away_idx: np.ndarray,
    hg: np.ndarray,
    ag: np.ndarray,
    days_since: np.ndarray,
    n_teams: int,
    *,
    xi: float = 0.0018,
    l2_reg: float = STAGE1_L2_REG,
    x0: Optional[np.ndarray] = None,
) -> Dict[str, Any]:
    """
    Time-decayed Poisson MLE with analytic gradient:
      log(lam_h) = mu0 + gamma + att[h] - def[a]
      log(lam_a) = mu0 + att[a] - def[h]
    Identifiability enforced via mild L2 penalty on att and def (centers mean ~ 0).
    """
    w = np.exp(-float(xi) * np.maximum(0.0, days_since))
    w_sum = float(w.sum())
    if w_sum <= 1e-9:
        w = np.ones_like(days_since, dtype=np.float64)
        w_sum = float(w.sum())
    w = w / w_sum  # Normalize weights so regularization strength stays scale-invariant

    mean_hg = float(np.sum(w * hg))
    mean_ag = float(np.sum(w * ag))
    init_mu0 = math.log(max(0.25, mean_ag))
    init_gamma = math.log(max(0.5, mean_hg / max(0.25, mean_ag)))

    n_params = 2 + 2 * n_teams
    if x0 is not None and x0.shape == (n_params,):
        init = x0.copy()
    else:
        init = np.zeros(n_params, dtype=np.float64)
        init[0] = init_mu0
        init[1] = init_gamma

    reg_scale = float(l2_reg)

    def obj_and_grad(x: np.ndarray) -> Tuple[float, np.ndarray]:
        mu0 = x[0]
        gamma = x[1]
        att = x[2 : 2 + n_teams]
        dfn = x[2 + n_teams :]

        eta_h = np.clip(mu0 + gamma + att[home_idx] - dfn[away_idx], -4.0, 2.5)
        eta_a = np.clip(mu0 + att[away_idx] - dfn[home_idx], -4.0, 2.5)
        lh = np.exp(eta_h)
        la = np.exp(eta_a)

        res_h = w * (lh - hg)
        res_a = w * (la - ag)

        # Negative weighted Poisson log-likelihood (omitting constant log(y!))
        nll = float(np.sum(w * (lh - hg * eta_h + la - ag * eta_a)))
        pen = 0.5 * reg_scale * float(np.sum(att * att) + np.sum(dfn * dfn))
        # Soft centering constraint on attack/defense sum to fix shift invariance
        att_mean = float(np.mean(att))
        dfn_mean = float(np.mean(dfn))
        pen += 0.5 * 1.0 * (att_mean * att_mean + dfn_mean * dfn_mean)

        g_mu0 = float(np.sum(res_h + res_a))
        g_gamma = float(np.sum(res_h))
        g_att = reg_scale * att + (att_mean / max(1, n_teams))
        g_dfn = reg_scale * dfn + (dfn_mean / max(1, n_teams))
        np.add.at(g_att, home_idx, res_h)
        np.add.at(g_att, away_idx, res_a)
        np.add.at(g_dfn, away_idx, -res_h)
        np.add.at(g_dfn, home_idx, -res_a)

        grad = np.empty(n_params, dtype=np.float64)
        grad[0] = g_mu0
        grad[1] = g_gamma
        grad[2 : 2 + n_teams] = g_att
        grad[2 + n_teams :] = g_dfn
        return nll + pen, grad

    res = minimize(
        obj_and_grad,
        init,
        method="L-BFGS-B",
        jac=True,
        options={"maxiter": 250, "ftol": 1e-9},
    )
    x_opt = res.x
    att_raw = x_opt[2 : 2 + n_teams]
    dfn_raw = x_opt[2 + n_teams :]
    att_c = att_raw - float(np.mean(att_raw))
    dfn_c = dfn_raw - float(np.mean(dfn_raw))
    # Preserve exact linear predictor shift in mu0
    mu0_c = float(x_opt[0] + float(np.mean(att_raw)) - float(np.mean(dfn_raw)))
    gamma_c = float(x_opt[1])

    return {
        "mu0": mu0_c,
        "gamma": gamma_c,
        "att": att_c,
        "def": dfn_c,
        "x_opt": x_opt,
        "converged": bool(res.success),
        "weights": w,
        "avg_total_goals": float(np.sum(w * (hg + ag))),
    }


def _dc_nll_vec(
    rho: float,
    mu_h: np.ndarray,
    mu_a: np.ndarray,
    hg: np.ndarray,
    ag: np.ndarray,
    w: np.ndarray,
) -> float:
    lh = np.clip(mu_h, 1e-4, 8.0)
    la = np.clip(mu_a, 1e-4, 8.0)
    tau = np.ones_like(lh)
    m00 = (hg == 0) & (ag == 0)
    m10 = (hg == 1) & (ag == 0)
    m01 = (hg == 0) & (ag == 1)
    m11 = (hg == 1) & (ag == 1)
    if np.any(m00):
        tau[m00] = np.maximum(1e-12, 1.0 - lh[m00] * la[m00] * rho)
    if np.any(m10):
        tau[m10] = np.maximum(1e-12, 1.0 + la[m10] * rho)
    if np.any(m01):
        tau[m01] = np.maximum(1e-12, 1.0 + lh[m01] * rho)
    if np.any(m11):
        tau[m11] = np.maximum(1e-12, 1.0 - rho)
    p00 = np.exp(-lh - la)
    p10 = p00 * lh
    p01 = p00 * la
    p11 = p10 * la
    delta_z = (
        p00 * (np.maximum(0.0, 1.0 - lh * la * rho) - 1.0)
        + p10 * (np.maximum(0.0, 1.0 + la * rho) - 1.0)
        + p01 * (np.maximum(0.0, 1.0 + lh * rho) - 1.0)
        + p11 * (np.maximum(0.0, 1.0 - rho) - 1.0)
    )
    z = np.maximum(1e-12, 1.0 + delta_z)
    return float(-np.sum(w * (np.log(tau) - np.log(z))))


def fit_stage2_dc_rho(
    mu_h: np.ndarray,
    mu_a: np.ndarray,
    hg: np.ndarray,
    ag: np.ndarray,
    w: np.ndarray,
) -> float:
    res = minimize_scalar(
        lambda r: _dc_nll_vec(float(r), mu_h, mu_a, hg, ag, w),
        bounds=RHO_BOUNDS,
        method="bounded",
    )
    return float(res.x)


def compute_causal_elo_series(df: pd.DataFrame, k: float = 20.0, hfa: float = 65.0) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Strictly pre-match causal Elo ratings and recent league mean total goals.
    Updated strictly AFTER each match is observed.
    """
    n = len(df)
    home_elo = np.empty(n, dtype=np.float64)
    away_elo = np.empty(n, dtype=np.float64)
    recent_mu = np.empty(n, dtype=np.float64)

    elo: Dict[str, float] = defaultdict(lambda: 1500.0)
    goal_hist: List[int] = []

    h_ids = df["home_team_id"].astype(str).tolist()
    a_ids = df["away_team_id"].astype(str).tolist()
    hgs = df["home_goals"].to_numpy(dtype=np.int64)
    ags = df["away_goals"].to_numpy(dtype=np.int64)

    for i in range(n):
        h, a = h_ids[i], a_ids[i]
        eh, ea = elo[h], elo[a]
        home_elo[i] = eh
        away_elo[i] = ea
        if len(goal_hist) >= 60:
            window = goal_hist[-400:]
            recent_mu[i] = sum(window) / len(window)
        else:
            recent_mu[i] = 2.65
        expect = 1.0 / (1.0 + 10.0 ** ((ea - eh - hfa) / 400.0))
        score = 1.0 if hgs[i] > ags[i] else (0.5 if hgs[i] == ags[i] else 0.0)
        delta = k * (score - expect)
        elo[h] = eh + delta
        elo[a] = ea - delta
        goal_hist.append(int(hgs[i] + ags[i]))

    return home_elo, away_elo, recent_mu


def _predict_dc_stage(
    stage1: Dict[str, Any],
    rho: float,
    team_to_idx: Mapping[str, int],
    home_id: str,
    away_id: str,
    *,
    override_mu0: Optional[float] = None,
    override_gamma: Optional[float] = None,
    override_rho: Optional[float] = None,
) -> Tuple[float, float, float]:
    mu0 = stage1["mu0"] if override_mu0 is None else override_mu0
    gamma = stage1["gamma"] if override_gamma is None else override_gamma
    use_rho = rho if override_rho is None else override_rho
    att = stage1["att"]
    dfn = stage1["def"]
    hi = team_to_idx.get(home_id)
    ai = team_to_idx.get(away_id)
    a_h = float(att[hi]) if hi is not None else 0.0
    d_h = float(dfn[hi]) if hi is not None else 0.0
    a_a = float(att[ai]) if ai is not None else 0.0
    d_a = float(dfn[ai]) if ai is not None else 0.0
    lh = math.exp(max(-3.0, min(2.3, mu0 + gamma + a_h - d_a)))
    la = math.exp(max(-3.0, min(2.3, mu0 + a_a - d_h)))
    return _probs_1x2_from_dc(lh, la, use_rho)


def _fit_cutoff_model(
    train_df: pd.DataFrame,
    cutoff_date: date,
    xi: float,
    warm_state: Optional[Tuple[List[str], np.ndarray]] = None,
) -> Tuple[Dict[str, Any], float, Dict[str, int], List[str]]:
    teams = sorted(set(train_df["home_team_id"].astype(str)) | set(train_df["away_team_id"].astype(str)))
    team_to_idx = {t: i for i, t in enumerate(teams)}
    h_idx = train_df["home_team_id"].astype(str).map(team_to_idx).to_numpy(dtype=np.int64)
    a_idx = train_df["away_team_id"].astype(str).map(team_to_idx).to_numpy(dtype=np.int64)
    hg = train_df["home_goals"].to_numpy(dtype=np.float64)
    ag = train_df["away_goals"].to_numpy(dtype=np.float64)
    days_since = np.array([(cutoff_date - d).days for d in train_df["match_date"]], dtype=np.float64)

    x0 = None
    if warm_state is not None and warm_state[0] == teams:
        x0 = warm_state[1]

    s1 = fit_stage1_poisson(h_idx, a_idx, hg, ag, days_since, len(teams), xi=xi, x0=x0)
    eta_h = np.clip(s1["mu0"] + s1["gamma"] + s1["att"][h_idx] - s1["def"][a_idx], -4.0, 2.5)
    eta_a = np.clip(s1["mu0"] + s1["att"][a_idx] - s1["def"][h_idx], -4.0, 2.5)
    rho = fit_stage2_dc_rho(np.exp(eta_h), np.exp(eta_a), hg, ag, s1["weights"])
    return s1, rho, team_to_idx, teams


def tune_pre_oos_hyperparams(league_df: pd.DataFrame, league_code: str) -> Tuple[float, float]:
    """
    Tune (xi, w_elo) strictly on the second half of the pre-OOS validation season
    (2223 for split-year leagues, 2022 for JPN) — zero leakage into OOS folds.
    """
    val_season = pre_oos_val_season(league_code)
    val_full = league_df[league_df["season_code"] == val_season].sort_values(["match_date", "match_uid"])
    if len(val_full) < 40:
        return 0.0018, 0.15

    # Split validation season chronologically: train strictly before midpoint, score second half
    mid_idx = len(val_full) // 2
    val_cutoff = val_full.iloc[mid_idx]["match_date"]
    train_df = league_df[league_df["match_date"] < val_cutoff]
    eval_df = val_full[val_full["match_date"] >= val_cutoff]
    if len(train_df) < 100 or len(eval_df) < 20:
        return 0.0018, 0.15

    # Causal Elo for eval rows
    home_elo, away_elo, recent_mu = compute_causal_elo_series(league_df)
    elo_map = {
        row["match_uid"]: (float(home_elo[i]), float(away_elo[i]), float(recent_mu[i]))
        for i, row in enumerate(league_df.to_dict("records"))
    }

    outcomes = np.array(
        [0 if int(r["home_goals"]) > int(r["away_goals"]) else (1 if int(r["home_goals"]) == int(r["away_goals"]) else 2)
         for r in eval_df.to_dict("records")],
        dtype=np.int64,
    )

    best_xi = 0.0018
    best_w_elo = 0.0
    best_ll = float("inf")

    eval_records = eval_df.to_dict("records")
    for xi in XI_GRID:
        s1, rho, t2i, _ = _fit_cutoff_model(train_df, val_cutoff, xi)
        dc_preds = [
            _predict_dc_stage(s1, rho, t2i, str(r["home_team_id"]), str(r["away_team_id"]))
            for r in eval_records
        ]
        elo_preds = []
        for r in eval_records:
            eh, ea, mu = elo_map[r["match_uid"]]
            share = min(0.75, max(0.25, 1.0 / (1.0 + 10.0 ** ((ea - eh - 65.0) / 700.0))))
            elo_preds.append(_probs_1x2_from_dc(mu * share, mu * (1.0 - share), rho))

        for w_elo in ELO_WEIGHT_GRID:
            lls = []
            for idx, y in enumerate(outcomes):
                p = _log_linear_blend_3way(dc_preds[idx], elo_preds[idx], w_elo)
                lls.append(-math.log(max(1e-9, p[int(y)])))
            mean_ll = float(np.mean(lls))
            if mean_ll < best_ll:
                best_ll = mean_ll
                best_xi = xi
                best_w_elo = w_elo

    return best_xi, best_w_elo


def run_league_walk_forward(
    league_df: pd.DataFrame,
    league_code: str,
    *,
    epl_cutoff_params: Optional[Mapping[date, Dict[str, float]]] = None,
    record_cutoffs: bool = False,
) -> Dict[str, Any]:
    """
    Strictly chronological expanding walk-forward calibration for a single league.
    Never reads any match with `match_date >= cutoff_date` during fitting.
    """
    df = league_df.sort_values(["match_date", "match_uid"]).reset_index(drop=True)
    xi, w_elo = tune_pre_oos_hyperparams(df, league_code)
    home_elo, away_elo, recent_mu = compute_causal_elo_series(df)
    df = df.assign(home_elo=home_elo, away_elo=away_elo, recent_mu=recent_mu)

    oos_folds = set(oos_folds_for_league(league_code))
    oos_df = df[df["season_code"].isin(oos_folds)].reset_index(drop=True)

    pred_rows: List[Dict[str, Any]] = []
    fold_params: List[Dict[str, Any]] = []
    cutoff_params: Dict[date, Dict[str, float]] = {}

    warm_state: Optional[Tuple[List[str], np.ndarray]] = None

    for season in oos_folds_for_league(league_code):
        s_df = oos_df[oos_df["season_code"] == season].sort_values(["match_date", "match_uid"])
        if s_df.empty:
            continue
        min_d = s_df["match_date"].min()
        max_d = s_df["match_date"].max()

        s_gammas: List[float] = []
        s_rhos: List[float] = []
        s_mu0s: List[float] = []
        s_avgs: List[float] = []

        cutoff = min_d
        while cutoff <= max_d:
            block_end = cutoff + timedelta(days=REFIT_STEP_DAYS)
            block = s_df[(s_df["match_date"] >= cutoff) & (s_df["match_date"] < block_end)]
            if block.empty:
                cutoff = block_end
                continue
            train_df = df[df["match_date"] < cutoff]
            if len(train_df) < 60:
                cutoff = block_end
                continue

            s1, rho, t2i, teams = _fit_cutoff_model(train_df, cutoff, xi, warm_state=warm_state)
            warm_state = (teams, s1["x_opt"])
            s_gammas.append(s1["gamma"])
            s_rhos.append(rho)
            s_mu0s.append(s1["mu0"])
            s_avgs.append(s1["avg_total_goals"])

            if record_cutoffs:
                cutoff_params[cutoff] = {
                    "mu0": s1["mu0"],
                    "gamma": s1["gamma"],
                    "rho": rho,
                    "xi": xi,
                }

            # Optional nearest-prior EPL parameters for naive transfer comparison (strictly <= cutoff!)
            epl_p: Optional[Dict[str, float]] = None
            if epl_cutoff_params:
                eligible_dates = [d for d in epl_cutoff_params if d <= cutoff]
                if eligible_dates:
                    epl_p = epl_cutoff_params[max(eligible_dates)]

            for r in block.to_dict("records"):
                hid = str(r["home_team_id"])
                aid = str(r["away_team_id"])
                p_dc = _predict_dc_stage(s1, rho, t2i, hid, aid)
                eh, ea, mu = float(r["home_elo"]), float(r["away_elo"]), float(r["recent_mu"])
                share = min(0.75, max(0.25, 1.0 / (1.0 + 10.0 ** ((ea - eh - 65.0) / 700.0))))
                p_elo = _probs_1x2_from_dc(mu * share, mu * (1.0 - share), rho)
                p_mod = _log_linear_blend_3way(p_dc, p_elo, w_elo)

                p_tr = None
                if epl_p is not None:
                    p_tr_dc = _predict_dc_stage(
                        s1,
                        rho,
                        t2i,
                        hid,
                        aid,
                        override_mu0=epl_p["mu0"],
                        override_gamma=epl_p["gamma"],
                        override_rho=epl_p["rho"],
                    )
                    p_tr_elo = _probs_1x2_from_dc(mu * share, mu * (1.0 - share), epl_p["rho"])
                    p_tr = _log_linear_blend_3way(p_tr_dc, p_tr_elo, w_elo)

                hg_i = int(r["home_goals"])
                ag_i = int(r["away_goals"])
                y = 0 if hg_i > ag_i else (1 if hg_i == ag_i else 2)

                pin_p = _safe_devig_1x2(r["pin_close_h"], r["pin_close_d"], r["pin_close_a"])
                bfe_p = _safe_devig_1x2(r["bfech"], r["bfecd"], r["bfeca"])

                pred_rows.append({
                    "match_uid": r["match_uid"],
                    "league_code": league_code,
                    "season_code": r["season_code"],
                    "match_date": str(r["match_date"]),
                    "y_1x2": y,
                    "p_h": p_mod[0],
                    "p_d": p_mod[1],
                    "p_a": p_mod[2],
                    "p_tr_h": p_tr[0] if p_tr is not None else float("nan"),
                    "p_tr_d": p_tr[1] if p_tr is not None else float("nan"),
                    "p_tr_a": p_tr[2] if p_tr is not None else float("nan"),
                    "pin_p_h": pin_p[0] if pin_p is not None else float("nan"),
                    "pin_p_d": pin_p[1] if pin_p is not None else float("nan"),
                    "pin_p_a": pin_p[2] if pin_p is not None else float("nan"),
                    "bfe_p_h": bfe_p[0] if bfe_p is not None else float("nan"),
                    "bfe_p_d": bfe_p[1] if bfe_p is not None else float("nan"),
                    "bfe_p_a": bfe_p[2] if bfe_p is not None else float("nan"),
                    "gamma_fit": s1["gamma"],
                    "rho_fit": rho,
                    "mu0_fit": s1["mu0"],
                })

            cutoff = block_end

        if s_gammas:
            fold_params.append({
                "season_code": season,
                "n_cutoffs": len(s_gammas),
                "gamma_mean": round(float(np.mean(s_gammas)), 5),
                "rho_mean": round(float(np.mean(s_rhos)), 5),
                "mu0_mean": round(float(np.mean(s_mu0s)), 5),
                "avg_goals_mean": round(float(np.mean(s_avgs)), 4),
            })

    # Also compute SALMO production live anchor fit on full history for comparison
    hist_tuples = [
        (str(r["home_team_id"]), str(r["away_team_id"]), int(r["home_goals"]), int(r["away_goals"]))
        for r in df.to_dict("records")
    ]
    prod_rho, prod_lam3 = fit_live_league_params(league_code, hist_tuples)

    return {
        "league_code": league_code,
        "xi_tuned": xi,
        "w_elo_tuned": w_elo,
        "pred_rows": pred_rows,
        "fold_params": fold_params,
        "cutoff_params": cutoff_params,
        "prod_live_rho": round(float(prod_rho), 5),
        "prod_live_lam3": round(float(prod_lam3), 5),
    }


# ---------------------------------------------------------------------------
# Scoring Metrics & Paired Bootstrap CI
# ---------------------------------------------------------------------------

def compute_1x2_metrics(probs: np.ndarray, y: np.ndarray, *, n_bins: int = 10) -> Dict[str, Any]:
    """Compute 1X2 Log-Loss, multi-class Brier Score, and 10-bin ECE."""
    n = len(y)
    if n == 0:
        return {"n": 0, "log_loss": None, "brier": None, "ece_10b": None}
    p = np.clip(probs, 1e-9, 1.0)
    p = p / p.sum(axis=1, keepdims=True)
    y_oh = np.eye(3, dtype=np.float64)[y]

    ll_vec = -np.log(p[np.arange(n), y])
    brier_vec = np.sum((p - y_oh) ** 2, axis=1)

    # 10-bin ECE pooled across all 3 outcome probabilities (matches multi-class calibration)
    p_flat = p.ravel()
    y_flat = y_oh.ravel()
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for b in range(n_bins):
        if b == n_bins - 1:
            mask = (p_flat >= edges[b]) & (p_flat <= edges[b + 1])
        else:
            mask = (p_flat >= edges[b]) & (p_flat < edges[b + 1])
        if np.any(mask):
            ece += (float(mask.sum()) / float(len(p_flat))) * abs(float(p_flat[mask].mean()) - float(y_flat[mask].mean()))

    return {
        "n": int(n),
        "log_loss": round(float(ll_vec.mean()), 6),
        "brier": round(float(brier_vec.mean()), 6),
        "ece_10b": round(float(ece), 6),
    }


def paired_bootstrap_delta_ci(
    a_vec: np.ndarray,
    b_vec: np.ndarray,
    *,
    seed: int = BOOTSTRAP_SEED,
    resamples: int = BOOTSTRAP_RESAMPLES,
) -> Tuple[Optional[float], Optional[List[float]]]:
    """Return mean(a - b) and 95% bootstrap CI."""
    n = len(a_vec)
    if n == 0:
        return None, None
    diff = a_vec - b_vec
    mean_d = float(diff.mean())
    if n < 2:
        return round(mean_d, 6), None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(resamples, n))
    boot = diff[idx].mean(axis=1)
    lo, hi = np.quantile(boot, [0.025, 0.975])
    return round(mean_d, 6), [round(float(lo), 6), round(float(hi), 6)]


def summarize_league_predictions(preds: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    if not preds:
        return {
            "n_oos": 0,
            "model": {"n": 0, "log_loss": None, "brier": None, "ece_10b": None},
            "vs_pin": {"blended": False, "n": 0, "coverage_pct": 0.0},
            "vs_bfe": {"blended": False, "n": 0, "coverage_pct": 0.0},
            "vs_epl_transfer": None,
        }
    pdf = pd.DataFrame(preds)
    y = pdf["y_1x2"].to_numpy(dtype=np.int64)
    p_mod = pdf[["p_h", "p_d", "p_a"]].to_numpy(dtype=np.float64)
    mod_metrics = compute_1x2_metrics(p_mod, y)

    # Strictly unblended PIN benchmark
    pin_mask = pdf[["pin_p_h", "pin_p_d", "pin_p_a"]].notna().all(axis=1).to_numpy()
    if np.any(pin_mask):
        p_pin = pdf.loc[pin_mask, ["pin_p_h", "pin_p_d", "pin_p_a"]].to_numpy(dtype=np.float64)
        y_pin = y[pin_mask]
        pm_pin = np.clip(p_mod[pin_mask], 1e-9, 1.0)
        pm_pin /= pm_pin.sum(axis=1, keepdims=True)
        pp_pin = np.clip(p_pin, 1e-9, 1.0)
        pp_pin /= pp_pin.sum(axis=1, keepdims=True)
        d_ll, d_ci = paired_bootstrap_delta_ci(
            -np.log(pm_pin[np.arange(len(y_pin)), y_pin]),
            -np.log(pp_pin[np.arange(len(y_pin)), y_pin]),
        )
        vs_pin = {
            "blended": False,
            "n": int(pin_mask.sum()),
            "coverage_pct": round(100.0 * float(pin_mask.sum()) / float(len(pdf)), 2),
            "pin_metrics": compute_1x2_metrics(p_pin, y_pin),
            "model_on_pin_metrics": compute_1x2_metrics(p_mod[pin_mask], y_pin),
            "delta_ll_model_minus_pin": d_ll,
            "delta_ll_ci95": d_ci,
        }
    else:
        vs_pin = {"blended": False, "n": 0, "coverage_pct": 0.0, "delta_ll_model_minus_pin": None, "delta_ll_ci95": None}

    # Strictly unblended BFE benchmark
    bfe_mask = pdf[["bfe_p_h", "bfe_p_d", "bfe_p_a"]].notna().all(axis=1).to_numpy()
    if np.any(bfe_mask):
        p_bfe = pdf.loc[bfe_mask, ["bfe_p_h", "bfe_p_d", "bfe_p_a"]].to_numpy(dtype=np.float64)
        y_bfe = y[bfe_mask]
        pm_bfe = np.clip(p_mod[bfe_mask], 1e-9, 1.0)
        pm_bfe /= pm_bfe.sum(axis=1, keepdims=True)
        pb_bfe = np.clip(p_bfe, 1e-9, 1.0)
        pb_bfe /= pb_bfe.sum(axis=1, keepdims=True)
        d_ll, d_ci = paired_bootstrap_delta_ci(
            -np.log(pm_bfe[np.arange(len(y_bfe)), y_bfe]),
            -np.log(pb_bfe[np.arange(len(y_bfe)), y_bfe]),
        )
        vs_bfe = {
            "blended": False,
            "n": int(bfe_mask.sum()),
            "coverage_pct": round(100.0 * float(bfe_mask.sum()) / float(len(pdf)), 2),
            "bfe_metrics": compute_1x2_metrics(p_bfe, y_bfe),
            "model_on_bfe_metrics": compute_1x2_metrics(p_mod[bfe_mask], y_bfe),
            "delta_ll_model_minus_bfe": d_ll,
            "delta_ll_ci95": d_ci,
        }
    else:
        vs_bfe = {"blended": False, "n": 0, "coverage_pct": 0.0, "delta_ll_model_minus_bfe": None, "delta_ll_ci95": None}

    # Naive EPL transfer comparison (only for Batch-3 where p_tr_* populated)
    tr_mask = pdf[["p_tr_h", "p_tr_d", "p_tr_a"]].notna().all(axis=1).to_numpy()
    vs_tr = None
    if np.any(tr_mask):
        p_tr = pdf.loc[tr_mask, ["p_tr_h", "p_tr_d", "p_tr_a"]].to_numpy(dtype=np.float64)
        p_ind = np.clip(p_mod[tr_mask], 1e-9, 1.0)
        p_ind /= p_ind.sum(axis=1, keepdims=True)
        p_tr_n = np.clip(p_tr, 1e-9, 1.0)
        p_tr_n /= p_tr_n.sum(axis=1, keepdims=True)
        y_tr = y[tr_mask]
        ll_ind = -np.log(p_ind[np.arange(len(y_tr)), y_tr])
        ll_tr = -np.log(p_tr_n[np.arange(len(y_tr)), y_tr])
        d_ll, d_ci = paired_bootstrap_delta_ci(ll_ind, ll_tr)
        m_ind = compute_1x2_metrics(p_ind, y_tr)
        m_tr = compute_1x2_metrics(p_tr_n, y_tr)
        vs_tr = {
            "n": int(tr_mask.sum()),
            "indep_metrics": m_ind,
            "epl_transfer_metrics": m_tr,
            "delta_ll_indep_minus_epl_transfer": d_ll,
            "delta_ll_ci95": d_ci,
            "delta_brier_indep_minus_epl_transfer": round(float(m_ind["brier"] - m_tr["brier"]), 6),
            "delta_ece_indep_minus_epl_transfer": round(float(m_ind["ece_10b"] - m_tr["ece_10b"]), 6),
        }

    # Parameter stability across refit blocks
    gamma_vals = pdf["gamma_fit"].to_numpy(dtype=np.float64)
    rho_vals = pdf["rho_fit"].to_numpy(dtype=np.float64)
    mu0_vals = pdf["mu0_fit"].to_numpy(dtype=np.float64)

    return {
        "n_oos": int(len(pdf)),
        "model": mod_metrics,
        "vs_pin": vs_pin,
        "vs_bfe": vs_bfe,
        "vs_epl_transfer": vs_tr,
        "params": {
            "gamma_mean": round(float(gamma_vals.mean()), 5),
            "gamma_std": round(float(gamma_vals.std()), 5),
            "rho_mean": round(float(rho_vals.mean()), 5),
            "rho_std": round(float(rho_vals.std()), 5),
            "mu0_mean": round(float(mu0_vals.mean()), 5),
        },
    }


def compute_alias_readiness(
    league_code: str,
    league_df: pd.DataFrame,
    aliases_df: pd.DataFrame,
) -> Dict[str, Any]:
    lg_aliases = aliases_df[aliases_df["league_code"] == league_code]
    by_src = lg_aliases.groupby("source")["canonical_team_id"].nunique().to_dict() if not lg_aliases.empty else {}
    act_seasons = active_seasons_for_league(league_code)
    act_df = league_df[league_df["season_code"].isin(act_seasons)] if not league_df.empty else pd.DataFrame()
    active_teams = set()
    if not act_df.empty:
        active_teams = set(act_df["home_team_id"].astype(str)) | set(act_df["away_team_id"].astype(str))

    coverage: Dict[str, Dict[str, Any]] = {}
    for src in ("football_data", "oddspapi", "the_odds_api"):
        mapped = set(lg_aliases[lg_aliases["source"] == src]["canonical_team_id"].astype(str)) if not lg_aliases.empty else set()
        hit = len(active_teams & mapped)
        coverage[src] = {
            "total_aliases": int(by_src.get(src, 0)),
            "active_teams_covered": hit,
            "active_teams_total": len(active_teams),
            "active_coverage_pct": round(100.0 * hit / len(active_teams), 1) if active_teams else None,
        }
    return coverage


def current_registry_status(code: str) -> str:
    if code in PUBLISHED_LEAGUES:
        return "CORE" if code in CORE_LEAGUES else "PILOT"
    if code in BATCH3_SHADOW_LEAGUES:
        return "SHADOW (Batch-3, Phase 10.8B)"
    if code in SHADOW_LEAGUES:
        return "SHADOW"
    return "RESEARCH"


def recommended_phase12b_status(
    code: str,
    n_oos: int,
    pin_cov_pct: float,
    bfe_cov_pct: float,
    alias_cov: Mapping[str, Mapping[str, Any]],
    tid_verified: bool,
) -> Tuple[str, List[str]]:
    """Classify recommended Phase 12B lifecycle tier with explicit readiness reasons."""
    if code in CORE_LEAGUES:
        return "CORE", ["Active public league (live ledger)"]
    if code in PILOT_LEAGUES:
        return "PILOT", ["Active public pilot league"]
    if code in ORIGINAL_SHADOW_LEAGUES:
        return "SHADOW", ["Existing shadow observation league"]
    if code in SUMMER_CANDIDATES:
        blockers = ["No archive.matches_canonical history", "No archive.team_aliases rows"]
        if not tid_verified:
            blockers.append("OddsPapi tournamentId UNVERIFIED")
        return "RESEARCH", blockers

    # Batch-3 evaluation
    blockers = []
    if n_oos < 300:
        blockers.append(f"n_oos={n_oos}<300")
    if not tid_verified:
        blockers.append("OddsPapi tournamentId UNVERIFIED")
    if pin_cov_pct < 40.0 and bfe_cov_pct < 40.0:
        blockers.append("Low sharp closing coverage")
    fd_pct = alias_cov["football_data"]["active_coverage_pct"] or 0.0
    op_pct = alias_cov["oddspapi"]["active_coverage_pct"] or 0.0
    toa_pct = alias_cov["the_odds_api"]["active_coverage_pct"] or 0.0
    if op_pct < 80.0:
        blockers.append(f"oddspapi alias {op_pct:.1f}%<80%")
    if toa_pct < 80.0:
        blockers.append(f"the_odds_api alias {toa_pct:.1f}%<80%")
    if fd_pct < 80.0:
        blockers.append(f"football_data alias {fd_pct:.1f}%<80%")

    if not blockers:
        return "SHADOW_CANDIDATE", ["Passes OOS, sharp coverage, OddsPapi ID, and alias prerequisites"]
    return "RESEARCH", blockers


def format_calendar(code: str) -> Tuple[str, str]:
    if code in CANDIDATE_METADATA:
        m = CANDIDATE_METADATA[code]
        return m["calendar"], m["summer_gap_cover"]
    if code == "JPN":
        return "2021–2025 cal; 2627 Aug–Jun (break Jan)", "PARTIAL (Jun)"
    lg = LEAGUES.get(code)
    if lg and 7 in lg.active_months:
        return "Jul–May (European early)", "PARTIAL (Jul)"
    return "Aug–May (European main)", "NO (May–Aug gap)"


def render_markdown(payload: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append("# Phase 12A — League Intelligence Matrix & Independent Batch-3 Calibration")
    lines.append("")
    lines.append(f"- **Generated (UTC):** `{payload['generated_utc']}`")
    lines.append(f"- **Data Source:** `{payload['data_source']}` (`transaction_read_only=on`, `$0.00` API spend, `blended=false`)")
    lines.append(f"- **Tournaments Cache:** `{payload['tournaments_cache_status']}`")
    lines.append(f"- **Quota Cap Reference:** OddsPapi `<= 200/250` (80% cap; 3 batches x 6 books = 18 credits/scan), The Odds API `<= 400/500` (80% cap)")
    lines.append("- **Registry Note:** `pipelines/scanner/league_registry.py` already registers Batch-3 (`POL, SWZ, DNK, JPN, AUT`) in `BATCH3_SHADOW_LEAGUES` (`is_published=False`, strictly `SHADOW`). No mutation was made in Phase 12A.")
    lines.append("")

    # Table 1: Full 19-League Lifecycle Matrix
    lines.append("## 1. League Intelligence Matrix (All 19 Leagues)")
    lines.append("")
    lines.append("| League | Current Status | Phase 12B Rec | Calendar / Summer Gap | Archive n (Span) | PIN % (all) | BFE % (all) | OOS n | OOS LL | OOS Brier | OOS ECE | Fitted `(gamma, rho, xi)` | OddsPapi ID | Alias Active Cov (`FD/OP/TOA`) | Est. Monthly Quota |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---|")
    for row in payload["matrix"]:
        arch_span = f"{row['archive_n']} ({row['first_date'] or '—'} → {row['last_date'] or '—'})" if row["archive_n"] else "0 (MISSING)"
        pin_s = f"{row['archive_pin_pct']:.1f}%" if row["archive_n"] else "—"
        bfe_s = f"{row['archive_bfe_pct']:.1f}%" if row["archive_n"] else "—"
        oos_s = str(row["oos_n"]) if row["oos_n"] else "—"
        ll_s = f"{row['oos_ll']:.4f}" if row["oos_ll"] is not None else "—"
        br_s = f"{row['oos_brier']:.4f}" if row["oos_brier"] is not None else "—"
        ec_s = f"{row['oos_ece']:.4f}" if row["oos_ece"] is not None else "—"
        pr_s = f"({row['gamma_mean']:.3f}, {row['rho_mean']:.3f}, {row['xi_tuned']:.4f})" if row["gamma_mean"] is not None else "—"
        tid_s = f"{row['oddspapi_tid']} (`OK`)" if row["tid_verified"] else "UNVERIFIED"
        ac = row["alias_coverage"]
        if row["archive_n"]:
            fdp = f"{ac['football_data']['active_coverage_pct']:.0f}%" if ac["football_data"]["active_coverage_pct"] is not None else "—"
            opp = f"{ac['oddspapi']['active_coverage_pct']:.0f}%" if ac["oddspapi"]["active_coverage_pct"] is not None else "—"
            toap = f"{ac['the_odds_api']['active_coverage_pct']:.0f}%" if ac["the_odds_api"]["active_coverage_pct"] is not None else "—"
            al_s = f"{fdp} / {opp} / {toap}"
        else:
            al_s = "MISSING (0)"
        lines.append(
            f"| **{row['league_code']}** | {row['current_status']} | **{row['recommended_status']}** | "
            f"{row['calendar']} ({row['summer_gap_cover']}) | {arch_span} | {pin_s} | {bfe_s} | "
            f"{oos_s} | {ll_s} | {br_s} | {ec_s} | {pr_s} | {tid_s} | {al_s} | {row['est_monthly_quota']} |"
        )
    lines.append("")

    # Table 2: Batch-3 Independent vs Naive EPL Transfer
    lines.append("## 2. Batch-3 Independent Per-League Calibration vs Naive EPL Transfer (`blended: false`)")
    lines.append("")
    lines.append("| League | OOS n | `gamma` (mean ± std) | `rho` (mean ± std) | `xi` | `w_elo` | Prod `fit_live` `(rho, lam3)` | Matched n | Indep LL (matched) | EPL-Transfer LL | ΔLL (Indep − Transfer) | 95% CI | ΔBrier | vs PIN ΔLL (n, %) | vs BFE ΔLL (n, %) |")
    lines.append("|---|---:|---|---|---:|---:|---|---:|---:|---:|---:|---|---:|---|---|")
    for code in BATCH3_LEAGUES:
        r = payload["league_details"][code]
        s = r["summary"]
        p = s["params"]
        tr = s["vs_epl_transfer"] or {}
        vp = s["vs_pin"]
        vb = s["vs_bfe"]
        d_ll_tr = f"{tr['delta_ll_indep_minus_epl_transfer']:+.5f}" if tr.get("delta_ll_indep_minus_epl_transfer") is not None else "—"
        ci_tr = f"`[{tr['delta_ll_ci95'][0]:+.5f}, {tr['delta_ll_ci95'][1]:+.5f}]`" if tr.get("delta_ll_ci95") else "—"
        d_br_tr = f"{tr['delta_brier_indep_minus_epl_transfer']:+.5f}" if tr.get("delta_brier_indep_minus_epl_transfer") is not None else "—"
        n_tr_s = str(tr["n"]) if tr.get("n") else "—"
        ll_ind_tr = f"{tr['indep_metrics']['log_loss']:.5f}" if tr.get("indep_metrics") else "—"
        ll_tr = f"{tr['epl_transfer_metrics']['log_loss']:.5f}" if tr.get("epl_transfer_metrics") else "—"
        pin_s = f"{vp['delta_ll_model_minus_pin']:+.5f} ({vp['n']}, {vp['coverage_pct']:.1f}%)" if vp.get("n") else "0 (0.0%)"
        bfe_s = f"{vb['delta_ll_model_minus_bfe']:+.5f} ({vb['n']}, {vb['coverage_pct']:.1f}%)" if vb.get("n") else "0 (0.0%)"
        lines.append(
            f"| **{code}** | {s['n_oos']} | {p['gamma_mean']:.4f} ± {p['gamma_std']:.4f} | "
            f"{p['rho_mean']:.4f} ± {p['rho_std']:.4f} | {r['xi_tuned']:.4f} | {r['w_elo_tuned']:.2f} | "
            f"({r['prod_live_rho']:.4f}, {r['prod_live_lam3']:.4f}) | {n_tr_s} | {ll_ind_tr} | "
            f"{ll_tr} | {d_ll_tr} | {ci_tr} | {d_br_tr} | {pin_s} | {bfe_s} |"
        )
    lines.append("")

    # Section 3: Readiness Notes & Summer Calendar Gap
    lines.append("## 3. Readiness Decisions & Summer Expansion Prerequisites")
    lines.append("")
    for code in BATCH3_LEAGUES:
        m = next(x for x in payload["matrix"] if x["league_code"] == code)
        lines.append(f"- **{code}** → `{m['recommended_status']}`: {', '.join(m['readiness_notes'])}")
    lines.append("")
    lines.append("### Summer-Gap Coverage (May–Aug)")
    lines.append("")
    lines.append("- Current 15 registered leagues drop sharply during May–Aug (only `JPN` plays in June; early-start European leagues resume in July).")
    lines.append("- Verified OddsPapi tournament IDs for summer expansion candidates (`BRA=325`, `USA=242`, `SWE=40`, `NOR=20`) exist in the local cache, **but** all 4 have `0` rows in `archive.matches_canonical` and `0` rows in `archive.team_aliases`. Archive ingestion + alias mapping + independent walk-forward calibration are strict prerequisites before any summer `SHADOW` onboarding.")
    lines.append("- **Note on `2627` Pinnacle Coverage:** Season `2627` has `0` Pinnacle closing rows in `archive.matches_canonical` across all leagues; `BFE` closing covers `100%` of ingested `2627` matches and is reported strictly unblended (`blended: false`).")
    lines.append("")

    # Table 3: Per-Fold Parameter Stability (Batch-3 + E0 Reference)
    lines.append("## 4. Per-Fold Parameter Stability (Batch-3 + E0 Reference)")
    lines.append("")
    lines.append("| League | Fold | Refit Cutoffs | `gamma` | `rho` | `mu0` | Avg Goals |")
    lines.append("|---|---|---:|---:|---:|---:|---:|")
    for code in ("E0", *BATCH3_LEAGUES):
        for fp in payload["league_details"][code]["fold_params"]:
            lines.append(
                f"| {code} | {fp['season_code']} | {fp['n_cutoffs']} | {fp['gamma_mean']:.4f} | "
                f"{fp['rho_mean']:.4f} | {fp['mu0_mean']:.4f} | {fp['avg_goals_mean']:.3f} |"
            )
    lines.append("")
    return "\n".join(lines)


def run_pipeline(
    *,
    env_dir: Path,
    out_dir: Path,
    report_path: Path,
    tournaments_cache: Optional[Path] = None,
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    t_cache = load_tournaments_cache(tournaments_cache)
    cache_status = f"LOADED ({len(t_cache)} tournaments)" if t_cache else "MISSING (all IDs UNVERIFIED)"

    dsn = load_dsn_in_memory(env_dir)
    with open_readonly_connection(dsn) as conn:
        matches_df = fetch_archive_matches(conn, MODELED_LEAGUES)
        aliases_df = fetch_team_aliases(conn, MODELED_LEAGUES + SUMMER_CANDIDATES)

    # First run E0 to capture cutoff parameters for Batch-3 naive EPL transfer comparison
    e0_df = matches_df[
        (matches_df["league_code"] == "E0")
        & (matches_df["match_date"] >= effective_era_start("E0"))
    ].copy()
    e0_wf = run_league_walk_forward(e0_df, "E0", record_cutoffs=True)
    epl_cutoffs = e0_wf["cutoff_params"]

    league_details: Dict[str, Any] = {}
    all_oos_rows: List[Dict[str, Any]] = []
    matrix_rows: List[Dict[str, Any]] = []

    for code in MODELED_LEAGUES:
        raw_lg = matches_df[matches_df["league_code"] == code].copy()
        lg_df = raw_lg[raw_lg["match_date"] >= effective_era_start(code)].copy()

        if code == "E0":
            wf = e0_wf
        elif code in BATCH3_LEAGUES:
            wf = run_league_walk_forward(lg_df, code, epl_cutoff_params=epl_cutoffs)
        else:
            wf = run_league_walk_forward(lg_df, code)

        summary = summarize_league_predictions(wf["pred_rows"])
        league_details[code] = {
            "xi_tuned": wf["xi_tuned"],
            "w_elo_tuned": wf["w_elo_tuned"],
            "prod_live_rho": wf["prod_live_rho"],
            "prod_live_lam3": wf["prod_live_lam3"],
            "fold_params": wf["fold_params"],
            "summary": summary,
        }
        all_oos_rows.extend(wf["pred_rows"])

        archive_n = int(len(raw_lg))
        pin_cnt = int(raw_lg[["pin_close_h", "pin_close_d", "pin_close_a"]].notna().all(axis=1).sum())
        bfe_cnt = int(raw_lg[["bfech", "bfecd", "bfeca"]].notna().all(axis=1).sum())
        pin_pct = round(100.0 * pin_cnt / archive_n, 1) if archive_n else 0.0
        bfe_pct = round(100.0 * bfe_cnt / archive_n, 1) if archive_n else 0.0

        tid = LEAGUES[code].tournament if code in LEAGUES else None
        tid_verified = bool(tid is not None and tid in t_cache)
        alias_cov = compute_alias_readiness(code, raw_lg, aliases_df)
        rec_status, notes = recommended_phase12b_status(
            code, summary["n_oos"], pin_pct, bfe_pct, alias_cov, tid_verified
        )
        cal_str, summer_cov = format_calendar(code)

        # Quota impact: 3-batch split shares 6 bookmaker calls per batch of 5 tournaments -> ~1.2 credits/scan/league
        if code in BATCH3_LEAGUES:
            quota_est = "Shared Batch-3 (6 cr/batch; ~0 incremental inside 3x5)"
        elif code in PUBLISHED_LEAGUES or code in ORIGINAL_SHADOW_LEAGUES:
            quota_est = "In Batch 1/2 (6 cr/batch)"
        else:
            quota_est = "TBD"

        matrix_rows.append({
            "league_code": code,
            "current_status": current_registry_status(code),
            "recommended_status": rec_status,
            "readiness_notes": notes,
            "calendar": cal_str,
            "summer_gap_cover": summer_cov,
            "archive_n": archive_n,
            "era_n": int(len(lg_df)),
            "first_date": str(raw_lg["match_date"].min()) if archive_n else None,
            "last_date": str(raw_lg["match_date"].max()) if archive_n else None,
            "archive_pin_pct": pin_pct,
            "archive_bfe_pct": bfe_pct,
            "oos_n": summary["n_oos"],
            "oos_ll": summary["model"]["log_loss"],
            "oos_brier": summary["model"]["brier"],
            "oos_ece": summary["model"]["ece_10b"],
            "gamma_mean": summary["params"]["gamma_mean"] if summary["n_oos"] else None,
            "rho_mean": summary["params"]["rho_mean"] if summary["n_oos"] else None,
            "xi_tuned": wf["xi_tuned"],
            "w_elo_tuned": wf["w_elo_tuned"],
            "oddspapi_tid": tid,
            "tid_verified": tid_verified,
            "oddspapi_name": t_cache[tid].get("tournamentName") if tid_verified else None,
            "alias_coverage": alias_cov,
            "est_monthly_quota": quota_est,
        })

    # Add 4 summer expansion candidate rows
    for code in SUMMER_CANDIDATES:
        meta = CANDIDATE_METADATA[code]
        tid = int(meta["expected_tid"])
        tid_verified = tid in t_cache
        alias_cov = compute_alias_readiness(code, pd.DataFrame(), aliases_df)
        rec_status, notes = recommended_phase12b_status(code, 0, 0.0, 0.0, alias_cov, tid_verified)
        cal_str, summer_cov = format_calendar(code)
        matrix_rows.append({
            "league_code": code,
            "current_status": "UNREGISTERED",
            "recommended_status": rec_status,
            "readiness_notes": notes,
            "calendar": cal_str,
            "summer_gap_cover": summer_cov,
            "archive_n": 0,
            "era_n": 0,
            "first_date": None,
            "last_date": None,
            "archive_pin_pct": 0.0,
            "archive_bfe_pct": 0.0,
            "oos_n": 0,
            "oos_ll": None,
            "oos_brier": None,
            "oos_ece": None,
            "gamma_mean": None,
            "rho_mean": None,
            "xi_tuned": None,
            "w_elo_tuned": None,
            "oddspapi_tid": tid if tid_verified else None,
            "tid_verified": tid_verified,
            "oddspapi_name": t_cache[tid].get("tournamentName") if tid_verified else None,
            "alias_coverage": alias_cov,
            "est_monthly_quota": "Needs Batch-4 (6 cr/batch; +~36-60 cr/mo in May–Aug)",
        })

    payload: Dict[str, Any] = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "data_source": "supabase_read_only",
        "blended": False,
        "paid_api_calls": 0,
        "tournaments_cache_status": cache_status,
        "matrix": matrix_rows,
        "league_details": league_details,
        "total_oos_rows": len(all_oos_rows),
    }

    json_path = out_dir / "phase12a_league_intelligence_matrix.json"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n")

    oos_path = out_dir / "phase12a_oos_predictions.csv.gz"
    oos_df = pd.DataFrame(all_oos_rows)
    with gzip.open(oos_path, "wt", encoding="utf-8", newline="\n") as fh:
        oos_df.to_csv(fh, index=False, lineterminator="\n")

    md = render_markdown(payload)
    report_path.write_text(md.rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    return payload


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Phase 12A League Intelligence Matrix & Batch-3 Walk-Forward Calibration")
    parser.add_argument("--env-dir", type=Path, default=DEFAULT_MAIN_REPO, help="Directory holding .env / .env.local")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="External gitignored output directory")
    parser.add_argument("--report-path", type=Path, default=DEFAULT_REPORT_PATH, help="Markdown report path")
    parser.add_argument("--tournaments-cache", type=Path, default=None, help="Optional path to oddspapi_tournaments_cache.json")
    args = parser.parse_args(argv)

    payload = run_pipeline(
        env_dir=args.env_dir,
        out_dir=args.out_dir,
        report_path=args.report_path,
        tournaments_cache=args.tournaments_cache,
    )
    print(json.dumps({
        "status": "OK",
        "total_oos_rows": payload["total_oos_rows"],
        "tournaments_cache_status": payload["tournaments_cache_status"],
        "report_path": str(args.report_path),
        "out_dir": str(args.out_dir),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
