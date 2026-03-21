# Clinical trend analysis (standalone skill)

Portable skill at **repo root** for medication–lab temporal trends and monitoring-gap checks (`acei_missing_k`). Evals use **bundle JSON only** (no MCP). Optional MCP bridge for the demo’s `fhir-mcp` is in `scripts/mcp_adapter.py`.

## Layout

| Path | Purpose |
|------|---------|
| `SKILL.md` | Agent-facing skill entry |
| `scripts/clinical_trend_analysis.py` | Pure analysis (**no MCP**) |
| `scripts/mcp_adapter.py` | Optional MCP client (`pip install -r requirements-mcp.txt`) |
| `evals/` | Gold manifest, eval runner, bundle helpers |
| `synthea-data/` | Optional local copy of bundles (gitignored `*.json`; see `synthea-data/README.md`) |

## Run evals (stdlib + bundle JSON only)

From repo root:

```bash
cd clinical-trend-analysis-skill
python evals/run_clinical_trend_eval.py
```

Resolution order for bundles when `SYNTHEA_JSON_DIR` is unset:

1. `clinical-trend-analysis-skill/synthea-data/` (if it contains `*.json`)
2. `patientQA_demo/synthea-data/` (demo / MCP)

## Optional: MCP demo path

```bash
pip install -r requirements-mcp.txt
cd clinical-trend-analysis-skill
python scripts/mcp_adapter.py --patient-id <UUID> \
  --project-root ..
```

(`--project-root` should be the `patientQA_demo` directory so `.venv` and `fhir-mcp/` resolve.)

## Data distribution

See [DATA.md](DATA.md).
