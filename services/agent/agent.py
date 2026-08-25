import hashlib
import os
import sys
from pathlib import Path
from urllib.parse import quote

import requests
from uagents import Agent, Context

AGENT_NAME = os.getenv("AGENT_NAME", "solver_agent_alpha")
PDS_URL = os.getenv("PDS_URL", "http://pds-node:8001")
INFERENCE_URL = os.getenv("INFERENCE_URL", "http://inference-node:8002")
LEDGER_URL = os.getenv("LEDGER_URL", "http://ledger-node:8545")
MODERATION_URL = os.getenv("MODERATION_URL", "http://moderation-node:8004")
AGENT_SEED = os.getenv("AGENT_SEED", "agent_secret_seed_phrase_deai")
PORT = int(os.getenv("PORT", "8003"))
AGENT_ENDPOINT = os.getenv("AGENT_ENDPOINT", f"http://localhost:{PORT}/submit")
AGENT_SOURCE_PATH = os.getenv("AGENT_SOURCE_PATH", str(Path(__file__).resolve()))


def register_agent_with_moderation(agent_did: str) -> None:
    source_code = Path(AGENT_SOURCE_PATH).read_text(encoding="utf-8")
    response = requests.post(
        f"{MODERATION_URL}/scan/agent",
        json={
            "agent_did": agent_did,
            "agent_name": AGENT_NAME,
            "source_code": source_code,
        },
        timeout=15,
    )
    response.raise_for_status()
    body = response.json()
    if not body.get("allowed", False):
        notice = body.get("user_notice") or "Agent rejected by trust & safety policy."
        print(f"AGENT REGISTRATION BLOCKED: {notice}", file=sys.stderr)
        if body.get("incident_id"):
            print(f"Incident reference: {body['incident_id']}", file=sys.stderr)
        sys.exit(1)


agent = Agent(
    name=AGENT_NAME,
    seed=AGENT_SEED,
    port=PORT,
    endpoint=[AGENT_ENDPOINT],
)


def commit_to_ledger(agent_did: str, payload_hash: str, attestation: str) -> str:
    response = requests.post(
        LEDGER_URL,
        json={
            "jsonrpc": "2.0",
            "method": "deai_commitState",
            "params": {
                "agent_did": agent_did,
                "payload_hash": payload_hash,
                "attestation": attestation,
            },
            "id": 1,
        },
        timeout=10,
    )
    response.raise_for_status()
    body = response.json()
    if "error" in body:
        raise RuntimeError(body["error"]["message"])
    return body["result"]["tx_hash"]


@agent.on_event("startup")
async def startup_routine(ctx: Context):
    did = f"did:key:{agent.address}"
    ctx.logger.info(f"Agent {AGENT_NAME} active with address: {agent.address}")

    register_agent_with_moderation(did)
    ctx.logger.info("Agent passed trust & safety registration gate")

    seed_data = "Encrypted prompt context vector payload"
    pds_res = requests.post(
        f"{PDS_URL}/store",
        json={"did": did, "data": seed_data},
        timeout=10,
    )
    pds_res.raise_for_status()
    ctx.logger.info(f"PDS seed status: {pds_res.json()}")


@agent.on_interval(period=15.0)
async def autonomous_execution_loop(ctx: Context):
    ctx.logger.info("Starting autonomous task execution loop...")
    did = f"did:key:{agent.address}"

    pds_val = requests.get(f"{PDS_URL}/store/{quote(did, safe='')}", timeout=10)
    pds_val.raise_for_status()
    context_data = pds_val.json()["data"]
    ctx.logger.info(f"Retrieved context from PDS: {context_data}")

    input_hash = hashlib.sha256(context_data.encode()).hexdigest()
    inf_res = requests.post(
        f"{INFERENCE_URL}/compute",
        json={
            "input_hash": input_hash,
            "policy": "default",
            "content": context_data,
            "subject_did": did,
        },
        timeout=10,
    )
    inf_res.raise_for_status()
    inference = inf_res.json()
    ctx.logger.info(f"Inference completed. Attestation: {inference['attestation']}")

    tx_hash = commit_to_ledger(
        agent_did=did,
        payload_hash=inference["result_hash"],
        attestation=inference["attestation"],
    )
    ctx.logger.info(f"Ledger commit tx: {tx_hash}")

    verify_res = requests.get(f"{PDS_URL}/verify/{quote(tx_hash, safe='')}", timeout=10)
    verify_res.raise_for_status()
    ctx.logger.info(f"Ledger verify via PDS: {verify_res.json()}")


if __name__ == "__main__":
    agent.run()
