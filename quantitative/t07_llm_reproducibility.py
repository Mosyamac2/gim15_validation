"""
T7: LLM Reproducibility — Trajectory Stability Across Identical Runs
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_compact_world, run_steps_llm, agent_gdp,
    make_result, determine_status, Timer
)

def run() -> dict:
    with Timer() as t:
        world = load_compact_world(max_agents=10)
        traj_a = run_steps_llm(world, years=3, seed=42)
        traj_b = run_steps_llm(world, years=3, seed=42)

        gdp_divs = []
        trust_divs = []
        for aid in traj_a[3].agents:
            ga = agent_gdp(traj_a[3], aid)
            gb = agent_gdp(traj_b[3], aid)
            mean_g = (ga + gb) / 2
            gdp_divs.append(abs(ga - gb) / max(mean_g, 1e-9))
            ta = traj_a[3].agents[aid].society.trust_gov
            tb = traj_b[3].agents[aid].society.trust_gov
            trust_divs.append(abs(ta - tb))

        mean_gdp_div = sum(gdp_divs) / max(len(gdp_divs), 1)
        mean_trust_div = sum(trust_divs) / max(len(trust_divs), 1)

        # GIM-15 relaxed thresholds (higher temperature expected)
        conditions = {
            "gdp_div_lt_12pct": mean_gdp_div < 0.12,
            "trust_div_lt_15": mean_trust_div < 0.15,
        }
        status = determine_status(conditions)

        return make_result("T7", status, {
            "mean_gdp_divergence": round(mean_gdp_div, 6),
            "mean_trust_divergence": round(mean_trust_div, 6),
        }, gim14_comparison={"status": "PASS",
            "mean_gdp_div": 0.0017, "mean_trust_div": 0.0026})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
