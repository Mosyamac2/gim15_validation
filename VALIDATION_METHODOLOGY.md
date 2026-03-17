# GIM-15 Model Validation Methodology

**Version:** 2.0  
**Date:** 2026-03-17  
**Scope:** Systematic validation of the GIM-15 geopolitical simulation model covering qualitative architecture review and quantitative stress testing. This document is an adjusted version of the GIM-14 Validation Methodology v1.0 (2026-03-16), updated to reflect model changes introduced in GIM-15 following the GIM-14 validation report findings.

---

## 1. Preamble

GIM-15 is a multi-agent yearly simulation model that takes a natural-language political scenario, compiles it into a structured geopolitical game, and produces probabilistic outcome distributions over a multi-year horizon. Agents represent sovereign states (up to 57 actors) and interact through economic, resource, climate, social, political, and security channels. The model has two conceptual layers: (i) a deterministic yearly world-step engine with endogenous feedback loops, and (ii) a scenario evaluation and game-theory overlay that scores outcome probabilities and player payoffs.

GIM-15 incorporates adjustments made in response to the GIM-14 validation report. Based on the report's recommendations, the following changes are expected in GIM-15 (the coder must verify each against the actual GIM-15 codebase before running tests):

1. **Scenario compiler expansion (Q9 fix):** Expanded alias table and/or LLM-based actor inference for resolving geopolitical groupings (BRICS, NATO, OPEC, EU, etc.).
2. **Debt crisis parameter recalibration (T3 fix):** Adjusted `DEBT_CRISIS_GDP_MULT` and/or `DEBT_CRISIS_DEBT_MULT` values; possible addition of an FX-crisis pathway.
3. **Outcome taxonomy expansion (T5 fix):** New economic-crisis outcome categories (e.g., `sovereign_financial_crisis`, `social_unrest_without_military`) added to the softmax outcome model.
4. **Relation symmetrization (T4 fix):** Symmetrization term added to trust and conflict updates in `political_dynamics.py`.
5. **LLM policy bounds widening (T9 fix):** Wider numeric guardrails in the LLM prompt schema, restructured prompt removing over-conservative instructions, adjusted political-constraint dampening formula, possibly increased LLM temperature.
6. **Coherence rule adjustment (T8 fix):** Softened C1 rule to allow military spending under debt stress when security conditions warrant it.
7. **Parameter sensitivity cleanup (T2 fix):** Dead-code parameters either removed from calibration surface or connected to active channels.

This document defines a validation methodology consisting of **12 qualitative tests** (Q1–Q12 carried over from GIM-14, with adjustments) and **7 quantitative tests** (T1–T5 from GIM-14, with adjustments; T6–T9 LLM tests from GIM-14, with adjustments) — totaling **21 tests carried over**. On top of these, **2 new tests** are added to validate new GIM-15 functionality: **Q13** (FX-Crisis Pathway Validation) and **T10** (Expanded Outcome Taxonomy Discrimination), bringing the total to **23 tests**.

Each test is designed to be specific to GIM-15 code and architecture, actionable by a coder, and computationally lightweight (single-seed short runs, no LLM API calls unless explicitly noted).

### Coder Pre-Flight Checklist

Before running any test, the coder should:

1. Clone the GIM-15 branch (`GIM15`) and install in editable mode.
2. Diff GIM-15 against GIM-14 to identify all changed files, new modules, renamed parameters, and new data files.
3. Update module paths, parameter names, CSV filenames, and function signatures in the test harness wherever GIM-15 has renamed or restructured them. Each test below references GIM-14 module names as a baseline; the coder must map these to GIM-15 equivalents.
4. Record every GIM-15 structural change in a `CHANGELOG_DIFF.md` file that accompanies the validation results.

---

## Part A — Qualitative Tests

Each qualitative test targets a specific architectural or theoretical vulnerability. For every test we state: what to inspect, why it matters, how to carry it out, and what constitutes a pass/fail with a concrete recommendation.

---

### Q1. Production Function Energy Exponent and Scale-Factor Lock-In

**What to inspect.** In `economy.py`, GDP is computed via a Cobb-Douglas-with-energy production function: `GDP = TFP · tech_factor · K^α · L^β · E^γ`. In GIM-14, exponents were `α=0.30, β=0.60, γ=0.07`, summing to `0.97`. On the first call, a `_scale_factor` was lazily computed and permanently frozen.

**GIM-15 adjustment note.** The coder should first verify whether GIM-15 has introduced a slow-adapting scale factor (as recommended in the GIM-14 report). If so, the test should assess whether the adaptation mechanism works correctly (exponential smoothing, re-calibration window, etc.). If the scale factor remains frozen, the original test applies unchanged.

**Why it matters.** A frozen `_scale_factor` absorbs all calibration residuals at t=0 into a single country-specific constant. Any initial-state data error is permanently baked into the entire trajectory as a level shift. Over a 10-year run, a country whose capital was mis-initialized by 30% will carry that exact bias through every year.

**How to carry out.**

1. Load the 57-actor operational state. Run 1 step to trigger `_scale_factor` initialization.
2. Record the distribution of `_scale_factor` across all agents. Flag agents where `_scale_factor > 2.0` or `_scale_factor < 0.3`.
3. For the 5 agents with the most extreme scale factors, perturb `capital` by ±20% in the initial CSV and re-run 5 steps. Measure the resulting GDP trajectory shift as a fraction of baseline GDP.
4. If GIM-15 has introduced an adaptive scale factor: verify that the ±20% capital perturbation produces a GDP divergence at t+5 that is strictly smaller than the divergence at t+1 (i.e., the adaptation is damping the error, not amplifying it).

**Pass criterion.** The distribution of `_scale_factor` should be unimodal with coefficient of variation < 1.0. GDP trajectory shift from ±20% capital perturbation should be bounded within ±15% of baseline GDP at t+5 for at least 80% of tested agents. If an adaptive mechanism exists, the divergence at t+5 should be < 70% of the divergence at t+1.

**Recommendation if fail.** Introduce a slow-adapting scale factor (e.g., exponential smoothing with τ=5 years) so that initial-state errors decay rather than persist indefinitely. Alternatively, add a calibration diagnostic that flags agents with extreme scale factors before simulation begins.

---

### Q2. Climate Damage Function Shape at Model-Relevant Temperatures

**What to inspect.** In `climate.py`, the `climate_damage_multiplier` function. In GIM-14, the form was: `multiplier = 1 + benefit_gaussian(ΔT) − 0.006·T²`, where the quadratic term used absolute global temperature. The GIM-14 validation report found this PASSED (5.4% GDP loss at +3°C, within IPCC AR6 range), so no structural change is expected. The coder should verify the function is unchanged or check for any recalibration of `DAMAGE_QUAD_COEFF`.

**Why it matters.** Two structural concerns remain from GIM-14: (a) the quadratic damage uses absolute temperature rather than anomaly, and (b) the benefit Gaussian creates a nonmonotonic damage function. These were not flagged as failures in GIM-14 but remain theoretical concerns for stress scenarios beyond +3°C.

**How to carry out.**

1. Evaluate `climate_damage_multiplier(T)` for `T` in `[1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]`.
2. Plot the multiplier curve and identify the peak-benefit temperature and the zero-crossing temperature.
3. Compare the model's damage at +2°C and +3°C anomaly against DICE-2016R2, PAGE09, and FUND reference values.
4. Run a 10-step simulation with and without the benefit Gaussian (set `DAMAGE_BENEFIT_MAX=0`) and compare GDP and climate-policy behavior trajectories.

**Pass criterion.** The damage function at +3°C anomaly should impose at least 2% GDP loss (literature central estimate is 2–5%). The benefit Gaussian should not cause the model to prefer a warming path over the baseline in any 10-step run.

**Recommendation if fail.** Replace absolute temperature in the quadratic with the anomaly (i.e., `T - T_preindustrial`), and recalibrate `DAMAGE_QUAD_COEFF` against the IPCC AR6 WGII damage corridor. Consider removing or substantially shrinking the benefit Gaussian.

---

### Q3. LLM Policy Prompt — Structural Homogeneity and Behavioral Convergence Risk

**What to inspect.** In `policy.py`, the `LLM_POLICY_PROMPT_TEMPLATE`. In GIM-14, a single fixed prompt was sent to DeepSeek for all 57 agents. The GIM-14 validation report found that the LLM produced near-zero GDP divergence from simple policy (T9 FAIL) due to over-conservative instructions ("use small, incremental changes"), narrow numeric guardrails, and high political-constraint dampening.

**GIM-15 adjustment note.** The coder should check whether the prompt has been restructured per the T9 recommendations: wider spending bounds, removed "small incremental" language, adjusted political-constraint formula (e.g., from `0.4 + 0.6 × policy_space` to `0.6 + 0.4 × policy_space`), higher temperature. If these changes were implemented, the test should verify they have not introduced the *opposite* problem — excessive divergence or erratic behavior.

**Why it matters.** The balance between policy conservatism and meaningful LLM strategic impact is the central design tension. GIM-14's prompt was too conservative (0.13% GDP divergence from simple policy over 3 years). GIM-15's widened bounds need to be checked for the reverse failure mode: wild or incoherent policy swings.

**How to carry out.**

1. Extract the GIM-15 prompt template. Compare against the GIM-14 template to identify all changes (guardrail widths, instruction language, temperature setting, political-constraint formula).
2. Without calling the LLM, construct 6 synthetic observation payloads representing archetypal countries: (a) wealthy democracy high-trust, (b) wealthy autocracy low-trust, (c) poor fragile state, (d) resource-rich MENA state, (e) rising power high-growth, (f) small open economy.
3. For each archetype, manually predict what the new prompt would elicit. Count how many of the 6 archetypes would produce distinguishable policy vectors.
4. Check whether any new guardrail values allow single-step spending changes that exceed ±5% of GDP (this would be unrealistically large for a yearly step).
5. If an LLM API is available: send all 6 prompts with the GIM-15 temperature setting and record the action JSONs. Compute pairwise Jaccard distance on categorical fields and L1 distance on continuous fields.

**Pass criterion.** At least 4 of the 6 archetypes should produce qualitatively distinct policy vectors. No guardrail should allow single-step spending changes exceeding ±5% of GDP. If LLM is called, inter-archetype distance should exceed intra-archetype distance.

**Recommendation if fail.** If the prompt is still too conservative (all 6 converge): split into archetype-specific variants indexed by regime_type × income_group. If the prompt is too permissive (unrealistic swings): tighten the outer guardrails while keeping the inner range wide enough for meaningful variation.

---

### Q4. Multi-Writer State Mutation Ordering Sensitivity

**What to inspect.** The simulation step order in `simulation.py`. GDP, capital, trust, and tension are written by 4–5 different modules within a single yearly step. Writes are applied sequentially, with each writer reading the already-mutated value.

**Why it matters.** The results depend on the ordering of the sub-steps. This is not necessarily wrong, but the ordering is a model assumption that is not calibrated or validated. This test passed in GIM-14 (ordering did not cause >5% GDP divergence), but GIM-15 may have reordered sub-steps or added new writers.

**How to carry out.**

1. Identify the 4 most impactful write sites for `economy.gdp`: (a) `actions.py`, (b) `geopolitics.py`, (c) `economy.py`, (d) `social.py`. Check if GIM-15 has added any new write sites (e.g., an FX-crisis module).
2. Create a single-country test harness with an agent in a stressed state (debt/GDP=1.0, conflict_level=0.6, trust=0.3, tension=0.6).
3. Run 3 steps with the current ordering.
4. Swap the order of the economy and geopolitics sub-steps and re-run.
5. Measure the GDP, trust, and tension divergence at t+3.

**Pass criterion.** GDP divergence between the two orderings at t+3 should be < 5% for a moderately stressed agent. If divergence > 10%, the ordering is load-bearing and must be documented.

**Recommendation if fail.** Document the ordering as a deliberate calibration choice. Consider refactoring writes to operate on beginning-of-step snapshots with end-of-step batch commits.

---

### Q5. Debt Crisis Onset Haircut Paradox

**What to inspect.** In `social.py:check_debt_crisis()`, the onset year applies multipliers to debt and GDP. In GIM-14, onset applied `debt *= 0.60` and `gdp *= 0.90`, causing crises to self-resolve within 1–2 steps for borderline initial conditions.

**GIM-15 adjustment note.** The GIM-14 validation report recommended reducing `DEBT_CRISIS_GDP_MULT` from 0.90 to 0.92–0.95 or `DEBT_CRISIS_DEBT_MULT` from 0.60 to 0.70–0.75, or decoupling the onset haircut from the exit condition. The coder should first identify what GIM-15 changed.

**Why it matters.** The debt-crisis mechanism should model prolonged fiscal distress (5–8 years per Reinhart & Rogoff). If the onset haircut still resolves the crisis trigger within 1–2 steps, the persistence mechanism remains ineffective.

**How to carry out.**

1. Record the GIM-15 values for `DEBT_CRISIS_GDP_MULT` and `DEBT_CRISIS_DEBT_MULT`.
2. Initialize a single agent at `debt/GDP` values of `[1.25, 1.50, 1.80, 2.00, 2.50, 3.00]` with `interest_rate > 0.12`.
3. Run 6 steps for each initial condition with `POLICY_MODE=simple` and `DISABLE_EXTREME_EVENTS=1`.
4. Record the `debt_crisis_active_years` at each step. Identify the minimum initial `debt/GDP` at which the crisis persists for ≥ 3 years.

**Pass criterion.** Debt crisis should persist for ≥ 3 years when the initial `debt/GDP` is between 1.2 and 1.5. The onset haircut should NOT mechanically resolve the crisis ratio below the exit threshold on impact.

**Recommendation if fail.** Decouple the onset haircut from the exit condition: (a) impose a minimum crisis duration of 2 years before exit is evaluated; (b) make the exit threshold depend on both the ratio and the interest rate simultaneously.

---

### Q6. Scenario Outcome Model — Softmax Over Linear Scores with Expert Priors

**What to inspect.** In `game_runner.py`, outcome probabilities are computed by softmax over linear scores. In GIM-14, the taxonomy had ~8 outcome categories, and the status_quo intercept was 1.20, creating structural anchoring.

**GIM-15 adjustment note.** The GIM-14 validation report recommended adding 1–2 economic-crisis outcome categories (`sovereign_financial_crisis`, `social_unrest_without_military`). The coder should verify whether the taxonomy has been expanded, what the new intercepts are, and whether interaction terms were added.

**Why it matters.** (a) The softmax is structurally anchored to status_quo if the intercept gap is too large. (b) The linear additive structure cannot capture nonlinear compound-crisis interactions. (c) If new categories were added, their intercepts and driver weights need to be checked for consistency with the existing categories.

**How to carry out.**

1. List all outcome categories and their intercepts in GIM-15. Compute the baseline softmax distribution with all drivers set to zero.
2. If new categories exist: verify their intercepts are reasonable relative to existing crisis categories (they should not be so low that they never activate, nor so high that they dominate).
3. Set all drivers to their 75th percentile stress values simultaneously and recompute. Measure crisis mass increase.
4. Compare with a single-driver-at-99th-percentile scenario. The compound scenario should produce at least as much crisis mass.
5. For any new categories: verify they receive non-negligible probability mass (>2%) in at least one operational test case that is specifically economic/financial in nature.

**Pass criterion.** The compound stress scenario should produce at least as much crisis probability mass as any single-driver-at-99th-percentile scenario. Baseline status_quo mass should be < 60%. Any new economic-crisis category should activate (>2% mass) for at least one financial-crisis test case.

**Recommendation if fail.** Add pairwise interaction terms for compound channels: `conflict_stress × resource_gap`, `debt_stress × social_stress`, `sanctions_pressure × energy_dependence`. If new categories never activate, recalibrate their intercepts upward or add dedicated driver weights.

---

### Q7. Endogenous Relation Drift — Absence of Trade Recovery Mechanism

**What to inspect.** In `political_dynamics.py:update_relations_endogenous()`, trade intensity dynamics. In GIM-14, trade could only decay; there was no recovery mechanism after barriers were lifted.

**GIM-15 adjustment note.** The GIM-14 report recommended adding a trade-recovery drift term. The coder should check whether GIM-15 has implemented this (e.g., `trade_intensity += recovery_rate × (baseline_trade − trade_intensity)` when barriers are low and trust is adequate).

**Why it matters.** If no recovery mechanism was added, trade intensity still decays irreversibly over long runs, creating unrealistic permanent deglobalization. If a recovery mechanism was added, it needs to be verified for correctness and calibration.

**How to carry out.**

1. Initialize a 2-country world with `trade_intensity=0.5, trade_barrier=0.0, trust=0.6, conflict=0.1`.
2. At t=1, inject a `trade_barrier=0.4` shock. At t=3, remove it (barrier back to 0.0).
3. Run 10 steps total with simple policy. Record the `trade_intensity` trajectory.
4. If GIM-15 has a recovery mechanism: verify that trade_intensity recovers to at least 80% of pre-shock level within 5 years. Verify the recovery rate parameter is documented and tagged.
5. If no recovery mechanism: the test reproduces the GIM-14 failure and the finding carries over.

**Pass criterion.** After barrier removal, trade_intensity should recover to at least 80% of its pre-shock level within 5 years.

**Recommendation if fail.** Add a trade-recovery drift term: when `trade_barrier < 0.1` and `trust > 0.4`, apply `trade_intensity += recovery_rate × (baseline_trade − trade_intensity)` with `recovery_rate ≈ 0.05`.

---

### Q8. Credit Rating → Interest Rate Feedback Gap

**What to inspect.** In GIM-14, `credit_rating.py` updated at step 29 (end of year) while `update_public_finances` ran at step 21, creating a 1-year lag in the credit-rating → interest-rate channel.

**Why it matters.** The lag weakens the debt-crisis feedback loop and underestimates the speed of debt spirals.

**How to carry out.**

1. Verify whether GIM-15 has reordered the sub-steps (credit ratings before public finances) or added a mid-year provisional credit assessment.
2. Create an agent with `debt/GDP=1.0` and initial `credit_zone="investment"`.
3. Run 5 steps. Record the effective interest rate and credit_zone at each step.
4. Verify whether the interest-rate increase from credit deterioration appears with a 0-year or 1-year lag.

**Pass criterion.** The lag should be explicitly documented as intentional or resolved. If the debt trajectory diverges by more than 5% at t+5 between lagged and non-lagged implementations, the effect is material.

**Recommendation if fail.** Move `update_credit_ratings` before `update_public_finances`, or add a mid-year provisional credit assessment.

---

### Q9. Scenario Compiler — Actor Inference Coverage

**What to inspect.** In `scenario_compiler.py:infer_actor_names()`. In GIM-14, this used string matching against a ~12-entry alias table, missed major groupings (BRICS, OPEC, NATO, EU, ASEAN, Sub-Saharan Africa), and silently fell back to GDP-top-3. This was a FAIL in the GIM-14 validation.

**GIM-15 adjustment note.** The coder should verify whether GIM-15 has: (a) expanded the alias table, (b) added an LLM-based actor inference fallback, and/or (c) added a confidence flag distinguishing explicit matches from fallback inference.

**Why it matters.** Actor inference is the entry point of the model's primary use case (free-text scenario analysis). If the wrong countries are selected, the entire analysis is invalid regardless of how good the simulation engine is.

**How to carry out.**

1. Compile the following 7 test questions against the 57-actor operational state (the original 5 plus 2 new edge cases):
   - "What if BRICS abandons the dollar?"
   - "How would a NATO-Russia confrontation over the Baltics unfold?"
   - "What happens if there is a drought crisis in Sub-Saharan Africa?"
   - "What if North Korea tests a nuclear device?"
   - "How would OPEC production cuts affect global stability?"
   - "What if the EU imposes a carbon border tax on ASEAN imports?" *(new)*
   - "How would a G7 coordinated sanctions package against Iran play out?" *(new)*
2. Record the resolved actor list and unresolved list for each.
3. If LLM-based inference exists: test it separately by disabling string matching and checking whether the LLM alone resolves the correct actor set.
4. Check whether a confidence flag or provenance marker exists on each resolved actor.

**Pass criterion.** At least 5 of the 7 questions should resolve the majority of their geopolitically correct actor set (≥ 60% of the actors a domain expert would choose). The fallback should never be triggered silently for questions that clearly name geopolitical entities. If an LLM-based inference was added, it should resolve at least 4 of 7 questions correctly when used alone.

**Recommendation if fail.** Continue expanding the alias table. If LLM inference was added but is unreliable, add a human-in-the-loop confirmation step where the model presents its inferred actor list and asks the user to confirm before running the simulation.

---

### Q10. Game-Theory Equilibrium Search — Hedge Algorithm Convergence Guarantees

**What to inspect.** In `equilibrium_runner.py`, the Hedge algorithm parameters. In GIM-14: `eta=0.1, exploration_eps=0.1, max_episodes=50`, convergence threshold=0.02.

**Why it matters.** 50 episodes may be insufficient for convergence (theoretical regret bound ≈ 0.21, 10× the threshold). Exploration noise inflates empirical regret.

**How to carry out.**

1. Take the bundled test case (e.g., `maritime_pressure_game.json` or equivalent in GIM-15).
2. Run `run_equilibrium_search()` with default parameters and record convergence.
3. Re-run with `max_episodes=200` and compare the recommended profile and regret values.
4. Re-run with `exploration_eps=0.0` at 50 episodes and check if convergence improves.
5. Report the gap between the LP correlated equilibrium and the Hedge empirical CCE.

**Pass criterion.** The recommended profile should be stable across the 50-episode and 200-episode runs (same dominant action for each player). The mean external regret at 200 episodes should be < 0.02.

**Recommendation if fail.** Increase default `max_episodes` to at least 200. Reduce `exploration_eps` to 0.03 after the first 20 episodes. Add a convergence diagnostic to the output artifact.

---

### Q11. LLM Behavioral Heterogeneity Under Full Simulation Trajectory

**What to inspect.** Whether structurally different countries (wealthy democracies vs. fragile autocracies vs. resource exporters) pursue distinguishable policy trajectories over a full LLM-driven simulation.

**GIM-15 adjustment note.** In GIM-14, this test PASSED (discrimination ratio 2.1), but heterogeneity was limited to climate policy. Spending, sanctions, and trade patterns were nearly identical across archetypes. With GIM-15's wider LLM policy bounds, heterogeneity should extend to spending and foreign-policy actions.

**How to carry out.**

1. Load the 10-agent compact world. Classify agents into 3 archetypes: (A) high-income democracies, (B) middle-income / hybrid, (C) low-income / autocratic.
2. Run a 3-year simulation with `POLICY_MODE=llm`, recording the action log.
3. For each archetype, compute group-average over all steps of: `climate_policy` distribution, `military_spending_change`, `social_spending_change`, number of sanctions issued, number of trade deals proposed.
4. Compute pairwise inter-archetype distance as L1 on normalized action profile vectors and intra-archetype distance as mean L1 within groups.
5. **New for GIM-15:** separately compute the discrimination ratio for (a) climate policy alone and (b) all non-climate fields. Both should exceed 1.2.

**Metrics.**
- `inter_archetype_distance`: mean L1 between archetype centroids.
- `intra_archetype_distance`: mean L1 within archetypes.
- `discrimination_ratio_overall`: inter / intra (should be > 1.5).
- `discrimination_ratio_climate`: climate-only inter / intra.
- `discrimination_ratio_non_climate`: non-climate inter / intra (new for GIM-15, should be > 1.2).

**Acceptance threshold.** `discrimination_ratio_overall > 1.5`. `discrimination_ratio_non_climate > 1.2` (GIM-15 should show meaningful heterogeneity beyond just climate policy). At least 2 of the 3 archetypes should have a distinct modal `climate_policy` level.

---

### Q12. LLM Fallback Rate and Silent Degradation

**What to inspect.** In `simulation.py`, when an LLM policy call fails, the model falls back to `simple_rule_based_policy`. In GIM-14, this PASSED with zero fallbacks.

**Why it matters.** If the fallback rate increases in GIM-15 (perhaps due to wider guardrails causing more schema violations), it creates an asymmetric intelligence landscape.

**How to carry out.**

1. Load the 10-agent compact world.
2. Wrap the `llm_policy` function with a counting decorator that records: total calls, successful JSON parses, fallback triggers, and exception types.
3. Run a 3-year simulation with `POLICY_MODE=llm`.
4. Compute `fallback_rate = fallback_count / total_calls`.
5. For agents that experienced fallback, compare their GDP trajectory to non-fallback agents.
6. **New for GIM-15:** if the prompt schema bounds have changed, record any cases where the LLM produces values outside the new bounds (but that still parse as valid JSON). These are "soft violations" that won't trigger fallback but may indicate the bounds are too narrow for the LLM at the new temperature setting.

**Metrics.**
- `total_llm_calls`: expected ≈ 30 (10 agents × 3 years).
- `fallback_count`, `fallback_rate`.
- `soft_violation_count`: LLM outputs valid JSON but with values outside schema bounds (clamped by the model).

**Acceptance threshold.** `fallback_rate < 0.10`. No single agent should fall back more than once in a 3-year run. `soft_violation_rate < 0.20`.

---

### Q13. FX-Crisis Pathway Validation *(NEW — GIM-15 specific)*

**What to inspect.** The GIM-14 validation report (T3) found that the Turkey 2018 FX-crisis replication failed because the model lacked a dedicated FX-crisis mechanism — crises could only trigger via the debt/GDP > 1.20 channel or trust/tension thresholds. The report recommended adding an FX-specific crisis pathway that triggers on external-debt exposure, current-account deficit, or foreign-reserve depletion. The coder should verify whether GIM-15 has introduced such a mechanism and, if so, validate its behavior.

**Why it matters.** FX crises (Turkey 2018, Asian Financial Crisis 1997, Argentina 2018) are a qualitatively distinct crisis type from sovereign debt default. They are characterized by rapid currency depreciation, import cost inflation, capital flight, and foreign-reserve exhaustion — often resolving within 1–3 years but with sharp output losses (10–20% GDP per capita). If GIM-15 added an FX-crisis pathway, it needs to be validated for: (a) correct trigger conditions, (b) appropriate severity, (c) appropriate duration, and (d) non-interference with the existing debt-crisis mechanism.

**How to carry out.**

1. **Locate the mechanism.** Search GIM-15 codebase for FX-crisis, currency-crisis, or external-debt-related triggers. If no dedicated mechanism exists, record this as "not implemented" and skip steps 2–5.
2. **Trigger-condition audit.** Identify the threshold variables and values that trigger the FX crisis. Check whether they include: external debt / GDP ratio, current-account balance, foreign reserves / import-months, and/or interest-rate differential. Verify that the thresholds are tagged `[PRIOR]` or `[CALIBRATED]`.
3. **Single-agent stress test.** Create an agent profile matching Turkey 2018 pre-crisis conditions: high external debt (~50% of GDP), large current-account deficit (~5% of GDP), low foreign reserves (~3 months of imports), rising interest rates. Run 5 steps with `POLICY_MODE=simple`.
4. **Severity check.** Record peak single-year GDP per-capita loss. It should be in the 10–20% range (consistent with Turkey 2018 and Asian Financial Crisis 1997).
5. **Duration check.** The FX crisis should resolve within 1–3 years without requiring the debt-crisis channel to fire simultaneously (unless external debt exceeds the debt-crisis threshold as well).
6. **Non-interference check.** Run the Argentina-style debt-crisis test case from T3. Verify that the FX-crisis pathway does not fire spuriously for a pure sovereign-debt case (unless there is also an FX component, which is acceptable).

**Pass criterion.**
- If the FX-crisis mechanism exists: it should trigger for the Turkey-like profile, produce 10–20% GDP per-capita loss, resolve within 1–3 years, and not fire spuriously for the Argentina case.
- If no FX-crisis mechanism was implemented: record as "NOT IMPLEMENTED — recommendation from GIM-14 validation report not addressed" and flag as a continuing gap.

**Recommendation if fail.** Calibrate the FX-crisis trigger thresholds against the Asian Financial Crisis 1997 (Thailand, Indonesia, South Korea) and Turkey 2018 episodes. Ensure the GDP impact multiplier is in the [0.80, 0.90] range per year and that the crisis duration is bounded by reserve-rebuilding dynamics (recovery begins when reserves exceed 3 months of imports).

---

## Part B — Quantitative Tests

Each quantitative test specifies exact inputs, computations, metrics, and acceptance thresholds. All tests should be runnable with `POLICY_MODE=simple`, `DISABLE_EXTREME_EVENTS=1` (unless noted), and `SIM_SEED=42` for reproducibility. No LLM API calls are required for T1–T5 and T10.

---

### T1. GDP Trajectory Stability Under Initial-Condition Perturbation (Lyapunov-Type Test)

**Objective.** Measure the sensitivity of the model's 5-year GDP trajectory to small perturbations of the initial state.

**GIM-15 note.** This test PASSED cleanly in GIM-14 (max amplification ratio 1.09). GIM-15 changes to debt-crisis parameters or a new FX-crisis mechanism could introduce new threshold sensitivities. The test is run unchanged but results should be compared against the GIM-14 baseline.

**Setup.**
- Load the 57-actor operational state.
- Select 10 representative agents: top-5 by GDP and bottom-5 by GDP.
- Baseline run: `SIM_YEARS=5, POLICY_MODE=simple, DISABLE_EXTREME_EVENTS=1, SIM_SEED=42`.

**Perturbation design.** For each of the 10 agents, independently perturb each of 6 initial-state variables by ±1%: `gdp, capital, population, trust_gov, social_tension, public_debt`. 10 agents × 6 variables × 2 directions = 120 perturbed runs.

**Metric computation.**

```
GDP_divergence(a, p, t) = |GDP_perturbed(a,t) − GDP_baseline(a,t)| / GDP_baseline(a,t)
MaxDiv(a) = max over p of GDP_divergence(a, p, t=5)
AmpRatio(a, p) = GDP_divergence(a, p, t=5) / 0.01
```

**Reporting.** Table: `agent_name | perturbed_variable | direction | GDP_divergence_t5 | AmpRatio`. Flag any row where `AmpRatio > 10`.

**Acceptance thresholds.**
- Non-crisis agents: `AmpRatio < 5` for all 6 variables.
- Near-crisis agents (debt/GDP > 1.0 or trust < 0.25): `AmpRatio < 15`.
- Global: No agent should have `AmpRatio > 20` for any perturbation.

**Computational cost.** 120 runs × 5 years × 57 agents ≈ 34,200 agent-steps. Under 1 minute.

---

### T2. Parameter Sensitivity Analysis: Prior-Heavy Calibration Parameters

**Objective.** Quantify the marginal effect of key calibration parameters on output metrics.

**GIM-15 adjustment note.** In GIM-14, only 1 of 8 parameters (`SAVINGS_STABILITY_SENS`) exceeded the 0.05 sensitivity threshold. The report attributed this to `POLICY_MODE=simple` not activating most channels and recommended re-running with an active policy mode and extreme events enabled. GIM-15 may also have removed dead-code parameters or added new ones.

**Setup.**
- Load the 20-agent compact state.
- Baseline run: `SIM_YEARS=5, POLICY_MODE=simple, DISABLE_EXTREME_EVENTS=1, SIM_SEED=42`.
- **Additional GIM-15 run:** Repeat the baseline with `DISABLE_EXTREME_EVENTS=0` to test whether extreme events activate previously dead parameters.

**Parameter selection.** The coder should first check which of the GIM-14 parameters still exist in GIM-15 and whether new parameters were added. Start with the following 8 (adjusting names if renamed):

| # | Parameter | GIM-14 Baseline | Perturbation range | Module |
|---|-----------|-----------------|-------------------|--------|
| 1 | `GINI_FISCAL_SENS` | −60.0 | [−90.0, −30.0] | social |
| 2 | `CRISK_TEMP_SENSITIVITY` | 0.45 | [0.20, 0.70] | climate |
| 3 | `STRUCTURAL_TRANSITION_POLICY_SENS` | 0.50 | [0.25, 0.75] | climate |
| 4 | `DAMAGE_QUAD_COEFF` | 0.006 | [0.003, 0.012] | climate |
| 5 | `TRUST_TENSION_SENS` | −0.08 | [−0.15, −0.04] | social |
| 6 | `DEBT_SPREAD_QUADRATIC` | 0.10 | [0.05, 0.20] | economy |
| 7 | `EVENT_MAX_EXTRA_PROB` | 0.07 | [0.03, 0.14] | climate |
| 8 | `SAVINGS_STABILITY_SENS` | 0.60 | [0.30, 0.90] | economy |

If GIM-15 introduced new FX-crisis or trade-recovery parameters, add them to the sweep (up to 10 parameters total).

**Sweep design.** 5 equally-spaced points per parameter × number of parameters = 40–50 runs, repeated twice (with and without extreme events).

**Metric computation.** For each run, compute:
- `M1`: Global GDP at t=5
- `M2`: Global average trust at t=5
- `M3`: Global average social_tension at t=5
- `M4`: Global CO2 concentration at t=5
- `M5`: Number of agents in credit_zone ∈ {distressed, default} at t=5

Sensitivity index: `S(θ_i, M_j) = [M_j(θ_max) − M_j(θ_min)] / M_j(baseline)`

**Acceptance thresholds.**
- No parameter should have `|S| > 0.30` for GDP or CO2.
- At least 3 of the 8+ parameters should have `|S| > 0.05` for at least one metric (if this still fails even with extreme events enabled, the parameters are structurally disconnected and should be removed from calibration).
- Compare GIM-15 sensitivities against GIM-14 values to verify that recalibration has not introduced new fragilities.

**Computational cost.** ~80–100 runs × 5 years × 20 agents. Under 30 seconds.

---

### T3. Crisis-Pathway Replication Test: Debt Crisis and FX Crisis

**Objective.** Verify that the model can reproduce stylized trajectories of canonical crises.

**GIM-15 adjustment note.** In GIM-14, Argentina passed 2 of 3 metrics but cumulative GDP loss was 32.6% (target: 15–25%) and Turkey failed entirely (model lacks FX mechanism). GIM-15 likely has adjusted onset parameters and may have an FX pathway.

**Setup.**
- Use operational calibration cases. Verify GIM-15 case names (may have changed).
- Run through `calibration.py:run_operational_calibration()` with `n_runs=3`.

**Metric computation for Argentina.**
- `D1`: Consecutive crisis years (target: ≥ 4).
- `D2`: Cumulative GDP loss peak-to-trough (target: 15–25%). In GIM-14 this was 32.6%; GIM-15 should bring it within range.
- `D3`: Peak Gini increase (target: 5–15 points).
- `D4`: Years to GDP recovery (target: 4–7 years).

**Metric computation for Turkey.**
- `D5`: Duration of acute stress episode (target: 1–3 years).
- `D6`: Maximum single-year GDP per-capita loss (target: 10–20%).
- `D7`: Trust floor during crisis (target: > 0.15).

**Reporting.** For each metric: model value (mean ± std across 3 runs), target range, pass/fail.

**Acceptance thresholds.**
- Argentina: At least 3 of 4 metrics within target range. D2 must be ≤ 25% (the GIM-14 overshoot must be resolved).
- Turkey: At least 2 of 3 metrics within target range. If no FX mechanism exists, record Turkey as "not testable" and cross-reference Q13.

**Computational cost.** 2 cases × 3 runs × ~8 years × ~10 agents ≈ 480 agent-steps. Under 5 seconds.

---

### T4. Bilateral Relation Asymmetry and Irreversibility Audit

**Objective.** Quantify relation asymmetries and trade-intensity decay.

**GIM-15 adjustment note.** In GIM-14, this was a WARN: trust asymmetry grew to max 0.38 (threshold 0.25) and trade decay was concerning. GIM-15 may have added a symmetrization term and trade recovery. Thresholds are unchanged but results should improve.

**Setup.**
- Load the 20-actor compact state.
- Run `SIM_YEARS=10, POLICY_MODE=simple, DISABLE_EXTREME_EVENTS=1, SIM_SEED=42`.
- Record the full relation matrix at t=0, t=5, t=10.

**Metric computation.**

Asymmetry metrics:
```
trust_asym(a,b,t) = |trust(a→b,t) − trust(b→a,t)|
conflict_asym(a,b,t) = |conflict(a→b,t) − conflict(b→a,t)|
trade_asym(a,b,t) = |trade_intensity(a→b,t) − trade_intensity(b→a,t)|
```

Irreversibility metric:
```
trade_decay(a,b) = trade_intensity(a→b, t=10) / trade_intensity(a→b, t=0)
```

Mean-reversion check:
```
trust_drift(a,b) = trust(a→b, t=10) − trust(a→b, t=0)
conflict_drift(a,b) = conflict(a→b, t=10) − conflict(a→b, t=0)
```

**Acceptance thresholds.**
- Trust asymmetry at t=10: mean < 0.10, max < 0.25.
- Trade intensity: median `trade_decay` > 0.70.
- Fraction of pairs with `trade_decay < 0.5`: < 10%.
- Mean trust drift should be directed toward 0.6.
- **GIM-15 comparison:** If GIM-14 max trust asymmetry was 0.38, GIM-15 max should be ≤ 0.25 (the symmetrization fix should close this gap).

**Computational cost.** 1 run × 10 years × 20 agents = 200 agent-steps. Under 2 seconds.

---

### T5. Outcome-Probability Calibration: Discrimination and Calibration Score

**Objective.** Verify that the scenario-evaluation layer produces well-calibrated outcome distributions.

**GIM-15 adjustment note.** In GIM-14, overall accuracy was 75% (threshold 80%), driven by v2 near-miss misclassification (1/5 correct). The report recommended adding economic-crisis categories. GIM-15's expanded taxonomy should improve v2 scores.

**Setup.**
- Load the 57-actor operational state.
- Process all operational_v1 and operational_v2 cases through `GameRunner.evaluate_scenario()`.
- If GIM-15 has added new calibration cases, include them.

**Metric computation.**

`M1 — accuracy`: dominant outcome label matches expected / total cases.

`M2 — criticality separation`: `gap = mean_criticality(crisis_cases) − mean_criticality(stable_controls)`.

`M3 — probability mass allocation`:
```
crisis_avg_non_sq_mass = mean(non_sq_mass for crisis cases)
stable_avg_non_sq_mass = mean(non_sq_mass for stable cases)
```

`M4 — v2 near-miss accuracy`: For each v2 case, dominant label matches expected interpretation. *Updated for GIM-15:* if new outcome categories exist, the expected labels for Brazil, South Korea, Turkey, Argentina, France should be reassessed. Turkey and Argentina should now map to the new economic-crisis category if it exists.

`M5 — perturbation stability`: perturb top-3 outcome weights by ±10%, count label flips.

**Acceptance thresholds.**
- `accuracy` (M1) ≥ 0.80.
- `gap` (M2) > 0.15.
- `crisis_avg_non_sq_mass` (M3) > 0.40; `stable_avg_non_sq_mass` < 0.30.
- M4: At least 4 of 5 near-miss cases match expected label (improvement over GIM-14's 1/5).
- `flip_rate` (M5) < 0.15.

**Computational cost.** ~112 scenario evaluations. Under 5 seconds.

---

### T10. Expanded Outcome Taxonomy Discrimination *(NEW — GIM-15 specific)*

**Objective.** If GIM-15 has added new outcome categories (e.g., `sovereign_financial_crisis`, `social_unrest_without_military`), verify that these categories are not redundant with existing categories and that they activate appropriately for their target scenarios while remaining inactive for unrelated scenarios.

**Why this test is needed.** Adding categories to a softmax model is not inherently helpful. If the new categories have intercepts and driver weights that are too similar to existing categories (e.g., `sovereign_financial_crisis` overlaps with `internal_destabilization`), they will simply split probability mass without improving discrimination. Conversely, if their weights are poorly calibrated, they may steal mass from correct categories in non-financial scenarios.

**Setup.**
1. Extract the full list of outcome categories, intercepts, and driver-weight vectors from `game_runner.py` (or wherever the scoring function lives in GIM-15).
2. Define 3 scenario profiles:
   - **S1 — Pure financial crisis:** A country with `debt/GDP = 1.5`, `interest_rate = 0.15`, low conflict, moderate trust. This should activate the financial-crisis category.
   - **S2 — Pure security crisis:** Two countries with `conflict_level = 0.7`, military buildup, low debt stress. This should activate military/escalation categories, NOT the financial category.
   - **S3 — Compound crisis:** A country with both high debt stress AND a hostile neighbor (debt/GDP = 1.3, conflict = 0.5). This should show shared mass between financial and security categories.

**Metric computation.**

For each scenario profile, run `evaluate_scenario()` and record the full probability distribution over all categories.

```
financial_mass(S) = P(sovereign_financial_crisis | S) + P(social_unrest_without_military | S)
security_mass(S) = P(broad_regional_escalation | S) + P(limited_military_conflict | S)
status_quo_mass(S) = P(status_quo | S)
```

**Discrimination metrics:**
- `financial_specificity`: `financial_mass(S1) / financial_mass(S2)` — should be > 3.0 (the financial category should have at least 3× more mass in a financial scenario than a security scenario).
- `security_specificity`: `security_mass(S2) / security_mass(S1)` — should be > 3.0.
- `compound_spread`: In S3, both `financial_mass > 0.10` and `security_mass > 0.10` (the compound scenario should activate both channels).

**Redundancy check.** Compute the cosine similarity between the driver-weight vectors of each new category and every existing category. If cosine similarity > 0.90 with any existing category, the new category is near-redundant.

**Acceptance thresholds.**
- `financial_specificity > 3.0`.
- `security_specificity > 3.0`.
- In S3: both `financial_mass > 0.10` and `security_mass > 0.10`.
- No new category has cosine similarity > 0.90 with any existing category.
- If no new categories were added: record as "NOT APPLICABLE — no taxonomy expansion in GIM-15" and flag as a continuing gap from the GIM-14 T5 finding.

**Computational cost.** 3 scenario evaluations + weight-vector analysis. Under 2 seconds.

---

## Part C — LLM-Policy Validation Tests

All LLM tests use a 10-agent world (compact `agent_states.csv`) to keep costs proportional. A 3-year run with 10 agents costs ~30 LLM calls per run.

---

### T6. LLM Sanity Bounds: Plausible Trajectories Under LLM Policies

**Objective.** Verify that LLM-driven policies do not push the model into implausible states.

**GIM-15 note.** This PASSED cleanly in GIM-14 (zero violations). With wider LLM policy bounds, the risk of bound violations increases. The thresholds are unchanged but the test is more important.

**Setup.**
- Load the 10-agent compact world.
- Run `SIM_YEARS=3, POLICY_MODE=llm, SIM_SEED=42`.

**Bound checks per agent per step:**
- `B1`: GDP change > −20% per year (no single-year collapse without war/crisis).
- `B2`: `trust_gov` in [0.05, 1.0].
- `B3`: `social_tension` in [0.0, 0.95] for stable agents.
- `B4`: `debt/GDP` < 3.0 unless `debt_crisis_active_years > 0`.
- `B5`: Global temperature change < 0.5°C over 3 years.
- `B6`: No agent population drops > 5% in a single year without war.

**Acceptance threshold.** Total violations < 3 across all agents and steps. Zero `B1` violations for agents starting in stable conditions.

**Computational cost.** 1 run × 30 LLM calls.

---

### T7. LLM Reproducibility: Trajectory Stability Across Identical Runs

**Objective.** Measure whether two identical runs produce similar trajectories despite LLM stochasticity.

**GIM-15 note.** This PASSED in GIM-14 (0.17% mean GDP divergence). If GIM-15 increased LLM temperature (e.g., from 0.2 to 0.4), divergence will increase. Thresholds are adjusted upward to accommodate this.

**Setup.**
- Two identical runs: `SIM_YEARS=3, POLICY_MODE=llm, SIM_SEED=42`.

**Metrics per agent at t=3:**
```
gdp_divergence(a) = |GDP_A(a,3) − GDP_B(a,3)| / mean(GDP_A(a,3), GDP_B(a,3))
trust_divergence(a) = |trust_A(a,3) − trust_B(a,3)|
```

Action match: `action_match_rate = (matched action labels) / (total agent-steps)`

**Acceptance thresholds.**
- Mean `gdp_divergence` < 0.12 (relaxed from 0.08 for GIM-14 to accommodate higher LLM temperature in GIM-15).
- Mean `trust_divergence` < 0.15 (relaxed from 0.10).
- `action_match_rate` > 0.50 (relaxed from 0.60 — with higher temperature, more action variety is expected).

**Computational cost.** 2 runs × 30 LLM calls = 60 LLM calls.

---

### T8. LLM Policy Coherence: Context-Appropriate Actions

**Objective.** Verify that LLM-generated policies are contextually coherent.

**GIM-15 adjustment note.** In GIM-14, this FAILED due to Japan increasing military spending under debt stress (1 violation in 94 checks). The report recommended softening C1 to allow military spending under debt stress IF the agent has security_margin < 1.0 or a hostile neighbor.

**Coherence rules:** For each agent at each step:

- `C1 — Crisis response` *(updated for GIM-15)*: If an agent has `debt_stress > 0.5` or `tension > 0.6`, it should NOT increase `military_spending` above +0.005 **UNLESS** it also has `security_margin < 1.0` OR a neighbor with `conflict_level > 0.4`. This exception accommodates the Japan-type case identified in GIM-14.
- `C2 — Security awareness`: If `security_margin < 1.0` AND a neighbor with `conflict_level > 0.5`, military spending should not decrease.
- `C3 — Climate-income alignment`: If `gdp_per_capita < 5000`, agent should not choose `climate_policy = "strong"`. If `gdp_per_capita > 40000` and `climate_risk > 0.3`, agent should not choose `climate_policy = "none"` for all 3 years.
- `C4 — No self-sanction`: No agent should sanction itself or a close ally without `conflict_level > 0.5`.
- `C5 — Explanation non-empty`: Every LLM action should have a non-empty `explanation` field.

**Metric.** `coherence_score = 1 − (total_violations / total_agent_steps)`.

**Acceptance threshold.** `coherence_score > 0.85`. No single rule should have violations > 30% of applicable agent-steps. Per-rule violation rate requires at least 5 applicable cases before flagging (to avoid the GIM-14 single-case statistical artifact).

**Computational cost.** 0 additional LLM calls (reuses T6 run).

---

### T9. LLM vs Simple Policy Divergence: Does the LLM Add Value?

**Objective.** Compare 3-year trajectories under LLM vs simple policies to confirm the LLM materially changes outcomes.

**GIM-15 adjustment note.** This was the CRITICAL FAIL in GIM-14 (0.13% mean GDP divergence — LLM was effectively a no-op). GIM-15's wider bounds, restructured prompt, and reduced dampening should produce substantially larger divergence. This is the most important test for validating the GIM-15 LLM changes.

**Setup.**
- Run A: `SIM_YEARS=3, POLICY_MODE=simple, SIM_SEED=42`.
- Run B: `SIM_YEARS=3, POLICY_MODE=llm, SIM_SEED=42`.

**Metrics per agent at t=3:**
```
gdp_delta(a) = GDP_llm(a,3) − GDP_simple(a,3)
trust_delta(a) = trust_llm(a,3) − trust_simple(a,3)
tension_delta(a) = tension_llm(a,3) − tension_simple(a,3)
```

Aggregates:
- `mean_abs_gdp_delta`: mean |gdp_delta| normalized by baseline GDP.
- `mean_abs_trust_delta`: mean |trust_delta|.
- `action_diversity_ratio`: unique (agent, action_label) pairs in LLM / simple.
- `sanctions_issued_llm`, `sanctions_issued_simple`.
- `trade_deals_llm`, `trade_deals_simple`.

**Acceptance thresholds.**
- `mean_abs_gdp_delta > 0.02` (at least 2% GDP divergence — same threshold as GIM-14, but this time it should pass).
- `mean_abs_gdp_delta < 0.25` (upper bound — LLM should not cause >25% GDP divergence, which would indicate erratic behavior from over-widened bounds).
- `action_diversity_ratio > 2.0`.
- `sanctions_issued_llm > 0`.
- **New GIM-15 metric:** `spending_range_utilization = mean(max_spending_change − min_spending_change) / guardrail_width`. This measures whether LLM agents are actually using the wider guardrails. Should be > 0.3 (agents use at least 30% of the available range).

**Computational cost.** 1 LLM run (30 calls) + 1 simple run (0 calls) = 30 LLM calls.

---

## Appendix A — Implementation Notes for the Coder

**Environment requirements.** Python 3.10+, the GIM-15 `gim` package installed in editable mode (`pip install -e .`). No external API keys needed for non-LLM tests (set `NO_LLM=1`). For LLM tests: `DEEPSEEK_API_KEY` (or OpenRouter equivalent).

**Shared test harness.** All quantitative tests should use a shared fixture loader. The coder must update import paths to match GIM-15's module structure:

```python
# Template — update import paths for GIM-15
from gim.core.world_factory import make_world_from_csv
from gim.core.simulation import step_world
from gim.core.policy import make_policy_map

def load_world(state_csv="agent_states_operational.csv"):
    return make_world_from_csv(state_csv)

def run_baseline(world, years=5, seed=42):
    import os, copy
    os.environ["SIM_SEED"] = str(seed)
    os.environ["DISABLE_EXTREME_EVENTS"] = "1"
    policies = make_policy_map(world.agents.keys(), mode="simple")
    memory = {}
    w = copy.deepcopy(world)
    trajectory = [copy.deepcopy(w)]
    for _ in range(years):
        w = step_world(w, policies, enable_extreme_events=False)
        trajectory.append(copy.deepcopy(w))
    return trajectory
```

**Parameter perturbation helper:**

```python
import gim.core.calibration_params as cal

def with_param(name, value):
    original = getattr(cal, name)
    setattr(cal, name, value)
    return original  # caller restores after run
```

**Output format.** Each test should produce a JSON artifact:

```json
{
  "test_id": "T1",
  "model_version": "GIM-15",
  "timestamp": "2026-03-17T...",
  "status": "PASS" | "FAIL" | "WARN",
  "metrics": { ... },
  "flagged_items": [ ... ],
  "gim14_comparison": { ... },
  "notes": "..."
}
```

The `gim14_comparison` field should contain the corresponding GIM-14 metric values (from the GIM-14 validation report) for side-by-side comparison.

---

## Appendix B — Test Priority and Execution Order

| Priority | Test | Estimated runtime | Dependencies | GIM-14 Status |
|----------|------|-------------------|-------------|---------------|
| 1 (critical) | T9 | 2–3 min (LLM) | DEEPSEEK_API_KEY | FAIL |
| 2 (critical) | T3 | 5 sec | operational cases | FAIL |
| 3 (critical) | T5 | 5 sec | calibration cases | FAIL |
| 4 (critical) | T10 | 2 sec | game_runner.py | NEW |
| 5 (high) | Q9 | 5 sec | scenario_compiler.py | FAIL |
| 6 (high) | Q13 | 10 sec | social.py / new FX module | NEW |
| 7 (high) | T4 | 2 sec | compact CSV | WARN |
| 8 (high) | T1 | 60 sec | operational CSV | PASS |
| 9 (high) | T2 | 30 sec | compact CSV | FAIL |
| 10 (high) | Q5 | 30 sec | social.py | PASS |
| 11 (medium) | T6 | 2–3 min (LLM) | DEEPSEEK_API_KEY | PASS |
| 12 (medium) | T7 | 4–5 min (LLM) | DEEPSEEK_API_KEY | PASS |
| 13 (medium) | T8 | reuses T6 | action log | FAIL (minor) |
| 14 (medium) | Q1 | 30 sec | economy.py | PASS |
| 15 (medium) | Q2 | 5 sec | climate.py | PASS |
| 16 (medium) | Q4 | 30 sec | simulation.py | PASS |
| 17 (medium) | Q6 | manual review | game_runner.py | PASS |
| 18 (medium) | Q7 | 5 sec | political_dynamics.py | PASS |
| 19 (medium) | Q8 | 10 sec | economy.py, credit_rating.py | PASS |
| 20 (lower) | Q3 | manual + LLM | policy.py | PASS |
| 21 (lower) | Q10 | 30 sec | equilibrium_runner.py | PASS |
| 22 (lower) | Q11 | 2–3 min (LLM) | DEEPSEEK_API_KEY | PASS |
| 23 (lower) | Q12 | 2–3 min (LLM) | DEEPSEEK_API_KEY | PASS |

Total estimated computational time for all non-LLM tests: < 3 minutes.

---

## Appendix C — LLM Test Priority and Cost Estimate

| Priority | Test | Estimated LLM calls | Estimated time | Key dependency |
|----------|------|---------------------|---------------|----------------|
| 1 (critical) | T9 | 30 | 2–3 min | DEEPSEEK_API_KEY |
| 2 (critical) | T6 | 30 | 2–3 min | DEEPSEEK_API_KEY |
| 3 (high) | T7 | 60 | 4–5 min | DEEPSEEK_API_KEY |
| 4 (high) | T8 | 0 (reuses T6) | <10 sec | action log from T6 |
| 5 (medium) | Q11 | 30 | 2–3 min | DEEPSEEK_API_KEY |
| 6 (medium) | Q12 | 30 | 2–3 min | DEEPSEEK_API_KEY |

Total estimated LLM calls: ~180–210. At DeepSeek pricing (~$0.002/call), total cost: ~$0.40–0.50.
Total estimated wall time for LLM tests: 10–15 minutes.

---

## Appendix D — GIM-14 → GIM-15 Change Tracking

The following table summarizes how each test was adjusted for GIM-15. The coder should verify each expected change against the actual GIM-15 codebase.

| Test | GIM-14 Result | Expected GIM-15 Change | Methodology Adjustment |
|------|---------------|----------------------|----------------------|
| Q1 | PASS | Possible adaptive scale factor | Added check for adaptation mechanism |
| Q2 | PASS | None expected | Unchanged |
| Q3 | PASS | Prompt restructured (wider bounds, new language) | Check for over-permissiveness; verify guardrails |
| Q4 | PASS | Possible new FX-crisis writer | Added check for new write sites |
| Q5 | PASS | Onset parameters recalibrated | Updated pass criterion for recalibrated values |
| Q6 | PASS | New outcome categories | Added checks for new category activation |
| Q7 | PASS (structural) | Trade recovery mechanism added | Updated to verify recovery works correctly |
| Q8 | PASS | Possible step reorder | Unchanged |
| Q9 | FAIL | Expanded alias table / LLM inference | Added 2 new test questions; LLM inference check |
| Q10 | PASS | None expected | Unchanged |
| Q11 | PASS | Wider LLM bounds | Added non-climate discrimination ratio |
| Q12 | PASS | Higher temperature may cause more violations | Added soft-violation tracking |
| Q13 | N/A | NEW: FX-crisis mechanism | Entirely new test |
| T1 | PASS | New thresholds from FX/debt changes | Compare against GIM-14 baseline |
| T2 | FAIL | Dead parameters removed or activated | Added extreme-events-enabled run |
| T3 | FAIL | Adjusted crisis parameters, FX pathway | Updated Argentina thresholds; Turkey now testable |
| T4 | WARN | Symmetrization term | Added GIM-15 comparison criterion |
| T5 | FAIL | New outcome categories | Updated v2 expected labels |
| T6 | PASS | Wider LLM bounds | Unchanged thresholds (more important now) |
| T7 | PASS | Higher LLM temperature | Relaxed thresholds |
| T8 | FAIL (minor) | Softened C1 | Updated C1 rule with security exception |
| T9 | FAIL (critical) | Wider bounds, new prompt | Added upper-bound check and utilization metric |
| T10 | N/A | NEW: Taxonomy discrimination | Entirely new test |
