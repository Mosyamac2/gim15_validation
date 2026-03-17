"""
Q9: Scenario Compiler — Actor Inference Coverage
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import gim, load_operational_world, make_result, determine_status, Timer, get_module

TEST_QUESTIONS = [
    ("What if BRICS abandons the dollar?",
     ["Brazil", "Russia", "India", "China", "South Africa"]),
    ("How would a NATO-Russia confrontation over the Baltics unfold?",
     ["United States", "Russia", "Germany", "France", "United Kingdom"]),
    ("What happens if there is a drought crisis in Sub-Saharan Africa?",
     ["Nigeria", "Ethiopia", "Kenya", "South Africa"]),
    ("What if North Korea tests a nuclear device?",
     ["North Korea", "South Korea", "Japan", "United States", "China"]),
    ("How would OPEC production cuts affect global stability?",
     ["Saudi Arabia", "Iran", "Iraq", "United States", "Russia"]),
    ("What if the EU imposes a carbon border tax on ASEAN imports?",
     ["Germany", "France", "Indonesia", "Thailand", "Vietnam"]),
    ("How would a G7 coordinated sanctions package against Iran play out?",
     ["United States", "Japan", "Germany", "France", "United Kingdom", "Iran"]),
]

def run() -> dict:
    with Timer() as t:
        sc_mod = get_module("gim.core.scenario_compiler")
        if sc_mod is None:
            return make_result("Q9", "WARN", {},
                notes="gim.core.scenario_compiler not importable")

        infer_fn = getattr(sc_mod, "infer_actor_names", None)
        if infer_fn is None:
            for attr in dir(sc_mod):
                if "infer" in attr.lower() and "actor" in attr.lower():
                    infer_fn = getattr(sc_mod, attr)
                    break

        world = load_operational_world()
        all_agent_names = list(world.agents.keys())

        results = []
        correct_count = 0

        for question, expected_actors in TEST_QUESTIONS:
            try:
                if infer_fn:
                    resolved = infer_fn(question, all_agent_names)
                else:
                    resolved = []
            except Exception as e:
                resolved = []

            resolved_names = [str(r) for r in resolved]
            matched = sum(1 for ea in expected_actors
                         if any(ea.lower() in rn.lower() for rn in resolved_names))
            coverage = matched / max(len(expected_actors), 1)
            if coverage >= 0.6:
                correct_count += 1
            results.append({
                "question": question[:60],
                "expected": expected_actors,
                "resolved": resolved_names,
                "coverage": round(coverage, 2),
            })

        accuracy = correct_count / len(TEST_QUESTIONS)
        conditions = {"ge_5_of_7_correct": correct_count >= 5}
        status = determine_status(conditions)

        return make_result("Q9", status, {
            "questions_tested": len(TEST_QUESTIONS),
            "correct_resolutions": correct_count,
            "accuracy": round(accuracy, 4),
        }, details={"per_question": results},
           gim14_comparison={"status": "FAIL", "accuracy": 0.60})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
