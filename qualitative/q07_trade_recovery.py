"""
Q7: Endogenous Relation Drift — Trade Recovery Mechanism
"""
from __future__ import annotations
import sys, os, copy
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_compact_world, run_steps, set_relation_field,
    get_relation, make_result, determine_status, Timer
)

def run() -> dict:
    with Timer() as t:
        world = load_compact_world(max_agents=5)
        agents = list(world.agents.keys())
        if len(agents) < 2:
            return make_result("Q7", "WARN", {}, notes="Need >= 2 agents")

        a, b = agents[0], agents[1]
        rel = get_relation(world, a, b)
        if rel is None:
            return make_result("Q7", "WARN", {},
                notes=f"No relation found {a}->{b}")

        # Set initial trade_intensity
        initial_ti = getattr(rel, "trade_intensity", 0.5)
        w = set_relation_field(world, a, b, "trade_intensity", 0.5)
        w = set_relation_field(w, a, b, "trust", 0.6)

        # Run 1 step baseline
        traj = run_steps(w, years=1, seed=42)

        # Inject barrier at t=1
        w1 = copy.deepcopy(traj[1])
        try:
            w1 = set_relation_field(w1, a, b, "trade_barrier", 0.4)
        except Exception:
            return make_result("Q7", "WARN", {},
                notes="trade_barrier field not found on relation")

        # Run 2 more steps with barrier
        traj2 = run_steps(w1, years=2, seed=42)

        # Remove barrier at t=3
        w3 = copy.deepcopy(traj2[2])
        w3 = set_relation_field(w3, a, b, "trade_barrier", 0.0)

        # Run 7 more steps without barrier
        traj3 = run_steps(w3, years=7, seed=42)

        ti_final = getattr(get_relation(traj3[7], a, b), "trade_intensity", None)
        recovery_ratio = ti_final / 0.5 if ti_final and ti_final > 0 else 0

        conditions = {
            "recovery_ge_80pct": recovery_ratio >= 0.80,
        }
        status = determine_status(conditions)

        return make_result("Q7", status, {
            "initial_trade_intensity": 0.5,
            "final_trade_intensity": round(ti_final, 4) if ti_final else None,
            "recovery_ratio": round(recovery_ratio, 4),
        }, gim14_comparison={"status": "structural finding",
            "note": "GIM-14 had no recovery mechanism"})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
