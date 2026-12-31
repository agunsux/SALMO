"""
SALMO / HandicapLab — Strictly Causal Point-in-Time Feature Factory (Phase 2).

Hard LeakageGuard Invariant:
  Every single feature on match_date `d` is computed using a batch-by-date state
  machine that ONLY reads state updated from matches with `match_date < d`.
  Mutating ANY match on date >= d leaves features on date < d bit-for-bit identical!

Features engineered:
  1. Dynamic Elo Rating System (tier-aware K, home advantage, GD dampening,
     offseason mean-reversion between seasons, unbroken across promotions/relegations).
  2. Exponential Time-Decayed Attack/Defense Strengths (goals & proxy-xG, shrunk
     toward strictly prior league mean to prevent early-season instability).
  3. Rolling Windows (5, 10, 20 overall + 10 venue-specific home/away) for goals,
     proxy-xG, shots on target, scoring rate, clean-sheet rate, and points-per-game.
  4. Shot-Proxy xG Engine trained strictly on prior training folds using box-score
     stats (`shots`, `shots_on_target`, `corners`, `opponent_shots`, `red_cards`),
     seamlessly preferring real `home_xg`/`away_xg` when available (`has_xg=TRUE`).
  5. Schedule, Rest Days, Fatigue (<=3d), Matchweek, and Market Regime Classifier
     (`EARLY_SEASON`, `MID_SEASON`, `LATE_SEASON`).
  6. Quarantined post-hoc microstructure columns (`_posthoc_*`), forbidden as inputs.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Deque, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

# Expected matchweeks per league for accurate LATE_SEASON classification
LEAGUE_TOTAL_MATCHWEEKS: Dict[str, int] = {
    "E0": 38,
    "E1": 46,
    "E2": 46,
    "E3": 46,
    "SP1": 38,
    "SP2": 42,
    "D1": 34,
    "D2": 34,
    "I1": 38,
    "I2": 38,
    "F1": 34,
    "F2": 34,
    "N1": 34,
    "P1": 34,
    "B1": 30,
    "T1": 36,
    "G1": 26,
    "SC0": 38,
    "USA": 34,
    "BRA": 38,
    "SWE": 30,
    "NOR": 30,
    "DNK": 32,
    "AUT": 32,
    "JPN": 38,
    "POL": 34,
    "SWZ": 38,
    "SC1": 36,
}

# Columns STRICTLY forbidden as pre-match predictive features (LeakageGuard contract)
FORBIDDEN_PREMATCH_COLUMNS = frozenset(
    {
        "home_goals",
        "away_goals",
        "ht_home_goals",
        "ht_away_goals",
        "outcome_1x2",
        "btts_yes",
        "over_25",
        "goal_diff",
        "home_xg",
        "away_xg",
        "home_npxg",
        "away_npxg",
        "home_shots",
        "away_shots",
        "home_sot",
        "away_sot",
        "home_corners",
        "away_corners",
        "home_reds",
        "away_reds",
        "pin_close_h",
        "pin_close_d",
        "pin_close_a",
        "sharp_close_prob_h",
        "sharp_close_prob_d",
        "sharp_close_prob_a",
        "sharp_close_prob_over25",
        "sharp_close_prob_under25",
        "sharp_close_prob_ah_home",
        "sharp_close_prob_ah_away",
        "_posthoc_drift_h",
        "_posthoc_drift_ou25",
        "_posthoc_drift_ah",
    }
)


class ShotProxyXGModel:
    """
    Calibrated Shot-Based Proxy xG Model trained strictly on prior training matches.
    Estimates expected goals from match box-score stats so historical team strength
    strips out actual-goal finishing noise when Understat xG is unavailable.
    Note: A match's proxy_xg is ONLY inserted into team history AFTER the match ends!
    """

    def __init__(self, alpha: float = 50.0):
        self.alpha = alpha
        self._model = Ridge(alpha=alpha)
        self._fitted = False
        self._fallback_home_mean = 1.48
        self._fallback_away_mean = 1.18

    @staticmethod
    def _build_design_matrix(df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """Build 2N team-perspective box-score feature matrix (home rows + away rows)."""
        n = len(df)

        def col_arr(name: str, default: float) -> np.ndarray:
            if name not in df.columns:
                return np.full(n, default, dtype=np.float64)
            return pd.to_numeric(df[name], errors="coerce").fillna(default).to_numpy(dtype=np.float64)

        hs = col_arr("home_shots", 13.0)
        as_ = col_arr("away_shots", 10.5)
        hst = col_arr("home_sot", 4.5)
        ast = col_arr("away_sot", 3.6)
        hc = col_arr("home_corners", 5.5)
        ac = col_arr("away_corners", 4.4)
        hr = col_arr("home_reds", 0.0)
        ar = col_arr("away_reds", 0.0)

        home_x = np.column_stack(
            [
                hs,
                hst,
                np.maximum(0.0, hs - hst),  # off-target shots
                hc,
                as_,  # opponent shots conceded
                ar,   # opponent red cards (man advantage)
                hr,   # own red cards
                np.ones(n, dtype=np.float64),  # is_home
            ]
        )
        away_x = np.column_stack(
            [
                as_,
                ast,
                np.maximum(0.0, as_ - ast),
                ac,
                hs,
                hr,
                ar,
                np.zeros(n, dtype=np.float64),
            ]
        )
        X = np.vstack([home_x, away_x])
        y = np.concatenate(
            [
                col_arr("home_goals", 1.4),
                col_arr("away_goals", 1.1),
            ]
        )
        return X, y

    def fit(self, train_df: pd.DataFrame) -> "ShotProxyXGModel":
        """Fit strictly on historical training matches."""
        if train_df.empty:
            self._fitted = False
            return self
        valid = train_df.dropna(subset=["home_goals", "away_goals"])
        if len(valid) < 50:
            self._fitted = False
            return self
        self._fallback_home_mean = float(valid["home_goals"].mean())
        self._fallback_away_mean = float(valid["away_goals"].mean())
        X, y = self._build_design_matrix(valid)
        self._model.fit(X, y)
        self._fitted = True
        return self

    def predict_post_match_pair(self, df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """
        Compute post-match (proxy_xg_home, proxy_xg_away) for populating FUTURE causal history.
        Whenever real `home_xg`/`away_xg` exist (`has_xg == True`), uses real xG seamlessly.
        """
        n = len(df)
        if not self._fitted or n == 0:
            ph = np.full(n, self._fallback_home_mean, dtype=np.float64)
            pa = np.full(n, self._fallback_away_mean, dtype=np.float64)
        else:
            X, _ = self._build_design_matrix(df)
            preds = np.clip(self._model.predict(X), 0.05, 5.5)
            ph = preds[:n]
            pa = preds[n:]

        # Seamlessly switch to real Understat / FD xG where present
        if "home_xg" in df.columns and "away_xg" in df.columns:
            real_h = pd.to_numeric(df["home_xg"], errors="coerce").to_numpy(dtype=np.float64)
            real_a = pd.to_numeric(df["away_xg"], errors="coerce").to_numpy(dtype=np.float64)
            mask = np.isfinite(real_h) & np.isfinite(real_a)
            ph = np.where(mask, np.clip(real_h, 0.05, 6.0), ph)
            pa = np.where(mask, np.clip(real_a, 0.05, 6.0), pa)

        return ph, pa


@dataclass
class _TeamHistoryEntry:
    match_date: date
    season_code: str
    is_home: bool
    gf: float
    ga: float
    xg_for: float
    xg_ag: float
    shots_for: float
    shots_ag: float
    sot_for: float
    sot_ag: float
    points: float


@dataclass
class _TeamState:
    elo: float
    last_season: Optional[str] = None
    last_match_date: Optional[date] = None
    season_games: int = 0
    history: Deque[_TeamHistoryEntry] = field(default_factory=lambda: deque(maxlen=40))


@dataclass
class _LeagueState:
    total_games: int = 0
    sum_home_goals: float = 0.0
    sum_away_goals: float = 0.0
    sum_btts: float = 0.0
    sum_over25: float = 0.0
    elo_sum: float = 0.0
    elo_cnt: int = 0

    def prior_home_avg(self) -> float:
        return (self.sum_home_goals + 15.0 * 1.48) / (self.total_games + 15.0)

    def prior_away_avg(self) -> float:
        return (self.sum_away_goals + 15.0 * 1.18) / (self.total_games + 15.0)

    def prior_btts_rate(self) -> float:
        return (self.sum_btts + 20.0 * 0.52) / (self.total_games + 20.0)

    def prior_over25_rate(self) -> float:
        return (self.sum_over25 + 20.0 * 0.51) / (self.total_games + 20.0)

    def prior_mean_elo(self, tier: int) -> float:
        base = 1550.0 if tier == 1 else 1450.0
        if self.elo_cnt < 10:
            return base
        return self.elo_sum / self.elo_cnt


def _rolling_mean(entries: Sequence[_TeamHistoryEntry], attr: str, window: int, default: float) -> float:
    if not entries:
        return default
    sub = entries[-window:]
    return float(sum(getattr(e, attr) for e in sub) / len(sub))


def _exp_decayed_mean(
    entries: Sequence[_TeamHistoryEntry],
    attr: str,
    current_date: date,
    xi: float,
    prior_mean: float,
    prior_weight: float = 5.0,
) -> float:
    """Exponentially time-decayed average with Bayesian shrinkage toward strictly prior league mean."""
    w_sum = prior_weight
    v_sum = prior_weight * prior_mean
    for e in entries:
        days = max(1, (current_date - e.match_date).days)
        w = math.exp(-xi * days)
        w_sum += w
        v_sum += w * getattr(e, attr)
    return v_sum / w_sum


def _venue_rolling_mean(
    entries: Sequence[_TeamHistoryEntry],
    attr: str,
    is_home: bool,
    window: int,
    prior_mean: float,
    prior_weight: float = 3.0,
) -> float:
    sub = [e for e in entries if e.is_home == is_home][-window:]
    if not sub:
        return prior_mean
    return (sum(getattr(e, attr) for e in sub) + prior_weight * prior_mean) / (len(sub) + prior_weight)


def classify_regime(matchweek: int, league_code: str) -> str:
    total_mw = LEAGUE_TOTAL_MATCHWEEKS.get(league_code, 34)
    if matchweek <= 6:
        return "EARLY_SEASON"
    if matchweek > total_mw - 6:
        return "LATE_SEASON"
    return "MID_SEASON"


def build_causal_features(
    df: pd.DataFrame,
    proxy_xg_model: ShotProxyXGModel,
    *,
    xi_decay: float = 0.0045,
    elo_home_adv: float = 65.0,
    elo_k_tier1: float = 20.0,
    elo_k_tier2: float = 24.0,
    elo_season_reversion: float = 0.25,
) -> pd.DataFrame:
    """
    Build strictly causal point-in-time feature table aligned row-for-row with `df`.

    GUARANTEE: Uses strict batch-by-date processing so EVERY feature for a match on
    date `d` depends ONLY on matches with `match_date < d`.
    """
    if df.empty:
        return df.copy()

    # Work on chronologically sorted copy while preserving original order mapping
    work = df.sort_values(
        by=["match_date", "league_code", "match_uid"],
        ascending=[True, True, True],
    ).reset_index(drop=True)

    # Precompute post-match proxy_xg values ONLY for insertion AFTER each match completes
    post_proxy_h, post_proxy_a = proxy_xg_model.predict_post_match_pair(work)

    team_states: Dict[str, _TeamState] = {}
    league_states: Dict[str, _LeagueState] = {}

    feature_rows: List[Dict[str, Any]] = [{} for _ in range(len(work))]

    # Group indices by exact match_date in strict ascending order
    date_groups = work.groupby("match_date", sort=True).indices

    for current_date, idx_arr in date_groups.items():
        # =====================================================================
        # PASS 1 (READ-ONLY): Extract strictly prior features for all matches on `current_date`
        # =====================================================================
        for i in idx_arr:
            row = work.iloc[i]
            lg = str(row["league_code"])
            season = str(row["season_code"])
            tier = int(row["tier"])
            hid = str(row["home_team_id"])
            aid = str(row["away_team_id"])

            lstate = league_states.setdefault(lg, _LeagueState())
            lg_h_avg = lstate.prior_home_avg()
            lg_a_avg = lstate.prior_away_avg()
            lg_mean_g = 0.5 * (lg_h_avg + lg_a_avg)
            lg_elo_mean = lstate.prior_mean_elo(tier)

            hstate = team_states.get(hid)
            if hstate is None:
                hstate = _TeamState(elo=lg_elo_mean)
                team_states[hid] = hstate
            elif hstate.last_season is not None and hstate.last_season != season:
                # Offseason mean-reversion (causal: triggered upon observing new season start)
                hstate.elo = (1.0 - elo_season_reversion) * hstate.elo + elo_season_reversion * lg_elo_mean
                hstate.season_games = 0
                hstate.last_season = season

            astate = team_states.get(aid)
            if astate is None:
                astate = _TeamState(elo=lg_elo_mean)
                team_states[aid] = astate
            elif astate.last_season is not None and astate.last_season != season:
                astate.elo = (1.0 - elo_season_reversion) * astate.elo + elo_season_reversion * lg_elo_mean
                astate.season_games = 0
                astate.last_season = season

            h_hist = list(hstate.history)
            a_hist = list(astate.history)

            h_rest = (
                min(14.0, float((current_date - hstate.last_match_date).days))
                if hstate.last_match_date is not None
                else 7.0
            )
            a_rest = (
                min(14.0, float((current_date - astate.last_match_date).days))
                if astate.last_match_date is not None
                else 7.0
            )

            mw = min(hstate.season_games, astate.season_games) + 1
            regime = classify_regime(mw, lg)

            # Scoring / Clean-sheet rates (last 10) for BTTS decomposition
            h_last10 = h_hist[-10:]
            a_last10 = a_hist[-10:]
            h_score_r10 = (sum(1.0 for e in h_last10 if e.gf > 0) + 3.0 * 0.72) / (len(h_last10) + 3.0)
            h_conc_r10 = (sum(1.0 for e in h_last10 if e.ga > 0) + 3.0 * 0.68) / (len(h_last10) + 3.0)
            a_score_r10 = (sum(1.0 for e in a_last10 if e.gf > 0) + 3.0 * 0.68) / (len(a_last10) + 3.0)
            a_conc_r10 = (sum(1.0 for e in a_last10 if e.ga > 0) + 3.0 * 0.72) / (len(a_last10) + 3.0)

            h_cs_r10 = 1.0 - h_conc_r10
            a_cs_r10 = 1.0 - a_conc_r10

            # Post-hoc market drift (strictly quarantined from pre-match predictors!)
            op_h = row.get("sharp_open_prob_h")
            cl_h = row.get("sharp_close_prob_h")
            op_ou = row.get("sharp_open_prob_over25")
            cl_ou = row.get("sharp_close_prob_over25")
            op_ah = row.get("sharp_open_prob_ah_home")
            cl_ah = row.get("sharp_close_prob_ah_home")

            feature_rows[i] = {
                # Dynamic Elo
                "home_elo": hstate.elo,
                "away_elo": astate.elo,
                "elo_diff": hstate.elo - astate.elo,
                "elo_abs_diff": abs(hstate.elo - astate.elo),
                # Prior league baseline rates
                "league_prior_home_goals": lg_h_avg,
                "league_prior_away_goals": lg_a_avg,
                "league_prior_btts_rate": lstate.prior_btts_rate(),
                "league_prior_over25_rate": lstate.prior_over25_rate(),
                # Exponentially time-decayed goal & proxy-xG attack/defense strengths
                "home_att_exp": _exp_decayed_mean(h_hist, "gf", current_date, xi_decay, lg_mean_g),
                "home_def_exp": _exp_decayed_mean(h_hist, "ga", current_date, xi_decay, lg_mean_g),
                "away_att_exp": _exp_decayed_mean(a_hist, "gf", current_date, xi_decay, lg_mean_g),
                "away_def_exp": _exp_decayed_mean(a_hist, "ga", current_date, xi_decay, lg_mean_g),
                "home_xg_att_exp": _exp_decayed_mean(h_hist, "xg_for", current_date, xi_decay, lg_mean_g),
                "home_xg_def_exp": _exp_decayed_mean(h_hist, "xg_ag", current_date, xi_decay, lg_mean_g),
                "away_xg_att_exp": _exp_decayed_mean(a_hist, "xg_for", current_date, xi_decay, lg_mean_g),
                "away_xg_def_exp": _exp_decayed_mean(a_hist, "xg_ag", current_date, xi_decay, lg_mean_g),
                # Venue-specific rolling 10 (home team at home, away team away)
                "home_venue_gf10": _venue_rolling_mean(h_hist, "gf", True, 10, lg_h_avg),
                "home_venue_ga10": _venue_rolling_mean(h_hist, "ga", True, 10, lg_a_avg),
                "away_venue_gf10": _venue_rolling_mean(a_hist, "gf", False, 10, lg_a_avg),
                "away_venue_ga10": _venue_rolling_mean(a_hist, "ga", False, 10, lg_h_avg),
                "home_venue_xg_for10": _venue_rolling_mean(h_hist, "xg_for", True, 10, lg_h_avg),
                "home_venue_xg_ag10": _venue_rolling_mean(h_hist, "xg_ag", True, 10, lg_a_avg),
                "away_venue_xg_for10": _venue_rolling_mean(a_hist, "xg_for", False, 10, lg_a_avg),
                "away_venue_xg_ag10": _venue_rolling_mean(a_hist, "xg_ag", False, 10, lg_h_avg),
                # Rolling 5 / 10 / 20 form & shots
                "home_gf5": _rolling_mean(h_hist, "gf", 5, lg_mean_g),
                "home_ga5": _rolling_mean(h_hist, "ga", 5, lg_mean_g),
                "away_gf5": _rolling_mean(a_hist, "gf", 5, lg_mean_g),
                "away_ga5": _rolling_mean(a_hist, "ga", 5, lg_mean_g),
                "home_xg_for5": _rolling_mean(h_hist, "xg_for", 5, lg_mean_g),
                "home_xg_ag5": _rolling_mean(h_hist, "xg_ag", 5, lg_mean_g),
                "away_xg_for5": _rolling_mean(a_hist, "xg_for", 5, lg_mean_g),
                "away_xg_ag5": _rolling_mean(a_hist, "xg_ag", 5, lg_mean_g),
                "home_xg_for20": _rolling_mean(h_hist, "xg_for", 20, lg_mean_g),
                "away_xg_for20": _rolling_mean(a_hist, "xg_for", 20, lg_mean_g),
                "home_sot_for10": _rolling_mean(h_hist, "sot_for", 10, 4.2),
                "home_sot_ag10": _rolling_mean(h_hist, "sot_ag", 10, 4.0),
                "away_sot_for10": _rolling_mean(a_hist, "sot_for", 10, 4.0),
                "away_sot_ag10": _rolling_mean(a_hist, "sot_ag", 10, 4.2),
                "home_ppg10": _rolling_mean(h_hist, "points", 10, 1.38),
                "away_ppg10": _rolling_mean(a_hist, "points", 10, 1.38),
                # BTTS scoring / clean-sheet rates
                "home_scoring_rate10": h_score_r10,
                "home_conceding_rate10": h_conc_r10,
                "away_scoring_rate10": a_score_r10,
                "away_conceding_rate10": a_conc_r10,
                "home_cs_rate10": h_cs_r10,
                "away_cs_rate10": a_cs_r10,
                # Schedule, fatigue, sample depth & regime
                "home_rest_days": h_rest,
                "away_rest_days": a_rest,
                "rest_diff": h_rest - a_rest,
                "home_fatigue": 1.0 if h_rest <= 3.0 else 0.0,
                "away_fatigue": 1.0 if a_rest <= 3.0 else 0.0,
                "home_prior_games": len(h_hist),
                "away_prior_games": len(a_hist),
                "min_prior_games": min(len(h_hist), len(a_hist)),
                "matchweek": mw,
                "regime": regime,
                # Quarantined post-hoc market drift (NEVER used as pre-match feature!)
                "_posthoc_drift_h": (float(cl_h) - float(op_h)) if (pd.notna(op_h) and pd.notna(cl_h)) else np.nan,
                "_posthoc_drift_ou25": (float(cl_ou) - float(op_ou)) if (pd.notna(op_ou) and pd.notna(cl_ou)) else np.nan,
                "_posthoc_drift_ah": (float(cl_ah) - float(op_ah)) if (pd.notna(op_ah) and pd.notna(cl_ah)) else np.nan,
            }

        # =====================================================================
        # PASS 2 (STATE UPDATE): Update Elo, history & league stats AFTER all matches on `current_date`
        # =====================================================================
        for i in idx_arr:
            row = work.iloc[i]
            lg = str(row["league_code"])
            season = str(row["season_code"])
            tier = int(row["tier"])
            hid = str(row["home_team_id"])
            aid = str(row["away_team_id"])

            hg = float(row["home_goals"])
            ag = float(row["away_goals"])
            pxg_h = float(post_proxy_h[i])
            pxg_a = float(post_proxy_a[i])
            hs = float(row["home_shots"]) if pd.notna(row.get("home_shots")) else 12.0
            as_ = float(row["away_shots"]) if pd.notna(row.get("away_shots")) else 10.0
            hst = float(row["home_sot"]) if pd.notna(row.get("home_sot")) else 4.2
            ast = float(row["away_sot"]) if pd.notna(row.get("away_sot")) else 3.6

            h_pts = 3.0 if hg > ag else (1.0 if hg == ag else 0.0)
            a_pts = 3.0 if ag > hg else (1.0 if hg == ag else 0.0)

            hstate = team_states[hid]
            astate = team_states[aid]
            lstate = league_states[lg]

            # Update Dynamic Elo
            elo_diff_eff = (hstate.elo + elo_home_adv) - astate.elo
            exp_h = 1.0 / (1.0 + 10.0 ** (-elo_diff_eff / 400.0))
            actual_h = 1.0 if hg > ag else (0.5 if hg == ag else 0.0)
            gd = abs(hg - ag)
            gd_mult = math.log(gd + 1.0) * (2.2 / (0.001 * abs(elo_diff_eff) + 2.2)) if gd > 0 else 1.0
            k_base = elo_k_tier1 if tier == 1 else elo_k_tier2
            delta = k_base * max(1.0, gd_mult) * (actual_h - exp_h)

            hstate.elo += delta
            astate.elo -= delta
            hstate.last_season = season
            astate.last_season = season
            hstate.last_match_date = current_date
            astate.last_match_date = current_date
            hstate.season_games += 1
            astate.season_games += 1

            hstate.history.append(
                _TeamHistoryEntry(
                    match_date=current_date,
                    season_code=season,
                    is_home=True,
                    gf=hg,
                    ga=ag,
                    xg_for=pxg_h,
                    xg_ag=pxg_a,
                    shots_for=hs,
                    shots_ag=as_,
                    sot_for=hst,
                    sot_ag=ast,
                    points=h_pts,
                )
            )
            astate.history.append(
                _TeamHistoryEntry(
                    match_date=current_date,
                    season_code=season,
                    is_home=False,
                    gf=ag,
                    ga=hg,
                    xg_for=pxg_a,
                    xg_ag=pxg_h,
                    shots_for=as_,
                    shots_ag=hs,
                    sot_for=ast,
                    sot_ag=hst,
                    points=a_pts,
                )
            )

            lstate.total_games += 1
            lstate.sum_home_goals += hg
            lstate.sum_away_goals += ag
            lstate.sum_btts += 1.0 if (hg > 0 and ag > 0) else 0.0
            lstate.sum_over25 += 1.0 if (hg + ag > 2) else 0.0
            lstate.elo_sum += 0.5 * (hstate.elo + astate.elo)
            lstate.elo_cnt += 1

    feat_df = pd.DataFrame(feature_rows, index=work.index)
    return pd.concat([work, feat_df], axis=1)
