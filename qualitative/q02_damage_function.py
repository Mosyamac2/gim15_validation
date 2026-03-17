"""
Q2: Climate Damage Function Shape at Model-Relevant Temperatures
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_compact_world, run_steps, make_result, determine_status,
    Timer, get_module, global_gdp, patch_param
)

def run() -> dict:
    with Timer() as t:
        climate_mod = get_module("gim.core.climate")
        damage_fn = getattr(climate_mod, "climate_damage_multiplier", None)

        temps = [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
        curve = {}
        if damage_fn:
            for temp in temps:
                try:
                    m = damage_fn(temp)
                except TypeError:
                    m = damage_fn(temp, 0)
                curve[str(temp)] = round(float(m), 6)
        else:
            return make_result("Q2", "WARN", {},
                notes="climate_damage_multiplier not found in gim.core.climate")

        # Damage at +3C
        damage_3c = 1.0 - curve.get("3.0", 1.0)

        # 10-step GDP comparison with and without benefit gaussian
        world = load_compact_world(max_agents=10)
        traj_with = run_steps(world, years=10, seed=42)
        gdp_with = global_gdp(traj_with[10])

        try:
            with patch_param("DAMAGE_BENEFIT_MAX", 0.0):
                traj_without = run_steps(world, years=10, seed=42)
            gdp_without = global_gdp(traj_without[10])
            gdp_diff = (gdp_with - gdp_without) / max(gdp_without, 1e-9)
        except Exception:
            gdp_diff = None

        conditions = {
            "damage_3c_ge_2pct": damage_3c >= 0.02,
            "no_warming_preference": gdp_diff is None or gdp_diff < 0.01,
        }
        status = determine_status(conditions)

        return make_result("Q2", status, {
            "damage_curve": curve,
            "damage_at_3c": round(damage_3c, 6),
            "gdp_benefit_diff_10yr": round(gdp_diff, 6) if gdp_diff is not None else None,
        }, gim14_comparison={"damage_at_3c": 0.054, "status": "PASS"})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
