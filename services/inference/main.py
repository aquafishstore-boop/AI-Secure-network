from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import hashlib
import os
import time
import uuid

import requests

app = FastAPI(title="Off-Chain Privacy Inference Node")

MODERATION_URL = os.getenv("MODERATION_URL", "http://moderation-node:8004")


class InferenceRequest(BaseModel):
    input_hash: str
    policy: str = "default"
    content: str | None = None
    subject_did: str = "unknown"


def _scan_inference_content(content: str, subject_did: str) -> None:
    response = requests.post(
        f"{MODERATION_URL}/scan/content",
        json={
            "content": content,
            "subject_did": subject_did,
            "source_service": "inference-node",
        },
        timeout=10,
    )
    response.raise_for_status()
    body = response.json()
    if not body.get("allowed", False):
        raise HTTPException(
            status_code=403,
            detail={
                "error": "inference_blocked",
                "message": "Inference request rejected by trust & safety policy.",
                "incident_id": body.get("incident_id"),
                "user_notice": body.get("user_notice"),
                "findings": body.get("findings", []),
            },
        )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/compute")
def execute_inference(req: InferenceRequest):
    if req.content:
        _scan_inference_content(req.content, req.subject_did)

    execution_start = time.time()
    time.sleep(0.1)

    result_hash = hashlib.sha256(
        f"{req.input_hash}:{req.policy}:{execution_start}".encode()
    ).hexdigest()

    return {
        "result_hash": result_hash,
        "attestation": "TEE_HARDWARE_ISOLATED",
        "execution_id": str(uuid.uuid4()),
    }
