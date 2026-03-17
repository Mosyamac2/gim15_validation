#!/usr/bin/env python3
"""
GIM-15 Validation Suite Runner

Usage:
    python run_validation.py              # Run all non-LLM tests
    python run_validation.py --all        # Run ALL tests including LLM
    python run_validation.py Q1 Q5 T1 T3  # Run specific tests
    python run_validation.py --qualitative  # Run only qualitative
    python run_validation.py --quantitative # Run only quantitative
    python run_validation.py --llm          # Run only LLM tests
    python run_validation.py --no-llm       # Run only non-LLM tests (default)
    python run_validation.py --output results.json

Environment:
    GIM15_REPO            Path to the GIM-15 repository root
    OPENROUTER_API_KEY    Required for LLM tests (Q11, Q12, T6-T9)
    DEEPSEEK_API_KEY      Alternative to OPENROUTER_API_KEY
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

# Ensure project root is on path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT.parent))

# ---------------------------------------------------------------------------
# Test registry: maps test IDs to their module paths
# ---------------------------------------------------------------------------
TEST_REGISTRY = {
    # Qualitative
    "Q1":  "qualitative.q01_scale_factor",
    "Q2":  "qualitative.q02_damage_function",
    "Q3":  "qualitative.q03_llm_homogeneity",
    "Q4":  "qualitative.q04_write_ordering",
    "Q5":  "qualitative.q05_debt_haircut",
    "Q6":  "qualitative.q06_softmax_structure",
    "Q7":  "qualitative.q07_trade_recovery",
    "Q8":  "qualitative.q08_credit_lag",
    "Q9":  "qualitative.q09_actor_inference",
    "Q10": "qualitative.q10_equilibrium",
    "Q11": "qualitative.q11_llm_heterogeneity",
    "Q12": "qualitative.q12_llm_fallback",
    "Q13": "qualitative.q13_fx_crisis",
    # Quantitative
    "T1":  "quantitative.t01_lyapunov",
    "T2":  "quantitative.t02_sensitivity",
    "T3":  "quantitative.t03_crisis_replication",
    "T4":  "quantitative.t04_relation_audit",
    "T5":  "quantitative.t05_outcome_calibration",
    "T6":  "quantitative.t06_llm_sanity",
    "T7":  "quantitative.t07_llm_reproducibility",
    "T8":  "quantitative.t08_llm_coherence",
    "T9":  "quantitative.t09_llm_vs_simple",
    "T10": "quantitative.t10_taxonomy_discrimination",
}

LLM_TESTS = {"Q11", "Q12", "T6", "T7", "T8", "T9"}
QUALITATIVE_TESTS = {k for k in TEST_REGISTRY if k.startswith("Q")}
QUANTITATIVE_TESTS = {k for k in TEST_REGISTRY if k.startswith("T")}


def import_test(test_id: str):
    """Dynamically import a test module and return its run() function."""
    module_path = TEST_REGISTRY[test_id]
    import importlib
    mod = importlib.import_module(module_path)
    return mod.run


def run_single_test(test_id: str, verbose: bool = False) -> dict:
    """Run a single test by ID, catching and wrapping any errors."""
    print(f"  [{test_id}] Running...", end="", flush=True)
    t0 = time.perf_counter()
    try:
        run_fn = import_test(test_id)
        result = run_fn()
        elapsed = time.perf_counter() - t0
        result["elapsed_seconds"] = round(elapsed, 2)
        status = result.get("status", "?")
        symbol = {"PASS": "✓", "WARN": "⚠", "FAIL": "✗"}.get(status, "?")
        print(f"\r  [{test_id}] {symbol} {status} ({elapsed:.1f}s)")
        if verbose and result.get("notes"):
            print(f"         Note: {result['notes']}")
        return result
    except Exception as e:
        elapsed = time.perf_counter() - t0
        print(f"\r  [{test_id}] ✗ ERROR ({elapsed:.1f}s): {e}")
        if verbose:
            traceback.print_exc()
        return {
            "test_id": test_id,
            "status": "ERROR",
            "error": str(e),
            "traceback": traceback.format_exc(),
            "elapsed_seconds": round(elapsed, 2),
        }


def main():
    parser = argparse.ArgumentParser(
        description="GIM-15 Validation Suite Runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("tests", nargs="*", help="Specific test IDs (e.g., Q1 T3 Q13)")
    parser.add_argument("--all", action="store_true", help="Run ALL tests including LLM")
    parser.add_argument("--no-llm", action="store_true", default=True,
                        help="Exclude LLM tests (default)")
    parser.add_argument("--llm", action="store_true", help="Run ONLY LLM tests")
    parser.add_argument("--qualitative", action="store_true", help="Run only qualitative tests")
    parser.add_argument("--quantitative", action="store_true", help="Run only quantitative tests")
    parser.add_argument("--output", "-o", default=None, help="Output JSON path")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    args = parser.parse_args()

    # Determine which tests to run
    if args.tests:
        test_ids = [t.upper() for t in args.tests]
        # Validate
        for tid in test_ids:
            if tid not in TEST_REGISTRY:
                print(f"ERROR: Unknown test ID '{tid}'. Available: {sorted(TEST_REGISTRY.keys())}")
                sys.exit(1)
    elif args.llm:
        test_ids = sorted(LLM_TESTS)
    elif args.qualitative:
        test_ids = sorted(QUALITATIVE_TESTS - (LLM_TESTS if not args.all else set()))
    elif args.quantitative:
        test_ids = sorted(QUANTITATIVE_TESTS - (LLM_TESTS if not args.all else set()))
    elif args.all:
        test_ids = sorted(TEST_REGISTRY.keys())
    else:
        # Default: all non-LLM
        test_ids = sorted(set(TEST_REGISTRY.keys()) - LLM_TESTS)

    # Header
    print("=" * 60)
    print(f"  GIM-15 Validation Suite")
    print(f"  {len(test_ids)} tests queued")
    print(f"  LLM tests: {len(set(test_ids) & LLM_TESTS)}")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    print()

    # Pre-flight: verify GIM-15 is importable
    try:
        from helpers import gim, GIM_REPO_ROOT
        g = gim()
        print(f"  GIM repo: {GIM_REPO_ROOT}")
        print(f"  Modules loaded: {len(g)} entries")
        print()
    except Exception as e:
        print(f"  FATAL: Cannot import GIM-15: {e}")
        print(f"  Set GIM15_REPO or place this project adjacent to the GIM repo.")
        sys.exit(1)

    # Run tests
    total_start = time.perf_counter()
    results = []
    counts = {"PASS": 0, "WARN": 0, "FAIL": 0, "ERROR": 0}

    for tid in test_ids:
        result = run_single_test(tid, verbose=args.verbose)
        results.append(result)
        status = result.get("status", "ERROR")
        counts[status] = counts.get(status, 0) + 1

    total_elapsed = time.perf_counter() - total_start

    # Summary
    print()
    print("=" * 60)
    print(f"  SUMMARY: {counts['PASS']} PASS | {counts['WARN']} WARN | "
          f"{counts['FAIL']} FAIL | {counts['ERROR']} ERROR")
    print(f"  Total time: {total_elapsed:.1f}s")
    print("=" * 60)

    # Build output
    output = {
        "suite": "GIM-15 Validation",
        "model_version": "GIM-15",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_tests": len(results),
        "passed": counts["PASS"],
        "warned": counts["WARN"],
        "failed": counts["FAIL"],
        "errors": counts["ERROR"],
        "elapsed_seconds": round(total_elapsed, 2),
        "results": results,
    }

    # Determine output path
    if args.output:
        out_path = args.output
    else:
        has_llm = bool(set(test_ids) & LLM_TESTS)
        out_path = "validation_results_llm.json" if has_llm else "validation_results_no_llm.json"

    out_full = PROJECT_ROOT / out_path
    with open(out_full, "w") as f:
        json.dump(output, f, indent=2, default=str)
    print(f"\n  Results saved to: {out_full}")

    # Exit code: 0 if no FAIL/ERROR, 1 otherwise
    sys.exit(0 if counts["FAIL"] + counts["ERROR"] == 0 else 1)


if __name__ == "__main__":
    main()
