# DEAI Prototype - Decentralized Autonomous Economic Inference

## Overview

This prototype demonstrates a 4-tier decentralized system for autonomous economic inference:

1. **Personal Data Store (PDS)** - Sovereign data storage with DID-based access
2. **Ledger Node** - Blockchain integration for state verification
3. **Inference Node** - Off-chain privacy-preserving computation (TEE simulation)
4. **Autonomous Agent** - Microagent runtime for autonomous task execution
5. **Moderation Node** - Trust & safety gate; blocks harmful agents/content and reports incidents

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      DEAI Network                            │
├─────────────────┬─────────────────┬─────────────────────────┤
│  PDS Service    │  Inference      │  Agent Service           │
│  (FastAPI)      │  Service        │  (uagents)              │
│  Port 8001      │  Port 8002      │  Port 8003               │
└─────────────────┴─────────────────┴─────────────────────────┘
         │                    │                    │
         ▼                    ▼                    ▼
┌─────────────────────────────────────────────────────────────┐
│  Ledger Node (Blockchain) - Port 8545                       │
└─────────────────────────────────────────────────────────────┘
```

## Quick Start

```bash
# Optional: copy environment defaults
cp .env.example .env

# Build and start all services
docker compose up --build -d

# View logs
docker compose logs -f
```

## Service Descriptions

### PDS Service (`services/pds/`)
- Stores DID-protected personal data
- Implements sovereign data access patterns
- File-based storage with SHA-256 DID hashing

### Inference Service (`services/inference/`)
- Simulates TEE-protected computation
- Returns execution attestations
- Privacy guarantee: TEE_HARDWARE_ISOLATED

### Agent Service (`services/agent/`)
- Autonomous microagent runtime
- Seeds data to PDS on startup
- Executes tasks every 15 seconds
- Commits results to ledger

### Ledger Node (`services/ledger/`)
- Ethereum-compatible RPC endpoint
- State verification for agent outputs

### Moderation Node (`services/moderation/`)
- Scans agents before registration and all content uploads
- Blocks malware, terror, CSAM, and illegal communications
- Files incident reports and notifies configured authorities

See [`MODERATION.md`](MODERATION.md) for trust & safety configuration.

## Configuration

All services are configured via environment variables in `docker-compose.yml`. Copy `.env.example` to `.env` for local overrides.

See [`AGENT_SPEC.md`](AGENT_SPEC.md) for service API and agent loop details.

## Development

```bash
# Run in foreground for debugging
docker compose up --build

# Stop all services
docker compose down

# Clean up volumes
docker compose down -v
```

## License

Proprietary - All rights reserved

## Contact

- Support: support@deai.example.com
- Documentation: See individual service docs
