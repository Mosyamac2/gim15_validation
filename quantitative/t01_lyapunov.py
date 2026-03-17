"""
T1: GDP Trajectory Stability Under Initial-Condition Perturbation
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_operational_world, run_steps, perturb_agent_field,
    agent_gdp, make_result, determine_status, Timer,
    agent_population, population_field_path
)

def run() -> dict:
    with Timer() as t:
        world = load_operational_world()

        # Discover where population lives in GIM-15's AgentState
        first_agent = next(iter(world.agents.values()))
        agent_population(first_agent)  # triggers path discovery
        pop_field = population_field_path()

        PERTURB_FIELDS = [
            "economy.gdp", "economy.capital", pop_field,
            "society.trust_gov", "society.social_tension", "economy.public_debt",
        ]
        agents_sorted = sorted(world.agents.items(),
                               key=lambda x: x[1].economy.gdp, reverse=True)
        top5 = [a[0] for a in agents_sorted[:5]]
        bot5 = [a[0] for a in agents_sorted[-5:]]
        test_agents = top5 + bot5

        traj_base = run_steps(world, years=5, seed=42)

        rows = []
        for aid in test_agents:
            for field in PERTURB_FIELDS:
                for direction, factor in [("up", 1.01), ("down", 0.99)]:
                    w_pert = perturb_agent_field(world, aid, field, factor)
                    traj_p = run_steps(w_pert, years=5, seed=42)
                    gdp_b = agent_gdp(traj_base[5], aid)
                    gdp_p = agent_gdp(traj_p[5], aid)
                    div = abs(gdp_p - gdp_b) / max(gdp_b, 1e-9)
                    amp = div / 0.01
                    rows.append({
                        "agent": aid, "field": field, "dir": direction,
                        "div_t5": round(div, 6), "amp_ratio": round(amp, 4),
                    })

        flagged = [r for r in rows if r["amp_ratio"] > 10]
        max_amp = max(r["amp_ratio"] for r in rows) if rows else 0
        mean_amp = sum(r["amp_ratio"] for r in rows) / max(len(rows), 1)

        conditions = {
            "no_amp_gt_20": all(r["amp_ratio"] <= 20 for r in rows),
            "mean_amp_lt_5": mean_amp < 5,
        }
        status = determine_status(conditions)

        return make_result("T1", status, {
            "total_perturbations": len(rows),
            "max_amp_ratio": round(max_amp, 4),
            "mean_amp_ratio": round(mean_amp, 4),
            "flagged_count": len(flagged),
        }, flagged_items=[f["agent"] + "/" + f["field"] for f in flagged],
           details={"top_10_rows": sorted(rows, key=lambda x: -x["amp_ratio"])[:10]},
           gim14_comparison={"max_amp": 1.09, "mean_amp": 0.19, "status": "PASS"})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
