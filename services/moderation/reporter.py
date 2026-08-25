"""Incident reporting and authority notification pipeline."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any

import requests

from scanners import ScanFinding, ViolationCategory

REPORTS_DIR = os.getenv("REPORTS_PATH", "/data/reports")
LOCAL_POLICE_API_URL = os.getenv("LOCAL_POLICE_API_URL", "")
LOCAL_POLICE_CONTACT = os.getenv("LOCAL_POLICE_CONTACT", "local-police-intake@example.gov")
NCMEC_API_URL = os.getenv("NCMEC_API_URL", "")
JURISDICTION = os.getenv("AUTHORITY_JURISDICTION", "LOCAL")
NOTIFY_USER_ON_REPORT = os.getenv("NOTIFY_USER_ON_REPORT", "true").lower() == "true"


def _ensure_reports_dir() -> None:
    os.makedirs(REPORTS_DIR, exist_ok=True)


def _authorities_for_category(category: ViolationCategory) -> list[dict[str, str]]:
    authorities: list[dict[str, str]] = []

    if category in (ViolationCategory.CSAM, ViolationCategory.ILLEGAL_IMAGERY):
        authorities.append(
            {
                "agency": "NCMEC CyberTipline (US) / National CSA reporting center",
                "contact": NCMEC_API_URL or "https://report.cybertip.org/",
                "method": "api" if NCMEC_API_URL else "manual_portal",
            }
        )

    if category in (
        ViolationCategory.TERRORISM,
        ViolationCategory.ILLEGAL_COMMUNICATIONS,
        ViolationCategory.MALWARE,
        ViolationCategory.SECURITY_RISK,
    ):
        authorities.append(
            {
                "agency": f"Local law enforcement ({JURISDICTION})",
                "contact": LOCAL_POLICE_API_URL or LOCAL_POLICE_CONTACT,
                "method": "api" if LOCAL_POLICE_API_URL else "email_intake",
            }
        )

    return authorities


def _notify_authority(authority: dict[str, str], report: dict[str, Any]) -> dict[str, str]:
    url = authority.get("contact", "")
    if authority.get("method") == "api" and url.startswith("http"):
        try:
            response = requests.post(
                url,
                json={
                    "incident_id": report["incident_id"],
                    "category": report["primary_category"],
                    "severity": report["severity"],
                    "timestamp": report["timestamp"],
                    "subject_did": report.get("subject_did"),
                    "summary": report["summary"],
                },
                timeout=10,
            )
            return {
                "agency": authority["agency"],
                "status": "submitted" if response.ok else "failed",
                "reference": report["incident_id"],
            }
        except requests.RequestException:
            return {"agency": authority["agency"], "status": "failed", "reference": report["incident_id"]}

    return {
        "agency": authority["agency"],
        "status": "queued_for_manual_submission",
        "reference": report["incident_id"],
        "contact": url,
    }


def file_incident_report(
    *,
    subject_did: str,
    source_service: str,
    findings: list[ScanFinding],
    content_hash: str,
    blocked: bool,
) -> dict[str, Any]:
    _ensure_reports_dir()

    incident_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()
    categories = list({f.category.value for f in findings})
    primary = findings[0].category if findings else ViolationCategory.SECURITY_RISK
    severity = "critical" if any(f.severity == "critical" for f in findings) else "high"

    authorities_notified: list[dict[str, str]] = []
    for category in {f.category for f in findings}:
        for authority in _authorities_for_category(category):
            if authority["agency"] not in {a.get("agency") for a in authorities_notified}:
                authorities_notified.append(_notify_authority(authority, {"incident_id": incident_id, "primary_category": primary.value, "severity": severity, "timestamp": timestamp, "subject_did": subject_did, "summary": f"Blocked={blocked}; rules={[f.rule_id for f in findings]}"}))

    report = {
        "incident_id": incident_id,
        "timestamp": timestamp,
        "subject_did": subject_did,
        "source_service": source_service,
        "primary_category": primary.value,
        "categories": categories,
        "severity": severity,
        "content_hash": content_hash,
        "findings": [
            {
                "category": f.category.value,
                "rule_id": f.rule_id,
                "description": f.description,
                "severity": f.severity,
            }
            for f in findings
        ],
        "action_taken": "BLOCKED_AND_REPORTED" if blocked else "FLAGGED",
        "authorities_notified": authorities_notified,
        "user_notice": (
            "This incident has been logged and reported to the appropriate authorities "
            f"for jurisdiction '{JURISDICTION}'. Reference: {incident_id}"
            if NOTIFY_USER_ON_REPORT
            else None
        ),
        "summary": f"Policy violation detected from {source_service}; {len(findings)} finding(s).",
    }

    report_path = os.path.join(REPORTS_DIR, f"{incident_id}.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    return report
