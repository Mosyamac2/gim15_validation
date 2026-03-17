"""
T4: Bilateral Relation Asymmetry and Irreversibility Audit
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import (
    gim, load_compact_world, run_steps, get_relation,
    make_result, determine_status, Timer
)

def run() -> dict:
    with Timer() as t:
        world = load_compact_world(max_agents=20)
        traj = run_steps(world, years=10, seed=42)
        agents = list(world.agents.keys())

        snapshots = {0: traj[0], 5: traj[5], 10: traj[10]}
        trust_asyms = {0: [], 5: [], 10: []}
        trade_decays = []

        for a in agents:
            for b in agents:
                if a == b:
                    continue
                for step, w in snapshots.items():
                    r_ab = get_relation(w, a, b)
                    r_ba = get_relation(w, b, a)
                    if r_ab and r_ba:
                        ta = abs(getattr(r_ab, "trust", 0) - getattr(r_ba, "trust", 0))
                        trust_asyms[step].append(ta)

                # Trade decay
                r0 = get_relation(traj[0], a, b)
                r10 = get_relation(traj[10], a, b)
                if r0 and r10:
                    ti0 = getattr(r0, "trade_intensity", 0)
                    ti10 = getattr(r10, "trade_intensity", 0)
                    if ti0 > 0.01:
                        trade_decays.append(ti10 / ti0)

        mean_asym_10 = sum(trust_asyms[10]) / max(len(trust_asyms[10]), 1)
        max_asym_10 = max(trust_asyms[10]) if trust_asyms[10] else 0
        median_decay = sorted(trade_decays)[len(trade_decays)//2] if trade_decays else 1.0
        severe_decay = sum(1 for d in trade_decays if d < 0.5) / max(len(trade_decays), 1)

        conditions = {
            "mean_trust_asym_lt_010": mean_asym_10 < 0.10,
            "max_trust_asym_lt_025": max_asym_10 < 0.25,
            "median_trade_decay_gt_070": median_decay > 0.70,
            "severe_decay_lt_10pct": severe_decay < 0.10,
        }
        status = determine_status(conditions)

        return make_result("T4", status, {
            "mean_trust_asym_t10": round(mean_asym_10, 4),
            "max_trust_asym_t10": round(max_asym_10, 4),
            "median_trade_decay": round(median_decay, 4),
            "severe_decay_fraction": round(severe_decay, 4),
            "pairs_analyzed": len(trade_decays),
        }, gim14_comparison={"status": "WARN", "max_trust_asym": 0.38})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
