"""
Common helper functions for GIM-15 validation tests.

Provides world loading, simulation running, parameter perturbation,
and result formatting utilities shared across all test modules.

Adapted from the GIM-14 validation project with updates for GIM-15:
  - GIM15_REPO environment variable (falls back to ../GIM-GIM15)
  - OpenRouter API support via LLM_API_URL / LLM_MODEL
  - Defensive imports with clear diagnostics for renamed modules
"""
from __future__ import annotations

import copy
import json
import os
import sys
import time
import importlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

MODEL_VERSION = "GIM-15"

# ---------------------------------------------------------------------------
# Ensure the GIM-15 package is importable.
# ---------------------------------------------------------------------------
_REPO_ROOT_CANDIDATES = [
    os.environ.get("GIM15_REPO", ""),
    os.environ.get("GIM14_REPO", ""),          # backwards compat
    str(Path(__file__).resolve().parent.parent / "GIM-GIM15"),
    str(Path(__file__).resolve().parent.parent / "GIM_15"),
    str(Path(__file__).resolve().parent.parent / "GIM-GIM14"),
    str(Path(__file__).resolve().parent.parent / "GIM_14"),
]

GIM_REPO_ROOT: Optional[Path] = None
for _candidate in _REPO_ROOT_CANDIDATES:
    _p = Path(_candidate)
    if _p.is_dir() and (_p / "gim").is_dir():
        GIM_REPO_ROOT = _p
        break

if GIM_REPO_ROOT is not None and str(GIM_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(GIM_REPO_ROOT))

# ---------------------------------------------------------------------------
# .env file loader
# ---------------------------------------------------------------------------
def _load_dotenv():
    """Load .env file from the project directory if it exists."""
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if key and key not in os.environ:
            os.environ[key] = value

_load_dotenv()

# ---------------------------------------------------------------------------
# CRITICAL: Bridge OPENROUTER_API_KEY → DEEPSEEK_API_KEY *before* GIM loads.
# GIM-15 reads os.environ["DEEPSEEK_API_KEY"] at module-import time and in
# every HTTP request.  We must force-set it now, unconditionally.
# ---------------------------------------------------------------------------
_or_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
if _or_key:
    # Force-overwrite (not setdefault!) so even an empty DEEPSEEK_API_KEY
    # from .env gets replaced with the actual OpenRouter key.
    os.environ["DEEPSEEK_API_KEY"] = _or_key

# ---------------------------------------------------------------------------
# Patch GIM LLM endpoint for OpenRouter
# ---------------------------------------------------------------------------
def _patch_llm_endpoint():
    """
    Monkey-patch gim.core.policy so LLM calls hit OpenRouter (or custom
    endpoint) with the correct URL, model name, and API key.
    """
    custom_url = os.environ.get("LLM_API_URL", "").strip()
    custom_model = os.environ.get("LLM_MODEL", "").strip()
    api_key = (os.environ.get("OPENROUTER_API_KEY", "").strip()
               or os.environ.get("DEEPSEEK_API_KEY", "").strip())

    # Always keep DEEPSEEK_API_KEY in sync (GIM reads it from os.environ)
    if api_key:
        os.environ["DEEPSEEK_API_KEY"] = api_key

    policy_mod = sys.modules.get("gim.core.policy")
    if policy_mod is None:
        return

    # Patch URL — try every known attribute name
    if custom_url:
        for attr in ("DEEPSEEK_API_URL", "LLM_API_URL", "API_URL",
                      "OPENROUTER_URL", "BASE_URL"):
            if hasattr(policy_mod, attr):
                setattr(policy_mod, attr, custom_url)

    # Patch model name
    if custom_model:
        for attr in ("DEEPSEEK_MODEL", "LLM_MODEL", "MODEL_NAME",
                      "OPENROUTER_MODEL"):
            if hasattr(policy_mod, attr):
                setattr(policy_mod, attr, custom_model)

    # Patch API key — force-set every possible attribute
    if api_key:
        for attr in ("DEEPSEEK_API_KEY", "LLM_API_KEY", "API_KEY",
                      "OPENROUTER_API_KEY"):
            if hasattr(policy_mod, attr):
                setattr(policy_mod, attr, api_key)


# ---------------------------------------------------------------------------
# GIM-15 imports (lazy, defensive)
# ---------------------------------------------------------------------------
def _import_gim():
    """Import GIM-15 core modules and return them as a namespace dict."""
    ns = {}

    # --- world factory ---
    try:
        from gim.core.world_factory import make_world_from_csv
        ns["make_world_from_csv"] = make_world_from_csv
    except ImportError:
        from gim.core.core import make_world_from_csv
        ns["make_world_from_csv"] = make_world_from_csv

    # --- simulation step ---
    try:
        from gim.core.simulation import step_world
        ns["step_world"] = step_world
    except ImportError:
        from gim.core.core import step_world
        ns["step_world"] = step_world

    # --- policy ---
    try:
        from gim.core.policy import make_policy_map, simple_rule_based_policy
        ns["make_policy_map"] = make_policy_map
        ns["simple_rule_based_policy"] = simple_rule_based_policy
    except ImportError:
        ns["make_policy_map"] = None
        ns["simple_rule_based_policy"] = None

    # --- core types ---
    try:
        from gim.core.core import WorldState, AgentState, RelationState
        ns["WorldState"] = WorldState
        ns["AgentState"] = AgentState
        ns["RelationState"] = RelationState
    except ImportError:
        pass

    # --- paths ---
    try:
        from gim.paths import DEFAULT_STATE_CSV, OPERATIONAL_STATE_CSV
        ns["DEFAULT_STATE_CSV"] = DEFAULT_STATE_CSV
        ns["OPERATIONAL_STATE_CSV"] = OPERATIONAL_STATE_CSV
    except ImportError:
        # Fallback: look for data directory in repo
        if GIM_REPO_ROOT:
            data_dir = GIM_REPO_ROOT / "data"
            for candidate in ["agent_states_operational.csv", "agent_states.csv"]:
                p = data_dir / candidate
                if p.exists():
                    if "operational" in candidate:
                        ns["OPERATIONAL_STATE_CSV"] = p
                    else:
                        ns["DEFAULT_STATE_CSV"] = p
            if "DEFAULT_STATE_CSV" not in ns:
                csvs = list(data_dir.glob("*.csv")) if data_dir.exists() else []
                if csvs:
                    ns["DEFAULT_STATE_CSV"] = csvs[0]
            if "OPERATIONAL_STATE_CSV" not in ns:
                ns["OPERATIONAL_STATE_CSV"] = ns.get("DEFAULT_STATE_CSV")

    _patch_llm_endpoint()
    return ns


_gim_cache: Optional[dict] = None

def gim():
    """Return the cached GIM-15 module namespace."""
    global _gim_cache
    if _gim_cache is None:
        _gim_cache = _import_gim()
    return _gim_cache


_cal_cache = None

def get_cal():
    """Return gim.core.calibration_params (lazy, cached)."""
    global _cal_cache
    if _cal_cache is None:
        _cal_cache = sys.modules.get("gim.core.calibration_params")
        if _cal_cache is None:
            gim()  # ensure gim.core is initialized
            _cal_cache = sys.modules.get("gim.core.calibration_params")
        if _cal_cache is None:
            try:
                _cal_cache = importlib.import_module("gim.core.calibration_params")
            except ImportError:
                pass
    return _cal_cache


def get_module(name: str):
    """Safely import a gim submodule by dotted name, e.g. 'gim.core.climate'."""
    gim()  # ensure core is loaded
    mod = sys.modules.get(name)
    if mod is None:
        try:
            mod = importlib.import_module(name)
        except ImportError:
            mod = None
    return mod


# ---------------------------------------------------------------------------
# World loading helpers
# ---------------------------------------------------------------------------
def load_operational_world(max_agents: int | None = None):
    """Load the full operational world state (up to 57 agents)."""
    g = gim()
    csv_path = g.get("OPERATIONAL_STATE_CSV")
    if csv_path is None or not Path(str(csv_path)).exists():
        csv_path = g.get("DEFAULT_STATE_CSV")
    return g["make_world_from_csv"](str(csv_path), max_agents=max_agents)


def load_compact_world(max_agents: int | None = None):
    """Load the compact world state (~10-20 agents)."""
    g = gim()
    return g["make_world_from_csv"](str(g["DEFAULT_STATE_CSV"]), max_agents=max_agents)


# ---------------------------------------------------------------------------
# Simulation helpers
# ---------------------------------------------------------------------------
def run_steps(world, years: int = 5, seed: int = 42,
              enable_extreme_events: bool = False,
              policy_mode: str = "simple") -> list:
    """
    Run *years* simulation steps with deterministic policy.
    Returns [world_t0, world_t1, ..., world_tN].
    """
    g = gim()
    os.environ["SIM_SEED"] = str(seed)
    if not enable_extreme_events:
        os.environ["DISABLE_EXTREME_EVENTS"] = "1"
    else:
        os.environ.pop("DISABLE_EXTREME_EVENTS", None)
    os.environ["NO_LLM"] = "1"

    policies = g["make_policy_map"](world.agents.keys(), mode=policy_mode)
    w = copy.deepcopy(world)
    trajectory = [copy.deepcopy(w)]
    for _ in range(years):
        w = g["step_world"](w, policies, enable_extreme_events=enable_extreme_events)
        trajectory.append(copy.deepcopy(w))
    return trajectory


def require_api_key() -> str:
    """Return the LLM API key or raise with a clear message."""
    key = (os.environ.get("OPENROUTER_API_KEY", "").strip()
           or os.environ.get("DEEPSEEK_API_KEY", "").strip())
    if not key:
        raise RuntimeError(
            "No LLM API key found. Set OPENROUTER_API_KEY or DEEPSEEK_API_KEY "
            "in .env or environment."
        )
    # Force-set (not setdefault!) — GIM reads this from os.environ at call time
    os.environ["DEEPSEEK_API_KEY"] = key
    # Re-patch module attributes now that gim.core.policy is loaded
    _patch_llm_endpoint()
    return key


def run_steps_llm(world, years: int = 3, seed: int = 42,
                  enable_extreme_events: bool = False,
                  action_log: list | None = None) -> list:
    """
    Run *years* steps with LLM policies.  Requires API key.
    """
    require_api_key()
    g = gim()
    _patch_llm_endpoint()

    os.environ["SIM_SEED"] = str(seed)
    os.environ.pop("NO_LLM", None)
    os.environ.pop("USE_SIMPLE_POLICIES", None)
    os.environ["POLICY_MODE"] = "llm"
    if not enable_extreme_events:
        os.environ["DISABLE_EXTREME_EVENTS"] = "1"
    else:
        os.environ.pop("DISABLE_EXTREME_EVENTS", None)
    os.environ.setdefault("LLM_MAX_CONCURRENCY", "4")
    os.environ.setdefault("LLM_BATCH_SIZE", "10")

    policies = g["make_policy_map"](world.agents.keys(), mode="llm")
    # Re-patch AGAIN after make_policy_map, which may have reloaded the
    # policy module and reset its module-level constants.
    _patch_llm_endpoint()

    w = copy.deepcopy(world)
    trajectory = [copy.deepcopy(w)]
    for _ in range(years):
        kwargs = dict(
            policies=policies,
            enable_extreme_events=enable_extreme_events,
        )
        # Pass action_log if the step_world signature supports it
        if action_log is not None:
            kwargs["action_log"] = action_log
        try:
            w = g["step_world"](w, **kwargs)
        except TypeError:
            # Fallback: step_world may not accept action_log kwarg
            w = g["step_world"](w, policies,
                                enable_extreme_events=enable_extreme_events)
        trajectory.append(copy.deepcopy(w))
    return trajectory


# ---------------------------------------------------------------------------
# Parameter perturbation helpers
# ---------------------------------------------------------------------------
class ParamPatch:
    """Context manager to temporarily monkey-patch a calibration parameter."""
    def __init__(self, name: str, value: float):
        self.name = name
        self.value = value
        self._original: float | None = None

    def __enter__(self):
        cal = get_cal()
        if cal is None:
            raise RuntimeError(f"Cannot patch {self.name}: calibration_params not found")
        self._original = getattr(cal, self.name)
        setattr(cal, self.name, self.value)
        return self

    def __exit__(self, *exc):
        cal = get_cal()
        if cal and self._original is not None:
            setattr(cal, self.name, self._original)


def patch_param(name: str, value: float) -> ParamPatch:
    return ParamPatch(name, value)


# ---------------------------------------------------------------------------
# Agent state perturbation
# ---------------------------------------------------------------------------
def perturb_agent_field(world, agent_id: str, field_path: str, factor: float):
    """Multiply a nested agent field by *factor*.  Returns deep copy."""
    w = copy.deepcopy(world)
    agent = w.agents[agent_id]
    parts = field_path.split(".")
    obj = agent
    for part in parts[:-1]:
        obj = getattr(obj, part)
    current = getattr(obj, parts[-1])
    setattr(obj, parts[-1], current * factor)
    return w


def set_agent_field(world, agent_id: str, field_path: str, value):
    """Set a nested agent field to an absolute value.  Returns deep copy."""
    w = copy.deepcopy(world)
    agent = w.agents[agent_id]
    parts = field_path.split(".")
    obj = agent
    for part in parts[:-1]:
        obj = getattr(obj, part)
    setattr(obj, parts[-1], value)
    return w


# ---------------------------------------------------------------------------
# Relation helpers
# ---------------------------------------------------------------------------
def get_relation(world, from_id: str, to_id: str):
    return world.relations.get(from_id, {}).get(to_id)


def set_relation_field(world, from_id: str, to_id: str, field: str, value):
    w = copy.deepcopy(world)
    rel = w.relations[from_id][to_id]
    setattr(rel, field, value)
    return w


# ---------------------------------------------------------------------------
# Metric extraction helpers
# ---------------------------------------------------------------------------
def agent_gdp(world, agent_id: str) -> float:
    return world.agents[agent_id].economy.gdp

def global_gdp(world) -> float:
    return sum(a.economy.gdp for a in world.agents.values())

def global_avg_trust(world) -> float:
    agents = list(world.agents.values())
    return sum(a.society.trust_gov for a in agents) / len(agents)

def global_avg_tension(world) -> float:
    agents = list(world.agents.values())
    return sum(a.society.social_tension for a in agents) / len(agents)

def global_co2(world) -> float:
    return world.global_state.co2

def count_distressed_agents(world) -> int:
    return sum(
        1 for a in world.agents.values()
        if getattr(a, "credit_zone", "investment") in ("distressed", "default")
    )

def safe_getattr(obj, dotted: str, default=None):
    """Safely traverse dotted attribute path."""
    parts = dotted.split(".")
    for p in parts:
        obj = getattr(obj, p, None)
        if obj is None:
            return default
    return obj


# ---------------------------------------------------------------------------
# Population accessor — GIM-15 may store it in different locations
# ---------------------------------------------------------------------------
_POP_PATH_CACHE: str | None = None

def agent_population(agent) -> float:
    """
    Return population for an agent, probing multiple possible attribute paths.
    GIM-14 used agent.population; GIM-15 may nest it under society, demographics, etc.
    """
    global _POP_PATH_CACHE
    # Fast path: use cached location
    if _POP_PATH_CACHE:
        val = safe_getattr(agent, _POP_PATH_CACHE)
        if val is not None:
            return float(val)

    # Probe candidates
    candidates = [
        "population",
        "society.population",
        "demographics.population",
        "economy.population",
        "economy.labor_force",
        "society.pop",
    ]
    for path in candidates:
        val = safe_getattr(agent, path)
        if val is not None and val != 0:
            _POP_PATH_CACHE = path
            return float(val)

    # Last resort: scan all sub-objects for a 'population' attribute
    for attr_name in dir(agent):
        if attr_name.startswith("_"):
            continue
        sub = getattr(agent, attr_name, None)
        if sub is None or isinstance(sub, (int, float, str, bool)):
            continue
        pop = getattr(sub, "population", None)
        if pop is not None and pop != 0:
            _POP_PATH_CACHE = f"{attr_name}.population"
            return float(pop)

    return 1.0  # fallback to avoid division by zero


def population_field_path() -> str:
    """Return the discovered dotted path to population (or best guess)."""
    return _POP_PATH_CACHE or "society.population"


# ---------------------------------------------------------------------------
# Result formatting
# ---------------------------------------------------------------------------
def make_result(test_id: str, status: str, metrics: dict,
                flagged_items: list | None = None,
                notes: str = "",
                details: dict | None = None,
                gim14_comparison: dict | None = None) -> dict:
    result = {
        "test_id": test_id,
        "model_version": MODEL_VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "metrics": metrics,
        "flagged_items": flagged_items or [],
        "notes": notes,
    }
    if details:
        result["details"] = details
    if gim14_comparison:
        result["gim14_comparison"] = gim14_comparison
    return result


def determine_status(conditions: dict[str, bool]) -> str:
    if all(conditions.values()):
        return "PASS"
    failing = sum(1 for v in conditions.values() if not v)
    if failing <= len(conditions) // 3:
        return "WARN"
    return "FAIL"


# ---------------------------------------------------------------------------
# Timer utility
# ---------------------------------------------------------------------------
class Timer:
    def __init__(self):
        self.start = None
        self.elapsed = None
    def __enter__(self):
        self.start = time.perf_counter()
        return self
    def __exit__(self, *exc):
        self.elapsed = time.perf_counter() - self.start
