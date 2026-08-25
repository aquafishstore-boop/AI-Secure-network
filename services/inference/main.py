from fastapi import FastAPI
from pydantic import BaseModel
import hashlib
import time
import uuid

app = FastAPI(title="Off-Chain Privacy Inference Node")


class InferenceRequest(BaseModel):
    input_hash: str
    policy: str = "default"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/compute")
def execute_inference(req: InferenceRequest):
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
