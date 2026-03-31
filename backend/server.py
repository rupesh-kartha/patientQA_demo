"""
Backend API for Patient Q&A Agent Demo.
Connects to fhir-mcp via stdio MCP client, uses Claude (Anthropic) as the LLM
to map natural-language chat to the right MCP tool calls, and exposes
REST endpoints for the Care Team Dashboard.
"""

import asyncio
import json
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv()

# ---------------------------------------------------------------------------
# MCP client – spawns fhir-mcp server as a subprocess over stdio
# ---------------------------------------------------------------------------
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

MCP_SERVER_SCRIPT = str(
    Path(__file__).resolve().parent.parent / "fhir-mcp" / "fhir_mcp_server.py"
)
DEFAULT_SYNTHEA_DIR = str(Path(__file__).resolve().parent.parent / "synthea-data")
SYNTHEA_DIR = os.getenv("SYNTHEA_JSON_DIR", DEFAULT_SYNTHEA_DIR)


def resolve_python_bin() -> str:
    # Railway and other hosts should use the active runtime interpreter.
    env_python = os.getenv("MCP_PYTHON_BIN", "").strip()
    if env_python:
        return env_python
    if sys.executable:
        return sys.executable

    local_venv_python = Path(__file__).resolve().parent.parent / ".venv" / "bin" / "python3"
    if local_venv_python.exists():
        return str(local_venv_python)
    return "python3"


PYTHON_BIN = resolve_python_bin()

mcp_session: Optional[ClientSession] = None
_mcp_context = None
_stdio_context = None
_available_tools: list[dict] = []


async def start_mcp():
    global mcp_session, _mcp_context, _stdio_context, _available_tools

    server_params = StdioServerParameters(
        command=PYTHON_BIN,
        args=[MCP_SERVER_SCRIPT],
        env={**os.environ, "SYNTHEA_JSON_DIR": SYNTHEA_DIR},
    )

    _stdio_context = stdio_client(server_params)
    read_stream, write_stream = await _stdio_context.__aenter__()

    _mcp_context = ClientSession(read_stream, write_stream)
    mcp_session = _mcp_context
    await mcp_session.__aenter__()
    await mcp_session.initialize()

    tools_result = await mcp_session.list_tools()
    _available_tools.clear()
    for t in tools_result.tools:
        _available_tools.append({
            "name": t.name,
            "description": t.description,
            "parameters": t.inputSchema,
        })
    print(f"MCP connected. {len(_available_tools)} tools available.", file=sys.stderr)


async def stop_mcp():
    global mcp_session, _mcp_context, _stdio_context
    if _mcp_context:
        await _mcp_context.__aexit__(None, None, None)
    if _stdio_context:
        await _stdio_context.__aexit__(None, None, None)
    mcp_session = None


async def call_mcp_tool(tool_name: str, arguments: dict) -> str:
    if not mcp_session:
        raise RuntimeError("MCP session not initialized")
    result = await mcp_session.call_tool(tool_name, arguments)
    parts = []
    for block in result.content:
        if hasattr(block, "text"):
            parts.append(block.text)
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# LLM integration – maps NL query to MCP tool call(s) using Claude (Anthropic)
# ---------------------------------------------------------------------------
import anthropic

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")

_anthropic_client: Optional[anthropic.AsyncAnthropic] = None


def get_anthropic():
    global _anthropic_client
    if _anthropic_client is None:
        _anthropic_client = anthropic.AsyncAnthropic(api_key=ANTHROPIC_API_KEY)
    return _anthropic_client


SYSTEM_PROMPT_TEMPLATE = (
    "You are a clinical assistant. The user is a care-team member "
    "asking questions about a SINGLE patient whose ID is provided.\n\n"
    "You have the following tools to query FHIR data. Pick the best tool(s) and "
    'return a JSON array of tool calls. Each element: {{"tool": "<name>", "arguments": {{...}}}}.\n\n'
    "Available tools:\n{tools_json}\n\n"
    "RULES:\n"
    '- Always include the patient ID (as "patient" or "patient_id" depending on the tool).\n'
    '- For get_patient use "patient_id"; for all search_* tools use "patient".\n'
    "- Return ONLY the JSON array, nothing else.\n"
    "- If you need multiple tools, return multiple elements in the array."
)


async def nl_to_tool_calls(user_message: str, patient_id: str) -> list[dict]:
    """Use Claude to decide which MCP tool(s) to call."""
    tools_json = json.dumps(_available_tools, indent=2)
    system = SYSTEM_PROMPT_TEMPLATE.format(tools_json=tools_json)
    user_content = f"Patient ID: {patient_id}\nQuestion: {user_message}"

    client = get_anthropic()
    resp = await client.messages.create(
        model=ANTHROPIC_MODEL,
        max_tokens=1024,
        system=system,
        messages=[
            {"role": "user", "content": user_content},
        ],
        temperature=0,
    )
    raw = resp.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0]
    return json.loads(raw)


SUMMARIZE_PROMPT = """You are a clinical assistant. Summarize the following FHIR
tool results into a concise, helpful answer for a care-team member.
Be specific: include dates, values, medication names, etc.
If the data shows nothing relevant, say so clearly.

User question: {question}

Tool results:
{results}
"""


async def summarize_results(question: str, results: str) -> str:
    client = get_anthropic()
    resp = await client.messages.create(
        model=ANTHROPIC_MODEL,
        max_tokens=1024,
        system="You are a helpful clinical assistant.",
        messages=[
            {"role": "user", "content": SUMMARIZE_PROMPT.format(question=question, results=results)},
        ],
        temperature=0.2,
    )
    return resp.content[0].text.strip()


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    await start_mcp()
    yield
    await stop_mcp()


app = FastAPI(title="Patient Q&A Backend", lifespan=lifespan)
cors_origins = os.getenv("CORS_ORIGINS", "*").strip()
allowed_origins = ["*"] if cors_origins == "*" else [o.strip() for o in cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str
    patient_id: str


class ChatResponse(BaseModel):
    answer: str
    tool_calls: list[dict] = []
    raw_results: str = ""


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    if not ANTHROPIC_API_KEY:
        raise HTTPException(500, "ANTHROPIC_API_KEY not configured")

    try:
        tool_calls = await nl_to_tool_calls(req.message, req.patient_id)
    except anthropic.BadRequestError as e:
        return ChatResponse(answer=f"LLM error: {e.message}", tool_calls=[], raw_results=str(e))
    except Exception as e:
        return ChatResponse(answer=f"Failed to interpret query: {e}", tool_calls=[], raw_results=str(e))

    raw_parts = []
    for tc in tool_calls:
        tool_name = tc.get("tool", "")
        args = tc.get("arguments", {})
        # Trend questions need deeper history than default MCP _count values.
        if tool_name == "search_observations" and "_count" not in args:
            args["_count"] = 200
        try:
            result = await call_mcp_tool(tool_name, args)
            raw_parts.append(f"[{tool_name}]\n{result}")
        except Exception as e:
            raw_parts.append(f"[{tool_name}] ERROR: {e}")

    raw_results = "\n\n".join(raw_parts)

    try:
        answer = await summarize_results(req.message, raw_results)
    except Exception as e:
        answer = raw_results

    return ChatResponse(answer=answer, tool_calls=tool_calls, raw_results=raw_results)


@app.get("/api/patients")
async def list_patients():
    result = await call_mcp_tool("search_all_patients", {"_count": 100})
    return {"raw": result}


@app.get("/api/patients/{patient_id}")
async def get_patient(patient_id: str):
    result = await call_mcp_tool("get_patient", {"patient_id": patient_id})
    return {"raw": result}


@app.get("/api/patients/{patient_id}/summary")
async def patient_summary(patient_id: str):
    tasks = {
        "patient": call_mcp_tool("get_patient", {"patient_id": patient_id}),
        "conditions": call_mcp_tool("search_conditions", {"patient": patient_id, "_count": 20}),
        "medications": call_mcp_tool("search_medication_requests", {"patient": patient_id, "_count": 20}),
        "observations": call_mcp_tool("search_observations", {"patient": patient_id, "_count": 200}),
        "procedures": call_mcp_tool("search_procedures", {"patient": patient_id, "_count": 20}),
    }
    results = {}
    for key, coro in tasks.items():
        try:
            results[key] = await coro
        except Exception as e:
            results[key] = f"Error: {e}"
    return results


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
