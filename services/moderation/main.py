from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from reporter import file_incident_report
from scanners import scan_agent_source, scan_content

app = FastAPI(title="DEAI Trust & Safety Moderation Gate")


class ContentScanRequest(BaseModel):
    content: str
    subject_did: str = "unknown"
    source_service: str = "unknown"


class AgentScanRequest(BaseModel):
    agent_did: str
    agent_name: str
    source_code: str


class ScanResponse(BaseModel):
    allowed: bool
    content_hash: str = ""
    findings: list[dict] = Field(default_factory=list)
    incident_id: str | None = None
    user_notice: str | None = None


@app.get("/health")
def health():
    return {"status": "ok", "service": "moderation-node"}


@app.post("/scan/content", response_model=ScanResponse)
def scan_content_endpoint(req: ContentScanRequest):
    result = scan_content(req.content)

    incident_id = None
    user_notice = None
    if not result.allowed:
        report = file_incident_report(
            subject_did=req.subject_did,
            source_service=req.source_service,
            findings=result.findings,
            content_hash=result.content_hash,
            blocked=True,
        )
        incident_id = report["incident_id"]
        user_notice = report.get("user_notice")

    return ScanResponse(
        allowed=result.allowed,
        content_hash=result.content_hash,
        findings=[
            {
                "category": f.category.value,
                "rule_id": f.rule_id,
                "description": f.description,
                "severity": f.severity,
            }
            for f in result.findings
        ],
        incident_id=incident_id,
        user_notice=user_notice,
    )


@app.post("/scan/agent", response_model=ScanResponse)
def scan_agent_endpoint(req: AgentScanRequest):
    result = scan_agent_source(req.source_code, req.agent_name)

    incident_id = None
    user_notice = None
    if not result.allowed:
        report = file_incident_report(
            subject_did=req.agent_did,
            source_service="agent-registration",
            findings=result.findings,
            content_hash=result.content_hash,
            blocked=True,
        )
        incident_id = report["incident_id"]
        user_notice = report.get("user_notice")

    return ScanResponse(
        allowed=result.allowed,
        content_hash=result.content_hash,
        findings=[
            {
                "category": f.category.value,
                "rule_id": f.rule_id,
                "description": f.description,
                "severity": f.severity,
            }
            for f in result.findings
        ],
        incident_id=incident_id,
        user_notice=user_notice,
    )


@app.get("/reports/{incident_id}")
def get_report(incident_id: str):
    import json
    import os

    path = os.path.join(os.getenv("REPORTS_PATH", "/data/reports"), f"{incident_id}.json")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Incident report not found")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
