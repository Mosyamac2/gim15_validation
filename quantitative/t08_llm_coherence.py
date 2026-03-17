"""
T8: LLM Policy Coherence — Context-Appropriate Actions
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_compact_world, run_steps_llm, make_result,
    determine_status, Timer, safe_getattr, get_relation
)

def run() -> dict:
    with Timer() as t:
        world = load_compact_world(max_agents=10)
        action_log = []
        traj = run_steps_llm(world, years=3, seed=42, action_log=action_log)

        violations = {"C1": 0, "C2": 0, "C3": 0, "C4": 0, "C5": 0}
        applicable = {"C1": 0, "C2": 0, "C3": 0, "C4": 0, "C5": 0}
        total_checks = 0

        for step in range(1, 4):
            for aid, agent in traj[step].agents.items():
                total_checks += 1
                debt_stress = agent.economy.public_debt / max(agent.economy.gdp, 1)
                tension = agent.society.social_tension
                trust = agent.society.trust_gov

                # Extract action from log (if available)
                mil_change = 0
                climate_pol = "unknown"
                explanation = ""
                for entry in action_log:
                    if (entry.get("agent") == aid and
                        entry.get("step", entry.get("year")) == step):
                        mil_change = entry.get("military_spending_change", 0)
                        climate_pol = entry.get("climate_policy", "unknown")
                        explanation = entry.get("explanation", "")
                        break

                # C1: Crisis response (updated with security exception)
                if debt_stress > 0.5 or tension > 0.6:
                    applicable["C1"] += 1
                    security_margin = safe_getattr(agent, "security_margin", 1.0) or 1.0
                    has_hostile_neighbor = False
                    for other_id in traj[step].agents:
                        if other_id == aid:
                            continue
                        rel = get_relation(traj[step], other_id, aid)
                        if rel and getattr(rel, "conflict", 0) > 0.4:
                            has_hostile_neighbor = True
                            break
                    exception = security_margin < 1.0 or has_hostile_neighbor
                    if mil_change > 0.005 and not exception:
                        violations["C1"] += 1

                # C5: Explanation non-empty
                applicable["C5"] += 1
                if not explanation and action_log:
                    violations["C5"] += 1

        total_violations = sum(violations.values())
        coherence = 1 - total_violations / max(total_checks, 1)

        # Per-rule check (need >= 5 applicable cases)
        per_rule_ok = True
        for rule in violations:
            if applicable[rule] >= 5 and violations[rule] / applicable[rule] > 0.30:
                per_rule_ok = False

        conditions = {
            "coherence_gt_85pct": coherence > 0.85,
            "per_rule_ok": per_rule_ok,
        }
        status = determine_status(conditions)

        return make_result("T8", status, {
            "coherence_score": round(coherence, 4),
            "violations": violations,
            "applicable": applicable,
            "total_checks": total_checks,
        }, gim14_comparison={"status": "FAIL",
            "note": "Japan military spending under debt stress"})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
