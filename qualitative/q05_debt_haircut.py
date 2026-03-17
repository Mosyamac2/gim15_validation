"""
Q5: Debt Crisis Onset Haircut Paradox
Tests whether debt crises self-resolve too quickly.
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_compact_world, run_steps, set_agent_field,
    make_result, determine_status, Timer, get_cal, safe_getattr
)

def run() -> dict:
    with Timer() as t:
        cal = get_cal()
        debt_gdp_mult = getattr(cal, "DEBT_CRISIS_GDP_MULT", None) if cal else None
        debt_debt_mult = getattr(cal, "DEBT_CRISIS_DEBT_MULT", None) if cal else None

        world = load_compact_world(max_agents=5)
        aid = list(world.agents.keys())[0]

        initial_ratios = [1.25, 1.50, 1.80, 2.00, 2.50, 3.00]
        results = []

        for ratio in initial_ratios:
            gdp0 = world.agents[aid].economy.gdp
            w = set_agent_field(world, aid, "economy.public_debt", gdp0 * ratio)
            # Ensure high interest rate to trigger crisis
            try:
                w = set_agent_field(w, aid, "economy.interest_rate", 0.15)
            except Exception:
                pass

            traj = run_steps(w, years=6, seed=42)
            crisis_years = []
            for step in range(1, 7):
                a = traj[step].agents[aid]
                active = safe_getattr(a, "society.debt_crisis_active_years",
                         safe_getattr(a, "debt_crisis_active_years", 0))
                crisis_years.append(int(active or 0))

            max_consecutive = 0
            current_run = 0
            for cy in crisis_years:
                if cy > 0:
                    current_run += 1
                    max_consecutive = max(max_consecutive, current_run)
                else:
                    current_run = 0

            results.append({
                "initial_debt_gdp": ratio,
                "crisis_years_per_step": crisis_years,
                "max_consecutive": max_consecutive,
            })

        # Check: at ratio 1.25-1.50, crisis should persist >= 3 years
        mid_range = [r for r in results if 1.2 <= r["initial_debt_gdp"] <= 1.5]
        persists = any(r["max_consecutive"] >= 3 for r in mid_range)

        conditions = {
            "crisis_persists_mid_range": persists,
        }
        status = determine_status(conditions)

        return make_result("Q5", status, {
            "DEBT_CRISIS_GDP_MULT": debt_gdp_mult,
            "DEBT_CRISIS_DEBT_MULT": debt_debt_mult,
            "crisis_persistence": results,
        }, gim14_comparison={"status": "PASS",
            "note": "GIM-14 crisis cleared in 1 step at debt/GDP=1.25"})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
