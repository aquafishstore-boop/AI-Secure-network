"""Application gateway for submitting and tracking AI inference jobs."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import os
import uuid
from datetime import datetime, timezone

import requests

app = FastAPI(title="DEAI Application Node")

STORAGE_URL = os.getenv("STORAGE_URL", "http://storage-node:8005")
MODERATION_URL = os.getenv("MODERATION_URL", "http://moderation-node:8004")

apps: dict[str, dict] = {}
jobs: dict[str, dict] = {}


class AppRegister(BaseModel):
    name: str
    owner_id: str
    description: str = ""


class JobSubmit(BaseModel):
    app_id: str
    payload: str
    model_id: str = "deep-reasoner-v1"
    subject_did: str = "did:app:user"


class JobComplete(BaseModel):
    status: str = "completed"
    output_blob_id: str | None = None
    worker_id: str | None = None
    execution_id: str | None = None
    result_hash: str | None = None
    reward_tokens: float | None = None


@app.get("/health")
def health():
    pending = sum(1 for j in jobs.values() if j["status"] == "pending")
    return {
        "status": "ok",
        "service": "application-node",
        "apps": len(apps),
        "jobs": len(jobs),
        "pending_jobs": pending,
    }


@app.post("/apps")
def register_app(app_reg: AppRegister):
    app_id = str(uuid.uuid4())
    record = {
        "app_id": app_id,
        "name": app_reg.name,
        "owner_id": app_reg.owner_id,
        "description": app_reg.description,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    apps[app_id] = record
    return {"status": "registered", **record}


@app.get("/apps/{app_id}")
def get_app(app_id: str):
    if app_id not in apps:
        raise HTTPException(status_code=404, detail="Application not found")
    return apps[app_id]


@app.post("/jobs")
def submit_job(job: JobSubmit):
    if job.app_id not in apps:
        raise HTTPException(status_code=404, detail="Application not registered")

    scan = requests.post(
        f"{MODERATION_URL}/scan/content",
        json={
            "content": job.payload,
            "subject_did": job.subject_did,
            "source_service": "application-node",
        },
        timeout=10,
    )
    scan.raise_for_status()
    scan_body = scan.json()
    if not scan_body.get("allowed", False):
        raise HTTPException(
            status_code=403,
            detail={
                "error": "job_blocked",
                "incident_id": scan_body.get("incident_id"),
                "user_notice": scan_body.get("user_notice"),
            },
        )

    storage_res = requests.post(
        f"{STORAGE_URL}/blobs",
        json={
            "content": job.payload,
            "content_type": "inference/input",
            "owner_id": job.subject_did,
            "tags": ["inference-input", job.model_id],
        },
        timeout=10,
    )
    storage_res.raise_for_status()
    input_blob = storage_res.json()

    job_id = str(uuid.uuid4())
    record = {
        "job_id": job_id,
        "app_id": job.app_id,
        "model_id": job.model_id,
        "subject_did": job.subject_did,
        "input_blob_id": input_blob["blob_id"],
        "output_blob_id": None,
        "status": "pending",
        "worker_id": None,
        "execution_id": None,
        "result_hash": None,
        "reward_tokens": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "completed_at": None,
    }
    jobs[job_id] = record
    return {"status": "queued", **record}


@app.get("/jobs/pending")
def list_pending_jobs():
    pending = [j for j in jobs.values() if j["status"] == "pending"]
    return {"pending": pending, "count": len(pending)}


@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    return jobs[job_id]


@app.post("/jobs/{job_id}/claim")
def claim_job(job_id: str, worker_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    job = jobs[job_id]
    if job["status"] != "pending":
        raise HTTPException(status_code=409, detail=f"Job already {job['status']}")

    job["status"] = "processing"
    job["worker_id"] = worker_id
    job["claimed_at"] = datetime.now(timezone.utc).isoformat()
    return {"status": "claimed", **job}


@app.patch("/jobs/{job_id}/complete")
def complete_job(job_id: str, update: JobComplete):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    job = jobs[job_id]
    job["status"] = update.status
    job["output_blob_id"] = update.output_blob_id
    job["execution_id"] = update.execution_id
    job["result_hash"] = update.result_hash
    job["reward_tokens"] = update.reward_tokens
    job["completed_at"] = datetime.now(timezone.utc).isoformat()
    return {"status": "updated", **job}
