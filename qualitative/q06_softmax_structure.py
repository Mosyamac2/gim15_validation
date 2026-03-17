"""
Q6: Scenario Outcome Model — Softmax Over Linear Scores
"""
from __future__ import annotations
import sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import gim, make_result, determine_status, Timer, get_module

def softmax(scores: dict) -> dict:
    vals = list(scores.values())
    mx = max(vals)
    exps = {k: math.exp(v - mx) for k, v in scores.items()}
    total = sum(exps.values())
    return {k: v / total for k, v in exps.items()}

def run() -> dict:
    with Timer() as t:
        gr_mod = get_module("gim.core.game_runner")
        if gr_mod is None:
            return make_result("Q6", "WARN", {},
                notes="gim.core.game_runner not importable")

        intercepts = getattr(gr_mod, "OUTCOME_INTERCEPTS", None)
        if intercepts is None:
            for attr in dir(gr_mod):
                if "intercept" in attr.lower():
                    intercepts = getattr(gr_mod, attr)
                    break

        if intercepts is None:
            return make_result("Q6", "WARN", {},
                notes="OUTCOME_INTERCEPTS not found")

        intercepts_dict = dict(intercepts) if not isinstance(intercepts, dict) else intercepts

        # Baseline softmax (drivers=0)
        baseline = softmax(intercepts_dict)
        sq_mass = baseline.get("status_quo", 0)

        # Identify new economic categories
        new_cats = [k for k in intercepts_dict
                    if k in ("sovereign_financial_crisis", "social_unrest_without_military",
                             "financial_crisis", "economic_crisis")]

        conditions = {
            "sq_mass_lt_60pct": sq_mass < 0.60,
            "new_categories_exist": len(new_cats) > 0,
        }
        status = determine_status(conditions)

        return make_result("Q6", status, {
            "outcome_categories": list(intercepts_dict.keys()),
            "intercepts": {k: round(v, 4) for k, v in intercepts_dict.items()},
            "baseline_distribution": {k: round(v, 4) for k, v in baseline.items()},
            "status_quo_mass": round(sq_mass, 4),
            "new_economic_categories": new_cats,
        }, gim14_comparison={"status": "PASS", "sq_mass": "~0.47"})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
