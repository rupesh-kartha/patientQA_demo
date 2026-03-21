# Evals moved

The clinical trend **eval harness** lives inside the skill at repo root:

**`clinical-trend-analysis-skill/evals/`**

```bash
cd clinical-trend-analysis-skill
python evals/run_clinical_trend_eval.py
```

Bundled copy of Synthea JSON (for local runs) is optional under **`clinical-trend-analysis-skill/synthea-data/`** (gitignored). The demo still uses **`synthea-data/`** at repo root for `fhir-mcp`.
