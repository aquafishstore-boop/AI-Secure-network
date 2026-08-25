# Agent Execution Specification

This specification outlines the operational logic for the autonomous economic agent, off-chain privacy inference server, and sovereign PDS.

## 1. Sovereign PDS Service (`services/pds/main.py`)

- `POST /store` — store `{did, data}` with SHA-256 DID hashing
- `GET /store/{did}` — retrieve stored data by DID
- `GET /verify/{tx_hash}` — verify ledger state via JSON-RPC proxy
- `GET /health` — readiness probe

## 2. Off-Chain Encrypted Inference Engine (`services/inference/main.py`)

- `POST /compute` — accept `{input_hash, policy}`, simulate TEE execution (~100ms)
- Returns `{result_hash, attestation, execution_id}` with `TEE_HARDWARE_ISOLATED` guarantee
- `GET /health` — readiness probe

## 3. Ledger Node (`services/ledger/main.go`)

Mock Ethereum JSON-RPC on port 8545:

- `eth_chainId` → `0x539` (dev chain 1337)
- `eth_blockNumber` — monotonic block counter
- `deai_commitState` — store agent attestation, returns `tx_hash`
- `deai_verifyState` — lookup committed state by `tx_hash`
- `GET /health` — readiness probe

## 4. Autonomous Microagent (`services/agent/agent.py`)

**Startup:**
1. Register uAgent on configured port/endpoint
2. Seed dummy context data to PDS via `POST /store`

**Loop (every 15s):**
1. Fetch private context from PDS (`GET /store/{did}`)
2. Offload computation to inference node (`POST /compute`)
3. Commit attestation to ledger (`deai_commitState` JSON-RPC)
4. Log transaction hash

## Environment Variables

See `.env.example` for all configurable values.
