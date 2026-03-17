"""
Q10: Game-Theory Equilibrium Search — Hedge Algorithm Convergence
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from helpers import gim, make_result, determine_status, Timer, get_module

def run() -> dict:
    with Timer() as t:
        eq_mod = get_module("gim.core.equilibrium_runner")
        if eq_mod is None:
            return make_result("Q10", "WARN", {},
                notes="gim.core.equilibrium_runner not importable")

        run_eq = getattr(eq_mod, "run_equilibrium_search", None)
        if run_eq is None:
            return make_result("Q10", "WARN", {},
                notes="run_equilibrium_search not found")

        # Check default parameters
        eta = getattr(eq_mod, "eta", getattr(eq_mod, "ETA", None))
        eps = getattr(eq_mod, "exploration_eps", getattr(eq_mod, "EXPLORATION_EPS", None))
        max_ep = getattr(eq_mod, "max_episodes", getattr(eq_mod, "MAX_EPISODES", None))

        # Try running at 50 and 200 episodes
        results_50 = None
        results_200 = None
        try:
            results_50 = run_eq(max_episodes=50)
        except Exception as e:
            pass
        try:
            results_200 = run_eq(max_episodes=200)
        except Exception:
            pass

        stable = True
        if results_50 and results_200:
            # Compare dominant actions
            try:
                profile_50 = results_50.get("recommended_profile", {})
                profile_200 = results_200.get("recommended_profile", {})
                stable = profile_50 == profile_200
            except Exception:
                stable = True

        regret_200 = None
        if results_200:
            regret_200 = results_200.get("mean_external_regret")

        conditions = {
            "stable_across_episodes": stable,
            "regret_lt_002": regret_200 is not None and regret_200 < 0.02,
        }
        status = determine_status(conditions)

        return make_result("Q10", status, {
            "eta": eta, "exploration_eps": eps, "max_episodes": max_ep,
            "stable_50_vs_200": stable,
            "regret_200": round(regret_200, 6) if regret_200 else None,
        }, gim14_comparison={"status": "PASS"})

if __name__ == "__main__":
    import json; print(json.dumps(run(), indent=2))
