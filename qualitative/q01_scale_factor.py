"""
Q1: Production Function Scale-Factor Lock-In
Tests whether the _scale_factor is well-distributed and whether
capital perturbations propagate linearly or are damped.
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_operational_world, run_steps, perturb_agent_field,
    agent_gdp, make_result, determine_status, Timer, get_module
)
import statistics

def run() -> dict:
    with Timer() as t:
        world = load_operational_world()
        # Step 1: trigger scale-factor init
        traj_base = run_steps(world, years=1, seed=42)
        w1 = traj_base[1]

        # Collect scale factors
        economy_mod = get_module("gim.core.economy")
        scale_factors = {}
        for aid, agent in w1.agents.items():
            sf = getattr(agent.economy, "_scale_factor", None)
            if sf is None and economy_mod:
                sf = getattr(economy_mod, "_scale_factors", {}).get(aid)
            if sf is not None:
                scale_factors[aid] = sf

        if not scale_factors:
            return make_result("Q1", "WARN", {},
                notes="Could not extract _scale_factor from agents. "
                      "GIM-15 may store them differently.")

        vals = list(scale_factors.values())
        mean_sf = statistics.mean(vals)
        stdev_sf = statistics.stdev(vals) if len(vals) > 1 else 0
        cv = stdev_sf / mean_sf if mean_sf else float("inf")
        flagged_high = {k: v for k, v in scale_factors.items() if v > 2.0}
        flagged_low = {k: v for k, v in scale_factors.items() if v < 0.3}

        # Step 2: Perturbation test on 5 most extreme agents
        sorted_agents = sorted(scale_factors.items(), key=lambda x: abs(x[1] - 1.0), reverse=True)
        test_agents = [a[0] for a in sorted_agents[:5]]

        perturbation_results = []
        traj_base5 = run_steps(world, years=5, seed=42)
        for aid in test_agents:
            for direction, factor in [("up", 1.20), ("down", 0.80)]:
                w_pert = perturb_agent_field(world, aid, "economy.capital", factor)
                traj_pert = run_steps(w_pert, years=5, seed=42)
                gdp_base_t5 = agent_gdp(traj_base5[5], aid)
                gdp_pert_t5 = agent_gdp(traj_pert[5], aid)
                gdp_base_t1 = agent_gdp(traj_base5[1], aid)
                gdp_pert_t1 = agent_gdp(traj_pert[1], aid)
                div_t5 = abs(gdp_pert_t5 - gdp_base_t5) / max(gdp_base_t5, 1e-9)
                div_t1 = abs(gdp_pert_t1 - gdp_base_t1) / max(gdp_base_t1, 1e-9)
                perturbation_results.append({
                    "agent": aid, "direction": direction,
                    "div_t1": round(div_t1, 6), "div_t5": round(div_t5, 6),
                    "damping": div_t5 < 0.7 * div_t1 if div_t1 > 0.001 else None,
                })

        bounded = sum(1 for r in perturbation_results if r["div_t5"] < 0.15)
        bounded_pct = bounded / max(len(perturbation_results), 1)

        conditions = {
            "cv_below_1": cv < 1.0,
            "80pct_bounded": bounded_pct >= 0.80,
        }
        status = determine_status(conditions)

        return make_result("Q1", status, {
            "scale_factor_count": len(scale_factors),
            "mean": round(mean_sf, 4),
            "stdev": round(stdev_sf, 4),
            "cv": round(cv, 4),
            "flagged_high": len(flagged_high),
            "flagged_low": len(flagged_low),
            "perturbation_bounded_pct": round(bounded_pct, 4),
        }, flagged_items=list(flagged_high.keys()) + list(flagged_low.keys()),
           details={"perturbation_results": perturbation_results},
           gim14_comparison={"cv": 0.15, "status": "PASS"},
        )

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
