# Synthea FHIR bundles (local data)

Patient bundle JSON files in this directory are **not committed** to git (see repo root `.gitignore`: `synthea-data/*.json`) because they are large.

## For PR reviewers / CI

1. Obtain Synthea FHIR R4 patient bundles (e.g. [Synthea sample data](https://github.com/synthetichealth/synthea/wiki/Getting-Started) or your team’s export).
2. Copy `*.json` patient bundle files here (exclude `*Information*.json` if present unless your loader expects them).
3. Run the eval as documented in `clinical-trend-analysis-skill/evals/README.md` and `clinical-trend-analysis-skill/evals/reports/EVAL_REPORT.md`.

The **gold manifest** (`clinical-trend-analysis-skill/evals/gold/clinical_trends_manifest.json`) was built against a specific cohort; see that file’s `description` field for provenance.
