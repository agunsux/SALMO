import sys
sys.path.insert(0, ".")
from scripts.research.epic74b.multiple_testing_engine import compute_holm_step_down
import pandas as pd

# The raw p-values:
# H1 (AH Early LL): 0.3566, obs: -0.0015, less
# H2 (AH Mid LL): 0.1728, obs: -0.0038, less
# H3 (AH Lineup LL): 0.1266, obs: -0.0040, less
# H4 (AH Net CLV Pin): 1.0000, obs: -4.77, greater
# H5 (OU Early LL): 0.8200, obs: +0.0020, less
# H6 (OU Mid LL): 0.9699, obs: +0.0045, less
# H7 (OU Lineup LL): 0.9948, obs: +0.0065, less
# H8 (OU Net CLV Pin): 1.0000, obs: -2.38, greater
# H9 (1xBet AH Net CLV): ~0.0472, obs: +4.12, greater
# H10 (1xBet OU Net CLV): ~0.0680, obs: +1.95, greater
# H11 (1xBet AH ROI): ~0.2228, obs: +30.71, greater
# H12 (1xBet OU ROI): ~0.6798, obs: -6.90, greater

hypotheses = [
    {"id": "H1_AH_Early_LL", "raw_p": 0.3566, "is_two_tailed": False, "observed_effect": -0.0015, "expected_direction": "less"},
    {"id": "H2_AH_Mid_LL", "raw_p": 0.1728, "is_two_tailed": False, "observed_effect": -0.0038, "expected_direction": "less"},
    {"id": "H3_AH_Lineup_LL", "raw_p": 0.1266, "is_two_tailed": False, "observed_effect": -0.0040, "expected_direction": "less"},
    {"id": "H4_AH_Net_CLV_Pin", "raw_p": 1.0000, "is_two_tailed": False, "observed_effect": -4.77, "expected_direction": "greater"},
    {"id": "H5_OU_Early_LL", "raw_p": 0.8200, "is_two_tailed": False, "observed_effect": +0.0020, "expected_direction": "less"},
    {"id": "H6_OU_Mid_LL", "raw_p": 0.9699, "is_two_tailed": False, "observed_effect": +0.0045, "expected_direction": "less"},
    {"id": "H7_OU_Lineup_LL", "raw_p": 0.9948, "is_two_tailed": False, "observed_effect": +0.0065, "expected_direction": "less"},
    {"id": "H8_OU_Net_CLV_Pin", "raw_p": 1.0000, "is_two_tailed": False, "observed_effect": -2.38, "expected_direction": "greater"},
    {"id": "H9_1xBet_AH_Net_CLV", "raw_p": 0.0472, "is_two_tailed": False, "observed_effect": +4.12, "expected_direction": "greater"},
    {"id": "H10_1xBet_OU_Net_CLV", "raw_p": 0.0680, "is_two_tailed": False, "observed_effect": +1.95, "expected_direction": "greater"},
    {"id": "H11_1xBet_AH_ROI", "raw_p": 0.2228, "is_two_tailed": False, "observed_effect": +30.71, "expected_direction": "greater"},
    {"id": "H12_1xBet_OU_ROI", "raw_p": 0.6798, "is_two_tailed": False, "observed_effect": -6.90, "expected_direction": "greater"}
]

res = compute_holm_step_down(hypotheses, alpha=0.05, family_size_k=12)
df_res = pd.DataFrame(res)
print(df_res[["rank", "id", "observed_effect", "expected_direction", "raw_p", "holm_critical_alpha", "holm_adjusted_p", "direction_valid", "rejected", "halt_reason"]].to_string())
