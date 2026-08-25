from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import hashlib
import json
import os

import requests

app = FastAPI(title="Sovereign Personal Data Store (PDS)")

DATA_DIR = os.getenv("STORAGE_PATH", "/data/store")
LEDGER_URL = os.getenv("LEDGER_URL", "http://ledger-node:8545")
MODERATION_URL = os.getenv("MODERATION_URL", "http://moderation-node:8004")
os.makedirs(DATA_DIR, exist_ok=True)


class StoreRequest(BaseModel):
    did: str
    data: str


def _scan_content(content: str, subject_did: str) -> None:
    response = requests.post(
        f"{MODERATION_URL}/scan/content",
        json={
            "content": content,
            "subject_did": subject_did,
            "source_service": "pds-node",
        },
        timeout=10,
    )
    response.raise_for_status()
    body = response.json()
    if not body.get("allowed", False):
        detail = {
            "error": "content_blocked",
            "message": "Upload rejected by trust & safety policy.",
            "incident_id": body.get("incident_id"),
            "user_notice": body.get("user_notice"),
            "findings": body.get("findings", []),
        }
        raise HTTPException(status_code=403, detail=detail)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/store")
def store_data(record: StoreRequest):
    _scan_content(record.data, record.did)

    did_hash = hashlib.sha256(record.did.encode()).hexdigest()
    filepath = os.path.join(DATA_DIR, f"{did_hash}.json")

    payload = {"did": record.did, "data": record.data}
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f)

    return {"status": "success", "did": record.did, "did_hash": did_hash}


@app.get("/store/{did}")
def retrieve_data(did: str):
    did_hash = hashlib.sha256(did.encode()).hexdigest()
    filepath = os.path.join(DATA_DIR, f"{did_hash}.json")

    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="DID not found in sovereign PDS")

    with open(filepath, "r", encoding="utf-8") as f:
        payload = json.load(f)

    return payload


@app.get("/verify/{tx_hash}")
def verify_ledger_state(tx_hash: str):
    response = requests.post(
        LEDGER_URL,
        json={
            "jsonrpc": "2.0",
            "method": "deai_verifyState",
            "params": {"tx_hash": tx_hash},
            "id": 1,
        },
        timeout=10,
    )
    response.raise_for_status()
    body = response.json()
    if "error" in body:
        raise HTTPException(status_code=404, detail=body["error"]["message"])
    return body["result"]
