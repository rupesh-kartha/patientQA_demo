# Patient Q&A Agent Demo

A Care Team Dashboard with a **Patient Summary** view and a **Clinical Chat** sidebar powered by a FHIR MCP server reading local Synthea JSON data. The chat uses Claude (Anthropic) to interpret natural-language questions and invoke the right MCP tools.

## Project Structure

```
patientQA_demo/
  fhir-mcp/        # FHIR MCP server (extended with local Synthea support)
  synthea-data/     # 100 Synthea FHIR R4 patient bundle JSONs
  backend/          # FastAPI backend (MCP client + Claude LLM)
  dashboard/        # React + Vite Care Team Dashboard
  clinical-trend-analysis-skill/  # Portable skill + analysis script (MCP adapter + reasoning)
  evals/              # Gold manifest + eval runner for trend/safety checks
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

## Clinical trend analysis (skill + evals)

- **Skill docs**: `clinical-trend-analysis-skill/SKILL.md`
- **Run analysis for one patient**:

  ```bash
  source .venv/bin/activate
  python clinical-trend-analysis-skill/scripts/clinical_trend_analysis.py --patient-id <FHIR_PATIENT_ID>
  ```

- **Eval vs gold manifest** (requires `synthea-data/`):

  ```bash
  source .venv/bin/activate
  python evals/run_clinical_trend_eval.py --patient-count 200
  ```

  See `evals/README.md` for details.

## Pull requests

- **What to include:** see [`PR_REQUIRED_FILES.md`](PR_REQUIRED_FILES.md) (skill, eval harness, gold manifest, `evals/reports/*`).
- **Synthea JSON bundles** are not committed; see [`synthea-data/README.md`](synthea-data/README.md).
