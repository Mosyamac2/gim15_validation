"""
Q3: LLM Policy Prompt — Structural Homogeneity and Behavioral Convergence Risk
Inspects the prompt template for over-conservatism or over-permissiveness.
"""
from __future__ import annotations
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import gim, make_result, determine_status, Timer, get_module

def run() -> dict:
    with Timer() as t:
        policy_mod = get_module("gim.core.policy")
        if policy_mod is None:
            return make_result("Q3", "WARN", {},
                notes="gim.core.policy not importable")

        prompt_template = getattr(policy_mod, "LLM_POLICY_PROMPT_TEMPLATE", None)
        if prompt_template is None:
            for attr in dir(policy_mod):
                if "prompt" in attr.lower() and "template" in attr.lower():
                    prompt_template = getattr(policy_mod, attr, None)
                    break

        if prompt_template is None:
            return make_result("Q3", "WARN", {},
                notes="LLM prompt template not found in policy module")

        prompt_text = str(prompt_template)

        # Check for conservative language
        conservative_phrases = [
            "small, incremental", "use small", "avoid extreme",
            "use sparingly", "minimal changes",
        ]
        found_conservative = [p for p in conservative_phrases if p.lower() in prompt_text.lower()]

        # Check guardrail bounds
        spending_bounds = re.findall(r"[-+]?0\.\d+", prompt_text)
        max_bound = max(abs(float(x)) for x in spending_bounds) if spending_bounds else 0
        excessive_bound = max_bound > 0.05  # >5% of GDP per step is too wide

        # Check temperature setting
        temp_val = getattr(policy_mod, "DEEPSEEK_TEMPERATURE",
                   getattr(policy_mod, "LLM_TEMPERATURE", None))

        # Check political constraint formula
        constraint_fn = getattr(policy_mod, "apply_political_constraints", None)
        constraint_src = ""
        if constraint_fn:
            import inspect
            try:
                constraint_src = inspect.getsource(constraint_fn)
            except Exception:
                pass

        conditions = {
            "no_over_conservative": len(found_conservative) == 0,
            "no_excessive_bounds": not excessive_bound,
        }
        status = determine_status(conditions)

        return make_result("Q3", status, {
            "prompt_length_chars": len(prompt_text),
            "conservative_phrases_found": found_conservative,
            "max_spending_bound": round(max_bound, 4),
            "llm_temperature": temp_val,
            "constraint_formula_snippet": constraint_src[:200] if constraint_src else "not inspectable",
        }, gim14_comparison={"status": "PASS",
            "note": "GIM-14 was too conservative (0.13% GDP divergence)"})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
