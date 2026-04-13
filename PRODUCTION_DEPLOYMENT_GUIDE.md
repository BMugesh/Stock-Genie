# 🚀 Production Deployment Guide

## Overview

This guide covers preparing your StockGenie system for production deployment with security, logging, monitoring, and resilience.

**Timeline**: ~2 hours for full setup  
**Difficulty**: Intermediate  
**Prerequisites**: Deployed staging environment, SSL certificates ready

---

## 1. Environment Configuration

### Load Configuration from Environment

All configuration is managed through environment variables loaded at startup.

#### `config/environment.py`

```python
from config.environment import get_config

config = get_config()
print(config.env)              # dev/staging/prod
print(config.security.https_only)  # True in prod
print(config.logging.level)    # WARNING in prod
```

### Core Configuration Hierarchy

```
Environment Variables (.env)
        ↓
AppConfig (dataclass with defaults)
        ↓
SecurityConfig
DatabaseConfig
LoggingConfig
MonitoringConfig
```

### Configuration by Environment

#### Development

```yaml
ENV: dev
DEBUG: true
HTTPS_ONLY: false
LOG_LEVEL: DEBUG
RATE_LIMIT: 60/min
API_KEY: not required
```

#### Staging

```yaml
ENV: staging
DEBUG: false
HTTPS_ONLY: true
LOG_LEVEL: INFO
RATE_LIMIT: 60/min
API_KEY: required
```

#### Production

```yaml
ENV: prod
DEBUG: false
HTTPS_ONLY: true
LOG_LEVEL: WARNING
RATE_LIMIT: 30/min
API_KEY: required
```

---

## 2. Security Implementation

### HTTPS Enforcement

#### Middleware Setup

```python
from api.middleware.security import setup_security_middleware
from fastapi import FastAPI

app = FastAPI()
setup_security_middleware(app)
```

#### Features

- ✅ HTTP → HTTPS redirect (configurable)
- ✅ HSTS headers (HTTP Strict Transport Security)
- ✅ Security headers (X-Frame-Options, X-Content-Type-Options)
- ✅ XSS protection headers

#### Production Configuration

```bash
STOCKGENIE_ENV=prod
STOCKGENIE_HTTPS_ONLY=true
```

### API Key Authentication

#### Enable API Keys

```bash
STOCKGENIE_API_KEY_REQUIRED=true
STOCKGENIE_API_KEYS=abc123def456,xyz789uvw111
```

#### Generate API Keys

```bash
# Generate secure API key
python -c "import secrets; print(secrets.token_urlsafe(32))"

# Output: abcDEF-1234567890_GHIJKLmnopqrs
```

#### Usage in Requests

```bash
curl -H "X-API-Key: your-api-key" https://api.stockgenie.com/train_robust?symbol=AAPL
```

### Rate Limiting

#### Configuration

```bash
# Allow 30 requests per minute
STOCKGENIE_RATE_LIMIT=30

# Rate limiting is per-IP by default
```

#### Bypassing Rate Limits

- Health checks (`/health`) are exempt
- API documentation endpoints are exempt
- Authenticated requests can have higher limits (implement custom logic)

### CORS Security

#### Development (Permissive)

```bash
STOCKGENIE_CORS_ORIGINS=*
```

#### Production (Restrictive)

```bash
STOCKGENIE_CORS_ORIGINS=https://stockgenie.com,https://app.stockgenie.com,https://www.stockgenie.com
```

---

## 3. Logging Implementation

### Backend Logging

#### Automatic Setup

```python
from config.logging import get_logger

logger = get_logger(__name__)
logger.info("Training started for AAPL")
logger.error("Database connection failed", exc_info=True)
```

#### Log Levels

```
DEBUG    - Detailed information for debugging
INFO     - General informational messages
WARNING  - Warning messages for potential issues
ERROR    - Error messages for problems
CRITICAL - Critical errors requiring immediate attention
```

#### Production Logging

```bash
STOCKGENIE_LOG_LEVEL=WARNING
STOCKGENIE_LOG_TO_FILE=true
```

#### Log File Location

```
logs/
├── stockgenie.log          (current)
├── stockgenie.log.1        (rotated)
├── stockgenie.log.2
└── ...
```

#### Log Format

```
2026-04-06 14:23:45 - stockgenie - INFO - [app.py:42] - Starting training
2026-04-06 14:23:46 - stockgenie.training - ERROR - Training error occurred
2026-04-06 14:23:47 - stockgenie.http - INFO - ✓ POST /train_robust 200 (45.2ms)
```

### Frontend Error Logging

#### Initialize in App

```typescript
// src/main.tsx
import { initializeErrorLogger } from "@/services/errorLogger";

initializeErrorLogger("/api");
```

#### Use in Components

```typescript
import { useErrorLogger } from "@/hooks/useErrorLogger";

function Dashboard() {
  const { logError, logInfo } = useErrorLogger({
    componentName: "Dashboard"
  });

  const handleTraining = async () => {
    try {
      logInfo("Starting training");
      // training code
    } catch (error) {
      logError("Training failed", error);
    }
  };

  return <div>Dashboard</div>;
}
```

#### Log Backend Endpoint

```bash
POST /logs/errors
Content-Type: application/json

{
  "errors": [
    {
      "id": "1712434625000_0.123",
      "timestamp": "2026-04-06T14:23:45.000Z",
      "level": "error",
      "message": "Failed to load predictions",
      "component": "Dashboard",
      "stack": "Error: ...at Dashboard.tsx:42"
    }
  ],
  "sessionId": "session_1712434625000_xyz123"
}
```

---

## 4. Health Monitoring

### Health Check Endpoints

#### Lightweight Health Check

```bash
GET /health

Response (200 OK):
{
  "status": "healthy",
  "timestamp": "2026-04-06T14:23:45Z",
  "uptime_seconds": 3661,
  "environment": "prod"
}

Response (503 Unavailable):
{
  "detail": "Service unhealthy"
}
```

#### Readiness Check (for Kubernetes)

```bash
GET /health/ready

# 200 = Ready to accept traffic
# 503 = Not ready (dependencies not initialized)
```

#### Liveness Check (for Kubernetes)

```bash
GET /health/live

# 200 = Process alive
# 500 = Process dead
```

#### Detailed Status

```bash
GET /health/detailed

Response:
{
  "status": "healthy",
  "components": [
    {
      "name": "database",
      "status": "healthy",
      "message": "Database connection OK"
    },
    {
      "name": "cache",
      "status": "degraded",
      "message": "Cache unavailable (optional)"
    }
  ],
  "metrics": {
    "cpu_percent": 45.2,
    "memory_percent": 62.1,
    "memory_mb": 4096,
    "disk_percent": 65.3,
    "disk_free_gb": 125.4,
    "uptime_seconds": 3661
  },
  "warnings": []
}
```

#### System Metrics

```bash
GET /health/metrics

Response:
{
  "metrics": {
    "cpu_percent": 45.2,
    "memory_percent": 62.1,
    "disk_percent": 65.3,
    "uptime_seconds": 3661
  },
  "alerts": [
    "High CPU usage: 85%",
    "Low disk space: 10.5GB free"
  ]
}
```

#### Service Info

```bash
GET /health/info

Response:
{
  "service": "StockGenie",
  "version": "1.0.0",
  "environment": "prod",
  "security": {
    "https_only": true,
    "rate_limiting_enabled": true,
    "api_key_required": true
  },
  "logging": {
    "level": "WARNING",
    "file_logging_enabled": true
  }
}
```

### Monitoring Dashboard Queries

#### Prometheus-compatible metrics

```bash
# CPU usage
node_cpu_seconds_total{job="stockgenie"}

# Memory usage
process_resident_memory_bytes{job="stockgenie"}

# Request count
http_requests_total{job="stockgenie",method="GET"}

# Error rate
http_requests_total{job="stockgenie",status=~"5.."}
```

### Log Monitoring

#### Watch for errors

```bash
tail -f logs/stockgenie.log | grep ERROR
```

#### Check training logs

```bash
grep "Training" logs/stockgenie.log
```

#### Check HTTP errors

```bash
grep "✗" logs/stockgenie.log
```

---

## 5. Error Tracking (Optional: Sentry Integration)

### Setup Sentry

#### Create Sentry Project

1. Go to https://sentry.io
2. Create new project for Python + JavaScript
3. Get DSN (Data Source Name)

#### Configure Environment

```bash
SENTRY_DSN=https://examplePublicKey@o0.ingest.sentry.io/0
STOCKGENIE_ENV=prod
```

#### Backend Integration (Auto)

```python
# Sentry is automatically initialized if SENTRY_DSN is set
# All errors are captured and reported
```

#### Frontend Integration

```typescript
// Install Sentry SDK
npm install @sentry/react

// Initialize in main.tsx
import * as Sentry from "@sentry/react";

Sentry.init({
  dsn: import.meta.env.VITE_SENTRY_DSN,
  environment: import.meta.env.VITE_ENV,
  integrations: [
    new Sentry.Replay({
      maskAllText: false,
      blockAllMedia: false,
    }),
  ],
  tracesSampleRate: 0.1,
  replaysSessionSampleRate: 0.1,
  replaysOnErrorSampleRate: 1.0,
});
```

---

## 6. Deployment Steps

### Step 1: Pre-deployment Checks

```bash
# 1. Run tests
pytest tests/

# 2. Check code quality
pylint api/
black --check .
flake8 .

# 3. Verify configuration
python -c "from config.environment import get_config; print(get_config())"

# 4. Check dependencies
pip check

# 5. Build frontend
cd stockgenie-dashboard
npm run build
```

### Step 2: Environment Setup

```bash
# 1. Copy environment file
cp .env.example .env.prod

# 2. Edit with production values
nano .env.prod

# 3. Set permissions
chmod 600 .env.prod

# 4. Verify critical settings
grep "STOCKGENIE_ENV" .env.prod        # Should be: prod
grep "STOCKGENIE_HTTPS_ONLY" .env.prod # Should be: true
grep "STOCKGENIE_API_KEY" .env.prod    # Should be set
```

### Step 3: Database Migration

```bash
# 1. Backup current database
cp stockgenie.db stockgenie.db.backup

# 2. Run migrations
alembic upgrade head

# 3. Verify database
python -c "from api.services.health_monitor import DatabaseHealthChecker; \
           result = DatabaseHealthChecker.check(); \
           print(f'DB Status: {result.status.value}')"
```

### Step 4: Deploy Backend

Using Docker:

```dockerfile
# Dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

ENV STOCKGENIE_ENV=prod
EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```bash
# Build and run
docker build -t stockgenie:latest .
docker run -d -p 8000:8000 \
  --env-file .env.prod \
  --name stockgenie-prod \
  stockgenie:latest

# Verify
curl http://localhost:8000/health
```

### Step 5: Deploy Frontend

```bash
# Build
cd stockgenie-dashboard
npm run build

# Deploy to CDN or server
aws s3 cp dist/ s3://stockgenie-cdn/ --recursive

# Or use your deployment platform
vercel deploy --prod
```

### Step 6: Health Verification

```bash
# Check backend health
curl https://api.stockgenie.com/health
curl https://api.stockgenie.com/health/detailed
curl https://api.stockgenie.com/health/info

# Check frontend loads
curl https://stockgenie.com/

# Test API with key
curl -H "X-API-Key: your-api-key" https://api.stockgenie.com/train_robust?symbol=AAPL

# Test logging
curl -X POST https://api.stockgenie.com/logs/errors \
  -H "Content-Type: application/json" \
  -d '{...}'
```

---

## 7. Monitoring & Alerts

### Setup Monitoring

#### Uptime Monitoring

```bash
# Using services like Pingdom, UptimeRobot, or Datadog
curl -X GET https://api.stockgenie.com/health
# Expected: 200 OK
```

#### Log Aggregation

```bash
# Stream logs to centralized service
# ELK Stack / Splunk / CloudWatch

# Example: CloudWatch
tail -f logs/stockgenie.log | aws logs put-log-events
```

#### Metrics Collection

```bash
# Export metrics to Prometheus/Grafana
# Via StatsD or direct scraping
```

### Alert Conditions

Set up alerts for:

- ❌ Service down (HTTP 503)
- ❌ High error rate (>5% 5xx responses)
- ❌ High CPU (>80%)
- ❌ High memory (>85%)
- ❌ Low disk space (<10%)
- ❌ Slow requests (>5s)
- ⚠️ Rate limit violations (429 responses)

---

## 8. Troubleshooting

### Common Issues

#### HTTPS Redirect Loop

```
Problem: Infinite redirect from HTTP to HTTPS
Solution:
1. Check STOCKGENIE_HTTPS_ONLY=true
2. Verify SSL certificate is valid
3. Check proxy/load balancer headers
```

#### Rate Limit Too Strict

```
Problem: Legitimate requests being blocked (429)
Solution:
1. Increase STOCKGENIE_RATE_LIMIT
2. Implement custom rate limiting per endpoint
3. Whitelist internal IPs
```

#### Health Check Failures

```
Problem: GET /health returning 503
Solution:
1. Check database connection: GET /health/detailed
2. Review logs: grep ERROR logs/stockgenie.log
3. Check system resources: GET /health/metrics
```

#### Missing Error Logs

```
Problem: Frontend errors not appearing in backend
Solution:
1. Check errorLogger service is initialized
2. Verify network connectivity in /health/metrics
3. Check /logs/errors endpoint is working
4. Check CORS allows error logging endpoint
```

---

## 9. Maintenance

### Regular Tasks

#### Daily

- [ ] Check health endpoint (automated)
- [ ] Review error logs
- [ ] Monitor resource usage

#### Weekly

- [ ] Rotate logs manually if needed
- [ ] Review API key usage
- [ ] Check for security updates

#### Monthly

- [ ] Update dependencies
- [ ] Review and optimize slow queries
- [ ] Analyze error trends
- [ ] Test backup/restore procedures

#### Quarterly

- [ ] Security audit
- [ ] Performance testing
- [ ] Database optimization
- [ ] Disaster recovery drill

---

## 10. Performance Optimization

### Caching

```bash
# Enable Redis caching
REDIS_URL=redis://redis-server:6379

# Caches:
# - Model predictions (1 hour)
# - Stock data (1 hour)
# - Health status (30 seconds)
```

### Database Optimization

```python
# Use connection pooling
STOCKGENIE_DB_URL=postgresql://user:pass@db:5432/stockgenie?pool_size=20

# Use indexes
CREATE INDEX idx_training_symbol ON training_states(symbol);
CREATE INDEX idx_training_status ON training_states(status);
```

### Load Balancing

```yaml
# Example: Nginx configuration
upstream stockgenie {
server app1:8000;
server app2:8000;
server app3:8000;
}

server {
listen 443 ssl;
location / {
proxy_pass http://stockgenie;
proxy_set_header X-Forwarded-Proto https;
}
}
```

---

## 11. Disaster Recovery

### Backup Strategy

#### Database Backups

```bash
# Daily backup
0 2 * * * pg_dump stockgenie > backup-$(date +\%Y\%m\%d).sql

# Verify backup
pg_restore -l backup-20260406.sql | head
```

#### Logs Backup

```bash
# Weekly log archival
0 0 * * 0 tar czf logs-$(date +\%Y\%m\%d).tar.gz logs/
```

### Recovery Procedures

#### Database Recovery

```bash
# Restore from backup
pg_restore -d stockgenie backup-20260406.sql

# Verify
curl http://localhost:8000/health/detailed
```

#### Full System Recovery

```bash
1. Spin up new instances from machine image
2. Mount persistent volumes (database, logs)
3. Restore from latest backup
4. Run migrations
5. Verify health checks
6. Switch traffic
```

---

## Summary

**Security**: ✅ HTTPS, API keys, rate limiting  
**Logging**: ✅ File and console logging, frontend error tracking  
**Monitoring**: ✅ Health endpoints, metrics, alerting  
**Configuration**: ✅ Environment-based, dev/staging/prod profiles  
**Resilience**: ✅ Error recovery, health checks, graceful degradation

Your system is now **production-ready**! 🚀
