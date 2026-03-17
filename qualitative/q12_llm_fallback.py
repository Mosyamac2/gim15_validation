"""
Q12: LLM Fallback Rate and Silent Degradation (LLM required)
"""
from __future__ import annotations
import sys, os, functools
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_compact_world, run_steps_llm, make_result,
    determine_status, Timer, get_module
)

def run() -> dict:
    with Timer() as t:
        policy_mod = get_module("gim.core.policy")
        if policy_mod is None:
            return make_result("Q12", "WARN", {},
                notes="policy module not importable")

        # Wrap the LLM call to count fallbacks
        call_counts = {"total": 0, "success": 0, "fallback": 0, "errors": []}
        original_fn = getattr(policy_mod, "call_llm_policy",
                     getattr(policy_mod, "llm_policy", None))
        simple_fn = getattr(policy_mod, "simple_rule_based_policy", None)

        if original_fn is None:
            return make_result("Q12", "WARN", {},
                notes="LLM policy function not found")

        @functools.wraps(original_fn)
        def counting_wrapper(*args, **kwargs):
            call_counts["total"] += 1
            try:
                result = original_fn(*args, **kwargs)
                call_counts["success"] += 1
                return result
            except Exception as e:
                call_counts["fallback"] += 1
                call_counts["errors"].append(str(e)[:100])
                if simple_fn:
                    return simple_fn(*args[:2])
                raise

        # Monkey-patch
        attr_name = "call_llm_policy" if hasattr(policy_mod, "call_llm_policy") else "llm_policy"
        setattr(policy_mod, attr_name, counting_wrapper)

        try:
            world = load_compact_world(max_agents=10)
            traj = run_steps_llm(world, years=3, seed=42)
        finally:
            setattr(policy_mod, attr_name, original_fn)

        fallback_rate = call_counts["fallback"] / max(call_counts["total"], 1)

        conditions = {
            "fallback_rate_lt_10pct": fallback_rate < 0.10,
        }
        status = determine_status(conditions)

        return make_result("Q12", status, {
            "total_calls": call_counts["total"],
            "successful": call_counts["success"],
            "fallbacks": call_counts["fallback"],
            "fallback_rate": round(fallback_rate, 4),
            "error_samples": call_counts["errors"][:5],
        }, gim14_comparison={"status": "PASS", "fallback_rate": 0.0})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
