import argparse
import asyncio
import json
import os
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@dataclass
class MedicationEvent:
    name: str
    status: str
    date: Optional[datetime]


@dataclass
class LabObservation:
    name: str
    value: Optional[float]
    unit: str
    date: Optional[datetime]


@dataclass
class SafetyGap:
    rule_id: str
    trigger_evidence: str
    missing_evidence: str
    lookback_days: int
    severity: str
    suggested_follow_up: str


def parse_dt(raw: str) -> Optional[datetime]:
    if not raw or raw == "?":
        return None
    v = raw.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(v)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class MCPRetrievalAdapter:
    def __init__(self, python_bin: str, mcp_script: str, synthea_dir: str):
        self.python_bin = python_bin
        self.mcp_script = mcp_script
        self.synthea_dir = synthea_dir
        self._session: Optional[ClientSession] = None
        self._stdio_ctx = None
        self._sess_ctx = None

    async def __aenter__(self):
        params = StdioServerParameters(
            command=self.python_bin,
            args=[self.mcp_script],
            env={**os.environ, "SYNTHEA_JSON_DIR": self.synthea_dir},
        )
        self._stdio_ctx = stdio_client(params)
        read_stream, write_stream = await self._stdio_ctx.__aenter__()
        self._sess_ctx = ClientSession(read_stream, write_stream)
        self._session = self._sess_ctx
        await self._session.__aenter__()
        await self._session.initialize()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        if self._sess_ctx:
            await self._sess_ctx.__aexit__(exc_type, exc, tb)
        if self._stdio_ctx:
            await self._stdio_ctx.__aexit__(exc_type, exc, tb)
        self._session = None

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        if not self._session:
            raise RuntimeError("MCP session not initialized")
        result = await self._session.call_tool(name, arguments)
        parts: list[str] = []
        for block in result.content:
            if hasattr(block, "text"):
                parts.append(block.text)
        return "\n".join(parts)

    async def list_patient_ids(self, count: int = 100) -> list[str]:
        raw = await self.call_tool("search_all_patients", {"_count": count})
        ids: list[str] = []
        for line in raw.splitlines():
            m = re.match(r"^- ID:\s*(\S+)\s*\|", line.strip())
            if m:
                ids.append(m.group(1))
        return ids

    async def get_medication_events(self, patient_id: str, count: int = 500) -> list[MedicationEvent]:
        raw = await self.call_tool("search_medication_requests", {"patient": patient_id, "_count": count})
        events: list[MedicationEvent] = []
        for line in raw.splitlines():
            m = re.match(r"^-\s*(.*?)\s*\|\s*Status:\s*(.*?)\s*\|\s*Date:\s*(.*)$", line.strip())
            if not m:
                continue
            events.append(MedicationEvent(name=m.group(1).strip(), status=m.group(2).strip(), date=parse_dt(m.group(3).strip())))
        return events

    async def get_labs(self, patient_id: str, count: int = 1000) -> list[LabObservation]:
        raw = await self.call_tool("search_observations", {"patient": patient_id, "_count": count})
        labs: list[LabObservation] = []
        # Format: "- Name: value unit (date: ISO)" — avoid greedy split that steals value into unit group.
        line_re = re.compile(r"^-\s*(.+?):\s*(.+)\s*\(date:\s*(.+)\)\s*$")
        for line in raw.splitlines():
            m = line_re.match(line.strip())
            if not m:
                continue
            name = m.group(1).strip()
            rest = m.group(2).strip()
            dt = parse_dt(m.group(3).strip())
            unit = ""
            value: Optional[float] = None
            if " " in rest:
                value_part, unit = rest.rsplit(" ", 1)
            else:
                value_part = rest
            try:
                value = float(value_part)
            except ValueError:
                value = None
            labs.append(LabObservation(name=name, value=value, unit=unit, date=dt))
        return labs


def is_ace_inhibitor(name: str) -> bool:
    lowered = name.lower()
    ace_keywords = [
        "lisinopril",
        "enalapril",
        "ramipril",
        "benazepril",
        "captopril",
        "quinapril",
        "fosinopril",
        "perindopril",
        "trandolapril",
    ]
    return any(k in lowered for k in ace_keywords)


def infer_trend(delta_abs: float, epsilon: float = 1e-9) -> str:
    if delta_abs > epsilon:
        return "increase"
    if delta_abs < -epsilon:
        return "decrease"
    return "no_material_change"


def _to_iso(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [_to_iso(v) for v in value]
    if isinstance(value, dict):
        return {k: _to_iso(v) for k, v in value.items()}
    return value


def _lab_matches(name: str, focus_labs: Optional[list[str]]) -> bool:
    if not focus_labs:
        return True
    lowered = name.lower()
    return any(token.lower() in lowered for token in focus_labs)


def analyze_clinical_trends(
    patient_id: str,
    meds: list[MedicationEvent],
    labs: list[LabObservation],
    window_days_pre: int = 30,
    window_days_post: int = 30,
    focus_labs: Optional[list[str]] = None,
    safety_lookback_days: int = 90,
) -> dict[str, Any]:
    anchors = [m for m in meds if m.date is not None and m.status.lower() in {"active", "completed", "on-hold", "stopped"}]
    anchors.sort(key=lambda x: x.date or datetime.min.replace(tzinfo=timezone.utc))

    trends: list[dict[str, Any]] = []
    insufficient_data_flags: list[str] = []

    numeric_labs = [l for l in labs if l.value is not None and l.date is not None]

    for anchor in anchors:
        t0 = anchor.date
        if not t0:
            continue
        pre_start = t0 - timedelta(days=window_days_pre)
        post_end = t0 + timedelta(days=window_days_post)

        names = sorted(set(l.name for l in numeric_labs if _lab_matches(l.name, focus_labs)))
        for lab_name in names:
            rel = [l for l in numeric_labs if l.name == lab_name]
            pre_vals = [l for l in rel if l.date and pre_start <= l.date < t0]
            post_vals = [l for l in rel if l.date and t0 < l.date <= post_end]
            pre_nums = [l.value for l in pre_vals if l.value is not None]
            post_sorted = sorted(post_vals, key=lambda x: x.date or t0)
            post_nums = [l.value for l in post_sorted if l.value is not None]

            if not pre_nums or not post_nums:
                insufficient_data_flags.append(f"{anchor.name}:{lab_name}:{t0.isoformat()}")
                continue

            baseline_mean = sum(pre_nums) / len(pre_nums)
            post_value = post_nums[0]
            delta_abs = post_value - baseline_mean
            delta_pct = None if abs(baseline_mean) < 1e-9 else delta_abs / baseline_mean
            trends.append(
                {
                    "medication": anchor.name,
                    "medication_status": anchor.status,
                    "lab": lab_name,
                    "classification": infer_trend(delta_abs),
                    "baseline_mean": baseline_mean,
                    "post_value": post_value,
                    "delta_abs": delta_abs,
                    "delta_pct": delta_pct,
                    "evidence": {
                        "anchor_date": t0,
                        "pre_values": pre_nums,
                        "post_values": post_nums,
                    },
                }
            )

    safety_gaps: list[SafetyGap] = []
    if labs:
        newest_lab_dt = max((l.date for l in labs if l.date is not None), default=None)
    else:
        newest_lab_dt = None

    if newest_lab_dt:
        window_start = newest_lab_dt - timedelta(days=safety_lookback_days)
        has_recent_k = any(
            l.date and l.date >= window_start and "potassium" in l.name.lower() and l.value is not None for l in labs
        )
    else:
        has_recent_k = False

    for anchor in anchors:
        if is_ace_inhibitor(anchor.name) and not has_recent_k:
            safety_gaps.append(
                SafetyGap(
                    rule_id="acei_missing_k",
                    trigger_evidence=f"Medication event: {anchor.name} ({anchor.status}) on {anchor.date.isoformat() if anchor.date else 'unknown'}",
                    missing_evidence=f"No Potassium lab in last {safety_lookback_days} days",
                    lookback_days=safety_lookback_days,
                    severity="moderate",
                    suggested_follow_up="Review monitoring protocol; consider Potassium lab if clinically appropriate.",
                )
            )
            break

    result = {
        "patient_id": patient_id,
        "anchors": [asdict(a) for a in anchors],
        "trends": trends,
        "safety_gaps": [asdict(g) for g in safety_gaps],
        "data_quality": {"insufficient_data_flags": insufficient_data_flags},
    }
    return _to_iso(result)


async def run_patient(patient_id: str, base_dir: Path) -> dict[str, Any]:
    python_bin = str(base_dir / ".venv" / "bin" / "python3")
    mcp_script = str(base_dir / "fhir-mcp" / "fhir_mcp_server.py")
    synthea_dir = str(base_dir / "synthea-data")
    async with MCPRetrievalAdapter(python_bin=python_bin, mcp_script=mcp_script, synthea_dir=synthea_dir) as adapter:
        meds = await adapter.get_medication_events(patient_id)
        labs = await adapter.get_labs(patient_id)
        return analyze_clinical_trends(patient_id=patient_id, meds=meds, labs=labs)


def main():
    parser = argparse.ArgumentParser(description="Run clinical trend analysis for a patient.")
    parser.add_argument("--patient-id", required=True, help="FHIR patient id")
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[2]), help="patientQA_demo root")
    args = parser.parse_args()
    result = asyncio.run(run_patient(args.patient_id, Path(args.project_root)))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
