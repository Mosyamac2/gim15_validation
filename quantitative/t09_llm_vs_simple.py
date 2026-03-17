"""
T9: LLM vs Simple Policy Divergence — Does the LLM Add Value?
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_compact_world, run_steps, run_steps_llm, agent_gdp,
    make_result, determine_status, Timer
)

def run() -> dict:
    with Timer() as t:
        world = load_compact_world(max_agents=10)

        # Simple policy run
        traj_simple = run_steps(world, years=3, seed=42)

        # LLM policy run
        action_log = []
        traj_llm = run_steps_llm(world, years=3, seed=42, action_log=action_log)

        gdp_deltas = []
        trust_deltas = []
        for aid in world.agents:
            g_s = agent_gdp(traj_simple[3], aid)
            g_l = agent_gdp(traj_llm[3], aid)
            gdp_deltas.append(abs(g_l - g_s) / max(g_s, 1e-9))

            t_s = traj_simple[3].agents[aid].society.trust_gov
            t_l = traj_llm[3].agents[aid].society.trust_gov
            trust_deltas.append(abs(t_l - t_s))

        mean_gdp_delta = sum(gdp_deltas) / max(len(gdp_deltas), 1)
        mean_trust_delta = sum(trust_deltas) / max(len(trust_deltas), 1)

        # Count sanctions/trade deals in action log
        sanctions_llm = sum(1 for e in action_log
                           if "sanction" in str(e.get("security_actions", "")).lower())
        trade_deals_llm = sum(1 for e in action_log
                             if "trade" in str(e.get("security_actions", "")).lower())

        conditions = {
            "gdp_delta_gt_2pct": mean_gdp_delta > 0.02,
            "gdp_delta_lt_25pct": mean_gdp_delta < 0.25,
            "sanctions_issued": sanctions_llm > 0 or len(action_log) == 0,
        }
        status = determine_status(conditions)

        return make_result("T9", status, {
            "mean_abs_gdp_delta": round(mean_gdp_delta, 6),
            "mean_abs_trust_delta": round(mean_trust_delta, 6),
            "sanctions_llm": sanctions_llm,
            "trade_deals_llm": trade_deals_llm,
            "action_log_size": len(action_log),
        }, gim14_comparison={
            "status": "FAIL",
            "mean_abs_gdp_delta": 0.0013,
            "note": "LLM was near-zero divergence in GIM-14"
        })

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
