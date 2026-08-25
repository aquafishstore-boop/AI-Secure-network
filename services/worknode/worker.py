"""Simulated inference work node — executes jobs and earns DEAI tokens."""

import hashlib
import json
import os
import sys
import time
import uuid

import requests

WORKER_ID = os.getenv("WORKER_ID", f"worker-{uuid.uuid4().hex[:8]}")
APPLICATION_URL = os.getenv("APPLICATION_URL", "http://application-node:8006")
STORAGE_URL = os.getenv("STORAGE_URL", "http://storage-node:8005")
INFERENCE_URL = os.getenv("INFERENCE_URL", "http://inference-node:8002")
CRYPTO_URL = os.getenv("CRYPTO_URL", "http://crypto-node:8007")
POLL_INTERVAL = float(os.getenv("POLL_INTERVAL", "10"))
SEED_DEMO_JOB = os.getenv("SEED_DEMO_JOB", "true").lower() == "true"

wallet_id: str | None = None
demo_app_id: str | None = None


def log(msg: str) -> None:
    print(f"[{WORKER_ID}] {msg}", flush=True)


def ensure_wallet() -> str:
    global wallet_id
    res = requests.post(
        f"{CRYPTO_URL}/wallets",
        json={"owner_id": WORKER_ID, "label": "inference-work-wallet"},
        timeout=10,
    )
    res.raise_for_status()
    wallet_id = res.json()["wallet_id"]
    log(f"Wallet created: {wallet_id}")
    return wallet_id


def seed_demo_app_and_job() -> None:
    global demo_app_id
    app_res = requests.post(
        f"{APPLICATION_URL}/apps",
        json={
            "name": "deai-demo-inference-app",
            "owner_id": WORKER_ID,
            "description": "Demo application for simulated inference earning",
        },
        timeout=10,
    )
    app_res.raise_for_status()
    demo_app_id = app_res.json()["app_id"]
    log(f"Demo app registered: {demo_app_id}")

    job_res = requests.post(
        f"{APPLICATION_URL}/jobs",
        json={
            "app_id": demo_app_id,
            "payload": "Simulated customer prompt: analyze market vector for autonomous trade signal",
            "model_id": "deep-reasoner-v1",
            "subject_did": f"did:worker:{WORKER_ID}",
        },
        timeout=10,
    )
    job_res.raise_for_status()
    log(f"Demo job queued: {job_res.json()['job_id']}")


def process_job(job: dict) -> None:
    job_id = job["job_id"]
    log(f"Claiming job {job_id}")

    claim_res = requests.post(
        f"{APPLICATION_URL}/jobs/{job_id}/claim",
        params={"worker_id": WORKER_ID},
        timeout=10,
    )
    claim_res.raise_for_status()

    blob_res = requests.get(f"{STORAGE_URL}/blobs/{job['input_blob_id']}", timeout=10)
    blob_res.raise_for_status()
    payload = blob_res.json()["content"]
    subject_did = job.get("subject_did", f"did:worker:{WORKER_ID}")

    input_hash = hashlib.sha256(payload.encode()).hexdigest()
    inf_res = requests.post(
        f"{INFERENCE_URL}/compute",
        json={
            "input_hash": input_hash,
            "policy": "default",
            "content": payload,
            "subject_did": subject_did,
        },
        timeout=15,
    )
    inf_res.raise_for_status()
    inference = inf_res.json()
    log(f"Inference complete: {inference['execution_id']}")

    output_content = json.dumps(
        {
            "job_id": job_id,
            "model_id": job["model_id"],
            "result_hash": inference["result_hash"],
            "attestation": inference["attestation"],
            "execution_id": inference["execution_id"],
            "summary": f"Inference output for job {job_id}",
        }
    )
    out_res = requests.post(
        f"{STORAGE_URL}/blobs",
        json={
            "content": output_content,
            "content_type": "inference/output",
            "owner_id": WORKER_ID,
            "tags": ["inference-output", job["model_id"]],
        },
        timeout=10,
    )
    out_res.raise_for_status()
    output_blob_id = out_res.json()["blob_id"]

    reward_res = requests.post(
        f"{CRYPTO_URL}/rewards/claim",
        json={
            "worker_id": WORKER_ID,
            "wallet_id": wallet_id,
            "job_id": job_id,
            "execution_id": inference["execution_id"],
            "result_hash": inference["result_hash"],
            "attestation": inference["attestation"],
            "model_id": job["model_id"],
        },
        timeout=10,
    )
    reward_res.raise_for_status()
    reward = reward_res.json()
    log(f"Earned {reward['total_reward']} {reward['token']} (tx: {reward['ledger_tx']})")

    requests.patch(
        f"{APPLICATION_URL}/jobs/{job_id}/complete",
        json={
            "status": "completed",
            "output_blob_id": output_blob_id,
            "worker_id": WORKER_ID,
            "execution_id": inference["execution_id"],
            "result_hash": inference["result_hash"],
            "reward_tokens": reward["total_reward"],
        },
        timeout=10,
    ).raise_for_status()
    log(f"Job {job_id} completed")


def poll_and_work() -> None:
    pending_res = requests.get(f"{APPLICATION_URL}/jobs/pending", timeout=10)
    pending_res.raise_for_status()
    pending = pending_res.json().get("pending", [])
    for job in pending:
        try:
            process_job(job)
        except requests.RequestException as exc:
            log(f"Job {job.get('job_id')} failed: {exc}")


def wait_for_dependencies() -> None:
    endpoints = [
        ("application", f"{APPLICATION_URL}/health"),
        ("storage", f"{STORAGE_URL}/health"),
        ("inference", f"{INFERENCE_URL}/health"),
        ("crypto", f"{CRYPTO_URL}/health"),
    ]
    for name, url in endpoints:
        for _ in range(30):
            try:
                if requests.get(url, timeout=3).ok:
                    log(f"{name} node ready")
                    break
            except requests.RequestException:
                time.sleep(2)
        else:
            log(f"Dependency {name} not ready")
            sys.exit(1)


def main() -> None:
    log("Starting inference work node")
    wait_for_dependencies()
    ensure_wallet()
    if SEED_DEMO_JOB:
        seed_demo_app_and_job()

    while True:
        poll_and_work()
        if wallet_id:
            bal = requests.get(f"{CRYPTO_URL}/wallets/{wallet_id}", timeout=10).json()
            log(f"Wallet balance: {bal['balance']} DEAI (earned total: {bal['earned_total']})")
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
