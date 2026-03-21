# PR: Clinical trend analysis skill + evals — required files

Use this checklist when opening a PR (e.g. to `anthropics/healthcare` or this demo repo).

## Skill (marketplace-style layout)

Skill lives at repo root: **`clinical-trend-analysis-skill/`** (independent of demo backend).

| Path | Purpose |
|------|---------|
| `clinical-trend-analysis-skill/SKILL.md` | Skill entry (frontmatter + instructions) |
| `clinical-trend-analysis-skill/references/method.md` | Temporal windowing, baseline, safety rules |
| `clinical-trend-analysis-skill/examples/sample-output.md` | Example JSON shape |
| `clinical-trend-analysis-skill/scripts/clinical_trend_analysis.py` | Core `analyze_clinical_trends` (no MCP) |
| `clinical-trend-analysis-skill/scripts/mcp_adapter.py` | Optional: MCP client for fhir-mcp demo |

## Evaluation harness & gold

| Path | Purpose |
|------|---------|
| `clinical-trend-analysis-skill/evals/run_clinical_trend_eval.py` | Main eval runner (bundles on disk; no MCP) |
| `clinical-trend-analysis-skill/evals/gold/clinical_trends_manifest.json` | Gold expectations + thresholds + variation gate |
| `clinical-trend-analysis-skill/evals/bundle_extract.py` | FHIR bundle parsing |
| `clinical-trend-analysis-skill/evals/bundle_runner.py` | Scan bundles → predictions |
| `clinical-trend-analysis-skill/evals/discover_candidates.py` | Cohort discovery helper |
| `clinical-trend-analysis-skill/evals/ingest_latest_synthea.py` | Optional: ingest bundles |
| `clinical-trend-analysis-skill/evals/README.md` | How to run evals and ingest |

## Eval / test results (for reviewers)

| Path | Purpose |
|------|---------|
| `clinical-trend-analysis-skill/evals/reports/EVAL_REPORT.md` | Human-readable eval summary |
| `clinical-trend-analysis-skill/evals/reports/latest_eval_results.json` | Machine-readable metrics snapshot |

> **Note:** `clinical-trend-analysis-skill/evals/gold/new_candidates_from_latest.json` is an optional provenance artifact from ingestion; the canonical gold expectations live in `clinical_trends_manifest.json`.

Root `evals/README.md` is a **stub** pointing at `clinical-trend-analysis-skill/evals/`.

## Planning / UI (this demo repo)

| Path | Purpose |
|------|---------|
| `PLAN.md` | Original execution plan (skill + phases) |
| `DEMO_TREND_UI_PLAN.md` | Plan for trends in the dashboard UI |
| `README.md` | Project setup + eval commands |

## Supporting code changes (demo + MCP)

| Path | Purpose |
|------|---------|
| `fhir-mcp/fhir_mcp_server.py` | Local store + full observation/med formatting (no arbitrary `[:20]` cap) |
| `synthea-data/README.md` | Explains why JSON bundles are not in git |

## Intentionally excluded (do not commit)

| Item | Reason |
|------|--------|
| `synthea-data/*.json` | Large; listed in `.gitignore` |
| `clinical-trend-analysis-skill/synthea-data/*.json` | Optional mirror; gitignored |
| `.venv/`, `node_modules/` | Local env |
| `backend/.env` | Secrets |
| `dashboard/dist/` | Build output |

## Quick verify before push

```bash
git status
# Expect clinical-trend-analysis-skill/, evals/README stub, PR_REQUIRED_FILES.md, README updates, fhir-mcp change, synthea-data/README.md

cd clinical-trend-analysis-skill && python evals/run_clinical_trend_eval.py --max-patients 250
# Requires local synthea-data/*.json (skill mirror or repo root) or set SYNTHEA_JSON_DIR
```
