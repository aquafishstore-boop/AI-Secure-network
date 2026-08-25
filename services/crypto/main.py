"""Simulated DEAI token economy for inference work rewards."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import hashlib
import json
import os
import uuid
from datetime import datetime, timezone

import requests

app = FastAPI(title="DEAI Crypto Node")

LEDGER_URL = os.getenv("LEDGER_URL", "http://ledger-node:8545")
TOKEN_SYMBOL = os.getenv("TOKEN_SYMBOL", "DEAI")
REWARD_PER_INFERENCE = float(os.getenv("REWARD_PER_INFERENCE", "0.25"))
STAKE_BONUS_RATE = float(os.getenv("STAKE_BONUS_RATE", "0.05"))

wallets: dict[str, dict] = {}
rewards: dict[str, dict] = {}
stakes: dict[str, float] = {}


class WalletCreate(BaseModel):
    owner_id: str
    label: str = "worker-wallet"


class RewardClaim(BaseModel):
    worker_id: str
    wallet_id: str
    job_id: str
    execution_id: str
    result_hash: str
    attestation: str
    model_id: str = "deep-reasoner-v1"


class StakeRequest(BaseModel):
    wallet_id: str
    amount: float = Field(gt=0)


@app.get("/health")
def health():
    total_supply = sum(w["balance"] for w in wallets.values())
    return {
        "status": "ok",
        "service": "crypto-node",
        "token": TOKEN_SYMBOL,
        "wallets": len(wallets),
        "total_supply": round(total_supply, 4),
        "reward_per_inference": REWARD_PER_INFERENCE,
    }


@app.get("/economy/rates")
def get_rates():
    return {
        "token": TOKEN_SYMBOL,
        "reward_per_inference": REWARD_PER_INFERENCE,
        "stake_bonus_rate": STAKE_BONUS_RATE,
        "unit": f"{TOKEN_SYMBOL} tokens per verified inference",
    }


@app.post("/wallets")
def create_wallet(req: WalletCreate):
    wallet_id = str(uuid.uuid4())
    wallets[wallet_id] = {
        "wallet_id": wallet_id,
        "owner_id": req.owner_id,
        "label": req.label,
        "balance": 0.0,
        "earned_total": 0.0,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    stakes[wallet_id] = 0.0
    return {"status": "created", **wallets[wallet_id]}


@app.get("/wallets/{wallet_id}")
def get_wallet(wallet_id: str):
    if wallet_id not in wallets:
        raise HTTPException(status_code=404, detail="Wallet not found")
    wallet = wallets[wallet_id].copy()
    wallet["staked"] = stakes.get(wallet_id, 0.0)
    return wallet


@app.post("/wallets/{wallet_id}/stake")
def stake_tokens(wallet_id: str, req: StakeRequest):
    if wallet_id not in wallets:
        raise HTTPException(status_code=404, detail="Wallet not found")
    wallet = wallets[wallet_id]
    if wallet["balance"] < req.amount:
        raise HTTPException(status_code=400, detail="Insufficient balance to stake")
    wallet["balance"] -= req.amount
    stakes[wallet_id] = stakes.get(wallet_id, 0.0) + req.amount
    return {"status": "staked", "wallet_id": wallet_id, "staked": stakes[wallet_id], "balance": wallet["balance"]}


@app.post("/rewards/claim")
def claim_reward(claim: RewardClaim):
    if claim.wallet_id not in wallets:
        raise HTTPException(status_code=404, detail="Wallet not found")

    proof_hash = hashlib.sha256(
        f"{claim.job_id}:{claim.execution_id}:{claim.result_hash}:{claim.attestation}".encode()
    ).hexdigest()

    if proof_hash in rewards:
        raise HTTPException(status_code=409, detail="Reward already claimed for this proof")

    base_reward = REWARD_PER_INFERENCE
    stake_bonus = stakes.get(claim.wallet_id, 0.0) * STAKE_BONUS_RATE
    total_reward = round(base_reward + stake_bonus, 6)

    ledger_res = requests.post(
        LEDGER_URL,
        json={
            "jsonrpc": "2.0",
            "method": "deai_commitState",
            "params": {
                "agent_did": f"did:worker:{claim.worker_id}",
                "payload_hash": claim.result_hash,
                "attestation": f"{claim.attestation}|reward:{total_reward}{TOKEN_SYMBOL}",
            },
            "id": 1,
        },
        timeout=10,
    )
    ledger_res.raise_for_status()
    ledger_body = ledger_res.json()
    if "error" in ledger_body:
        raise HTTPException(status_code=502, detail=ledger_body["error"]["message"])
    tx_hash = ledger_body["result"]["tx_hash"]

    wallet = wallets[claim.wallet_id]
    wallet["balance"] += total_reward
    wallet["earned_total"] += total_reward

    reward_id = str(uuid.uuid4())
    record = {
        "reward_id": reward_id,
        "proof_hash": proof_hash,
        "worker_id": claim.worker_id,
        "wallet_id": claim.wallet_id,
        "job_id": claim.job_id,
        "execution_id": claim.execution_id,
        "model_id": claim.model_id,
        "base_reward": base_reward,
        "stake_bonus": stake_bonus,
        "total_reward": total_reward,
        "token": TOKEN_SYMBOL,
        "ledger_tx": tx_hash,
        "claimed_at": datetime.now(timezone.utc).isoformat(),
    }
    rewards[proof_hash] = record

    return {"status": "rewarded", **record}


@app.get("/rewards/worker/{worker_id}")
def worker_earnings(worker_id: str):
    worker_rewards = [r for r in rewards.values() if r["worker_id"] == worker_id]
    total = sum(r["total_reward"] for r in worker_rewards)
    return {
        "worker_id": worker_id,
        "jobs_completed": len(worker_rewards),
        "total_earned": round(total, 6),
        "token": TOKEN_SYMBOL,
        "rewards": worker_rewards,
    }
