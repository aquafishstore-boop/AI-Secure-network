# DEAI Prototype - Docker Setup Instructions

## Prerequisites
- Docker Engine 20.10+
- Docker Compose v2+
- ~2GB free disk space (PyTorch removed from inference service)

## Quick Start

```bash
# Clone the repository
git clone <repo-url> deai-prototype
cd deai-prototype

# Optional: copy environment defaults
cp .env.example .env

# Build and start all services
docker compose up --build -d

# View logs
docker compose logs -f

# Stop services
docker compose down
```

## Service Status Check

```bash
# Check container status
docker compose ps

# Test individual services
curl http://localhost:8001/health
curl -X POST http://localhost:8002/compute -H "Content-Type: application/json" -d "{\"input_hash\":\"abc\",\"policy\":\"default\"}"
curl http://localhost:8003
curl -X POST http://localhost:8545 -H "Content-Type: application/json" -d "{\"jsonrpc\":\"2.0\",\"method\":\"eth_chainId\",\"id\":1}"
```

## Troubleshooting

### Port Conflicts

Linux/macOS:
```bash
lsof -i :8001 -i :8002 -i :8003 -i :8545
```

Windows:
```powershell
netstat -ano | findstr "8001 8002 8003 8545"
```

### View Container Logs
```bash
docker compose logs ledger-node
docker compose logs pds-node
docker compose logs inference-node
docker compose logs uagent-node
```

### Rebuild After Code Changes
```bash
docker compose up --build -d
```

## Network Architecture

- **Network**: `deai-network` (bridge driver)
- **Inter-service communication**: Docker internal DNS
- **External access**: Host ports mapped to containers

## Cleanup

```bash
# Complete cleanup including volumes
docker compose down -v
```

## Security Notes

- All services run as non-root (recommended in Dockerfiles)
- Secrets should be managed via Docker secrets or environment variables
- Consider adding health checks for production use
