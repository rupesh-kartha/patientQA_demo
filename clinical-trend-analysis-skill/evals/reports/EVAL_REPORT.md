# Clinical Trend Analysis — Evaluation Report

**Report date:** 2026-03-23  
**Generated from commit:** `023dfa7`

**Purpose:** Evaluation Harness and summary of automated evaluation for the `clinical-trend-analysis` skill.  pipeline (**FHIR bundles on local** → `analyze_clinical_trends` + gold manifest). **No MCP** required for this harness.

**Disclaimer:** All metrics are computed on **synthetic Synthea FHIR bundles** in this demo repo. Results support **regression testing and internal QA**, not clinical validation or real-world performance claims.

---

## 1. Scope

| Item | Value |
|------|--------|
| **Analyzer** | `clinical-trend-analysis-skill/scripts/clinical_trend_analysis.py` |
| **Data source** | Local `*.json` patient bundles (`SYNTHEA_JSON_DIR` / `--synthea-dir`; default: `clinical-trend-analysis-skill/synthea-data/` if present, else `patientQA_demo/synthea-data/`) |
| **Gold manifest** | `clinical-trend-analysis-skill/evals/gold/clinical_trends_manifest.json` (version **1.2**) |
| **Gold patients** | **26** cases (expected trend rows + optional `acei_missing_k`) |
| **Bundles processed** | **120** patient JSON files (latest run) |

---

## 2. Methodology

### 2.1 Trend direction accuracy
- For each gold case, every `expected_trends[]` entry specifies `(medication, lab, classification)`.
- The runner compares against **all** produced trend rows for that patient (multiple medication anchors can yield duplicate `(medication, lab)` keys; a match passes if **any** row matches the expected classification).

### 2.2 Safety rule (`acei_missing_k`)
- Expected rules per case: `expected_safety_rules[]` (e.g. `["acei_missing_k"]` or `[]`).
- Metrics: precision / recall computed from aggregated TP / FP / FN across gold cases.

### 2.3 Insufficient-data rate (gold-scoped)
- Counts only gold **expected** `(medication, lab)` pairs for which **no** trend row exists (missing key), not internal analyzer `insufficient_data_flags` volume.

### 2.4 Variation gate
- Before threshold checks, the cohort must meet minimum counts (anchors, pre/post trend rows, rule positives/negatives). If the gate fails, overall evaluation is **`NOT_EVALUABLE`** (not shown in this run — gate **passed**).

### 2.5 Thresholds (from manifest)
| Metric | Minimum / maximum |
|--------|-------------------|
| Trend direction accuracy | ≥ **0.90** |
| Safety gap precision | ≥ **0.85** |
| Safety gap recall | ≥ **0.85** |
| Insufficient-data rate | ≤ **0.20** |

---

## 3. Results (latest run)

**Command:** `cd clinical-trend-analysis-skill && python3 evals/run_clinical_trend_eval.py`  
**Machine-readable output:** `clinical-trend-analysis-skill/evals/reports/latest_eval_results.json`

### 3.1 Variation / cohort coverage

| Metric | Value |
|--------|------:|
| Variation gate | **PASS** |
| Patients with ≥1 medication anchor (parsed) | **110** |
| Total trend rows (all patients, all anchor×lab with pre+post windows) | **1254** |
| Patients with `acei_missing_k` fired | **4** |
| Patients without that gap | **116** |
| Insufficient variation flags | *(none)* |

### 3.2 Gold-set metrics

| Metric | Value |
|--------|------:|
| Trend direction — correct / total | **32 / 32** |
| Trend direction — accuracy | **1.00** |
| Safety gap — TP / FP / FN | **4 / 0 / 0** |
| Safety gap — precision | **1.00** |
| Safety gap — recall | **1.00** |
| Insufficient data (missing expected rows) | **0 / 32** (rate **0.0**) |

### 3.3 Threshold evaluation

| Check | Result |
|-------|--------|
| `trend_direction_accuracy` | **PASS** |
| `safety_gap_precision` | **PASS** |
| `safety_gap_recall` | **PASS** |
| `insufficient_data_rate` | **PASS** |
| **Overall** | **PASS** |

**Recommended actions:** None recorded for this run.

---

## 4. Limitations (for reviewers)

1. **Small, curated gold set (26 patients)** — strong for regression, not for statistical generalization.
2. **Synthetic data only** — Synthea distributions and date alignment differ from production EHRs.
3. **`acei_missing_k` prevalence** — Only **4** patients in the current 120-bundle cohort trigger the rule; the manifest includes all four as positives.
4. **Duplicate (medication, lab)** — Eval semantics intentionally allow “any matching row” when multiple anchors exist; see `evals/run_clinical_trend_eval.py`.

---

## 5. Reproducibility

```bash
cd patientQA_demo/clinical-trend-analysis-skill
# Optional: export SYNTHEA_JSON_DIR=/path/to/bundles
# Option A (system environment):
python3 evals/run_clinical_trend_eval.py
# Option B (virtual environment):
# ../.venv/bin/python3 evals/run_clinical_trend_eval.py
```

No MCP dependencies are required for the standalone eval. Optional demo path: `scripts/mcp_adapter.py` + `fhir-mcp` (see `requirements-mcp.txt`).

Ensure the bundle directory contains the same set as this report (**120** files). Regenerate this document and `latest_eval_results.json` after changing the analyzer, manifest, or dataset.

---

## 6. Related files

| Path | Role |
|------|------|
| `clinical-trend-analysis-skill/evals/run_clinical_trend_eval.py` | Eval harness |
| `clinical-trend-analysis-skill/evals/gold/clinical_trends_manifest.json` | Gold expectations + thresholds |
| `clinical-trend-analysis-skill/evals/reports/latest_eval_results.json` | Raw structured result snapshot |
| `clinical-trend-analysis-skill/scripts/clinical_trend_analysis.py` | Trend + safety logic |
