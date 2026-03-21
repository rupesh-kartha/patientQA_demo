#!/usr/bin/env python3
"""Scan patients and print stats for gold manifest curation."""
import asyncio
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "clinical-trend-analysis-skill" / "scripts"))

from clinical_trend_analysis import MCPRetrievalAdapter, analyze_clinical_trends


async def main():
    root = PROJECT_ROOT
    py = str(root / ".venv" / "bin" / "python3")
    mcp = str(root / "fhir-mcp" / "fhir_mcp_server.py")
    syn = str(root / "synthea-data")

    trends_total = 0
    with_trends: list[tuple[str, int, list]] = []
    ace_gap: list[str] = []
    no_ace_gap: list[str] = []

    async with MCPRetrievalAdapter(py, mcp, syn) as a:
        ids = await a.list_patient_ids(100)
        for pid in ids:
            meds = await a.get_medication_events(pid)
            labs = await a.get_labs(pid)
            out = analyze_clinical_trends(pid, meds, labs)
            nt = len(out.get("trends", []))
            trends_total += nt
            if nt:
                with_trends.append((pid, nt, out["trends"]))
            gaps = [g["rule_id"] for g in out.get("safety_gaps", [])]
            if "acei_missing_k" in gaps:
                ace_gap.append(pid)
            else:
                no_ace_gap.append(pid)

    report = {
        "patient_count": len(ids),
        "total_trend_rows": trends_total,
        "patients_with_any_trend": len(with_trends),
        "acei_gap_patients": len(ace_gap),
        "no_acei_gap_patients": len(no_ace_gap),
        "sample_trend_patients": [
            {"patient_id": p, "trend_count": n, "first_trend": t[0] if t else None}
            for p, n, t in with_trends[:8]
        ],
        "sample_ace_gap_ids": ace_gap[:8],
        "sample_no_gap_ids": no_ace_gap[:8],
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
