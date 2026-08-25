# DEAI Work Economy — Storage, Application, Crypto & Work Nodes

Simulated decentralized inference marketplace where workers earn **DEAI tokens** for verified AI compute.

## Architecture

```
Application Node (:8006)  ──submit job──►  Storage Node (:8005)
       │                                         │
       │ pending jobs                            │ input/output blobs
       ▼                                         ▼
 Work Node (worker)  ──compute──►  Inference Node (:8002)
       │
       └──claim reward──►  Crypto Node (:8007) ──►  Ledger (:8545)
```

## Services

| Node | Port | Role |
|------|------|------|
| **storage-node** | 8005 | Simulated blob store for inference inputs/outputs |
| **application-node** | 8006 | App registry + job queue API |
| **crypto-node** | 8007 | DEAI token wallets, staking, inference rewards |
| **work-node** | — | Worker daemon: claims jobs, runs inference, earns tokens |

## Earning Flow

1. **Register app** — `POST /apps` on application-node
2. **Submit job** — `POST /jobs` (content scanned by moderation, input stored in storage-node)
3. **Work node claims** — polls `/jobs/pending`, claims and processes
4. **Inference** — work-node calls inference-node with TEE attestation
5. **Store output** — result blob saved to storage-node
6. **Claim reward** — crypto-node mints `0.25 DEAI` (+ stake bonus) per verified job
7. **Ledger commit** — reward proof written via `deai_commitState`

## Quick API Examples

```bash
# Register an application
curl -X POST http://localhost:8006/apps \
  -H "Content-Type: application/json" \
  -d '{"name":"my-ai-app","owner_id":"user-123"}'

# Submit inference job
curl -X POST http://localhost:8006/jobs \
  -H "Content-Type: application/json" \
  -d '{"app_id":"<APP_ID>","payload":"Analyze Q3 revenue trends","model_id":"deep-reasoner-v1"}'

# Check worker earnings
curl http://localhost:8007/rewards/worker/worker-alpha-01

# View token economy rates
curl http://localhost:8007/economy/rates
```

## Configuration

```bash
TOKEN_SYMBOL=DEAI
REWARD_PER_INFERENCE=0.25
STAKE_BONUS_RATE=0.05
WORKER_ID=worker-alpha-01
POLL_INTERVAL=10
SEED_DEMO_JOB=true
```

## Work Node Logs

```bash
docker compose logs -f work-node
```

Expected output: job claim → inference → reward → wallet balance update every poll cycle.
