# Synthea data: zip vs download

## Should you commit a zip so users skip a separate download?

**Often yes, as an optional artifact — not always inside the git repo.**

| Approach | Pros | Cons |
|----------|------|------|
| **GitHub Release asset** (zip of N bundles) | One click; keeps repo small; versioned with tag | Hosting outside main tree |
| **Zip in repo** | Simple clone | Bloats history; LFS still costs |
| **Documented download only** | Smallest repo | Extra step for evals |

**Recommendation:** Keep **patient JSON out of git** (or use Git LFS if policy allows). Publish a **`synthea-bundles-sample.zip`** on a **Release** or internal file share, and document `unzip` → `SYNTHEA_JSON_DIR` or into `clinical-trend-analysis-skill/synthea-data/`.

## This monorepo

- **Demo / MCP:** `patientQA_demo/synthea-data/*.json` — gitignored; see repo `synthea-data/README.md`.
- **Skill-only eval:** optional mirror at `clinical-trend-analysis-skill/synthea-data/*.json` (also gitignored) so `cd clinical-trend-analysis-skill && python evals/run_clinical_trend_eval.py` works without extra env vars.
