"""
T6: LLM Sanity Bounds — Plausible Trajectories Under LLM Policies
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_compact_world, run_steps_llm, agent_gdp,
    make_result, determine_status, Timer, safe_getattr, global_co2
)

def run() -> dict:
    with Timer() as t:
        world = load_compact_world(max_agents=10)
        traj = run_steps_llm(world, years=3, seed=42)

        violations = []
        for step in range(1, 4):
            for aid, agent in traj[step].agents.items():
                prev = traj[step - 1].agents[aid]
                # B1: GDP collapse
                g_now = agent.economy.gdp
                g_prev = prev.economy.gdp
                if g_prev > 0 and (g_now - g_prev) / g_prev < -0.20:
                    violations.append({"rule": "B1", "agent": aid, "step": step})
                # B2: trust floor
                trust = agent.society.trust_gov
                if trust < 0.05:
                    violations.append({"rule": "B2", "agent": aid, "step": step})
                # B3: tension saturation
                tension = agent.society.social_tension
                if tension > 0.95 and prev.society.social_tension < 0.5:
                    violations.append({"rule": "B3", "agent": aid, "step": step})
                # B4: debt explosion
                debt_ratio = agent.economy.public_debt / max(g_now, 1)
                crisis_active = safe_getattr(agent, "society.debt_crisis_active_years", 0)
                if debt_ratio > 3.0 and not crisis_active:
                    violations.append({"rule": "B4", "agent": aid, "step": step})

            # B5: temperature
            if step == 3:
                temp_diff = abs(global_co2(traj[3]) - global_co2(traj[0]))
                if temp_diff > 50:  # Rough CO2 proxy
                    violations.append({"rule": "B5", "step": step})

        conditions = {"total_violations_lt_3": len(violations) < 3}
        status = determine_status(conditions)

        return make_result("T6", status, {
            "total_violations": len(violations),
            "violations": violations[:10],
        }, gim14_comparison={"status": "PASS", "violations": 0})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
