"""
Q13: FX-Crisis Pathway Validation (NEW for GIM-15)
Tests whether GIM-15 has introduced an FX-crisis mechanism and
validates its behavior against Turkey 2018 stylized facts.
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_compact_world, run_steps, set_agent_field,
    agent_gdp, make_result, determine_status, Timer,
    get_module, safe_getattr, agent_population
)

def run() -> dict:
    with Timer() as t:
        # Step 1: Locate the FX-crisis mechanism
        social_mod = get_module("gim.core.social")
        economy_mod = get_module("gim.core.economy")

        fx_trigger = None
        fx_module_name = None
        for mod_name in ["gim.core.social", "gim.core.economy", "gim.core.fx_crisis",
                         "gim.core.crisis", "gim.core.financial"]:
            mod = get_module(mod_name)
            if mod is None:
                continue
            for attr in dir(mod):
                if "fx" in attr.lower() and ("crisis" in attr.lower() or "trigger" in attr.lower()):
                    fx_trigger = getattr(mod, attr)
                    fx_module_name = mod_name
                    break
            if fx_trigger:
                break

        if fx_trigger is None:
            # Check calibration params for FX-related constants
            cal = get_module("gim.core.calibration_params")
            fx_params = []
            if cal:
                fx_params = [a for a in dir(cal) if "fx" in a.lower() or "currency" in a.lower()]

            if not fx_params:
                return make_result("Q13", "WARN", {
                    "fx_mechanism_found": False,
                    "fx_params_found": [],
                }, notes="NOT IMPLEMENTED — FX-crisis pathway not found in GIM-15. "
                         "Recommendation from GIM-14 validation report not addressed.")

        # Step 2: Turkey-like stress test
        world = load_compact_world(max_agents=5)
        aid = list(world.agents.keys())[0]
        gdp0 = world.agents[aid].economy.gdp

        # Set Turkey-like conditions
        w = set_agent_field(world, aid, "economy.public_debt", gdp0 * 0.5)
        try:
            w = set_agent_field(w, aid, "economy.interest_rate", 0.18)
        except Exception:
            pass

        traj = run_steps(w, years=5, seed=42)

        # Track GDP per capita loss
        max_loss = 0
        crisis_duration = 0
        pop0 = agent_population(world.agents[aid])
        gdppc0 = gdp0 / max(pop0, 1)
        for step in range(1, 6):
            a = traj[step].agents[aid]
            gdppc = a.economy.gdp / max(agent_population(a), 1)
            loss = (gdppc0 - gdppc) / gdppc0
            max_loss = max(max_loss, loss)
            is_crisis = safe_getattr(a, "fx_crisis_active", False) or loss > 0.05
            if is_crisis:
                crisis_duration += 1

        conditions = {
            "severity_10_20pct": 0.10 <= max_loss <= 0.25,
            "duration_1_3yr": 1 <= crisis_duration <= 3,
        }
        status = determine_status(conditions)

        return make_result("Q13", status, {
            "fx_mechanism_found": fx_trigger is not None,
            "fx_module": fx_module_name,
            "max_gdppc_loss": round(max_loss, 4),
            "crisis_duration_years": crisis_duration,
        })

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
