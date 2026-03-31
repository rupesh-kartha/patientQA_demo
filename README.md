# Patient Q&A Agent Demo

A Care Team Dashboard with a **Patient Summary** view and a **Clinical Chat** sidebar powered by a FHIR MCP server reading local Synthea JSON data. The chat uses Claude (Anthropic) to interpret natural-language questions and invoke the right MCP tools.

## Project Structure

```
patientQA_demo/
  fhir-mcp/        # FHIR MCP server (extended with local Synthea support)
  synthea-data/     # 100 Synthea FHIR R4 patient bundle JSONs
  backend/          # FastAPI backend (MCP client + Claude LLM)
  dashboard/        # React + Vite Care Team Dashboard
  clinical-trend-analysis-skill/  # Trend skill + standalone evals (+ optional synthea-data mirror)
  evals/              # Stub → see clinical-trend-analysis-skill/evals/
  .venv/            # Python virtual environment
```

## Prerequisites

- Python 3.11+
- Node.js 18+
- An Anthropic API key

## Setup

### 1. Python environment (backend + MCP server)

```bash
cd patientQA_demo
python3 -m venv .venv
source .venv/bin/activate
pip install -r fhir-mcp/requirements.txt
pip install -r backend/requirements.txt
```

### 2. Configure API key

```bash
cp backend/.env.example backend/.env
# Edit backend/.env and set your ANTHROPIC_API_KEY
```

### 3. Start the backend

```bash
source .venv/bin/activate
cd backend
python server.py
```

The backend starts on http://localhost:8000. It automatically spawns the fhir-mcp server as a subprocess pointing at `synthea-data/`.

### 4. Start the dashboard

```bash
cd dashboard
npm install
npm run dev
```

Opens on http://localhost:5173.

## Usage

1. Open the dashboard in a browser.
2. Select a patient from the left panel.
3. View their summary in the center panel (demographics, conditions, medications, observations, procedures).
4. Ask questions in the Clinical Chat sidebar, e.g.:
   - "What is the latest A1C level?"
   - "What blood sugar related medications are being taken?"
   - "When did the patient have a colonoscopy?"

### Voice input (Clinical Chat)

- The **microphone** button is always shown next to the chat field. If your browser does not support the Web Speech API, it appears **disabled**; hover for the tooltip.
- Click the mic, speak, then click again to **stop**. Transcribed text is inserted into the field so you can **edit before Send**.
- **Browsers:** Chrome or Edge required for live dictation (`SpeechRecognition` / `webkitSpeechRecognition`). Safari/Firefox often lack this API.
- **HTTPS:** Required for microphone access on non-localhost deployments; `localhost` is usually allowed.
- Recognition runs in the **browser** (vendor speech service), not through this app’s backend.

## Deploy on Railway (two services)

### 1) Backend service (`backend/`)

- Root directory: `backend`
- Build command:
  ```bash
  pip install -r requirements.txt && pip install -r ../fhir-mcp/requirements.txt
  ```
- Start command:
  ```bash
  uvicorn server:app --host 0.0.0.0 --port $PORT
  ```
- Required env vars:
  - `ANTHROPIC_API_KEY`
  - `ANTHROPIC_MODEL` (optional)
  - `SYNTHEA_JSON_DIR` (set to Railway volume mount path, e.g. `/data/synthea`)
  - `CORS_ORIGINS` (set to your dashboard Railway URL)

### 2) Dashboard service (`dashboard/`)

- Root directory: `dashboard`
- Build command:
  ```bash
  npm ci && npm run build
  ```
- Start command:
  ```bash
  npm run preview -- --host 0.0.0.0 --port $PORT
  ```
- Required env vars:
  - `VITE_API_BASE_URL` (set to your Railway backend public URL)

### 3) Synthea data via Railway volume

- Create a Railway volume and mount it into backend (example mount: `/data/synthea`).
- Upload/copy patient JSON bundles to the mounted directory.
- Set `SYNTHEA_JSON_DIR=/data/synthea` in backend service variables.
- On backend start, MCP reads bundles from `SYNTHEA_JSON_DIR`.

## Clinical trend analysis (skill + evals)

- **Skill docs**: `clinical-trend-analysis-skill/SKILL.md`
- **Run analysis for one patient** (via MCP + fhir-mcp; requires `mcp` package):

  ```bash
  source .venv/bin/activate
  pip install -r clinical-trend-analysis-skill/requirements-mcp.txt
  python clinical-trend-analysis-skill/scripts/mcp_adapter.py --patient-id <ID> --project-root .
  ```

- **Eval vs gold manifest** (standalone; **no MCP**; uses `clinical-trend-analysis-skill/synthea-data/` if populated, else repo `synthea-data/`):

  ```bash
  cd clinical-trend-analysis-skill
  python evals/run_clinical_trend_eval.py --max-patients 200   # optional cap; omit for all bundles
  ```

  See `clinical-trend-analysis-skill/evals/README.md` (root `evals/README.md` redirects there).

## Pull requests

- **What to include:** see [`PR_REQUIRED_FILES.md`](PR_REQUIRED_FILES.md) (skill at `clinical-trend-analysis-skill/`, eval harness + `evals/reports/*` there).
- **Synthea JSON bundles** are not committed; see [`synthea-data/README.md`](synthea-data/README.md).
