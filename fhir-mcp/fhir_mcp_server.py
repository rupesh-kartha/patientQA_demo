#!/usr/bin/env python3
"""
FHIR MCP Server – supports remote FHIR endpoints *and* local Synthea JSON bundles.
Set SYNTHEA_JSON_DIR to a directory of Synthea FHIR R4 bundle JSON files to use
the local in-memory store instead of an HTTP FHIR server.
"""

import asyncio
import glob as globmod
import json
import logging
import os
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence
from urllib.parse import urljoin, urlparse

print("Working FHIR MCP Server starting...", file=sys.stderr)

try:
    import httpx
    print("httpx imported successfully", file=sys.stderr)
except ImportError as e:
    print(f"Failed to import httpx: {e}", file=sys.stderr)
    sys.exit(1)

try:
    from mcp.server.models import InitializationOptions
    from mcp.server.stdio import stdio_server
    from mcp.types import (
        CallToolRequest,
        CallToolResult,
        ListToolsRequest,
        ListToolsResult,
        TextContent,
        Tool,
    )
    from mcp.server import NotificationOptions, Server
    print("MCP imports successful", file=sys.stderr)
except ImportError as e:
    print(f"Failed to import MCP: {e}", file=sys.stderr)
    sys.exit(1)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FHIRClient:
    """Client for interacting with FHIR endpoints"""
    
    def __init__(self, base_url: str, auth_token: Optional[str] = None):
        self.base_url = base_url.rstrip('/')
        self.auth_token = auth_token
        self.client = httpx.AsyncClient(timeout=30.0)
        print(f"FHIR Client initialized with base_url: {self.base_url}", file=sys.stderr)
        
    async def __aenter__(self):
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.client.aclose()
        
    def _get_headers(self) -> Dict[str, str]:
        """Get headers for FHIR requests"""
        headers = {
            'Accept': 'application/fhir+json',
            'Content-Type': 'application/fhir+json'
        }
        if self.auth_token:
            headers['Authorization'] = f'Bearer {self.auth_token}'
        return headers
        
    async def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Make HTTP request to FHIR endpoint with enhanced error handling"""
        url = urljoin(self.base_url + '/', endpoint)
        headers = self._get_headers()
        
        try:
            print(f"Making FHIR request: {method} {url}", file=sys.stderr)
            response = await self.client.request(
                method=method,
                url=url,
                headers=headers,
                **kwargs
            )
            
            # Enhanced status code handling
            if response.status_code == 404:
                return {"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "not-found", "details": {"text": f"Resource not found: {endpoint}"}}]}
            elif response.status_code == 401:
                return {"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "security", "details": {"text": "Authentication required"}}]}
            elif response.status_code == 403:
                return {"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "forbidden", "details": {"text": "Access forbidden"}}]}
            
            response.raise_for_status()
            
            # Validate response is JSON
            try:
                result = response.json()
                print(f"FHIR response received: {result.get('resourceType', 'Unknown')} with {len(str(result))} chars", file=sys.stderr)
                return result
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON response: {e}")
                return {"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "invalid", "details": {"text": f"Invalid JSON response: {str(e)}"}}]}
                
        except httpx.TimeoutException:
            logger.error(f"FHIR request timeout for {url}")
            return {"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "timeout", "details": {"text": "Request timed out"}}]}
        except httpx.HTTPError as e:
            logger.error(f"FHIR request failed: {e}")
            return {"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "exception", "details": {"text": f"HTTP error: {str(e)}"}}]}
        except Exception as e:
            logger.error(f"Request processing failed: {e}")
            return {"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "exception", "details": {"text": f"Unexpected error: {str(e)}"}}]}
            
    async def get_patient(self, patient_id: str) -> Dict[str, Any]:
        """Get a specific patient by ID"""
        return await self._make_request('GET', f'Patient/{patient_id}')
        
    async def search_patients(self, **params) -> Dict[str, Any]:
        """Search for patients with given parameters"""
        return await self._make_request('GET', 'Patient', params=params)
        
    async def search_observations(self, **params) -> Dict[str, Any]:
        """Search for observations with given parameters"""
        return await self._make_request('GET', 'Observation', params=params)
        
    async def get_capability_statement(self) -> Dict[str, Any]:
        """Get FHIR server capability statement"""
        return await self._make_request('GET', 'metadata')
    
    async def search_conditions(self, **params) -> Dict[str, Any]:
        """Search for conditions (diagnoses) with given parameters"""
        return await self._make_request('GET', 'Condition', params=params)
    
    async def search_medication_requests(self, **params) -> Dict[str, Any]:
        """Search for medication requests with given parameters"""
        return await self._make_request('GET', 'MedicationRequest', params=params)
    
    async def search_diagnostic_reports(self, **params) -> Dict[str, Any]:
        """Search for diagnostic reports with given parameters"""
        return await self._make_request('GET', 'DiagnosticReport', params=params)
    
    async def search_care_plans(self, **params) -> Dict[str, Any]:
        """Search for care plans with given parameters"""
        return await self._make_request('GET', 'CarePlan', params=params)
    
    def _validate_fhir_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and analyze FHIR response quality"""
        validation_result = {
            "is_valid": True,
            "issues": [],
            "data_quality": {},
            "resource_type": response.get('resourceType', 'Unknown')
        }
        
        # Check if it's an OperationOutcome (error response)
        if response.get('resourceType') == 'OperationOutcome':
            validation_result["is_valid"] = False
            issues = response.get('issue', [])
            for issue in issues:
                validation_result["issues"].append({
                    "severity": issue.get('severity', 'unknown'),
                    "code": issue.get('code', 'unknown'),
                    "details": issue.get('details', {}).get('text', 'No details')
                })
            return validation_result
        
        # Check for Bundle (search results)
        if response.get('resourceType') == 'Bundle':
            entries = response.get('entry', [])
            total = response.get('total', 0)
            
            validation_result["data_quality"] = {
                "total_resources": total,
                "returned_resources": len(entries),
                "has_next_page": any(link.get('relation') == 'next' for link in response.get('link', [])),
                "resource_types": list(set(entry.get('resource', {}).get('resourceType') for entry in entries if 'resource' in entry))
            }
            
            # Check for orphaned references
            patient_refs = set()
            actual_patients = set()
            
            for entry in entries:
                resource = entry.get('resource', {})
                resource_type = resource.get('resourceType')
                
                if resource_type == 'Patient':
                    actual_patients.add(resource.get('id'))
                elif 'subject' in resource and 'reference' in resource['subject']:
                    ref = resource['subject']['reference']
                    if '/' in ref:
                        patient_refs.add(ref.split('/')[-1])
            
            if patient_refs and actual_patients:
                orphaned = patient_refs - actual_patients
                if orphaned:
                    validation_result["issues"].append({
                        "severity": "warning",
                        "code": "orphaned-references",
                        "details": f"Found {len(orphaned)} orphaned patient references"
                    })
                    validation_result["data_quality"]["orphaned_patient_refs"] = len(orphaned)
        
        return validation_result
    
    async def assess_data_quality(self, resource_type: str = None) -> Dict[str, Any]:
        """Assess overall data quality of the FHIR server"""
        assessment = {
            "server_url": self.base_url,
            "timestamp": datetime.now().isoformat(),
            "resource_assessments": {}
        }
        
        # Test basic resources
        test_resources = ['Patient', 'Observation', 'Condition', 'MedicationRequest'] if not resource_type else [resource_type]
        
        for resource in test_resources:
            try:
                # Small sample search
                result = await self._make_request('GET', resource, params={'_count': 10})
                validation = self._validate_fhir_response(result)
                
                assessment["resource_assessments"][resource] = {
                    "accessible": validation["is_valid"],
                    "total_available": validation.get("data_quality", {}).get("total_resources", 0),
                    "issues": validation["issues"],
                    "data_quality_score": self._calculate_quality_score(validation)
                }
            except Exception as e:
                assessment["resource_assessments"][resource] = {
                    "accessible": False,
                    "error": str(e),
                    "data_quality_score": 0
                }
        
        return assessment
    
    def _calculate_quality_score(self, validation: Dict[str, Any]) -> float:
        """Calculate a data quality score from 0-100"""
        if not validation["is_valid"]:
            return 0.0
        
        score = 100.0
        
        # Deduct points for issues
        for issue in validation["issues"]:
            if issue["severity"] == "error":
                score -= 30
            elif issue["severity"] == "warning":
                score -= 10
        
        # Check data completeness
        quality = validation.get("data_quality", {})
        if quality.get("orphaned_patient_refs", 0) > 0:
            score -= 20
        
        if quality.get("total_resources", 0) == 0:
            score -= 50
        
        return max(0.0, score)

class LocalFHIRStore:
    """In-memory store for Synthea FHIR R4 bundle JSON files."""

    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        self.patients: Dict[str, Dict] = {}
        self.resources: Dict[str, Dict[str, List[Dict]]] = {}
        self._loaded = False

    def load(self):
        if self._loaded:
            return
        files = globmod.glob(os.path.join(self.data_dir, "*.json"))
        print(f"LocalFHIRStore: loading {len(files)} bundle files from {self.data_dir}", file=sys.stderr)
        for fpath in files:
            try:
                with open(fpath) as fh:
                    bundle = json.load(fh)
                if bundle.get("resourceType") != "Bundle":
                    continue
                entries = bundle.get("entry", [])
                patient_id = None
                for entry in entries:
                    resource = entry.get("resource", {})
                    rtype = resource.get("resourceType")
                    if rtype == "Patient":
                        patient_id = resource.get("id")
                        self.patients[patient_id] = resource
                if patient_id is None:
                    continue
                if patient_id not in self.resources:
                    self.resources[patient_id] = {}
                for entry in entries:
                    resource = entry.get("resource", {})
                    rtype = resource.get("resourceType")
                    if rtype == "Patient":
                        continue
                    self.resources[patient_id].setdefault(rtype, []).append(resource)
            except Exception as e:
                print(f"LocalFHIRStore: error loading {fpath}: {e}", file=sys.stderr)
        self._loaded = True
        print(f"LocalFHIRStore: loaded {len(self.patients)} patients", file=sys.stderr)

    def _patient_id_from_ref(self, resource: Dict) -> Optional[str]:
        ref = resource.get("subject", resource.get("patient", {}))
        if isinstance(ref, dict):
            ref = ref.get("reference", "")
        if isinstance(ref, str) and "/" in ref:
            return ref.split("/")[-1]
        return None

    def get_patient(self, patient_id: str) -> Dict:
        self.load()
        p = self.patients.get(patient_id)
        if p:
            return p
        return {"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "not-found", "details": {"text": f"Patient {patient_id} not found"}}]}

    def search_patients(self, name: str = None, family: str = None, _count: int = 10) -> Dict:
        self.load()
        results = list(self.patients.values())
        if name:
            nl = name.lower()
            results = [p for p in results if any(nl in g.lower() for n in p.get("name", []) for g in n.get("given", []))]
        if family:
            fl = family.lower()
            results = [p for p in results if any(fl in n.get("family", "").lower() for n in p.get("name", []))]
        return self._bundle(results[:_count], len(results))

    def search_observations(self, patient: str = None, _count: int = 10) -> Dict:
        self.load()
        items = self._get_resources("Observation", patient)
        total = len(items)

        def _obs_sort_key(r: Dict) -> tuple:
            d = r.get("effectiveDateTime") or r.get("issued") or ""
            return (d, r.get("id", ""))

        sorted_items = sorted(items, key=_obs_sort_key)
        # LLM tool calls often pass a modest _count (e.g. 100). New labs appended at the
        # end of Synthea bundles would then be silently dropped. For local demo data,
        # return the full observation set when it is reasonably small; otherwise keep the
        # most recent _count observations in chronological order.
        cap = max(_count, 500)
        if total <= cap:
            chosen = sorted_items
        else:
            chosen = sorted_items[-_count:]
        return self._bundle(chosen, total)

    def search_conditions(self, patient: str = None, code: str = None, clinical_status: str = None, _count: int = 10) -> Dict:
        self.load()
        items = self._get_resources("Condition", patient)
        if code:
            cl = code.lower()
            items = [r for r in items if self._code_matches(r, cl)]
        if clinical_status:
            items = [r for r in items if self._clinical_status_matches(r, clinical_status)]
        return self._bundle(items[:_count], len(items))

    def search_medication_requests(self, patient: str = None, status: str = None, _count: int = 10) -> Dict:
        self.load()
        items = self._get_resources("MedicationRequest", patient)
        if status:
            items = [r for r in items if r.get("status", "").lower() == status.lower()]
        return self._bundle(items[:_count], len(items))

    def search_diagnostic_reports(self, patient: str = None, _count: int = 10) -> Dict:
        return self._search_resource("DiagnosticReport", patient, _count)

    def search_care_plans(self, patient: str = None, status: str = None, _count: int = 10) -> Dict:
        self.load()
        items = self._get_resources("CarePlan", patient)
        if status:
            items = [r for r in items if r.get("status", "").lower() == status.lower()]
        return self._bundle(items[:_count], len(items))

    def search_procedures(self, patient: str = None, code: str = None, _count: int = 10) -> Dict:
        self.load()
        items = self._get_resources("Procedure", patient)
        if code:
            cl = code.lower()
            items = [r for r in items if self._code_matches(r, cl)]
        return self._bundle(items[:_count], len(items))

    def find_patients_with_conditions(self, code: str = None, _count: int = 100) -> Dict:
        self.load()
        patient_ids = set()
        for pid, res_map in self.resources.items():
            for cond in res_map.get("Condition", []):
                if code and not self._code_matches(cond, code.lower()):
                    continue
                patient_ids.add(pid)
        return {"patient_ids": sorted(patient_ids)[:_count], "total": len(patient_ids)}

    def _get_resources(self, rtype: str, patient: str = None) -> List[Dict]:
        self.load()
        if patient:
            return list(self.resources.get(patient, {}).get(rtype, []))
        all_items = []
        for pid in self.patients:
            all_items.extend(self.resources.get(pid, {}).get(rtype, []))
        return all_items

    def _search_resource(self, rtype: str, patient: str = None, _count: int = 10) -> Dict:
        items = self._get_resources(rtype, patient)
        return self._bundle(items[:_count], len(items))

    @staticmethod
    def _code_matches(resource: Dict, term: str) -> bool:
        code_obj = resource.get("code", {})
        if term in code_obj.get("text", "").lower():
            return True
        for coding in code_obj.get("coding", []):
            if term in coding.get("display", "").lower() or term in coding.get("code", "").lower():
                return True
        return False

    @staticmethod
    def _clinical_status_matches(resource: Dict, status: str) -> bool:
        cs = resource.get("clinicalStatus", {})
        for coding in cs.get("coding", []):
            if coding.get("code", "").lower() == status.lower():
                return True
        return False

    @staticmethod
    def _bundle(entries: List[Dict], total: int) -> Dict:
        return {
            "resourceType": "Bundle",
            "type": "searchset",
            "total": total,
            "entry": [{"resource": r} for r in entries]
        }


# Initialize MCP server
server = Server("fhir-mcp-server")
fhir_client: Optional[FHIRClient] = None
local_store: Optional[LocalFHIRStore] = None

@server.list_tools()
async def handle_list_tools() -> List[Tool]:
    """List available FHIR tools"""
    print("list_tools handler called", file=sys.stderr)
    
    tools = [
        Tool(
            name="get_patient",
            description="Get a specific patient by their ID",
            inputSchema={
                "type": "object",
                "required": ["patient_id"],
                "properties": {
                    "patient_id": {"type": "string", "description": "The patient ID to retrieve"}
                }
            }
        ),
        Tool(
            name="search_patients",
            description="Search for patients in the FHIR server",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Patient name"},
                    "family": {"type": "string", "description": "Patient family name"},
                    "_count": {"type": "integer", "description": "Number of results", "default": 10}
                }
            }
        ),
        Tool(
            name="search_all_patients",
            description="Get all patients (no filters)",
            inputSchema={
                "type": "object",
                "properties": {
                    "_count": {"type": "integer", "description": "Number of results", "default": 10}
                }
            }
        ),
        Tool(
            name="search_observations",
            description="Search for observations",
            inputSchema={
                "type": "object",
                "properties": {
                    "patient": {"type": "string", "description": "Patient ID"},
                    "_count": {"type": "integer", "description": "Number of results", "default": 10}
                }
            }
        ),
        Tool(
            name="get_capability_statement",
            description="Get FHIR server capabilities",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        ),
        Tool(
            name="search_conditions",
            description="Search for conditions/diagnoses (e.g., diabetes)",
            inputSchema={
                "type": "object",
                "properties": {
                    "patient": {"type": "string", "description": "Patient ID"},
                    "code": {"type": "string", "description": "Condition code (e.g., SNOMED code)"},
                    "clinical-status": {"type": "string", "description": "Clinical status (active, resolved, etc.)"},
                    "_count": {"type": "integer", "description": "Number of results", "default": 10}
                }
            }
        ),
        Tool(
            name="search_medication_requests",
            description="Search for medication requests/prescriptions (e.g., diabetes medications)",
            inputSchema={
                "type": "object",
                "properties": {
                    "patient": {"type": "string", "description": "Patient ID"},
                    "status": {"type": "string", "description": "Status (active, completed, etc.)"},
                    "intent": {"type": "string", "description": "Intent (order, plan, etc.)"},
                    "_count": {"type": "integer", "description": "Number of results", "default": 10}
                }
            }
        ),
        Tool(
            name="search_diagnostic_reports",
            description="Search for diagnostic reports (e.g., lab results, HbA1c tests)",
            inputSchema={
                "type": "object",
                "properties": {
                    "patient": {"type": "string", "description": "Patient ID"},
                    "status": {"type": "string", "description": "Report status"},
                    "category": {"type": "string", "description": "Category of report"},
                    "_count": {"type": "integer", "description": "Number of results", "default": 10}
                }
            }
        ),
        Tool(
            name="search_care_plans",
            description="Search for care plans (e.g., diabetes management plans)",
            inputSchema={
                "type": "object",
                "properties": {
                    "patient": {"type": "string", "description": "Patient ID"},
                    "status": {"type": "string", "description": "Plan status (active, completed, etc.)"},
                    "category": {"type": "string", "description": "Category of care plan"},
                    "_count": {"type": "integer", "description": "Number of results", "default": 10}
                }
            }
        ),
        Tool(
            name="find_patients_with_conditions",
            description="Find unique patient IDs from condition records (useful when patient records are missing)",
            inputSchema={
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Condition code to filter by (optional)"},
                    "_count": {"type": "integer", "description": "Number of results", "default": 100}
                }
            }
        ),
        Tool(
            name="search_procedures",
            description="Search for procedures (e.g., colonoscopy, surgery)",
            inputSchema={
                "type": "object",
                "properties": {
                    "patient": {"type": "string", "description": "Patient ID"},
                    "code": {"type": "string", "description": "Procedure code or keyword (e.g., colonoscopy)"},
                    "_count": {"type": "integer", "description": "Number of results", "default": 10}
                }
            }
        ),
        Tool(
            name="assess_data_quality",
            description="Assess the data quality and integrity of the FHIR server",
            inputSchema={
                "type": "object",
                "properties": {
                    "resource_type": {"type": "string", "description": "Specific resource type to assess (optional, defaults to all basic types)"}
                }
            }
        )
    ]
    
    print(f"Returning {len(tools)} tools", file=sys.stderr)
    return tools

def _format_patient(result: Dict) -> str:
    pid = result.get('id', 'Unknown')
    pname = "Unknown Name"
    if 'name' in result and result['name']:
        name_obj = result['name'][0]
        family = name_obj.get('family', '')
        given = ' '.join(name_obj.get('given', []))
        pname = f"{given} {family}".strip()
    birth_date = result.get('birthDate', 'Unknown')
    gender = result.get('gender', 'Unknown')
    lines = [f"Patient found:", f"ID: {pid}", f"Name: {pname}", f"Date of Birth: {birth_date}", f"Gender: {gender}"]
    if 'address' in result and result['address']:
        a = result['address'][0]
        lines.append(f"Location: {a.get('city','')}, {a.get('state','')} {a.get('country','')}".strip())
    if 'telecom' in result:
        for c in result['telecom']:
            if c.get('system') == 'phone':
                lines.append(f"Phone: {c.get('value','Unknown')}")
            elif c.get('system') == 'email':
                lines.append(f"Email: {c.get('value','Unknown')}")
    return "\n".join(lines)

def _format_bundle_patients(result: Dict) -> str:
    total = result.get('total', 0)
    entries = result.get('entry', [])
    lines = [f"Found {total} patients total.", f"Returned {len(entries)} entries."]
    if entries:
        lines.append("\nPatients found:")
        for entry in entries:
            r = entry.get('resource', {})
            pid = r.get('id', 'Unknown')
            pname = "Unknown Name"
            if 'name' in r and r['name']:
                no = r['name'][0]
                pname = f"{' '.join(no.get('given',[]))} {no.get('family','')}".strip()
            lines.append(f"- ID: {pid} | Name: {pname} | DOB: {r.get('birthDate','?')} | Gender: {r.get('gender','?')}")
    return "\n".join(lines)

def _format_observations(result: Dict) -> str:
    total = result.get('total', 0)
    entries = result.get('entry', [])
    lines = [f"Found {total} observations total", f"Returned {len(entries)} entries"]
    if entries:
        lines.append("\nObservations:")
        for entry in entries:
            r = entry.get('resource', {})
            code = r.get('code', {}).get('text', '')
            if not code:
                codings = r.get('code', {}).get('coding', [])
                code = codings[0].get('display', 'Unknown') if codings else 'Unknown'
            vq = r.get('valueQuantity', {})
            value = vq.get('value', r.get('valueString', 'N/A'))
            unit = vq.get('unit', '')
            date = r.get('effectiveDateTime', r.get('issued', ''))
            lines.append(f"- {code}: {value} {unit} (date: {date})")
    return "\n".join(lines)

def _format_conditions(result: Dict) -> str:
    total = result.get('total', 0)
    entries = result.get('entry', [])
    lines = [f"Found {total} conditions total", f"Returned {len(entries)} entries"]
    if entries:
        lines.append("\nConditions:")
        for entry in entries:
            r = entry.get('resource', {})
            code_text = r.get('code', {}).get('text', '')
            if not code_text:
                codings = r.get('code', {}).get('coding', [])
                code_text = codings[0].get('display', 'Unknown') if codings else 'Unknown'
            cs = 'Unknown'
            cs_codings = r.get('clinicalStatus', {}).get('coding', [])
            if cs_codings:
                cs = cs_codings[0].get('code', 'Unknown')
            onset = r.get('onsetDateTime', '?')
            lines.append(f"- {code_text} | Status: {cs} | Onset: {onset}")
    return "\n".join(lines)

def _format_medication_requests(result: Dict) -> str:
    total = result.get('total', 0)
    entries = result.get('entry', [])
    lines = [f"Found {total} medication requests total", f"Returned {len(entries)} entries"]
    if entries:
        lines.append("\nMedication Requests:")
        for entry in entries:
            r = entry.get('resource', {})
            med = 'Unknown medication'
            mcc = r.get('medicationCodeableConcept', {})
            if 'text' in mcc:
                med = mcc['text']
            elif mcc.get('coding'):
                med = mcc['coding'][0].get('display', 'Unknown')
            status = r.get('status', '?')
            date = r.get('authoredOn', '?')
            lines.append(f"- {med} | Status: {status} | Date: {date}")
    return "\n".join(lines)

def _format_procedures(result: Dict) -> str:
    total = result.get('total', 0)
    entries = result.get('entry', [])
    lines = [f"Found {total} procedures total", f"Returned {len(entries)} entries"]
    if entries:
        lines.append("\nProcedures:")
        for entry in entries:
            r = entry.get('resource', {})
            code_text = r.get('code', {}).get('text', '')
            if not code_text:
                codings = r.get('code', {}).get('coding', [])
                code_text = codings[0].get('display', 'Unknown') if codings else 'Unknown'
            date = r.get('performedDateTime', r.get('performedPeriod', {}).get('start', '?'))
            status = r.get('status', '?')
            lines.append(f"- {code_text} | Date: {date} | Status: {status}")
    return "\n".join(lines)

def _format_diagnostic_reports(result: Dict) -> str:
    total = result.get('total', 0)
    entries = result.get('entry', [])
    lines = [f"Found {total} diagnostic reports total", f"Returned {len(entries)} entries"]
    if entries:
        lines.append("\nDiagnostic Reports:")
        for entry in entries[:20]:
            r = entry.get('resource', {})
            code_text = r.get('code', {}).get('text', '')
            if not code_text:
                codings = r.get('code', {}).get('coding', [])
                code_text = codings[0].get('display', 'Unknown') if codings else 'Unknown'
            status = r.get('status', '?')
            date = r.get('effectiveDateTime', '?')
            lines.append(f"- {code_text} | Status: {status} | Date: {date}")
    return "\n".join(lines)

def _format_care_plans(result: Dict) -> str:
    total = result.get('total', 0)
    entries = result.get('entry', [])
    lines = [f"Found {total} care plans total", f"Returned {len(entries)} entries"]
    if entries:
        lines.append("\nCare Plans:")
        for entry in entries[:20]:
            r = entry.get('resource', {})
            title = r.get('title', 'Untitled')
            status = r.get('status', '?')
            cat = '?'
            cats = r.get('category', [])
            if cats:
                cat = cats[0].get('text', '')
                if not cat and cats[0].get('coding'):
                    cat = cats[0]['coding'][0].get('display', '?')
            lines.append(f"- {title} | Status: {status} | Category: {cat}")
    return "\n".join(lines)


@server.call_tool()
async def handle_call_tool(name: str, arguments: dict) -> List[TextContent]:
    """Handle tool calls – uses local_store when available, otherwise fhir_client."""
    print(f"call_tool handler called with: {name}", file=sys.stderr)
    print(f"Arguments: {arguments}", file=sys.stderr)

    if not fhir_client and not local_store:
        return [TextContent(type="text", text="No FHIR data source configured")]

    try:
        if name == "get_patient":
            patient_id = arguments.get('patient_id')
            if not patient_id:
                return [TextContent(type="text", text="Patient ID is required")]

            if local_store:
                result = local_store.get_patient(patient_id)
            else:
                result = await fhir_client.get_patient(patient_id)
            if result.get("resourceType") == "OperationOutcome":
                return [TextContent(type="text", text=result["issue"][0]["details"]["text"])]
            return [TextContent(type="text", text=_format_patient(result))]

        elif name == "search_patients":
            if local_store:
                result = local_store.search_patients(
                    name=arguments.get("name"), family=arguments.get("family"),
                    _count=arguments.get("_count", 10))
            else:
                result = await fhir_client.search_patients(**arguments)
            return [TextContent(type="text", text=_format_bundle_patients(result))]

        elif name == "search_all_patients":
            if local_store:
                result = local_store.search_patients(_count=arguments.get("_count", 10))
            else:
                result = await fhir_client.search_patients(_count=arguments.get("_count", 10))
            return [TextContent(type="text", text=_format_bundle_patients(result))]

        elif name == "search_observations":
            if local_store:
                result = local_store.search_observations(
                    patient=arguments.get("patient"), _count=arguments.get("_count", 10))
            else:
                result = await fhir_client.search_observations(**arguments)
            return [TextContent(type="text", text=_format_observations(result))]

        elif name == "get_capability_statement":
            if local_store:
                return [TextContent(type="text", text="Local Synthea store active. FHIR R4 bundles loaded in-memory.")]
            result = await fhir_client.get_capability_statement()
            fhir_version = result.get('fhirVersion', 'Unknown')
            publisher = result.get('publisher', 'Unknown')
            lines = [f"FHIR Version: {fhir_version}", f"Publisher: {publisher}"]
            return [TextContent(type="text", text="\n".join(lines))]
            
        elif name == "search_conditions":
            if local_store:
                result = local_store.search_conditions(
                    patient=arguments.get("patient"), code=arguments.get("code"),
                    clinical_status=arguments.get("clinical-status"), _count=arguments.get("_count", 10))
            else:
                result = await fhir_client.search_conditions(**arguments)
            return [TextContent(type="text", text=_format_conditions(result))]

        elif name == "search_medication_requests":
            if local_store:
                result = local_store.search_medication_requests(
                    patient=arguments.get("patient"), status=arguments.get("status"),
                    _count=arguments.get("_count", 10))
            else:
                result = await fhir_client.search_medication_requests(**arguments)
            return [TextContent(type="text", text=_format_medication_requests(result))]

        elif name == "search_diagnostic_reports":
            if local_store:
                result = local_store.search_diagnostic_reports(
                    patient=arguments.get("patient"), _count=arguments.get("_count", 10))
            else:
                result = await fhir_client.search_diagnostic_reports(**arguments)
            return [TextContent(type="text", text=_format_diagnostic_reports(result))]

        elif name == "search_care_plans":
            if local_store:
                result = local_store.search_care_plans(
                    patient=arguments.get("patient"), status=arguments.get("status"),
                    _count=arguments.get("_count", 10))
            else:
                result = await fhir_client.search_care_plans(**arguments)
            return [TextContent(type="text", text=_format_care_plans(result))]

        elif name == "search_procedures":
            if local_store:
                result = local_store.search_procedures(
                    patient=arguments.get("patient"), code=arguments.get("code"),
                    _count=arguments.get("_count", 10))
            else:
                return [TextContent(type="text", text="Procedure search requires local Synthea store (SYNTHEA_JSON_DIR)")]
            return [TextContent(type="text", text=_format_procedures(result))]

        elif name == "find_patients_with_conditions":
            if local_store:
                data = local_store.find_patients_with_conditions(
                    code=arguments.get("code"), _count=arguments.get("_count", 100))
                lines = [f"Found {data['total']} unique patients with conditions"]
                if data["patient_ids"]:
                    lines.append("\nPatient IDs:")
                    for pid in data["patient_ids"][:20]:
                        lines.append(f"- {pid}")
                return [TextContent(type="text", text="\n".join(lines))]
            else:
                result = await fhir_client.search_conditions(**arguments)
                entries = result.get('entry', [])
                pids = set()
                for e in entries:
                    ref = e.get('resource', {}).get('subject', {}).get('reference', '')
                    if '/' in ref:
                        pids.add(ref.split('/')[-1])
                lines = [f"Found {len(pids)} unique patients with conditions"]
                for pid in sorted(pids)[:20]:
                    lines.append(f"- {pid}")
                return [TextContent(type="text", text="\n".join(lines))]

        elif name == "assess_data_quality":
            if local_store:
                local_store.load()
                lines = ["Local Synthea Store Data Quality",
                         f"Patients loaded: {len(local_store.patients)}",
                         f"Resource types per patient: Patient, Observation, Condition, MedicationRequest, Procedure, DiagnosticReport, Encounter, CarePlan"]
                return [TextContent(type="text", text="\n".join(lines))]
            resource_type = arguments.get('resource_type')
            assessment = await fhir_client.assess_data_quality(resource_type)
            lines = [f"Server: {assessment['server_url']}"]
            for res, data in assessment['resource_assessments'].items():
                lines.append(f"{res}: score={data.get('data_quality_score',0):.0f}")
            return [TextContent(type="text", text="\n".join(lines))]

        else:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]

    except Exception as e:
        error_msg = f"Error calling tool {name}: {str(e)}"
        print(error_msg, file=sys.stderr)
        return [TextContent(type="text", text=error_msg)]


async def main():
    """Main server entry point"""
    global fhir_client, local_store

    print("Starting main function", file=sys.stderr)

    synthea_dir = os.environ.get("SYNTHEA_JSON_DIR")
    if synthea_dir:
        abs_dir = os.path.abspath(synthea_dir)
        print(f"SYNTHEA_JSON_DIR set: {abs_dir}", file=sys.stderr)
        local_store = LocalFHIRStore(abs_dir)
        local_store.load()
    else:
        fhir_base_url = os.environ.get("FHIR_BASE_URL", "https://hapi.fhir.org/baseR4")
        fhir_auth_token = os.environ.get("FHIR_AUTH_TOKEN")
        print(f"FHIR Base URL: {fhir_base_url}", file=sys.stderr)
        try:
            fhir_client = FHIRClient(fhir_base_url, fhir_auth_token)
            print("FHIR client initialized successfully", file=sys.stderr)
        except Exception as e:
            print(f"Failed to initialize FHIR client: {e}", file=sys.stderr)
            return

    try:
        async with stdio_server() as (read_stream, write_stream):
            await server.run(
                read_stream,
                write_stream,
                InitializationOptions(
                    server_name="fhir-mcp-server",
                    server_version="1.0.0",
                    capabilities={}
                )
            )
    except Exception as e:
        print(f"Error running server: {e}", file=sys.stderr)
        raise


if __name__ == "__main__":
    print("Script starting", file=sys.stderr)
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"Fatal error: {e}", file=sys.stderr)
        sys.exit(1)