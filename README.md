# GIM-15 Model Validation Suite

Comprehensive validation framework for the GIM-15 geopolitical simulation model,
implementing 13 qualitative architecture tests and 10 quantitative metric tests (23 total).

## Setup

1. Place this project **adjacent** to the GIM-15 repository, or set `GIM15_REPO`:

```
parent_directory/
├── GIM-GIM15/          # GIM-15 repository (branch GIM15)
│   ├── gim/
│   ├── data/
│   └── ...
└── gim15_validation/   # this project
    ├── run_validation.py
    └── ...
```

2. Install GIM-15 as an editable package and validation dependencies:

```bash
pip install -e /path/to/GIM-GIM15
pip install -r requirements.txt
```

3. For LLM tests (Q11, Q12, T6–T9), configure your API key:

```bash
cp .env.example .env
# Edit .env and set OPENROUTER_API_KEY=sk-or-v1-your-key
```

## Running Tests

```bash
# Run all non-LLM tests
python run_validation.py --no-llm

# Run all tests including LLM
python run_validation.py

# Run specific tests
python run_validation.py Q1 Q5 T1 T3 Q13 T10

# Run only qualitative / quantitative
python run_validation.py --qualitative
python run_validation.py --quantitative

# Run only LLM tests
python run_validation.py --llm

# Custom output
python run_validation.py --output my_results.json
```

## Test Inventory

### Qualitative Tests (Q1–Q13)

| ID  | Name                         | LLM? | GIM-14 Status |
|-----|------------------------------|------|---------------|
| Q1  | Scale-Factor Lock-In         | No   | PASS          |
| Q2  | Damage Function Shape        | No   | PASS          |
| Q3  | LLM Prompt Homogeneity       | No   | PASS          |
| Q4  | Write Ordering Sensitivity   | No   | PASS          |
| Q5  | Debt Crisis Haircut Paradox  | No   | PASS          |
| Q6  | Softmax Outcome Structure    | No   | PASS          |
| Q7  | Trade Recovery Absence       | No   | PASS          |
| Q8  | Credit Rating Feedback Lag   | No   | PASS          |
| Q9  | Actor Inference Coverage     | No   | **FAIL**      |
| Q10 | Equilibrium Convergence      | No   | PASS          |
| Q11 | LLM Behavioral Heterogeneity | Yes  | PASS          |
| Q12 | LLM Fallback Rate            | Yes  | PASS          |
| Q13 | **FX-Crisis Pathway (NEW)**  | No   | N/A           |

### Quantitative Tests (T1–T10)

| ID  | Name                               | LLM? | GIM-14 Status |
|-----|-------------------------------------|------|---------------|
| T1  | Lyapunov Perturbation              | No   | PASS          |
| T2  | Parameter Sensitivity              | No   | **FAIL**      |
| T3  | Crisis Replication                 | No   | **FAIL**      |
| T4  | Relation Audit                     | No   | **WARN**      |
| T5  | Outcome Calibration                | No   | **FAIL**      |
| T6  | LLM Sanity Bounds                  | Yes  | PASS          |
| T7  | LLM Reproducibility                | Yes  | PASS          |
| T8  | LLM Policy Coherence               | Yes  | **FAIL**      |
| T9  | LLM vs Simple Divergence           | Yes  | **FAIL**      |
| T10 | **Taxonomy Discrimination (NEW)**  | No   | N/A           |
