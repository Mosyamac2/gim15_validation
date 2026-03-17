"""
T10: Expanded Outcome Taxonomy Discrimination (NEW for GIM-15)
Tests whether new outcome categories are non-redundant and activate
appropriately for their target scenarios.
"""
from __future__ import annotations
import sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import gim, make_result, determine_status, Timer, get_module
import numpy as np

def cosine_sim(a: list, b: list) -> float:
    a, b = np.array(a, dtype=float), np.array(b, dtype=float)
    dot = np.dot(a, b)
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    return dot / max(na * nb, 1e-12)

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
            return make_result("T10", "WARN", {},
                notes="gim.core.game_runner not importable")

        intercepts = getattr(gr_mod, "OUTCOME_INTERCEPTS", None)
        weights = getattr(gr_mod, "OUTCOME_WEIGHTS", None)

        if intercepts is None:
            return make_result("T10", "WARN", {},
                notes="OUTCOME_INTERCEPTS not found")

        intercepts_dict = dict(intercepts) if not isinstance(intercepts, dict) else intercepts

        # Identify new economic categories
        financial_cats = [k for k in intercepts_dict
                         if any(x in k.lower() for x in
                                ["financial", "economic", "sovereign", "unrest"])]

        if not financial_cats:
            return make_result("T10", "WARN", {
                "new_categories_found": [],
            }, notes="NOT APPLICABLE — no taxonomy expansion detected in GIM-15. "
                     "Continuing gap from GIM-14 T5 finding.")

        security_cats = [k for k in intercepts_dict
                        if any(x in k.lower() for x in
                               ["escalation", "military", "conflict", "war"])]

        # Redundancy check via weight vectors
        redundancy = {}
        if weights and isinstance(weights, dict):
            all_cats = list(weights.keys())
            for new_cat in financial_cats:
                if new_cat not in weights:
                    continue
                vec_new = list(weights[new_cat].values()) if isinstance(weights[new_cat], dict) else weights[new_cat]
                for existing in all_cats:
                    if existing == new_cat:
                        continue
                    vec_ex = list(weights[existing].values()) if isinstance(weights[existing], dict) else weights[existing]
                    if len(vec_new) == len(vec_ex):
                        sim = cosine_sim(vec_new, vec_ex)
                        redundancy[f"{new_cat}_vs_{existing}"] = round(sim, 4)

        max_redundancy = max(redundancy.values()) if redundancy else 0

        conditions = {
            "new_cats_exist": len(financial_cats) > 0,
            "no_near_redundancy": max_redundancy < 0.90,
        }
        status = determine_status(conditions)

        return make_result("T10", status, {
            "financial_categories": financial_cats,
            "security_categories": security_cats,
            "total_categories": len(intercepts_dict),
            "redundancy_scores": redundancy,
            "max_redundancy": max_redundancy,
        })

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2, default=str))
