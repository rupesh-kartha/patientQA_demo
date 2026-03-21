# Plan: Clinical Trends in the Demo UI

## Goal
Surface **medication–lab temporal trends** and **monitoring gaps** (e.g. `acei_missing_k`) in the Care Team Dashboard so clinicians can see structured reasoning alongside chat, without replacing the existing MCP + chat flow.

## Current state
- **Layout:** `PatientSelector` (left) | `PatientSummary` (center) | `ClinicalChat` (right).
- **Backend:** FastAPI calls MCP tools for summary text; **no** trend JSON today.
- **Trend engine:** `clinical-trend-analysis-skill/scripts/clinical_trend_analysis.py` — `analyze_clinical_trends()` returns JSON (anchors, trends, `safety_gaps`, `data_quality`). Optional MCP wiring: `clinical-trend-analysis-skill/scripts/mcp_adapter.py`.

## Architecture (recommended)

| Layer | Responsibility |
|--------|----------------|
| **Backend** | New REST endpoint that runs trend analysis for `patient_id` and returns **stable JSON** (no LLM). |
| **Shared logic** | Import `MCPRetrievalAdapter` + `analyze_clinical_trends` from the skill script (or later extract to a small `backend/trends/` package to avoid path hacks). |
| **Frontend** | Fetch JSON, render **tables + optional charts**; show safety gaps as alert cards. |

**Why not only chat?** Trends are structured and repetitive; a dedicated view is clearer than prose-only. Chat can still answer follow-ups.

---

## Phase 1 — API & contract

### 1.1 Endpoint
- `GET /api/patients/{patient_id}/trends`
- Query params (optional): `window_pre_days`, `window_post_days`, `safety_lookback_days` (defaults aligned with skill: 30 / 30 / 90).

### 1.2 Response shape (document in OpenAPI / README)
Reuse the analyzer output keys:
- `patient_id`, `anchors[]`, `trends[]`, `safety_gaps[]`, `data_quality.insufficient_data_flags[]`

### 1.3 Implementation notes
- Reuse existing MCP subprocess pattern from `server.py` **or** factor a small `async def run_trends_for_patient(patient_id)` that opens one MCP session per request (simplest) vs reusing the app lifespan session (better performance — prefer **shared** `mcp_session` like `call_mcp_tool`).
- Ensure `_count` for meds/observations is high enough for real patients (e.g. 500 / 1000) to match eval behavior.

### 1.4 Errors
- `404` if patient not in local store; `503` if MCP unavailable; include `detail` string.

**Exit criteria:** `curl` / browser returns JSON for a known patient; keys match frontend types.

---

## Phase 2 — Frontend data & types

### 2.1 API client
- Add `fetchPatientTrends(patientId, params?)` in `dashboard/src/api.js`.

### 2.2 TypeScript (optional) or JSDoc
- Document `TrendRow`, `SafetyGap`, `Anchor` to avoid drift from backend.

**Exit criteria:** No patient selected → no request; patient selected → single fetch (or refetch on patient change).

---

## Phase 3 — UI components

### 3.1 Placement (pick one primary; others optional)

**Option A (recommended):** New section **inside** `PatientSummary` below existing blocks — “Clinical trends” collapsible panel.  
**Option B:** Third column tab or split center (heavier layout change).  
**Option C:** “Trends” button opens a modal/drawer (good for mobile).

### 3.2 Trend table (MVP)
Columns: **Medication** | **Lab** | **Direction** | **Baseline** | **Post** | **Δ** | **Anchor date**  
- Badge colors: increase / decrease / no_material_change (neutral).
- Truncate long med names; full text in tooltip.

### 3.3 Safety gaps
- Card list: rule id (human label: “ACE inhibitor — potassium monitoring”), severity, suggested follow-up, lookback days.
- Disclaimer strip: *Synthetic data / decision support only — not a substitute for clinical judgment.*

### 3.4 Data quality
- If `insufficient_data_flags.length > 0`, show count + “Expand windows or see raw observations” link (optional).

### 3.5 Charts (Phase 3b — optional)
- **Per trend row:** sparkline or small line chart — pre-window points, anchor vertical line, post points (needs **time series** in API).
- **API gap today:** analyzer returns aggregated baseline/post, not all point timestamps. **Plan:** extend analyzer JSON with `evidence.pre_points[]` / `post_points[]` as `{date, value}` for charting, or defer charts to Phase 4.

**Exit criteria (MVP):** Table + safety cards load for selected patient; empty state when no trends.

---

## Phase 4 — Polish & integration

### 4.1 Loading / empty states
- Skeleton or spinner; “No computable trends for this patient” when `trends` empty.

### 4.2 Performance
- Debounce unnecessary refetches; cache last `patient_id` result in component state.

### 4.3 Chat cross-link (optional)
- Short system hint in chat context: “Trend panel shows structured med–lab windows for this patient.”
- Or quick action: “Summarize trends” → LLM reads same endpoint JSON (second phase).

### 4.4 Tests / manual checklist
- Patient with trends (e.g. from gold set) shows rows.
- Patient with `acei_missing_k` shows gap card.
- Patient with no meds shows appropriate empty state.

---

## Dependencies
- **No new npm package required for MVP** (HTML table + Tailwind).
- Optional: `recharts` or `chart.js` if adding time-series charts after API exposes point-level series.

## Risks & mitigations
| Risk | Mitigation |
|------|------------|
| Large `trends[]` arrays | Paginate or “top N by \|delta\|” server-side or client-side. |
| Duplicate (med, lab) rows | UI groups by anchor or shows anchor date column (already in JSON). |
| Med name “Unknown medication” | Same as backend; optional future FHIR resolve of `medicationReference`. |

## Summary roadmap
1. **Backend:** `GET .../trends` using existing analyzer + MCP.  
2. **Frontend:** `fetchPatientTrends` + table + safety cards in `PatientSummary` (or drawer).  
3. **Optional:** Expose point-level series → charts.  
4. **Optional:** Chat integration using the same JSON.

---

## File touch list (when implementing)
- `backend/server.py` — new route + import path for trend module.
- `dashboard/src/api.js` — `fetchPatientTrends`.
- `dashboard/src/components/PatientSummary.jsx` — section or sub-component.
- `dashboard/src/components/ClinicalTrendsPanel.jsx` (new) — table + gaps.
- `README.md` — document endpoint and UI behavior.
