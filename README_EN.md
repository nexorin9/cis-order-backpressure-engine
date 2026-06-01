# CIS Order Backpressure Strategy Engine

A clinical backpressure strategy engine for CIS (Clinical Information System) order闭环. When order review rules are triggered, the case enters a manual review workflow. If the review times out, the system automatically handles it according to preset strategies (pass / suspend / block) and triggers escalation paths with full accountability audit trail.

## Core Scenarios

- **Information科 (IT)**: Configure strategy rules (department × drug × risk level → timeout threshold + escalation chain)
- **Medical Affairs Department**: Establish SOPs, approve escalation events
- **Clinical Pharmacists**: Perform review operations, receive escalation notifications on timeout

## System Architecture

```
Access Layer (HIS Order JSONL / REST Hook / Message Queue)
    ↓
Strategy Configuration Layer (YAML + JSON Schema + Version Management)
    ↓
Engine Layer (Timeout Priority Queue + APScheduler Scheduling + Strategy Execution)
    ↓
Escalation Chain (L1 Pharmacist → L2 Medical Team Lead → L3 Medical Affairs Office)
    ↓
Audit Chain (HMAC-SHA256 Tamper-Proof + JSONL Write)
    ↓
Interface Layer (REST API + Typer CLI + Configuration Panel)
```

## Minimum Data Contract

- **HIS Order JSONL**: `order_id / timestamp / rule_result / reviewer_status`
- **Policy Configuration YAML**: department × drug × risk level → timeout threshold + escalation chain
- **Audit Log JSONL**: `event_type / actor / timestamp / action / result / signature_hash`

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env

# Start service
python -m api.main
```

## CLI Usage

```bash
# Query timeout orders
python -m cli.main query --dept 急诊科 --status pending

# Export audit log
python -m cli.main export --format json --output audit.json

# Import policy configuration
python -m cli.main config-import --file policy.yaml
```

## API Documentation

After starting, access `http://127.0.0.1:8000/docs` to view Swagger UI.

## Testing

```bash
pytest -v
```

## Quick Acceptance Loop

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env

# 3. Start service
python -m src.api.main &
sleep 3

# 4. Verify API docs are accessible
curl -sS http://127.0.0.1:8000/docs | grep -q "swagger" && echo "API docs OK"

# 5. Create policy configuration
curl -sS -X POST http://127.0.0.1:8000/api/v1/policies \
  -H "Content-Type: application/json" \
  -d '{"departments":{"internal_medicine":{"antibiotics":{"high":{"timeout_minutes":30,"strategy":"suspend"}}},"icu":{"antibiotics":{"critical":{"timeout_minutes":5,"strategy":"block"}}}},"escalation":{"l1":{"role":"pharmacist","notify":["message_bus"]},"l2":{"role":"dept_chief","notify":["message_bus"]},"l3":{"role":"medical_affairs","notify":["sms"]}}}}' | python -c "import sys,json; d=json.load(sys.stdin); print(f'Policy created: {d.get(\"version\")}.{d.get(\"patch\")}')"

# 6. Query timeout status
curl -sS "http://127.0.0.1:8000/api/v1/timeout-orders?page=1&page_size=10"

# 7. CLI query
python -m src.cli.main query --dept 内科 --status pending

# 8. Health check
curl -sS http://127.0.0.1:8000/health
curl -sS http://127.0.0.1:8000/ready
```

## Deployment

### Docker Deployment

```bash
# Build image
docker build -t cis-order-backpressure-engine .

# Start service
docker run -d -p 8000:8000 \
  --env-file .env \
  -v ./data:/app/data \
  cis-order-backpressure-engine
```

### Manual Deployment

```bash
pip install -r requirements.txt
python -m src.api.main
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| DATABASE_URL | SQLite database path | `sqlite:///./data/backpressure.db` |
| SECRET_KEY | API signing key | `changeme` |
| LOG_LEVEL | Log level | `INFO` |
| API_KEY | API access key | `changeme` |

## HIS Integration

### REST Hook Method (Recommended)

Configure the HIS system to POST when order review events occur:
```
POST http://<service>/api/v1/ingest/order-event
Content-Type: application/json
X-API-Key: <your-api-key>

{
  "order_id": "<order_id>",
  "timestamp": "<ISO timestamp>",
  "rule_result": "timeout",
  "reviewer_id": "<reviewer_id>",
  "confirm_status": "pending",
  "dept": "<department>",
  "patient_risk_level": "high"
}
```

### Message Queue Method

Supports RabbitMQ / Kafka, see `config.yaml` for configuration:
```yaml
mq:
  type: rabbitmq  # or kafka
  host: localhost
  port: 5672
  queue: his_order_events
```

### File Polling Method

Write HIS order logs to a JSONL file, the engine polls periodically:
```yaml
file_poll:
  enabled: true
  path: /data/his_orders.jsonl
  interval_seconds: 60
```

## Troubleshooting

| Error Code | Description | Solution |
|------------|-------------|----------|
| 422 | Policy configuration validation failed | Check YAML format, refer to `config.yaml` examples |
| 404 | Policy version does not exist | Use `GET /api/v1/policies/versions` to view available versions |
| 401 | API Key missing or invalid | Check if request header `X-API-Key` is correctly set |
| 503 | Dependent service unavailable | Check if RabbitMQ/Kafka is running, `docker-compose ps` |

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
