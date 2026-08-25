# DEAI Trust & Safety / Moderation

The `moderation-node` service is the trust & safety gate for the DEAI prototype. It blocks harmful agents and illegal content before they enter the network, and files structured incident reports to configured authorities.

## What Gets Scanned

| Gate | Trigger | Checks |
|------|---------|--------|
| Agent registration | Agent startup (`POST /scan/agent`) | Malware patterns, shell execution, obfuscation, cryptominers, terror/CSAM/illegal comms keywords |
| PDS upload | Every `POST /store` | Illegal content, terror, CSAM indicators (pattern matching) |
| Inference | Every `POST /compute` with `content` | Same as PDS content scan |

## Violation Response

When content or an agent is blocked:

1. Upload/registration is **rejected** (HTTP 403)
2. An **incident report** is written to `/data/reports/{incident_id}.json`
3. Authorities are notified based on violation category:
   - **CSAM / illegal imagery** → NCMEC CyberTipline (or configured `NCMEC_API_URL`)
   - **Terrorism, malware, illegal communications** → Local law enforcement intake (`LOCAL_POLICE_API_URL` or `LOCAL_POLICE_CONTACT`)
4. The user receives an **`user_notice`** with the incident reference

## Configuration

Set in `.env` or `docker-compose.yml`:

```bash
MODERATION_URL=http://moderation-node:8004
AUTHORITY_JURISDICTION=LOCAL
LOCAL_POLICE_CONTACT=your-local-police-cyber-intake@example.gov
LOCAL_POLICE_API_URL=https://your-police-intake-api.example/report   # optional webhook
NCMEC_API_URL=https://your-ncmec-integration.example/tip            # production integration
NOTIFY_USER_ON_REPORT=true
```

## API Endpoints (port 8004)

- `POST /scan/content` — scan text/content payloads
- `POST /scan/agent` — scan agent source before deployment
- `GET /reports/{incident_id}` — retrieve incident report
- `GET /health` — readiness probe

## Production Requirements

This prototype uses pattern matching for demonstration. Production deployments must additionally:

- Integrate certified CSAM hash matching (e.g. PhotoDNA, CSAI Match) via external services — not simulated in this prototype
- Use official reporting APIs (NCMEC CyberTipline, IWF, national hotlines)
- Add human review workflows for edge cases
- Comply with local legal obligations (GDPR, mandatory reporting laws)
- Never store illegal material — only hashes, metadata, and audit logs

## Testing a Block

```bash
# Should be blocked and generate incident report
curl -X POST http://localhost:8001/store \
  -H "Content-Type: application/json" \
  -d '{"did":"did:test:bad","data":"child porn distribution plan"}'
```
