"""
T3: Crisis-Pathway Replication (Argentina + Turkey)
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_compact_world, run_steps, set_agent_field,
    agent_gdp, make_result, determine_status, Timer, safe_getattr,
    agent_population
)

def run() -> dict:
    with Timer() as t:
        world = load_compact_world(max_agents=10)
        aid = list(world.agents.keys())[0]

        # --- Argentina-style debt crisis ---
        gdp0 = world.agents[aid].economy.gdp
        w_arg = set_agent_field(world, aid, "economy.public_debt", gdp0 * 1.5)
        try:
            w_arg = set_agent_field(w_arg, aid, "economy.interest_rate", 0.15)
        except Exception:
            pass

        traj_arg = run_steps(w_arg, years=8, seed=42)
        gdp_peak = gdp0
        gdp_trough = gdp0
        crisis_years = 0
        for step in range(1, 9):
            a = traj_arg[step].agents[aid]
            g = a.economy.gdp
            gdp_trough = min(gdp_trough, g)
            active = safe_getattr(a, "society.debt_crisis_active_years",
                     safe_getattr(a, "debt_crisis_active_years", 0))
            if active and int(active) > 0:
                crisis_years += 1

        cum_loss_arg = (gdp_peak - gdp_trough) / max(gdp_peak, 1e-9)

        # Gini increase
        gini0 = safe_getattr(world.agents[aid], "society.gini", 0.4)
        gini_max = gini0
        for step in range(1, 9):
            g = safe_getattr(traj_arg[step].agents[aid], "society.gini", gini0)
            gini_max = max(gini_max, g)
        gini_increase = (gini_max - gini0) * 100  # Gini points

        arg_results = {
            "crisis_duration": crisis_years,
            "cumulative_gdp_loss": round(cum_loss_arg, 4),
            "gini_increase_points": round(gini_increase, 2),
            "D1_pass": crisis_years >= 4,
            "D2_pass": 0.15 <= cum_loss_arg <= 0.25,
            "D3_pass": 5 <= gini_increase <= 15,
        }
        arg_pass_count = sum(1 for k, v in arg_results.items() if k.endswith("_pass") and v)

        # --- Turkey-style FX crisis (simplified) ---
        w_tur = set_agent_field(world, aid, "economy.public_debt", gdp0 * 0.4)
        try:
            w_tur = set_agent_field(w_tur, aid, "economy.interest_rate", 0.20)
        except Exception:
            pass

        traj_tur = run_steps(w_tur, years=5, seed=42)
        pop0 = agent_population(world.agents[aid])
        gdppc0 = gdp0 / max(pop0, 1)
        max_loss_tur = 0
        tur_duration = 0
        for step in range(1, 6):
            a = traj_tur[step].agents[aid]
            gdppc = a.economy.gdp / max(agent_population(a), 1)
            loss = (gdppc0 - gdppc) / max(gdppc0, 1e-9)
            max_loss_tur = max(max_loss_tur, loss)
            if loss > 0.05:
                tur_duration += 1

        tur_results = {
            "max_gdppc_loss": round(max_loss_tur, 4),
            "stress_duration": tur_duration,
            "D5_pass": 1 <= tur_duration <= 3,
            "D6_pass": 0.10 <= max_loss_tur <= 0.20,
        }
        tur_pass_count = sum(1 for k, v in tur_results.items() if k.endswith("_pass") and v)

        conditions = {
            "argentina_ge_3_of_4": arg_pass_count >= 3,
            "argentina_d2_resolved": arg_results["D2_pass"],
        }
        status = determine_status(conditions)

        return make_result("T3", status, {
            "argentina": arg_results,
            "turkey": tur_results,
        }, gim14_comparison={
            "status": "FAIL",
            "argentina_cum_loss": 0.326,
            "turkey": "not testable (no FX mechanism)"
        })

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
