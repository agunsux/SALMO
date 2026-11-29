"""SALMO Research — Microstructure Feature Extraction Engine v3.

Full multi-bookmaker (Pinnacle, Singbet, 1xBet) feature extractor for:
- Asian Handicap (AH)
- Over/Under (OU)
- 1X2 (for Shin's z and structural cross-market tension)

Strictly enforces causality: max(tick_ts) <= t_decision < kickoff_ts across 100% of observations.
"""

import json
import os
from datetime import datetime
import numpy as np

from scripts.research.odds_microstructure.market_state_engine import (
    devig_power_2way,
    devig_shin_3way,
    invert_ah_to_latent_mu,
    invert_ou_to_latent_sigma,
    invert_1x2_to_latent_mu
)


def parse_iso(ts_str: str) -> datetime:
    return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))


class MicrostructureFeatureEngineV3:
    def __init__(self, cache_dir: str = "data/research/oddspapi_cache"):
        self.cache_dir = cache_dir
        dict_path = os.path.join(cache_dir, "oddspapi_markets_dictionary.json")
        self.market_dict = {}
        if os.path.exists(dict_path):
            with open(dict_path, "r", encoding="utf-8") as f:
                for m in json.load(f):
                    self.market_dict[str(m.get("marketId"))] = m

        # Pre-group AH and OU market IDs by handicap line strictly for Full Time markets
        self.ah_line_to_mid = {}
        self.ou_line_to_mid = {}
        for mid, info in self.market_dict.items():
            mname = str(info.get("marketName", "")).strip()
            h = info.get("handicap")
            if h is not None:
                if mname == "Asian Handicap":
                    self.ah_line_to_mid[float(h)] = mid
                elif mname == "Over Under Full Time":
                    self.ou_line_to_mid[float(h)] = mid

        # In-memory fixture cache to prevent redundant disk I/O
        self._mem_cache = {}

    def _load_bookmaker_data(self, fixture_id: str, bookmaker: str):
        cache_key = f"{fixture_id}_{bookmaker}"
        if cache_key in self._mem_cache:
            return self._mem_cache[cache_key]

        data = None
        # First check split file
        split_path = os.path.join(self.cache_dir, f"{fixture_id}_{bookmaker}.json")
        if os.path.exists(split_path):
            try:
                with open(split_path, "r", encoding="utf-8") as f:
                    d = json.load(f)
                    data = d.get("bookmakers", {}).get(bookmaker, {})
            except Exception:
                pass

        # Check combined file
        if data is None:
            comb_path = os.path.join(self.cache_dir, f"{fixture_id}_combined.json")
            if os.path.exists(comb_path):
                try:
                    with open(comb_path, "r", encoding="utf-8") as f:
                        d = json.load(f)
                        data = d.get("bookmakers", {}).get(bookmaker, {})
                except Exception:
                    pass

        self._mem_cache[cache_key] = data
        return data

    def _get_latest_tick(self, outcome_data: dict, t_dec_dt: datetime):
        ticks = outcome_data.get("ticks", [])
        if not ticks and "players" in outcome_data:
            p_dict = outcome_data.get("players", {})
            if isinstance(p_dict, dict):
                if "0" in p_dict:
                    ticks = p_dict["0"]
                elif len(p_dict) > 0:
                    first_k = next(iter(p_dict))
                    ticks = p_dict[first_k]
            elif isinstance(p_dict, list):
                ticks = p_dict

        if not ticks:
            # Fallback to single quote if createdAt <= t_dec
            ca = outcome_data.get("createdAt") or outcome_data.get("changedAt")
            if ca and parse_iso(ca) <= t_dec_dt:
                return outcome_data
            return None

        # Filter strictly <= t_dec
        valid_ticks = []
        for t in ticks:
            ts_str = t.get("createdAt") or t.get("changedAt")
            if ts_str:
                dt = parse_iso(ts_str)
                if dt <= t_dec_dt:
                    valid_ticks.append((dt, t))

        if not valid_ticks:
            return None
        valid_ticks.sort(key=lambda x: x[0])
        return valid_ticks[-1][1]

    def extract_state_at_timestamp(
        self,
        fixture_id: str,
        kickoff_iso: str,
        t_decision_iso: str,
        bookmaker: str = "pinnacle"
    ) -> dict:
        bm_data = self._load_bookmaker_data(fixture_id, bookmaker)
        if not bm_data:
            return None

        t_dec_dt = parse_iso(t_decision_iso)
        ko_dt = parse_iso(kickoff_iso)
        if t_dec_dt >= ko_dt:
            raise ValueError(f"Causality violation: t_dec {t_decision_iso} >= kickoff {kickoff_iso}")

        markets = bm_data.get("markets", {})
        state = {
            "bookmaker": bookmaker,
            "t_decision": t_decision_iso,
            "ah": None,
            "ou": None,
            "1x2": None,
            "mu_sup": None,
            "sigma_tot": None,
            "max_tick_ts": None
        }
        all_ts = []

        # 1. Asian Handicap — prioritize liquid primary lines: -0.25, -0.50, 0.0, -0.75, +0.25
        preferred_ah_lines = [-0.25, -0.50, 0.0, -0.75, 0.25, -1.0, 0.50, -1.25, -1.5]
        for line in preferred_ah_lines:
            mid = self.ah_line_to_mid.get(line)
            if not mid or mid not in markets:
                continue
            m_info = markets[mid]
            outcomes = m_info.get("outcomes", {})
            oids = list(outcomes.keys())
            if len(oids) == 2:
                t1 = self._get_latest_tick(outcomes[oids[0]], t_dec_dt)
                t2 = self._get_latest_tick(outcomes[oids[1]], t_dec_dt)
                if t1 and t2 and t1.get("price", 0.0) > 1.0 and t2.get("price", 0.0) > 1.0:
                    p1, p2, _ = devig_power_2way(t1["price"], t2["price"])
                    mu = invert_ah_to_latent_mu(line, p1)
                    ts1 = t1.get("createdAt") or t1.get("changedAt") or t_decision_iso
                    ts2 = t2.get("createdAt") or t2.get("changedAt") or t_decision_iso
                    all_ts.extend([ts1, ts2])
                    state["ah"] = {
                        "market_id": mid,
                        "handicap": line,
                        "o1": float(t1["price"]),
                        "o2": float(t2["price"]),
                        "p1": float(p1),
                        "p2": float(p2),
                        "mu_sup": float(mu),
                        "ts": max(ts1, ts2)
                    }
                    state["mu_sup"] = float(mu)
                    break

        # 2. Over/Under — prioritize primary lines: 2.5, 2.75, 2.25, 3.0, 2.0
        preferred_ou_lines = [2.5, 2.75, 2.25, 3.0, 2.0, 3.25, 1.75]
        for line in preferred_ou_lines:
            mid = self.ou_line_to_mid.get(line)
            if not mid or mid not in markets:
                continue
            m_info = markets[mid]
            outcomes = m_info.get("outcomes", {})
            oids = list(outcomes.keys())
            if len(oids) == 2:
                t_over = self._get_latest_tick(outcomes[oids[0]], t_dec_dt)
                t_under = self._get_latest_tick(outcomes[oids[1]], t_dec_dt)
                if t_over and t_under and t_over.get("price", 0.0) > 1.0 and t_under.get("price", 0.0) > 1.0:
                    p_o, p_u, _ = devig_power_2way(t_over["price"], t_under["price"])
                    sigma = invert_ou_to_latent_sigma(line, p_o)
                    tso = t_over.get("createdAt") or t_over.get("changedAt") or t_decision_iso
                    tsu = t_under.get("createdAt") or t_under.get("changedAt") or t_decision_iso
                    all_ts.extend([tso, tsu])
                    state["ou"] = {
                        "market_id": mid,
                        "line": line,
                        "o_over": float(t_over["price"]),
                        "o_under": float(t_under["price"]),
                        "p_over": float(p_o),
                        "p_under": float(p_u),
                        "sigma_tot": float(sigma),
                        "ts": max(tso, tsu)
                    }
                    state["sigma_tot"] = float(sigma)
                    break

        # 3. 1X2 Full Time Result (Market 101)
        if "101" in markets:
            outcomes = markets["101"].get("outcomes", {})
            oids = ["101", "102", "103"]
            if all(oid in outcomes for oid in oids):
                th = self._get_latest_tick(outcomes["101"], t_dec_dt)
                td = self._get_latest_tick(outcomes["102"], t_dec_dt)
                ta = self._get_latest_tick(outcomes["103"], t_dec_dt)
                if th and td and ta and th.get("price", 0.0) > 1.0 and td.get("price", 0.0) > 1.0 and ta.get("price", 0.0) > 1.0:
                    p1, px, p2, z = devig_shin_3way(th["price"], td["price"], ta["price"])
                    mu_1x2 = invert_1x2_to_latent_mu(p1, px, p2)
                    tsh = th.get("createdAt") or t_decision_iso
                    tsd = td.get("createdAt") or t_decision_iso
                    tsa = ta.get("createdAt") or t_decision_iso
                    all_ts.extend([tsh, tsd, tsa])
                    state["1x2"] = {
                        "p1": float(p1),
                        "px": float(px),
                        "p2": float(p2),
                        "shin_z": float(z),
                        "mu_1x2": float(mu_1x2),
                        "ts": max(tsh, tsd, tsa)
                    }

        if all_ts:
            state["max_tick_ts"] = max(all_ts)
        else:
            state["max_tick_ts"] = t_decision_iso

        return state

    def extract_full_microstructure_features(
        self,
        fixture_id: str,
        kickoff_iso: str,
        t_decision_iso: str,
        t_open_iso: str
    ) -> dict:
        t_dec_dt = parse_iso(t_decision_iso)
        t_open_dt = parse_iso(t_open_iso)
        dt_hours = max(1.0, (t_dec_dt - t_open_dt).total_seconds() / 3600.0)

        # 1. Decision States
        st_pin_dec = self.extract_state_at_timestamp(fixture_id, kickoff_iso, t_decision_iso, "pinnacle")
        st_sing_dec = self.extract_state_at_timestamp(fixture_id, kickoff_iso, t_decision_iso, "singbet")
        st_1x_dec = self.extract_state_at_timestamp(fixture_id, kickoff_iso, t_decision_iso, "1xbet")

        # 2. Opening Baseline State (Pinnacle)
        st_pin_open = self.extract_state_at_timestamp(fixture_id, kickoff_iso, t_open_iso, "pinnacle")

        # Feature defaults
        feat = {
            "feat_A_delta_mu_sup": 0.0,
            "feat_A_delta_sigma_tot": 0.0,
            "feat_A_velocity_mu": 0.0,
            "feat_B_div_mu_pin_sing": 0.0,
            "feat_B_div_sigma_pin_sing": 0.0,
            "feat_C_tension_1x2_ah": 0.0,
            "feat_D_shin_z": 0.0,
            "feat_D_delta_shin_z": 0.0,
            "feat_D_sigma_cross_book_mu": 0.0
        }

        # Group A: Steam
        if st_pin_dec and st_pin_dec.get("mu_sup") is not None and st_pin_open and st_pin_open.get("mu_sup") is not None:
            d_mu = st_pin_dec["mu_sup"] - st_pin_open["mu_sup"]
            feat["feat_A_delta_mu_sup"] = float(d_mu)
            feat["feat_A_velocity_mu"] = float(d_mu / dt_hours)

        if st_pin_dec and st_pin_dec.get("sigma_tot") is not None and st_pin_open and st_pin_open.get("sigma_tot") is not None:
            feat["feat_A_delta_sigma_tot"] = float(st_pin_dec["sigma_tot"] - st_pin_open["sigma_tot"])

        # Group B: Lead-Lag
        if st_pin_dec and st_sing_dec:
            if st_pin_dec.get("mu_sup") is not None and st_sing_dec.get("mu_sup") is not None:
                feat["feat_B_div_mu_pin_sing"] = float(st_pin_dec["mu_sup"] - st_sing_dec["mu_sup"])
            if st_pin_dec.get("sigma_tot") is not None and st_sing_dec.get("sigma_tot") is not None:
                feat["feat_B_div_sigma_pin_sing"] = float(st_pin_dec["sigma_tot"] - st_sing_dec["sigma_tot"])

        # Group C: Tension
        if st_pin_dec and st_pin_dec.get("1x2") and st_pin_dec.get("ah"):
            mu_1x2 = st_pin_dec["1x2"]["mu_1x2"]
            mu_ah = st_pin_dec["ah"]["mu_sup"]
            feat["feat_C_tension_1x2_ah"] = float(mu_1x2 - mu_ah)

        # Group D: Toxicity & Dispersion
        if st_pin_dec and st_pin_dec.get("1x2"):
            feat["feat_D_shin_z"] = float(st_pin_dec["1x2"]["shin_z"])
            if st_pin_open and st_pin_open.get("1x2"):
                feat["feat_D_delta_shin_z"] = float(st_pin_dec["1x2"]["shin_z"] - st_pin_open["1x2"]["shin_z"])

        mu_list = []
        for st in [st_pin_dec, st_sing_dec, st_1x_dec]:
            if st and st.get("mu_sup") is not None:
                mu_list.append(st["mu_sup"])
        if len(mu_list) > 1:
            feat["feat_D_sigma_cross_book_mu"] = float(np.std(mu_list))

        return {
            "features": feat,
            "pinnacle_state": st_pin_dec,
            "singbet_state": st_sing_dec,
            "1xbet_state": st_1x_dec,
            "max_feature_ts": st_pin_dec["max_tick_ts"] if st_pin_dec else t_decision_iso
        }
