# Clinical Trend Analysis Skill - Execution Plan

> **This demo monorepo:** the skill and standalone evals live at repo root **`clinical-trend-analysis-skill/`**. Root `evals/README.md` redirects there. An optional **`clinical-trend-analysis-skill/synthea-data/`** mirror can hold bundles for evals without touching demo `synthea-data/`.

## Goal
Implement a portable, PR-ready `clinical-trend-analysis` skill for `anthropics/healthcare` that follows **Interface over Implementation**:
- **Data Retrieval layer**: fetches normalized clinical facts via MCP tools.
- **Clinical Reasoning layer**: performs temporal analysis, baseline normalization, and safety gap detection.

The skill should work against the current local MCP server (100 Synthea FHIR patients) without coupling to local filesystem or MCP Server details.

---

## Anthropic Repo Alignment (Verified)

This plan is aligned to the current `anthropics/healthcare` repository structure and automation:

- Skill directories are top-level and suffixed `-skill` (example: `fhir-developer-skill`), each with `SKILL.md`.
- Skill review CI (`.github/workflows/claude-skill-review.yml`) auto-detects changed skill directories by looking for `SKILL.md`.
- Release packaging (`.github/workflows/release.yml`) zips `*-skill/` directories only.
- Marketplace registration is managed in `.claude-plugin/marketplace.json` and must include the new plugin entry + skill path.

No repository `CONTRIBUTING.md` or PR template file is currently present at the time of this plan; therefore "PR-ready" is anchored to observed repo conventions, workflows, and existing skill patterns.

---

## Architecture Contract (Interface over Implementation)

### 1) Data Retrieval Interface (stable contract)
Define a retrieval contract that reasoning code consumes, regardless of MCP implementation details:

- `get_patient_context(patient_id) -> PatientContext`
  - Demographics and anchor metadata for patient-scoped analysis.
- `get_medication_events(patient_id, med_filter?) -> MedicationEvent[]`
  - Medication starts/stops/status changes with effective timestamps.
- `get_labs(patient_id, lab_filter?, start_date?, end_date?) -> LabObservation[]`
  - Lab values with units, reference ranges, codes, timestamps.
- `get_conditions(patient_id, condition_filter?) -> Condition[]`
  - Comorbidity/context checks.
- `get_procedures(patient_id, procedure_filter?) -> Procedure[]` (optional for trend context)

Map these interfaces to existing MCP tools (adapter pattern):
- `get_patient` -> patient context
- `search_medication_requests` -> medication events
- `search_observations` -> labs
- `search_conditions` -> conditions
- `search_procedures` -> procedures

Implementation note: keep mapping in one adapter module so the reasoning logic only depends on typed retrieval outputs.

### 2) Reasoning Interface (skill API)
Expose a single reasoning entrypoint:

- `analyze_clinical_trends(input: TrendRequest) -> TrendAnalysisResult`

Where `TrendRequest` includes:
- `patient_id`
- `focus_medications` (optional)
- `focus_labs` (optional)
- `window_days_pre` (default 30)
- `window_days_post` (default 30)
- `safety_rules_enabled` (default true)

`TrendAnalysisResult` should return machine-readable JSON plus concise narrative:
- detected medication-linked lab trends
- baseline vs post-event deltas
- confidence/data-quality notes
- negative evidence findings (monitoring gaps)

---

## Phase 1 - Infrastructure Setup

### 1.1 Create skill scaffold (portable repo layout)
- Add top-level `clinical-trend-analysis-skill/SKILL.md` (match `*-skill` naming convention).
- Add `clinical-trend-analysis-skill/references/` for detailed clinical rules and data dictionaries.
- Add `clinical-trend-analysis-skill/examples/` with concrete I/O examples.
- Keep `SKILL.md` concise; move heavy logic details to reference files.
- Add optional `clinical-trend-analysis-skill/scripts/` only if deterministic helper scripts are required.
- Ensure frontmatter includes:
  - `name: clinical-trend-analysis-skill`
  - `description:` with clear WHAT + WHEN triggers.

### 1.1b Register plugin in marketplace
- Update `.claude-plugin/marketplace.json`:
  - add plugin `name` (e.g., `clinical-trend-analysis`)
  - set `source`, `description`, `category`, and healthcare-relevant `tags`
  - include `skills: ["./clinical-trend-analysis-skill"]`
- Validate JSON formatting and consistency with existing plugin entries.

### 1.2 Define typed schemas
- Create JSON schema (or Pydantic/TS types) for:
  - `MedicationEvent`, `LabObservation`, `PatientContext`
  - `TrendRequest`, `TrendAnalysisResult`, `SafetyGap`
- Normalize timestamps to ISO-8601 UTC.
- Normalize units and code aliases (LOINC/SNOMED text fallbacks).

### 1.3 Build MCP adapter layer
- Implement adapter functions for each retrieval interface using existing MCP tools.
- Add pagination handling and deterministic sorting by time.
- Add resilient parsing for variable FHIR representations:
  - effectiveDateTime vs issued vs authoredOn
  - valueQuantity vs valueString
  - medicationCodeableConcept vs medicationReference

### 1.4 Add feature flags/config
- Configurable default windows (pre/post 30 days).
- Configurable safety ruleset (e.g., ACE inhibitor -> Potassium monitoring).
- Environment-agnostic MCP endpoint/tool config for portability.

### 1.5 Deliverables / exit criteria
- Retrieval contract documented and implemented.
- Reasoning layer can run from mock data fixtures without live MCP.
- Adapter integration test confirms retrieval for at least 10 random Synthea patients.
- Skill is discoverable by repo automation (new top-level `*-skill` with `SKILL.md`).
- Marketplace entry for new skill/plugin is added and valid JSON.

---

## Phase 2 - Reasoning Logic Implementation

### 2.1 Event detection: medication change anchors
- Detect candidate anchors:
  - medication start
  - dose/status change where available
  - new active medication request
- De-duplicate near-identical events (same med/code/date bucket).
- Rank anchor confidence when event date precision is limited.

### 2.2 Temporal Windowing logic
For each medication anchor event `T0`:
- Pre-window: `[T0 - 30d, T0)` (default)
- Post-window: `(T0, T0 + 30d]` (default)
- Retrieve target labs in both windows.
- Produce trend classification:
  - `increase`, `decrease`, `no_material_change`, `insufficient_data`

Suggested rule:
- Require at least 1 pre and 1 post data point for directional trend.
- Prefer nearest post measurement; optionally include slope if >=2 post points.

### 2.3 Baseline Normalization
Compute pre-event baseline per lab:
- Baseline mean = arithmetic mean of all valid pre-window values.
- Also compute baseline spread (`stddev` or robust MAD) for confidence.
- Post comparison:
  - `delta_abs = post_value - baseline_mean`
  - `delta_pct = delta_abs / baseline_mean` (guard zero baseline)
- Include unit harmonization before comparisons.

### 2.4 Negative Evidence Checks (safety monitoring gaps)
Implement rule engine over medication-condition context:
- Example core rule:
  - If active ACE inhibitor, require Potassium and Creatinine/eGFR in recent interval (e.g., last 30-90 days configurable).
- Logic:
  1. Detect qualifying medication exposure.
  2. Search required monitoring labs in required interval.
  3. If absent, emit `SafetyGap` with severity and recommendation.

Output format for each gap:
- `rule_id`
- `trigger_evidence`
- `missing_evidence`
- `lookback_days`
- `severity`
- `suggested_follow_up`

### 2.5 Reasoning transparency and guardrails
- Return evidence pointers (resource ids/timestamps) for each conclusion.
- Explicitly mark assumptions and missing data.
- Avoid hard clinical directives; frame as review suggestions.

### 2.6 Deliverables / exit criteria
- Deterministic trend JSON for fixed test patients.
- Safety gap findings produced for known synthetic cases.
- No direct MCP/tool-specific objects leaking into reasoning output contract.

---

## Phase 3 - Evaluation and PR Readiness

### 3.1 Gold Standard manifest design
Create `evals/gold/clinical_trends_manifest.json` with per-patient expectations:
- `patient_id`
- expected medication anchor events
- expected baseline values (or bounded ranges)
- expected trend direction per lab
- expected negative evidence findings

Keep expected values tolerant to small numeric drift using thresholds.

### 3.2 Eval harness
Add `evals/run_clinical_trend_eval.py` (or repo-standard eval runner) that:
- loads manifest cases
- calls reasoning entrypoint
- compares output vs gold using structured matchers
- reports:
  - trend-direction accuracy
  - baseline error metrics (MAE / tolerance pass rate)
  - safety-gap precision/recall

Define explicit acceptance thresholds in config (versioned with eval code), for example:
- `trend_direction_accuracy >= 0.90`
- `baseline_delta_mae <= <lab-specific-threshold>`
- `safety_gap_precision >= 0.85`
- `safety_gap_recall >= 0.85`
- `insufficient_data_rate <= 0.20` (reported separately if intentionally expected)

Require metric transparency in report:
- numerator/denominator per metric
- per-lab and per-rule breakdown
- confidence interval or bootstrap range for key aggregate metrics

### 3.3 Test matrix
- **Unit tests** (pure reasoning):
  - temporal window boundaries
  - baseline math edge cases
  - negative evidence rule triggering
- **Adapter tests** (MCP contract):
  - field normalization and date extraction
  - missing/partial FHIR resources
- **End-to-end evals**:
  - at least 20 curated Synthea patients
  - include positive and negative safety cases

### 3.3b Dataset variation sufficiency gate
Before computing final precision/recall claims, run a data sufficiency check on the 100-patient cohort:
- unique medication classes represented in anchor events
- count of patients with qualifying medication-change anchors
- count of cases with both pre and post lab windows populated
- positive/negative case counts per safety rule (e.g., ACE inhibitor with and without Potassium monitoring)
- imbalance ratio for each rule/lab target

Define minimum support thresholds (configurable). If not met, mark affected metrics as:
- `NOT_EVALUABLE` (insufficient variation)

Do not mark underpowered metrics as pass/fail; instead emit:
- `coverage_status` = `PASS | PARTIAL | FAIL`
- `insufficient_variation_flags` with exact underpowered rules/labs
- `recommended_actions` (expand cohort, add synthetic edge cases, or narrow claimed scope)

### 3.4 PR readiness checklist
- Skill docs:
  - clear `SKILL.md` trigger description (WHAT + WHEN)
  - examples for normal, sparse-data, and safety-gap outputs
- Code quality:
  - typed interfaces, lint clean, deterministic outputs
  - no local-path or environment-specific assumptions
- Safety:
  - disclaimers: educational/assistive, not autonomous diagnosis
  - explicit uncertainty language when evidence is missing
- Reproducibility:
  - one-command eval runner
  - pinned dependencies or lockfile per repo standards
- Repo integration:
  - skill lives in top-level `clinical-trend-analysis-skill/`
  - `.claude-plugin/marketplace.json` updated with new plugin + skill path
  - directory name ends with `-skill` so release workflow includes it in zip packaging
  - changed files are scoped so `claude-skill-review` clearly detects this skill

### 3.5 Deliverables / exit criteria
- `evals/` pipeline passes against gold manifest with agreed thresholds.
- PR includes architecture note proving Data Retrieval / Reasoning separation.
- Reviewer can swap MCP backend implementation without changing reasoning code.
- PR description includes:
  - architecture diagram/summary (retrieval vs reasoning)
  - safety assumptions and non-diagnostic scope
  - eval metrics and pass/fail thresholds
  - marketplace registration change summary
- Eval report explicitly states when 100-patient sample lacks sufficient variation for reliable precision claims.

---

## Suggested Implementation Order (short path)
1. Define retrieval + reasoning schemas.
2. Implement MCP adapter contract and fixture-based tests.
3. Implement temporal windowing and baseline normalization.
4. Implement negative evidence rule engine.
5. Build gold manifest and eval runner.
6. Finalize skill docs and PR checklist.
