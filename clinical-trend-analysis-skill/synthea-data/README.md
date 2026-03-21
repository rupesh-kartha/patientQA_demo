# Synthea FHIR bundles (local data)

Patient bundle JSON files in this directory are **not committed** to git (see repo root `.gitignore`: `clinical-trend-analysis-skill/synthea-data/*.json`) because they are large.

This folder is an **optional mirror** of the demo dataset. The Care Team app and `fhir-mcp` still use **`patientQA_demo/synthea-data/`** at repo root.

## For PR reviewers / CI

1. Obtain Synthea FHIR R4 patient bundles (e.g. [Synthea sample data](https://github.com/synthetichealth/synthea/wiki/Getting-Started) or your team’s export).
2. Copy `*.json` patient bundle files here or into repo `synthea-data/` (exclude `*Information*.json` if present unless your loader expects them).
3. Run the eval as documented in `evals/README.md` and `evals/reports/EVAL_REPORT.md`.

The **gold manifest** (`evals/gold/clinical_trends_manifest.json`) was built against a specific cohort; see that file’s `description` field for provenance.
