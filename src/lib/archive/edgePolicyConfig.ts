// src/lib/archive/edgePolicyConfig.ts
// Reviewed live policy; research exports must not overwrite this file.
// Historical inputs originate in salmo_walkforward_edge_audit_2021_2027.json.

export type EdgePolicyStatus = 'GO' | 'SHADOW' | 'PILOT_WATCHLIST' | 'DISABLED';

export type ArchiveBacktestMarket = 'ML' | 'AH' | 'OU25' | 'BTTS';

export type MarketRegime = 'EARLY_SEASON' | 'MID_SEASON' | 'LATE_SEASON';

export interface LeagueMarketEdgePolicy {
  leagueCode: string;
  market: ArchiveBacktestMarket;
  status: EdgePolicyStatus;
  recommendedStrategy: string;
  recommendedVenue: string;
  minEvPct: number;
  oosBets: number;
  oosMeanClvPct: number | null;
  oosFlatYieldPct: number;
  oosYieldPValue: number;
  oosEce?: number;
  oosSeasons?: string[];
}

export interface EdgePolicyGuardrails {
  minDecimalOdds: number;
  maxDecimalOdds: number;
  maxExecutableEvPct: number;
  minConfidenceScore: number;
  minPoweredSampleSize: number;
  maxCalibrationEce: number;
  regimeEvSurchargePct: Record<MarketRegime, number>;
  bttsMode: 'RESEARCH_ONLY';
}

export const EDGE_POLICY_GENERATED_AT_UTC = "2026-12-05T15:30:00.000000+00:00";
export const POLICY_VERSION = "2026-12-11-phase7d-e3-swap";

export const EDGE_POLICY_GUARDRAILS: EdgePolicyGuardrails = {
  minDecimalOdds: 1.45,
  maxDecimalOdds: 4.5,
  maxExecutableEvPct: 15.0,
  minConfidenceScore: 0.65,
  minPoweredSampleSize: 200,
  maxCalibrationEce: 0.05,
  regimeEvSurchargePct: {
    EARLY_SEASON: 1.5,
    MID_SEASON: 0.0,
    LATE_SEASON: 1.5,
  },
  bttsMode: 'RESEARCH_ONLY',
};

/**
 * Learned Log-Linear Opinion Pool blend weights w_(tier, market, regime)
 * optimized strictly on validation season 2425 (zero holdout leakage).
 * P_blend propto P_model^w * P_sharp_open^(1 - w)
 */
export const HYBRID_BLEND_WEIGHTS: Record<string, number> = {
  "tier1_AH_EARLY_SEASON": 0.0,
  "tier1_AH_LATE_SEASON": 0.0,
  "tier1_AH_MID_SEASON": 0.0,
  "tier1_BTTS_EARLY_SEASON": 0.2452,
  "tier1_BTTS_LATE_SEASON": 0.1241,
  "tier1_BTTS_MID_SEASON": 0.5458,
  "tier1_ML_EARLY_SEASON": 0.0,
  "tier1_ML_LATE_SEASON": 0.0,
  "tier1_ML_MID_SEASON": 0.0,
  "tier1_OU25_EARLY_SEASON": 0.0,
  "tier1_OU25_LATE_SEASON": 0.1325,
  "tier1_OU25_MID_SEASON": 0.0,
  "tier2_AH_EARLY_SEASON": 0.0,
  "tier2_AH_LATE_SEASON": 0.306,
  "tier2_AH_MID_SEASON": 0.0,
  "tier2_BTTS_EARLY_SEASON": 0.1537,
  "tier2_BTTS_LATE_SEASON": 0.0264,
  "tier2_BTTS_MID_SEASON": 0.0,
  "tier2_ML_EARLY_SEASON": 0.0,
  "tier2_ML_LATE_SEASON": 0.306,
  "tier2_ML_MID_SEASON": 0.0,
  "tier2_OU25_EARLY_SEASON": 0.2327,
  "tier2_OU25_LATE_SEASON": 0.2803,
  "tier2_OU25_MID_SEASON": 0.0
};

/**
 * Portfolio-level (ALL 12 leagues pooled) pre-match executable market verdicts.
 * Zero closing-line oracle policies are ever included in production configs.
 */
export const AGGREGATE_MARKET_EDGE_POLICIES: LeagueMarketEdgePolicy[] = [
  {
    "leagueCode": "ALL",
    "market": "AH",
    "status": "PILOT_WATCHLIST",
    "recommendedStrategy": "M3_Hybrid_MarketBlend",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 250,
    "oosMeanClvPct": 2.13,
    "oosFlatYieldPct": 4.286,
    "oosYieldPValue": 0.2368
  },
  {
    "leagueCode": "ALL",
    "market": "ML",
    "status": "GO",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 1393,
    "oosMeanClvPct": 2.504,
    "oosFlatYieldPct": 8.341,
    "oosYieldPValue": 0.005
  },
  {
    "leagueCode": "ALL",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 318,
    "oosMeanClvPct": 1.082,
    "oosFlatYieldPct": -2.95,
    "oosYieldPValue": 0.7173
  }
];

/**
 * Empirically audited League x Market deployment allowlist from 4-fold expanding
 * walk-forward backtest (seasons 2324-2627, 1,000x weekly block-bootstrap, EV <= +15% guard).
 * Any pocket not marked 'GO' MUST remain gated / research-only in production.
 */
// ML-only release evidence: M4_TopDown_SharpOpen @ market_max_open, odds [1.45, 4.50],
// EV (+2%, +15%], four OOS folds (2324–2627). Checked-in ML pocket rows match
// the parquet recompute (scripts/research/reconcile_core_ml_audit.py).
// Core-5 (I1/D1/E0/E1/T1): n=762, +3.127% Avg CLV, +17.819% Flat ROI, +135.78u PnL, 19.45u MaxDD.
// Phase 7B/7C 3-for-3 Zero-Quota Slot Swap (B1/SP1/F1 retired from active scan -> I2/E2/G1 active):
//   - I2 (Italy Serie B) ML -> GO: n=198, +3.787% CLV, +26.81% ROI, p=0.0070, 4/4 seasons positive.
//   - E2 (England League One) ML -> PILOT_WATCHLIST (public with transparent Pilot badge): n=156, +1.674% CLV, +7.20% ROI, p=0.2557.
//   - G1 (Greece Super League) ML -> SHADOW (private forward CLV observation): n=90, +1.473% CLV, +4.50% ROI, p=0.4076.
// F1 and SP1 remain SHADOW (retired from active scanner); B1 and unverified AH/OU25 pockets remain DISABLED.
// P1 retains historical SHADOW policies; E3 replaces its active slot (ML pilot only). OOS evidence is not a verified forward track record.
export const LEAGUE_MARKET_EDGE_POLICIES: LeagueMarketEdgePolicy[] = [
  {"leagueCode":"B1","market":"BTTS","status":"DISABLED","recommendedStrategy":"NONE","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {"leagueCode":"P1","market":"BTTS","status":"SHADOW","recommendedStrategy":"RESEARCH_ONLY","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {"leagueCode":"SC0","market":"BTTS","status":"SHADOW","recommendedStrategy":"RESEARCH_ONLY","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {"leagueCode":"I1","market":"BTTS","status":"SHADOW","recommendedStrategy":"RESEARCH_ONLY","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {"leagueCode":"I2","market":"BTTS","status":"SHADOW","recommendedStrategy":"RESEARCH_ONLY","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {"leagueCode":"T1","market":"BTTS","status":"SHADOW","recommendedStrategy":"RESEARCH_ONLY","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {"leagueCode":"E1","market":"BTTS","status":"SHADOW","recommendedStrategy":"RESEARCH_ONLY","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {"leagueCode":"E2","market":"BTTS","status":"SHADOW","recommendedStrategy":"RESEARCH_ONLY","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {"leagueCode":"G1","market":"BTTS","status":"SHADOW","recommendedStrategy":"RESEARCH_ONLY","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {"leagueCode":"E0","market":"BTTS","status":"SHADOW","recommendedStrategy":"RESEARCH_ONLY","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {"leagueCode":"SP1","market":"BTTS","status":"SHADOW","recommendedStrategy":"RESEARCH_ONLY","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {"leagueCode":"D1","market":"BTTS","status":"SHADOW","recommendedStrategy":"RESEARCH_ONLY","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {"leagueCode":"F1","market":"BTTS","status":"SHADOW","recommendedStrategy":"RESEARCH_ONLY","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {
    "leagueCode": "B1",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 44,
    "oosMeanClvPct": 3.596,
    "oosFlatYieldPct": -14.386,
    "oosYieldPValue": 0.8641
  },
  {
    "leagueCode": "B1",
    "market": "ML",
    "status": "DISABLED",
    "recommendedStrategy": "M3_Hybrid_MarketBlend",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 71,
    "oosMeanClvPct": 1.017,
    "oosFlatYieldPct": -32.394,
    "oosYieldPValue": 0.975
  },
  {
    "leagueCode": "B1",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 44,
    "oosMeanClvPct": 0.825,
    "oosFlatYieldPct": 3.636,
    "oosYieldPValue": 0.3966
  },
  {
    "leagueCode": "D1",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M2_Enhanced_DC_Elo_ProxyXG",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 442,
    "oosMeanClvPct": -1.399,
    "oosFlatYieldPct": -9.394,
    "oosYieldPValue": 0.991
  },
  {
    "leagueCode": "D1",
    "market": "ML",
    "status": "GO",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 99,
    "oosMeanClvPct": 3.509,
    "oosFlatYieldPct": 10.081,
    "oosYieldPValue": 0.2727
  },
  {
    "leagueCode": "D1",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M3_Hybrid_MarketBlend",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 34,
    "oosMeanClvPct": -1.866,
    "oosFlatYieldPct": 7.735,
    "oosYieldPValue": 0.3926
  },
  {
    "leagueCode": "E0",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 30,
    "oosMeanClvPct": 1.712,
    "oosFlatYieldPct": -0.117,
    "oosYieldPValue": 0.5275
  },
  {
    "leagueCode": "E0",
    "market": "ML",
    "status": "GO",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 117,
    "oosMeanClvPct": 3.344,
    "oosFlatYieldPct": 10.718,
    "oosYieldPValue": 0.2218
  },
  {
    "leagueCode": "E0",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M3_Hybrid_MarketBlend",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 65,
    "oosMeanClvPct": -0.769,
    "oosFlatYieldPct": 36.938,
    "oosYieldPValue": 0.016
  },
  {
    "leagueCode": "E1",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M3_Hybrid_MarketBlend",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 56,
    "oosMeanClvPct": 1.174,
    "oosFlatYieldPct": 17.188,
    "oosYieldPValue": 0.044
  },
  {
    "leagueCode": "E1",
    "market": "ML",
    "status": "GO",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 147,
    "oosMeanClvPct": 2.336,
    "oosFlatYieldPct": 16.653,
    "oosYieldPValue": 0.0629
  },
  {
    "leagueCode": "E1",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 33,
    "oosMeanClvPct": 2.726,
    "oosFlatYieldPct": -9.515,
    "oosYieldPValue": 0.6973
  },
  {
    "leagueCode": "E2",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 43,
    "oosMeanClvPct": 0.524,
    "oosFlatYieldPct": -3.6,
    "oosYieldPValue": 0.6234
  },
  {
    "leagueCode": "E2",
    "market": "ML",
    "status": "PILOT_WATCHLIST",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 156,
    "oosMeanClvPct": 1.674,
    "oosFlatYieldPct": 7.2,
    "oosYieldPValue": 0.2557
  },
  {
    "leagueCode": "E2",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 50,
    "oosMeanClvPct": 0.602,
    "oosFlatYieldPct": 13.62,
    "oosYieldPValue": 0.1658
  },
  {"leagueCode":"E3","market":"ML","status":"PILOT_WATCHLIST","recommendedStrategy":"M4_TopDown_SharpOpen","recommendedVenue":"market_max_open","minEvPct":2.0,"oosBets":159,"oosMeanClvPct":2.307,"oosFlatYieldPct":5.868,"oosYieldPValue":0.3247,"oosEce":0.01664,"oosSeasons":["2324","2425","2526","2627"]},
  {"leagueCode":"E3","market":"AH","status":"DISABLED","recommendedStrategy":"M4_TopDown_SharpOpen","recommendedVenue":"market_max_open","minEvPct":2.0,"oosBets":48,"oosMeanClvPct":2.715,"oosFlatYieldPct":10.604,"oosYieldPValue":0.2148,"oosEce":0.02755,"oosSeasons":["2324","2425","2526","2627"]},
  {"leagueCode":"E3","market":"OU25","status":"DISABLED","recommendedStrategy":"M4_TopDown_SharpOpen","recommendedVenue":"market_max_open","minEvPct":2.0,"oosBets":36,"oosMeanClvPct":0.829,"oosFlatYieldPct":16.139,"oosYieldPValue":0.1748,"oosEce":0.01201,"oosSeasons":["2324","2425","2526","2627"]},
  {"leagueCode":"E3","market":"BTTS","status":"SHADOW","recommendedStrategy":"RESEARCH_ONLY","recommendedVenue":"NONE","minEvPct":3,"oosBets":0,"oosMeanClvPct":null,"oosFlatYieldPct":0,"oosYieldPValue":1},
  {
    "leagueCode": "F1",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M2_Enhanced_DC_Elo_ProxyXG",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 473,
    "oosMeanClvPct": -0.82,
    "oosFlatYieldPct": -8.73,
    "oosYieldPValue": 0.969
  },
  {
    "leagueCode": "F1",
    "market": "ML",
    "status": "SHADOW",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 129,
    "oosMeanClvPct": 2.383,
    "oosFlatYieldPct": -2.271,
    "oosYieldPValue": 0.5924
  },
  {
    "leagueCode": "F1",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M3_Hybrid_MarketBlend",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 40,
    "oosMeanClvPct": 0.538,
    "oosFlatYieldPct": 11.625,
    "oosYieldPValue": 0.2847
  },
  {
    "leagueCode": "G1",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 52,
    "oosMeanClvPct": 0.184,
    "oosFlatYieldPct": -0.913,
    "oosYieldPValue": 0.5115
  },
  {
    "leagueCode": "G1",
    "market": "ML",
    "status": "SHADOW",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 90,
    "oosMeanClvPct": 1.473,
    "oosFlatYieldPct": 4.5,
    "oosYieldPValue": 0.4076
  },
  {
    "leagueCode": "G1",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M3_Hybrid_MarketBlend",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 57,
    "oosMeanClvPct": -1.017,
    "oosFlatYieldPct": 3.439,
    "oosYieldPValue": 0.4386
  },
  {
    "leagueCode": "I1",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M2_Enhanced_DC_Elo_ProxyXG",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 615,
    "oosMeanClvPct": -0.996,
    "oosFlatYieldPct": -6.215,
    "oosYieldPValue": 0.955
  },
  {
    "leagueCode": "I1",
    "market": "ML",
    "status": "GO",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 191,
    "oosMeanClvPct": 4.031,
    "oosFlatYieldPct": 28.696,
    "oosYieldPValue": 0.006
  },
  {
    "leagueCode": "I1",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M3_Hybrid_MarketBlend",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 51,
    "oosMeanClvPct": -2.964,
    "oosFlatYieldPct": -14.137,
    "oosYieldPValue": 0.7942
  },
  {
    "leagueCode": "I2",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 32,
    "oosMeanClvPct": 1.505,
    "oosFlatYieldPct": 27.03,
    "oosYieldPValue": 0.029
  },
  {
    "leagueCode": "I2",
    "market": "ML",
    "status": "GO",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 198,
    "oosMeanClvPct": 3.787,
    "oosFlatYieldPct": 26.81,
    "oosYieldPValue": 0.007
  },
  {
    "leagueCode": "I2",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 14,
    "oosMeanClvPct": 3.92,
    "oosFlatYieldPct": 39.64,
    "oosYieldPValue": 0.0619
  },
  {
    "leagueCode": "N1",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M2_Enhanced_DC_Elo_ProxyXG",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 412,
    "oosMeanClvPct": -0.689,
    "oosFlatYieldPct": -7.002,
    "oosYieldPValue": 0.963
  },
  {
    "leagueCode": "N1",
    "market": "ML",
    "status": "DISABLED",
    "recommendedStrategy": "M3_Hybrid_MarketBlend",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 41,
    "oosMeanClvPct": 0.819,
    "oosFlatYieldPct": -15.683,
    "oosYieldPValue": 0.7802
  },
  {
    "leagueCode": "N1",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M3_Hybrid_MarketBlend",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 55,
    "oosMeanClvPct": -1.739,
    "oosFlatYieldPct": -25.309,
    "oosYieldPValue": 0.9491
  },
  {
    "leagueCode": "P1",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M2_Enhanced_DC_Elo_ProxyXG",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 483,
    "oosMeanClvPct": -0.819,
    "oosFlatYieldPct": -3.723,
    "oosYieldPValue": 0.8462
  },
  {
    "leagueCode": "P1",
    "market": "ML",
    "status": "SHADOW",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 61,
    "oosMeanClvPct": -0.103,
    "oosFlatYieldPct": 11.443,
    "oosYieldPValue": 0.2907
  },
  {
    "leagueCode": "P1",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M3_Hybrid_MarketBlend",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 36,
    "oosMeanClvPct": -2.82,
    "oosFlatYieldPct": 1.167,
    "oosYieldPValue": 0.4925
  },
  {
    "leagueCode": "SC0",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M2_Enhanced_DC_Elo_ProxyXG",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 358,
    "oosMeanClvPct": -0.463,
    "oosFlatYieldPct": -9.712,
    "oosYieldPValue": 0.964
  },
  {
    "leagueCode": "SC0",
    "market": "ML",
    "status": "SHADOW",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 46,
    "oosMeanClvPct": 1.948,
    "oosFlatYieldPct": 37.739,
    "oosYieldPValue": 0.0729
  },
  {
    "leagueCode": "SC0",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M2_Enhanced_DC_Elo_ProxyXG",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 347,
    "oosMeanClvPct": -2.482,
    "oosFlatYieldPct": 6.657,
    "oosYieldPValue": 0.0999
  },
  {
    "leagueCode": "SP1",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 31,
    "oosMeanClvPct": 0.689,
    "oosFlatYieldPct": -1.871,
    "oosYieldPValue": 0.5405
  },
  {
    "leagueCode": "SP1",
    "market": "ML",
    "status": "SHADOW",
    "recommendedStrategy": "M3_Hybrid_MarketBlend",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 126,
    "oosMeanClvPct": 3.619,
    "oosFlatYieldPct": -4.921,
    "oosYieldPValue": 0.6663
  },
  {
    "leagueCode": "SP1",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M2_Enhanced_DC_Elo_ProxyXG",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 555,
    "oosMeanClvPct": -3.342,
    "oosFlatYieldPct": -1.056,
    "oosYieldPValue": 0.5834
  },
  {
    "leagueCode": "T1",
    "market": "AH",
    "status": "DISABLED",
    "recommendedStrategy": "M3_Hybrid_MarketBlend",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 30,
    "oosMeanClvPct": 3.279,
    "oosFlatYieldPct": 6.8,
    "oosYieldPValue": 0.3596
  },
  {
    "leagueCode": "T1",
    "market": "ML",
    "status": "GO",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 208,
    "oosMeanClvPct": 2.551,
    "oosFlatYieldPct": 16.332,
    "oosYieldPValue": 0.0759
  },
  {
    "leagueCode": "T1",
    "market": "OU25",
    "status": "DISABLED",
    "recommendedStrategy": "M4_TopDown_SharpOpen",
    "recommendedVenue": "market_max_open",
    "minEvPct": 2.0,
    "oosBets": 35,
    "oosMeanClvPct": 0.277,
    "oosFlatYieldPct": -7.2,
    "oosYieldPValue": 0.6713
  }
];

export function getEdgePolicy(
  leagueCode: string,
  market: ArchiveBacktestMarket
): LeagueMarketEdgePolicy | undefined {
  const lg = leagueCode.trim().toUpperCase();
  if (lg === 'ALL') {
    return AGGREGATE_MARKET_EDGE_POLICIES.find((p) => p.market === market);
  }
  return LEAGUE_MARKET_EDGE_POLICIES.find((p) => p.leagueCode === lg && p.market === market);
}

export function isPocketProductionEligible(
  leagueCode: string,
  market: ArchiveBacktestMarket
): boolean {
  if (market === 'BTTS') return false;
  const policy = getEdgePolicy(leagueCode, market);
  return policy?.status === 'GO';
}

export function isPocketPilotWatchlist(
  leagueCode: string,
  market: ArchiveBacktestMarket | string = 'ML'
): boolean {
  const normalizedMarket = market === 'OU' ? 'OU25' : market;
  if (normalizedMarket === 'BTTS') return false;
  if (normalizedMarket !== 'ML' && normalizedMarket !== 'AH' && normalizedMarket !== 'OU25') {
    return false;
  }
  const policy = getEdgePolicy(leagueCode, normalizedMarket);
  return policy?.status === 'PILOT_WATCHLIST';
}

export function isLeaguePilot(leagueCode?: string | null): boolean {
  if (!leagueCode) return false;
  return isPocketPilotWatchlist(leagueCode, 'ML');
}

export function isPocketPublishedEligible(
  leagueCode: string,
  market: ArchiveBacktestMarket
): boolean {
  if (market === 'BTTS') return false;
  const policy = getEdgePolicy(leagueCode, market);
  return policy?.status === 'GO' || policy?.status === 'PILOT_WATCHLIST';
}
