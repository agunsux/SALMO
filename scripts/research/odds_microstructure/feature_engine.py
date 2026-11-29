"""SALMO Research — Microstructure Feature Extraction Engine.

Extracts:
- Group A: Line-Normalized Steam (delta_mu_sup, delta_sigma_tot, velocity_mu)
- Group B: Sharp-vs-Sharp Lead-Lag (div_mu_pin_sing, div_sigma_pin_sing)
- Group C: Cross-Market 1X2 vs AH Structural Tension (tension_1x2_ah)
- Group D: Market Toxicity & Dispersion (sigma_cross_book_mu, shin_z, delta_shin_z)

Strictly enforces causality:
max(tick_timestamp) <= t_decision < kickoff_timestamp
"""

import json
import os
from datetime import datetime, timezone
import numpy as np

from scripts.research.odds_microstructure.market_state_engine import (
    devig_power_2way,
    devig_shin_3way,
    invert_ah_to_latent_mu,
    invert_ou_to_latent_sigma,
    invert_1x2_to_latent_mu
)


def parse_iso(ts_str):
    return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))


class MicrostructureFeatureEngine:
    def __init__(self, cache_dir: str = "data/research/oddspapi_cache"):
        self.cache_dir = cache_dir
        # Load market dictionary
        dict_path = os.path.join(cache_dir, "oddspapi_markets_dictionary.json")
        self.market_dict = {}
        if os.path.exists(dict_path):
            with open(dict_path, "r", encoding="utf-8") as f:
                for m in json.load(f):
                    self.market_dict[str(m.get("marketId"))] = m

    def _load_bookmaker_ticks(self, fixture_id: str, bookmaker: str):
        path = os.path.join(self.cache_dir, f"{fixture_id}_{bookmaker}.json")
        if not os.path.exists(path):
            return None
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def extract_state_at_timestamp(
        self,
        fixture_id: str,
        kickoff_iso: str,
        t_decision_iso: str,
        bookmaker: str = "pinnacle"
    ) -> dict:
        """Extracts market state strictly using ticks with createdAt <= t_decision_iso."""
        data = self._load_bookmaker_ticks(fixture_id, bookmaker)
        if not data:
            return None

        t_decision_dt = parse_iso(t_decision_iso)
        kickoff_dt = parse_iso(kickoff_iso)

        if t_decision_dt >= kickoff_dt:
            raise ValueError(f"Causality violation: t_decision {t_decision_iso} >= kickoff {kickoff_iso}")

        bm_data = data.get("bookmakers", {}).get(bookmaker, {})
        markets = bm_data.get("markets", {})

        # Extract latest tick <= t_decision for 1X2 (101), AH (1070/main), OU (1010/main)
        state = {
            "bookmaker": bookmaker,
            "t_decision": t_decision_iso,
            "ah": None,
            "ou": None,
            "1x2": None,
            "mu_sup": None,
            "sigma_tot": None,
            "shin_z": None,
            "max_tick_ts": None
        }

        all_ts = []

        # 1. Asian Handicap (Market 1070 or main line)
        # Find AH market with most active pre-match ticks
        ah_markets = ["1070", "1068", "1072", "1066", "1074"]
        for mid in ah_markets:
            if mid in markets:
                m_info = markets[mid]
                outcomes = m_info.get("outcomes", {})
                oids = list(outcomes.keys())
                if len(oids) == 2:
                    t1 = self._get_latest_tick(outcomes[oids[0]], t_decision_dt)
                    t2 = self._get_latest_tick(outcomes[oids[1]], t_decision_dt)
                    if t1 and t2 and t1.get("price", 0.0) > 1.0 and t2.get("price", 0.0) > 1.0:
                        p1, p2, k = devig_power_2way(t1["price"], t2["price"])
                        h_def = self.market_dict.get(mid, {}).get("handicap", -0.25)
                        mu = invert_ah_to_latent_mu(h_def, p1)
                        all_ts.extend([t1["createdAt"], t2["createdAt"]])
                        state["ah"] = {
                            "market_id": mid,
                            "handicap": h_def,
                            "o1": t1["price"],
                            "o2": t2["price"],
                            "p1": p1,
                            "p2": p2,
                            "mu_sup": mu,
                            "ts": max(t1["createdAt"], t2["createdAt"])
                        }
                        state["mu_sup"] = mu
                        break

        # 2. Over/Under (Market 1010 or main line)
        ou_markets = ["1010", "10168", "10172", "1012"]
        for mid in ou_markets:
            if mid in markets:
                m_info = markets[mid]
                outcomes = m_info.get("outcomes", {})
                oids = list(outcomes.keys())
                if len(oids) == 2:
                    t_over = self._get_latest_tick(outcomes[oids[0]], t_decision_dt)
                    t_under = self._get_latest_tick(outcomes[oids[1]], t_decision_dt)
                    if t_over and t_under and t_over.get("price", 0.0) > 1.0 and t_under.get("price", 0.0) > 1.0:
                        p_o, p_u, k = devig_power_2way(t_over["price"], t_under["price"])
                        ou_line = self.market_dict.get(mid, {}).get("handicap", 2.5)
                        sigma = invert_ou_to_latent_sigma(ou_line, p_o)
                        all_ts.extend([t_over["createdAt"], t_under["createdAt"]])
                        state["ou"] = {
                            "market_id": mid,
                            "line": ou_line,
                            "o_over": t_over["price"],
                            "o_under": t_under["price"],
                            "p_over": p_o,
                            "p_under": p_u,
                            "sigma_tot": sigma,
                            "ts": max(t_over["createdAt"], t_under["createdAt"])
                        }
                        state["sigma_tot"] = sigma
                        break

        # 3. 1X2 Full Time Result (Market 101)
        if "101" in markets:
            outcomes = markets["101"].get("outcomes", {})
            oids = ["101", "102", "103"]
            if all(oid in outcomes for oid in oids):
                th = self._get_latest_tick(outcomes["101"], t_decision_dt)
                td = self._get_latest_tick(outcomes["102"], t_decision_dt)
                ta = self._get_latest_tick(outcomes["103"], t_decision_dt)
                if th and td and ta and th.get("price", 0.0) > 1.0 and td.get("price", 0.0) > 1.0 and ta.get("price", 0.0) > 1.0:
                    p1, px, p2, z = devig_shin_3way(th["price"], td["price"], ta["price"])
                    mu_1x2 = invert_1x2_to_latent_mu(p1, px, p2)
                    all_ts.extend([th["createdAt"], td["createdAt"], ta["createdAt"]])
                    state["1x2"] = {
                        "p1": p1,
                        "px": px,
                        "p2": p2,
                        "shin_z": z,
                        "mu_1x2": mu_1x2,
                        "ts": max(th["createdAt"], td["createdAt"], ta["createdAt"])
                    }
                    state["shin_z"] = z

        if all_ts:
            state["max_tick_ts"] = max(all_ts)

        return state

    def _get_latest_tick(self, outcome_data: dict, t_cutoff_dt: datetime) -> dict:
        players = outcome_data.get("players", {})
        ticks = players.get("0", [])
        valid_ticks = []
        for t in ticks:
            if not t.get("active", False):
                continue
            ts_str = t.get("createdAt")
            if not ts_str:
                continue
            t_dt = parse_iso(ts_str)
            if t_dt <= t_cutoff_dt:
                valid_ticks.append((t_dt, t))

        if not valid_ticks:
            return None
        valid_ticks.sort(key=lambda x: x[0])
        return valid_ticks[-1][1]

    def extract_microstructure_features(
        self,
        fixture_id: str,
        kickoff_iso: str,
        t_decision_iso: str,
        t_open_iso: str
    ) -> dict:
        """Extracts complete Feature Groups A, B, C, D strictly using data <= t_decision_iso."""
        # 1. State at t_decision for Pinnacle
        pin_t = self.extract_state_at_timestamp(fixture_id, kickoff_iso, t_decision_iso, "pinnacle")
        # 2. State at t_open for Pinnacle
        pin_open = self.extract_state_at_timestamp(fixture_id, kickoff_iso, t_open_iso, "pinnacle")
        # 3. State at t_decision for Singbet
        sing_t = self.extract_state_at_timestamp(fixture_id, kickoff_iso, t_decision_iso, "singbet")
        # 4. State at t_decision for Bet365
        b365_t = self.extract_state_at_timestamp(fixture_id, kickoff_iso, t_decision_iso, "bet365")

        features = {}

        # Assert zero leakage
        all_max_ts = [s["max_tick_ts"] for s in [pin_t, pin_open, sing_t, b365_t] if s and s.get("max_tick_ts")]
        max_feature_ts = max(all_max_ts) if all_max_ts else t_decision_iso
        assert parse_iso(max_feature_ts) <= parse_iso(t_decision_iso), f"LEAKAGE DETECTED: {max_feature_ts} > {t_decision_iso}"

        # Group A: Line-Normalized Steam
        mu_t = pin_t.get("mu_sup", 0.0) if pin_t else 0.0
        mu_open = pin_open.get("mu_sup", 0.0) if pin_open else mu_t
        sig_t = pin_t.get("sigma_tot", 2.70) if pin_t else 2.70
        sig_open = pin_open.get("sigma_tot", 2.70) if pin_open else sig_t

        delta_t_hours = max(0.1, (parse_iso(t_decision_iso) - parse_iso(t_open_iso)).total_seconds() / 3600.0)

        features["feat_A_delta_mu_sup"] = float(mu_t - mu_open) if (mu_t is not None and mu_open is not None) else 0.0
        features["feat_A_delta_sigma_tot"] = float(sig_t - sig_open) if (sig_t is not None and sig_open is not None) else 0.0
        features["feat_A_velocity_mu"] = float(features["feat_A_delta_mu_sup"] / delta_t_hours)

        # Group B: Sharp-vs-Sharp Lead-Lag (Pinnacle vs Singbet)
        mu_sing = sing_t.get("mu_sup", mu_t) if sing_t else mu_t
        sig_sing = sing_t.get("sigma_tot", sig_t) if sing_t else sig_t
        features["feat_B_div_mu_pin_sing"] = float(mu_t - mu_sing) if (mu_t is not None and mu_sing is not None) else 0.0
        features["feat_B_div_sigma_pin_sing"] = float(sig_t - sig_sing) if (sig_t is not None and sig_sing is not None) else 0.0

        # Group C: Cross-Market 1X2 vs AH Structural Tension
        mu_1x2 = pin_t.get("1x2", {}).get("mu_1x2") if (pin_t and pin_t.get("1x2")) else None
        features["feat_C_tension_1x2_ah"] = float(mu_1x2 - mu_t) if (mu_1x2 is not None and mu_t is not None) else 0.0

        # Group D: Market Toxicity & Dispersion
        book_mus = [m for m in [mu_t, mu_sing, (b365_t.get("mu_sup") if b365_t else None)] if m is not None]
        features["feat_D_sigma_cross_book_mu"] = float(np.std(book_mus)) if len(book_mus) > 1 else 0.0
        z_t = pin_t.get("shin_z", 0.0) if pin_t else 0.0
        z_open = pin_open.get("shin_z", 0.0) if pin_open else z_t
        features["feat_D_shin_z"] = float(z_t) if z_t is not None else 0.0
        features["feat_D_delta_shin_z"] = float(z_t - z_open) if (z_t is not None and z_open is not None) else 0.0

        return {
            "fixture_id": fixture_id,
            "t_decision": t_decision_iso,
            "max_feature_ts": max_feature_ts,
            "features": features,
            "pinnacle_state": pin_t
        }
