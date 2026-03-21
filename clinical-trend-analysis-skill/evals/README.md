# Evals (standalone)

No MCP or demo backend required. Reads **Synthea FHIR Bundle JSON** files from disk.

## Commands

```bash
cd clinical-trend-analysis-skill
# Optional: export SYNTHEA_JSON_DIR=/absolute/path/to/bundles
python evals/run_clinical_trend_eval.py
python evals/discover_candidates.py
python evals/ingest_latest_synthea.py --source /path/to/synthea_export --dry-run
```

## Default bundle location

If `SYNTHEA_JSON_DIR` is unset, runners pick the first directory that contains `*.json`:

1. `<skill>/synthea-data/`
2. `<repo>/synthea-data/` (parent of this skill folder)

## Files

| File | Role |
|------|------|
| `run_clinical_trend_eval.py` | Full eval vs `gold/clinical_trends_manifest.json` |
| `bundle_extract.py` | FHIR → `MedicationEvent` / `LabObservation` |
| `bundle_runner.py` | Scan directory → predictions |
| `discover_candidates.py` | Cohort stats for gold curation |
| `ingest_latest_synthea.py` | Select + copy bundles (default dest: `<skill>/synthea-data`) |
| `gold/` | Manifest + optional ingestion snapshot |
| `reports/` | PR-oriented `EVAL_REPORT.md` + JSON snapshot |
