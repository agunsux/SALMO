# EPIC 71 — PHASE 3: OPTA STATISTICAL FEATURE CATALOG & TAXONOMY

**SALMO.DEV & HandicapLab — Quantitative Research Data Preservation**  
**Audit Executed:** 2026-11-18  
**Branch:** `epic71/opta-feature-intelligence`  
**Governance State:** FORENSIC AUDIT COMPLETE — FEATURE TAXONOMY LOCKED  

---

## 1. Executive Summary & Family Classification

The preserved Dribble360 team-match corpus contains 298 candidate statistical metrics across 70,392 unique match observations. 

To prevent multi-collinearity and arbitrary feature proliferation, we classify all attributes into **10 functional feature families**:

```
                                  ┌──────────────────────────────┐
                                  │   303 Opta Raw Attributes    │
                                  └──────────────┬───────────────┘
                                                 │
                   ┌─────────────────────────────┼─────────────────────────────┐
                   │                             │                             │
                   ▼                             ▼                             ▼
       ┌───────────────────────┐   ┌───────────────────────┐   ┌───────────────────────┐
       │ xG & Chance Quality   │   │ Shot Volume & Quality │   │ Box Entries & Attacks │
       │ (24 Attributes)       │   │ (27 Attributes)       │   │ (29 Attributes)       │
       └───────────────────────┘   └───────────────────────┘   └───────────────────────┘
                   │                             │                             │
                   ▼                             ▼                             ▼
       ┌───────────────────────┐   ┌───────────────────────┐   ┌───────────────────────┐
       │ Possession & Dominance│   │ Passing & Progression │   │ Defensive Actions     │
       │ (7 Attributes)        │   │ (27 Attributes)       │   │ (18 Attributes)       │
       └───────────────────────┘   └───────────────────────┘   └───────────────────────┘
                   │                             │                             │
                   ▼                             ▼                             ▼
       ┌───────────────────────┐   ┌───────────────────────┐   ┌───────────────────────┐
       │ Pressing & Recoveries │   │ Set Pieces            │   │ Goalkeeper & Other    │
       │ (5 Attributes)        │   │ (9 Attributes)        │   │ (142 Attributes)      │
       └───────────────────────┘   └───────────────────────┘   └───────────────────────┘
```

---

## 2. Detailed Family Breakdown & Candidate Screening

### Family 1: Expected Goals & Chance Quality (24 Attributes)
* **Core Metrics:** `expected_goals` (xG), `expected_goals_conceded` (xGA), `big_chance_created`, `big_chance_missed`, `open_play_pass`.
* **Missingness:** 8.4% (well populated in top European flights).
* **Predictive Hypothesis:** xG and big chance creation measure underlying process rather than noisy conversion luck, identifying teams that are over- or under-performing their points total.
* **Selection Status:** **PRIMARY CANDIDATE FAMILY (Model C & Model D)**.

### Family 2: Shot Volume & Shot Accuracy (27 Attributes)
* **Core Metrics:** `total_scoring_att` (total shots), `ontarget_scoring_att` (shots on target), `blocked_scoring_att`, `shot_off_target`, `hit_woodwork`.
* **Missingness:** 4.1% (consistently populated across all leagues).
* **Predictive Hypothesis:** Shot volume indicates territory and match tempo; shot on target ratio captures shot quality and finishing threat.
* **Selection Status:** **APPROVED (Model D)**.

### Family 3: Box Entries & Dangerous Attacks (29 Attributes)
* **Core Metrics:** `touches_in_opp_box`, `total_cross`, `accurate_cross`, `deep_completions`.
* **Missingness:** 12.8%.
* **Predictive Hypothesis:** Touches inside the 18-yard box isolate dangerous final-third control better than generic possession percentages.
* **Selection Status:** **APPROVED (Model E)**.

### Family 4: Possession & Territory (7 Attributes)
* **Core Metrics:** `possession_percentage`, `total_touches`, `final_third_entries`.
* **Missingness:** 2.6%.
* **Predictive Hypothesis:** Possession without shot generation is largely non-predictive ("sterile possession"); useful primarily as a style interaction feature.
* **Selection Status:** **SECONDARY CANDIDATE**.

### Family 5: Passing & Progression (27 Attributes)
* **Core Metrics:** `accurate_pass`, `total_pass`, `pass_accuracy_percentage`, `backward_pass`, `long_pass`.
* **Missingness:** 3.8%.
* **Predictive Hypothesis:** Measures build-up style and press resistance. Highly correlated with raw possession.
* **Selection Status:** **REGULARIZED ONLY**.

### Family 6: Defensive Actions (18 Attributes)
* **Core Metrics:** `won_tackle`, `total_tackle`, `interception`, `effective_clearance`, `blocked_pass`, `clean_sheet`.
* **Missingness:** 6.2%.
* **Predictive Hypothesis:** Defensive volume (tackles + interceptions) captures ball-winning frequency and backline stability.
* **Selection Status:** **APPROVED (Model E)**.

### Family 7: Pressing & Recoveries (5 Attributes)
* **Core Metrics:** `ball_recovery`, `won_contest`, `ground_duel_won`, `aerial_won`.
* **Missingness:** 14.1%.
* **Predictive Hypothesis:** Pressing intensity and high turnover generation disrupt opponent buildup.
* **Selection Status:** **EXPLORATORY CANDIDATE**.

### Family 8: Set Pieces (9 Attributes)
* **Core Metrics:** `corner_taken`, `fk_foul_won`, `fk_foul_lost`, `penalty_won`, `penalty_conceded`.
* **Missingness:** 5.5%.
* **Predictive Hypothesis:** High corner counts correlate with defensive pinning; penalties are high-variance events.
* **Selection Status:** **SECONDARY CANDIDATE**.

### Family 9: Goalkeeper Performance (10 Attributes)
* **Core Metrics:** `saves`, `keeper_claims`, `keeper_diving_save`, `smother`.
* **Missingness:** 18.2%.
* **Predictive Hypothesis:** Goalkeeping save percentage over expected goals measures shot-stopping shot suppression.
* **Selection Status:** **HIGH VARIANCE (Regularized)**.

### Family 10: Other / Secondary / Sparse Attributes (142 Attributes)
* **Metrics:** Obscure event counts (e.g. `dive_tackle`, `unsuccessful_touch`, `referee_booking_points`).
* **Missingness:** > 65% or zero variance.
* **Selection Status:** **EXCLUDED FROM MODELING** to eliminate noise and spurious correlations.

---

## 3. Approved Pre-Match Rolling Features

From the screened families, we construct **5 core pre-match differential features** ($N=5$ rolling window, strictly $t-1$ lag):

1. **$\Delta \text{xG}_{\text{roll5}}$ (Net Expected Goal Process):**
   $$\Delta \text{xG}_{\text{roll5}} = \text{xG}_{\text{roll5}}(\text{Home}) - \text{xG}_{\text{roll5}}(\text{Away})$$
2. **$\Delta \text{SOT}_{\text{roll5}}$ (Net Shots on Target Dominance):**
   $$\Delta \text{SOT}_{\text{roll5}} = \text{SOT}_{\text{roll5}}(\text{Home}) - \text{SOT}_{\text{roll5}}(\text{Away})$$
3. **$\Delta \text{BoxTouches}_{\text{roll5}}$ (Net Danger Zone Control):**
   $$\Delta \text{Box}_{\text{roll5}} = \text{BoxTouches}_{\text{roll5}}(\text{Home}) - \text{BoxTouches}_{\text{roll5}}(\text{Away})$$
4. **$\Delta \text{DefensiveActions}_{\text{roll5}}$ (Net Ball Winning Volume):**
   $$\Delta \text{Def}_{\text{roll5}} = (\text{Tackles} + \text{Interceptions})_{\text{roll5}}(\text{Home}) - (\text{Tackles} + \text{Interceptions})_{\text{roll5}}(\text{Away})$$
5. **$\Delta \text{Rest}$ (Rest Differential in Days):**
   $$\Delta \text{Rest} = \text{DaysRest}(\text{Home}) - \text{DaysRest}(\text{Away})$$

---

## 4. Phase 3 Conclusion

Out of 298 attributes, **5 high-signal, low-missingness rolling differential features** have been selected for controlled experimentation. The remaining attributes are archived in the catalog to prevent data mining and overfitting.

---
*Proceed to Phase 4 & 5: `docs/epic71/EPIC71_MODEL_EXPERIMENTS.md` for controlled walk-forward experiments across Models A through G.*
