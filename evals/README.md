# Clinical trend analysis evals

## PR / review artifacts

- **`reports/EVAL_REPORT.md`** — human-readable eval summary for pull requests.
- **`reports/latest_eval_results.json`** — machine-readable snapshot from the last report run.

## Gold manifest

- `gold/clinical_trends_manifest.json` — expected trend classifications and safety rules for a fixed subset of patients in the bundled 100-patient Synthea cohort.
- Re-snapshot gold if you change temporal windows, parsing, or safety rules in `clinical-trend-analysis-skill/scripts/clinical_trend_analysis.py`.

## Ingest additional Synthea bundles (optional)

Select diverse patients from a Synthea export folder, copy JSON into `synthea-data/`, and write `evals/gold/new_candidates_from_latest.json`:

```bash
source .venv/bin/activate
python evals/ingest_latest_synthea.py \
  --source /path/to/synthea_sample_data_fhir_latest \
  --max-copy 20
```

Then merge new cases into `evals/gold/clinical_trends_manifest.json` (or run your own merge). Skips `*Information*.json` files.

## Run

From repo root (with `.venv` and `synthea-data/` present):

```bash
source .venv/bin/activate
python evals/run_clinical_trend_eval.py --patient-count 200
```

Use `--patient-count` at least as large as the number of `*.json` patient bundles in `synthea-data/`.

## Discover cohort stats

```bash
python evals/discover_candidates.py
```

## Notes

- Lab lines from MCP are parsed with a dedicated pattern; if `fhir_mcp_server.py` observation formatting changes, update `MCPRetrievalAdapter.get_labs` accordingly.
- Variation gate thresholds in the manifest are tuned for the current 100-patient sample (e.g. only **2** patients trigger `acei_missing_k`).
