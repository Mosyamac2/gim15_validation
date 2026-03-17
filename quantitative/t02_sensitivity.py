"""
T2: Parameter Sensitivity Analysis
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, get_cal, load_compact_world, run_steps, patch_param,
    global_gdp, global_avg_trust, global_avg_tension, global_co2,
    count_distressed_agents, make_result, determine_status, Timer
)
import numpy as np

PARAMS = [
    ("GINI_FISCAL_SENS", -60.0, -90.0, -30.0),
    ("CRISK_TEMP_SENSITIVITY", 0.45, 0.20, 0.70),
    ("STRUCTURAL_TRANSITION_POLICY_SENS", 0.50, 0.25, 0.75),
    ("DAMAGE_QUAD_COEFF", 0.006, 0.003, 0.012),
    ("TRUST_TENSION_SENS", -0.08, -0.15, -0.04),
    ("DEBT_SPREAD_QUADRATIC", 0.10, 0.05, 0.20),
    ("EVENT_MAX_EXTRA_PROB", 0.07, 0.03, 0.14),
    ("SAVINGS_STABILITY_SENS", 0.60, 0.30, 0.90),
]

def compute_metrics(world):
    return {
        "global_gdp": global_gdp(world),
        "avg_trust": global_avg_trust(world),
        "avg_tension": global_avg_tension(world),
        "co2": global_co2(world),
        "distressed": count_distressed_agents(world),
    }

def run() -> dict:
    with Timer() as t:
        cal = get_cal()
        world = load_compact_world(max_agents=20)

        # Baseline
        traj_base = run_steps(world, years=5, seed=42)
        m_base = compute_metrics(traj_base[5])

        # Filter to params that exist
        available_params = []
        for name, baseline, lo, hi in PARAMS:
            if cal and hasattr(cal, name):
                available_params.append((name, baseline, lo, hi))

        sensitivity_matrix = []
        for name, baseline, lo, hi in available_params:
            points = np.linspace(lo, hi, 5)
            metrics_at_points = []
            for val in points:
                with patch_param(name, float(val)):
                    traj = run_steps(world, years=5, seed=42)
                    metrics_at_points.append(compute_metrics(traj[5]))

            # Sensitivity index
            row = {"param": name}
            for metric_key in m_base:
                v_min = min(m[metric_key] for m in metrics_at_points)
                v_max = max(m[metric_key] for m in metrics_at_points)
                base_val = m_base[metric_key]
                s = (v_max - v_min) / max(abs(base_val), 1e-9)
                row[f"S_{metric_key}"] = round(s, 6)
            row["max_S"] = max(v for k, v in row.items() if k.startswith("S_"))
            sensitivity_matrix.append(row)

        # Also run with extreme events enabled
        traj_ee = run_steps(world, years=5, seed=42, enable_extreme_events=True)
        m_ee = compute_metrics(traj_ee[5])

        max_s_values = [r["max_S"] for r in sensitivity_matrix]
        no_fragile = all(r.get("S_global_gdp", 0) <= 0.30 for r in sensitivity_matrix)
        responsive = sum(1 for s in max_s_values if s > 0.05) >= 3

        conditions = {
            "no_param_gt_30pct_gdp": no_fragile,
            "ge_3_responsive": responsive or len(available_params) < 3,
        }
        status = determine_status(conditions)

        return make_result("T2", status, {
            "params_tested": len(available_params),
            "sensitivity_matrix": sensitivity_matrix,
            "extreme_events_gdp_diff": round(
                (m_ee["global_gdp"] - m_base["global_gdp"]) / max(m_base["global_gdp"], 1e-9), 6),
        }, gim14_comparison={"status": "FAIL",
            "note": "Only 1/8 params had S>0.05 in GIM-14"})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2, default=str))
