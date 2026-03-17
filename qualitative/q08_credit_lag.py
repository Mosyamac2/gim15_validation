"""
Q8: Credit Rating -> Interest Rate Feedback Gap
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_compact_world, run_steps, set_agent_field,
    make_result, determine_status, Timer, safe_getattr
)

def run() -> dict:
    with Timer() as t:
        world = load_compact_world(max_agents=5)
        aid = list(world.agents.keys())[0]

        w = set_agent_field(world, aid, "economy.public_debt",
                            world.agents[aid].economy.gdp * 1.0)

        traj = run_steps(w, years=5, seed=42)

        timeline = []
        for step in range(6):
            a = traj[step].agents[aid]
            rate = safe_getattr(a, "economy.interest_rate",
                   safe_getattr(a, "economy.effective_interest_rate", None))
            cz = getattr(a, "credit_zone",
                 safe_getattr(a, "credit_rating.zone", "unknown"))
            timeline.append({
                "step": step,
                "interest_rate": round(float(rate), 6) if rate else None,
                "credit_zone": str(cz),
            })

        # Check if rate changes same step as credit zone
        lag_detected = False
        for i in range(1, len(timeline)):
            cz_changed = timeline[i]["credit_zone"] != timeline[i-1]["credit_zone"]
            rate_changed = (timeline[i]["interest_rate"] != timeline[i-1]["interest_rate"]
                           if timeline[i]["interest_rate"] is not None else False)
            if cz_changed and not rate_changed:
                lag_detected = True

        return make_result("Q8", "PASS" if not lag_detected else "WARN", {
            "timeline": timeline,
            "lag_detected": lag_detected,
        }, gim14_comparison={"status": "PASS", "note": "1-year lag documented"})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
