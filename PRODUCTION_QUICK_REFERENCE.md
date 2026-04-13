# ⚡ Production System Quick Reference

Fast lookup guide for production operations.

---

## Health Endpoints (Copy & Paste Ready)

```bash
# Lightweight check (use for monitoring)
curl https://api.stockgenie.com/health

# Diagnostics (when something's wrong)
curl https://api.stockgenie.com/health/detailed

# Quick metrics check
curl https://api.stockgenie.com/health/metrics

# Service info
curl https://api.stockgenie.com/health/info

# Kubernetes readiness probe
curl https://api.stockgenie.com/health/ready

# Kubernetes liveness probe
curl https://api.stockgenie.com/health/live
```

---

## Environment Variables (Essential)

Copy to `.env.prod`:

```bash
# Environment
STOCKGENIE_ENV=prod
STOCKGENIE_DEBUG=false

# Security
STOCKGENIE_HTTPS_ONLY=true
STOCKGENIE_API_KEY_REQUIRED=true
STOCKGENIE_API_KEYS=key1,key2,key3
STOCKGENIE_RATE_LIMIT=30
STOCKGENIE_CORS_ORIGINS=https://your-domain.com

# Logging
STOCKGENIE_LOG_LEVEL=WARNING
STOCKGENIE_LOG_TO_FILE=true

# Database
STOCKGENIE_DB_URL=postgresql://user:pass@localhost/stockgenie

# Monitoring (optional)
SENTRY_DSN=https://key@sentry.io/project
```

---

## Generate API Key

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

---

## Backend Integration Code

Add to `api/main.py`:

```python
from config.environment import get_config
from api.middleware.security import setup_security_middleware
from api.routes.health import setup_health_routes

config = get_config()
app = FastAPI(debug=config.debug)

# Security (HTTPS, rate limiting, API keys, CORS)
setup_security_middleware(app)

# Health endpoints
setup_health_routes(app)
```

---

## Frontend Integration Code

Add to `stockgenie-dashboard/src/main.tsx`:

```typescript
import { initializeErrorLogger } from "@/services/errorLogger";

initializeErrorLogger(import.meta.env.VITE_API_URL || "/api");
```

In components:

```typescript
import { useErrorLogger } from "@/hooks/useErrorLogger";

const { logError, logInfo } = useErrorLogger({ componentName: "MyComponent" });

try {
  logInfo("Starting operation");
  // ... do something
} catch (error) {
  logError("Operation failed", error);
}
```

---

## API Calls with Authentication

```bash
# With API key
curl -H "X-API-Key: your-secret-key-123" \
  https://api.stockgenie.com/train_robust?symbol=AAPL

# Without API key (dev only)
curl https://api.stockgenie.com/health
```

---

## Monitoring - Common Queries

### Check Status

```bash
curl https://api.stockgenie.com/health/detailed | jq .
```

### Just Status Line

```bash
curl -s https://api.stockgenie.com/health | jq .status
```

### Check Metrics

```bash
curl https://api.stockgenie.com/health/metrics | jq .metrics
```

### Check Warnings

```bash
curl https://api.stockgenie.com/health/detailed | jq .warnings
```

### Component Status

```bash
curl https://api.stockgenie.com/health/detailed | jq '.components[] | {name, status, message}'
```

---

## Logging - Common Commands

### Tail Logs

```bash
tail -f logs/stockgenie.log
```

### Search Errors

```bash
grep ERROR logs/stockgenie.log | tail -20
```

### Count Errors

```bash
grep ERROR logs/stockgenie.log | wc -l
```

### Error Summary

```bash
grep ERROR logs/stockgenie.log | awk -F': ' '{print $2}' | sort | uniq -c | sort -rn
```

### Check Training Logs

```bash
grep -i training logs/stockgenie.log | tail -20
```

### Check Recent Activity

```bash
tail -50 logs/stockgenie.log
```

### Search by Time

```bash
grep "2026-04-06 14:" logs/stockgenie.log
```

---

## Docker Quick Commands

### Build

```bash
docker build -t stockgenie:latest .
```

### Run

```bash
docker run -d -p 8000:8000 \
  --env-file .env.prod \
  --name stockgenie \
  stockgenie:latest
```

### View Logs

```bash
docker logs -f stockgenie
```

### Stop

```bash
docker stop stockgenie
```

### Health Check

```bash
docker exec stockgenie curl http://localhost:8000/health
```

---

## Kubernetes Quick Commands

### Deploy

```bash
kubectl apply -f deployment.yaml
```

### Check Status

```bash
kubectl get pods -l app=stockgenie
kubectl describe pod <pod-name>
```

### View Logs

```bash
kubectl logs -f deployment/stockgenie
```

### Health Check

```bash
kubectl exec <pod-name> -- curl http://localhost:8000/health
```

### Restart

```bash
kubectl rollout restart deployment/stockgenie
```

### Scale

```bash
kubectl scale deployment stockgenie --replicas=5
```

---

## Troubleshooting Quick Fix

### Service Returns 503 (Unhealthy)

```bash
# 1. Check what's broken
curl https://api.stockgenie.com/health/detailed | jq .components

# 2. For database issue
# - Verify DB is running
# - Check connection string
# - Restart service

# 3. For any component
# - Check logs: tail logs/stockgenie.log
# - Restart: docker restart stockgenie (or kubectl)
```

### High CPU/Memory

```bash
# Check what's consuming
curl https://api.stockgenie.com/health/metrics | jq .metrics

# For high CPU
# - Check if training running
# - Check for slow queries in logs
# - Reduce concurrency or add resources

# For high memory
# - Restart service (clear memory)
# - Check for memory leaks in logs
# - Add more RAM
```

### API Errors (429 Rate Limited)

```bash
# Increase rate limit
STOCKGENIE_RATE_LIMIT=60  # was 30
```

### API Errors (401/403 Auth)

```bash
# Verify API key is correct
echo $STOCKGENIE_API_KEYS

# Regenerate if needed
STOCKGENIE_API_KEYS="new-key-1,new-key-2"
```

### Slow Responses

```bash
# Check response times
grep "took\|ms" logs/stockgenie.log | tail -10

# Check database
curl https://api.stockgenie.com/health/detailed | jq '.components[] | select(.name=="database")'

# If slow queries, restart DB or check indexes
```

---

## Alert Response

**Alert**: High CPU (>80%)  
→ Check training running: `grep -i training logs/stockgenie.log`  
→ Monitor until completes or restart

**Alert**: High Memory (>85%)  
→ Restart service to clear memory  
→ Check for memory leaks in logs

**Alert**: Low Disk (<10GB)  
→ Archive old logs: `tar czf logs-backup.tar.gz logs/`  
→ Delete backups

**Alert**: Service Down (503)  
→ Check detailed health: `.../health/detailed`  
→ Restart service

**Alert**: High Error Rate (>1%)  
→ Check error logs: `grep ERROR logs/stockgenie.log`  
→ Fix or rollback recent changes

---

## Performance Targets

| Metric              | Target | Check              |
| ------------------- | ------ | ------------------ |
| Uptime              | >99.9% | `/health/info`     |
| Response Time (p99) | <1s    | Monitor dashboards |
| Error Rate          | <0.1%  | Error logs         |
| CPU                 | <50%   | `/health/metrics`  |
| Memory              | <60%   | `/health/metrics`  |
| Disk                | <70%   | `/health/metrics`  |

---

## Pre-Deployment Checklist (Minimal)

- [ ] STOCKGENIE_ENV=prod
- [ ] STOCKGENIE_HTTPS_ONLY=true
- [ ] STOCKGENIE_API_KEY_REQUIRED=true
- [ ] STOCKGENIE_API_KEYS set
- [ ] STOCKGENIE_CORS_ORIGINS set
- [ ] Database backed up
- [ ] SSL certificate installed
- [ ] Health endpoints test (GET /health → 200)

---

## Files Cheat Sheet

| File                             | Purpose          | Edit When               |
| -------------------------------- | ---------------- | ----------------------- |
| `.env.prod`                      | Configuration    | Config changes          |
| `config/environment.py`          | Config system    | Adding new settings     |
| `api/middleware/security.py`     | Security         | Changing security rules |
| `config/logging.py`              | Logging          | Changing log format     |
| `api/services/health_monitor.py` | Health checks    | Adding checks           |
| `api/routes/health.py`           | Health endpoints | Modifying responses     |
| `logs/stockgenie.log`            | Application logs | Monitoring/debugging    |

---

## Support Links

- Full guide: [PRODUCTION_DEPLOYMENT_GUIDE.md](PRODUCTION_DEPLOYMENT_GUIDE.md)
- Checklist: [DEPLOYMENT_CHECKLIST.md](DEPLOYMENT_CHECKLIST.md)
- Monitoring: [MONITORING_GUIDE.md](MONITORING_GUIDE.md)
- Overview: [PRODUCTION_READY_SYSTEM.md](PRODUCTION_READY_SYSTEM.md)

---

## Emergency Contacts

- **On-Call Engineer**: [Configure paging service]
- **Database Admin**: [Configure access]
- **Security Team**: [Configure notification]
- **Team Slack Channel**: #stockgenie-incidents

---

## Status Commands

```bash
# One-liner health check
curl -s https://api.stockgenie.com/health | jq '{status, uptime_seconds}'

# Full status report
curl -s https://api.stockgenie.com/health/detailed | jq '{status, uptime_seconds, warnings, metrics: .metrics | {cpu: .cpu_percent, mem: .memory_percent, disk: .disk_free_gb}}'

# Alert check (are there warnings?)
curl -s https://api.stockgenie.com/health/detailed | jq '.warnings | length'
```

---

**Last Updated**: April 6, 2026  
**Status**: ✅ Production-Ready  
**Next Review**: By April 20, 2026
