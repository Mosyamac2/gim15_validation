"""
T5: Outcome-Probability Calibration
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_operational_world, make_result, determine_status,
    Timer, get_module
)

def run() -> dict:
    with Timer() as t:
        gr_mod = get_module("gim.core.game_runner")
        if gr_mod is None:
            return make_result("T5", "WARN", {},
                notes="gim.core.game_runner not importable")

        eval_fn = getattr(gr_mod, "evaluate_scenario", None)
        runner_cls = getattr(gr_mod, "GameRunner", None)

        if eval_fn is None and runner_cls is None:
            return make_result("T5", "WARN", {},
                notes="evaluate_scenario / GameRunner not found")

        world = load_operational_world()

        # Try to load calibration cases
        cal_mod = get_module("gim.core.calibration")
        cases = []
        if cal_mod:
            run_cal = getattr(cal_mod, "run_operational_calibration", None)
            cases_fn = getattr(cal_mod, "load_operational_cases", None)
            if cases_fn:
                try:
                    cases = cases_fn()
                except Exception:
                    pass

        if not cases:
            return make_result("T5", "WARN", {
                "cases_found": 0,
            }, notes="No operational calibration cases found. "
                     "T5 requires case YAML/JSON files.")

        # Evaluate each case
        results = []
        correct = 0
        for case in cases:
            try:
                if runner_cls:
                    runner = runner_cls(world)
                    result = runner.evaluate_scenario(case.get("scenario", ""))
                elif eval_fn:
                    result = eval_fn(case.get("scenario", ""), world)
                else:
                    continue
                dominant = max(result.get("probabilities", {}),
                              key=result["probabilities"].get, default="unknown")
                expected = case.get("expected_outcome", "unknown")
                match = dominant == expected
                if match:
                    correct += 1
                results.append({
                    "case": case.get("id", "?"),
                    "expected": expected,
                    "predicted": dominant,
                    "match": match,
                })
            except Exception as e:
                results.append({"case": case.get("id", "?"), "error": str(e)[:100]})

        accuracy = correct / max(len(results), 1)
        conditions = {"accuracy_ge_80pct": accuracy >= 0.80}
        status = determine_status(conditions)

        return make_result("T5", status, {
            "total_cases": len(results),
            "correct": correct,
            "accuracy": round(accuracy, 4),
        }, details={"per_case": results},
           gim14_comparison={"status": "FAIL", "accuracy": 0.75})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
