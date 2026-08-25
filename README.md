# AI Secure Network — DEAI Prototype

A local, multi-container prototype of a **decentralized autonomous economic inference (DEAI)** network. It combines sovereign data storage, privacy-preserving compute, autonomous agents, trust & safety moderation, and a tokenized work economy — all runnable with a single Docker Compose command.

> **Status:** Research prototype. Not production-ready. Simulates TEE execution, blockchain settlement, and token rewards for demonstration purposes.

---

## What This Is

This stack models a global AI network where:

- **Users** keep control of their data (Web5 / DID-based PDS)
- **Inference** runs off-chain with privacy attestations
- **Agents** operate autonomously and commit verified results to a ledger
- **Workers** earn **DEAI tokens** for completing inference jobs
- **Moderation** blocks harmful agents and illegal content before it enters the network

Everything runs as isolated Docker microservices on a shared bridge network (`deai-network`).

---

## Architecture

```
                         ┌──────────────────────────────────────┐
                         │           Application Layer           │
                         │  application-node (:8006)  uagent (:8003) │
                         └───────────────┬────────────────────────┘
                                         │
         ┌───────────────────────────────┼───────────────────────────────┐
         │                               │                               │
         ▼                               ▼                               ▼
┌─────────────────┐           ┌─────────────────┐           ┌─────────────────┐
│   pds-node      │           │ inference-node  │           │  storage-node   │
│   (:8001)       │           │   (:8002)       │           │   (:8005)       │
│ Sovereign data  │           │ TEE simulation  │           │ Blob artifacts  │
└────────┬────────┘           └────────┬────────┘           └────────┬────────┘
         │                             │                             │
         └──────────────┬──────────────┴──────────────┬──────────────┘
                        │                             │
                        ▼                             ▼
              ┌─────────────────┐           ┌─────────────────┐
              │ moderation-node │           │   work-node     │
              │   (:8004)       │           │  (worker)       │
              │ Trust & safety  │           │ Earns DEAI      │
              └─────────────────┘           └────────┬────────┘
                                                     │
                        ┌────────────────────────────┼────────────────────────────┐
                        ▼                            ▼                            ▼
              ┌─────────────────┐           ┌─────────────────┐           ┌─────────────────┐
              │  crypto-node    │           │  ledger-node    │           │  (settlements)  │
              │   (:8007)       │──────────►│   (:8545)       │           │                 │
              │ DEAI rewards    │           │ State verify    │           │                 │
              └─────────────────┘           └─────────────────┘           └─────────────────┘
```

---

## Services

| Service | Port | Stack | Description |
|---------|------|-------|-------------|
| **pds-node** | 8001 | Python / FastAPI | Sovereign personal data store with DID-based access |
| **inference-node** | 8002 | Python / FastAPI | Off-chain inference with TEE simulation and attestations |
| **uagent-node** | 8003 | Python / uAgents | Autonomous agent — seeds PDS, runs inference loop, commits to ledger |
| **moderation-node** | 8004 | Python / FastAPI | Trust & safety gate — scans agents and content, files incident reports |
| **storage-node** | 8005 | Python / FastAPI | Simulated blob storage for inference inputs and outputs |
| **application-node** | 8006 | Python / FastAPI | App registry and inference job queue |
| **crypto-node** | 8007 | Python / FastAPI | DEAI token wallets, staking, and reward payouts |
| **ledger-node** | 8545 | Go | Mock Ethereum JSON-RPC for state verification |
| **work-node** | — | Python | Worker daemon — claims jobs, runs inference, earns tokens |

---

## Two Runtime Flows

### 1. Autonomous Agent Loop

The uAgent runs every **15 seconds**:

1. Seed / read context from **PDS**
2. Submit compute request to **Inference**
3. Commit attestation to **Ledger**
4. Verify state via PDS

```bash
docker compose logs -f uagent-node
```

### 2. Inference Work Economy

Workers earn **0.25 DEAI** per verified job:

1. **Application** registers an app and submits a job
2. **Moderation** scans the payload
3. **Storage** persists the input blob
4. **Work node** claims the job, calls **Inference**, stores output
5. **Crypto node** pays the worker and records proof on **Ledger**

```bash
docker compose logs -f work-node
curl http://localhost:8007/rewards/worker/worker-alpha-01
```

See [WORK_ECONOMY.md](WORK_ECONOMY.md) for full API examples.

---

## Quick Start

### Prerequisites

- Docker Engine 24.0+
- Docker Compose v2.20+
- ~2 GB free disk space

### Launch

```bash
git clone https://github.com/aquafishstore-boop/AI-Secure-network.git
cd AI-Secure-network

cp .env.example .env          # optional local overrides
docker compose up --build -d
docker compose ps             # all services should be healthy
```

### Smoke Tests

```bash
# Health checks
curl http://localhost:8001/health
curl http://localhost:8002/health
curl http://localhost:8004/health
curl http://localhost:8005/health
curl http://localhost:8006/health
curl http://localhost:8007/health

# Ledger chain ID
curl -X POST http://localhost:8545 \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"eth_chainId","id":1}'

# Token economy rates
curl http://localhost:8007/economy/rates
```

### Stop & Clean Up

```bash
docker compose down           # stop containers
docker compose down -v        # stop + remove volumes
```

---

## Project Structure

```
.
├── docker-compose.yml
├── .env.example
├── README.md
├── DOCKER_SETUP.md          # Detailed Docker troubleshooting
├── AGENT_SPEC.md             # Agent loop & service API reference
├── MODERATION.md             # Trust & safety configuration
├── WORK_ECONOMY.md           # Inference earning workflow
└── services/
    ├── agent/                # uAgents autonomous runtime
    ├── application/          # Job queue & app registry
    ├── crypto/               # DEAI token economy
    ├── inference/            # TEE-simulated compute
    ├── ledger/               # Go mock JSON-RPC ledger
    ├── moderation/           # Content & agent safety gate
    ├── pds/                  # Sovereign data store
    ├── storage/              # Blob artifact storage
    └── worknode/             # Inference worker daemon
```

---

## Configuration

All services read environment variables from `docker-compose.yml`. Copy [`.env.example`](.env.example) to `.env` for local overrides.

| Variable | Default | Purpose |
|----------|---------|---------|
| `REWARD_PER_INFERENCE` | `0.25` | DEAI tokens paid per verified job |
| `STAKE_BONUS_RATE` | `0.05` | Extra reward multiplier on staked balance |
| `WORKER_ID` | `worker-alpha-01` | Identity for the work node |
| `LOCAL_POLICE_CONTACT` | — | Authority intake for incident reports |
| `AUTHORITY_JURISDICTION` | `LOCAL` | Jurisdiction label on reports |

---

## Trust & Safety

Every agent registration, PDS upload, and inference payload passes through **moderation-node** before processing. Violations are blocked and logged as incident reports with optional authority notification.

Configure reporting endpoints in `.env`:

```bash
LOCAL_POLICE_CONTACT=your-cyber-intake@example.gov
LOCAL_POLICE_API_URL=https://your-intake-api.example/report
NCMEC_API_URL=https://your-ncmec-integration.example/tip
```

See [MODERATION.md](MODERATION.md) for the full policy and API reference.

---

## Development

```bash
# Foreground mode with live logs
docker compose up --build

# Rebuild a single service
docker compose up --build -d inference-node

# View logs for a specific service
docker compose logs -f moderation-node
```

On Windows, check port conflicts with:

```powershell
netstat -ano | findstr "8001 8002 8003 8004 8005 8006 8007 8545"
```

---

## Documentation

| Document | Contents |
|----------|----------|
| [DOCKER_SETUP.md](DOCKER_SETUP.md) | Docker install, troubleshooting, cleanup |
| [AGENT_SPEC.md](AGENT_SPEC.md) | Agent loop, PDS/inference/ledger APIs |
| [MODERATION.md](MODERATION.md) | Trust & safety gates and incident reporting |
| [WORK_ECONOMY.md](WORK_ECONOMY.md) | Job submission, worker earning, token API |

---

## License

Proprietary — All rights reserved.

## Contact

- Support: support@deai.example.com
- Repository: [github.com/aquafishstore-boop/AI-Secure-network](https://github.com/aquafishstore-boop/AI-Secure-network)
