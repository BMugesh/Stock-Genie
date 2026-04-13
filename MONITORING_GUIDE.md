# 📊 Monitoring & Observability Guide

Production monitoring guide for StockGenie with health checks, metrics, logging, and alerting.

---

## 1. Health Check Endpoints

### Endpoint Reference

| Endpoint               | Use Case                | Latency | Response |
| ---------------------- | ----------------------- | ------- | -------- |
| `GET /health`          | Load balancer heartbeat | <10ms   | 200/503  |
| `GET /health/ready`    | K8s readiness probe     | <50ms   | 200/503  |
| `GET /health/live`     | K8s liveness probe      | <10ms   | 200/500  |
| `GET /health/detailed` | Diagnostics dashboard   | <100ms  | 200/503  |
| `GET /health/metrics`  | Performance metrics     | <20ms   | 200/500  |
| `GET /health/info`     | Service information     | <5ms    | 200      |

### Health Status Values

```
Status: "healthy" (200)
  ✓ All components functional
  ✓ Resources normal
  ✓ No warnings

Status: "degraded" (200)
  ⚠ Optional service unavailable
  ⚠ Performance reduced
  ⚠ But still operational

Status: "unhealthy" (503)
  ✗ Critical component failed
  ✗ Cannot serve requests
  ✗ Manual intervention needed
```

### Load Balancer Configuration

**Nginx**:

```nginx
upstream app {
    server app1:8000;
    server app2:8000;
    server app3:8000;
}

server {
    listen 443 ssl;
    location / {
        proxy_pass http://app;
        proxy_connect_timeout 5s;
    }
}
```

**HAProxy**:

```
backend app_servers
    balance roundrobin
    option httpchk GET /health
    server app1 app1:8000 check inter 10s
    server app2 app2:8000 check inter 10s
    server app3 app3:8000 check inter 10s
```

### Kubernetes Configuration

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: stockgenie
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: app
          image: stockgenie:latest

          # Readiness probe - can accept traffic?
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8000
            initialDelaySeconds: 10
            periodSeconds: 5
            timeoutSeconds: 3
            failureThreshold: 3

          # Liveness probe - is process alive?
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8000
            initialDelaySeconds: 30
            periodSeconds: 10
            timeoutSeconds: 3
            failureThreshold: 3

          # Startup probe - application started?
          startupProbe:
            httpGet:
              path: /health
              port: 8000
            failureThreshold: 30
            periodSeconds: 10
```

---

## 2. Metrics Collection

### System Metrics

Available at `GET /health/metrics`:

```json
{
  "metrics": {
    "cpu_percent": 45.2,
    "memory_percent": 62.1,
    "memory_mb": 4096,
    "disk_percent": 65.3,
    "disk_free_gb": 125.4,
    "uptime_seconds": 3661
  },
  "alerts": [],
  "status": "healthy"
}
```

### Key Metrics to Monitor

| Metric               | Alert Threshold | Notes                      |
| -------------------- | --------------- | -------------------------- |
| CPU %                | >80%            | Immediate action needed    |
| Memory %             | >85%            | Risk of OOM                |
| Disk %               | >90%            | Free space critical        |
| Response Time        | >2000ms (p99)   | User experience impact     |
| Error Rate           | >1%             | Service degradation        |
| Database Connections | >80% of pool    | Connection pool exhaustion |
| Request Queue        | >10             | Capacity exceeded          |

### Prometheus Scraping

```yaml
# prometheus.yml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: "stockgenie"
    metrics_path: "/health/metrics"
    static_configs:
      - targets: ["localhost:8000"]
```

### Grafana Dashboard

Create dashboard with panels:

1. **CPU Usage** - Graph, 1-hour window
2. **Memory Usage** - Gauge, threshold at 85%
3. **Disk Usage** - Gauge, threshold at 90%
4. **Response Time** - Heatmap, percentiles (p50, p95, p99)
5. **Error Rate** - Counter, threshold at 1%
6. **Uptime** - Stat, format as days/hours
7. **Health Status** - Stat, color-coded (green/yellow/red)

---

## 3. Logging

### Log Levels (Dev vs Prod)

**Development**:

```
DEBUG   - Detailed execution flow
INFO    - General informational
WARNING - Potential issues
ERROR   - Error conditions
```

**Production**:

```
INFO    - Application events
WARNING - Potential issues
ERROR   - Error conditions
CRITICAL - System failures
```

### Log Format

```
[2026-04-06 14:23:45.123] [INFO] [stockgenie.training] - Training started for AAPL (epoch 1/50)
[2026-04-06 14:23:46.456] [ERROR] [stockgenie.http] - Request failed: POST /train_robust (500)
[2026-04-06 14:23:47.789] [WARNING] [stockgenie.database] - Slow query (245ms): SELECT * FROM predictions
```

### Log Aggregation

**Docker Logs**:

```bash
# View container logs
docker logs stockgenie-prod -f

# Get today's logs
docker logs stockgenie-prod --since 24h
```

**Kubernetes Logs**:

```bash
# View pod logs
kubectl logs deployment/stockgenie -f

# Previous instance
kubectl logs deployment/stockgenie --previous

# All pods
kubectl logs --selector=app=stockgenie -f
```

**Local File Logs**:

```bash
# Watch logs
tail -f logs/stockgenie.log

# Search for errors
grep ERROR logs/stockgenie.log

# Get stats
grep -c ERROR logs/stockgenie.log
```

### Log Streaming to Central Service

**AWS CloudWatch**:

```bash
# Install CloudWatch agent
aws logs create-log-group --log-group-name /stockgenie/prod

# Stream logs
tail -f logs/stockgenie.log | aws logs put-log-events \
  --log-group-name /stockgenie/prod \
  --log-stream-name app-server-1
```

**ELK Stack**:

```yaml
# filebeat.yml
filebeat.inputs:
  - type: log
    enabled: true
    paths:
      - logs/stockgenie.log
    fields:
      service: stockgenie
      env: production

output.elasticsearch:
  hosts: ["elasticsearch:9200"]
```

**Datadog**:

```bash
# Configure agent
echo "logs:
  - type: file
    path: /app/logs/stockgenie.log
    service: stockgenie
    source: python
    env: prod" >> /etc/datadog-agent/datadog.yaml
```

### Error Log Analysis

```bash
# Count errors by type
grep "ERROR" logs/stockgenie.log | awk '{print $NF}' | sort | uniq -c | sort -rn

# Find slow endpoints
grep "took" logs/stockgenie.log | awk -F'took ' '{print $2}' | sort -n | tail -10

# Track training failures
grep "training error" logs/stockgenie.log | tail -20
```

---

## 4. Frontend Error Tracking

### Error Logger Dashboard

Access error logs at: `/logs/errors` (backend endpoint)

Example query:

```bash
curl -H "X-API-Key: monitoring-key" \
  https://api.stockgenie.com/logs/errors?limit=100&hours=24
```

### Common Frontend Errors to Monitor

1. **Network Errors** - API unreachable
2. **CORS Errors** - Cross-origin blocked
3. **Component Errors** - React component crash
4. **Async Errors** - Promise rejection
5. **Storage Errors** - localStorage quota exceeded
6. **Performance** - Slow component rendering

### Frontend Error Monitoring Tool

Using Sentry (optional but recommended):

```typescript
// src/main.tsx
import * as Sentry from "@sentry/react";

Sentry.init({
  dsn: "https://key@sentry.io/project",
  environment: "production",
  tracesSampleRate: 0.1,
});

// All errors automatically captured
```

---

## 5. Alerting Rules

### CPU Alert

**Condition**: CPU > 80% for 5 minutes  
**Action**: Page on-call engineer

```yaml
alert: HighCPU
  expr: cpu_percent > 80
  for: 5m
  annotations:
    summary: "High CPU usage"
    description: "CPU at {{ $value }}%"
```

### Memory Alert

**Condition**: Memory > 85% for 10 minutes  
**Action**: Send notification

```yaml
alert: HighMemory
  expr: memory_percent > 85
  for: 10m
  annotations:
    summary: "High memory usage"
    description: "Memory at {{ $value }}%"
```

### Disk Alert

**Condition**: Disk < 10GB  
**Action**: Critical alert, page on-call

```yaml
alert: LowDiskSpace
  expr: disk_free_gb < 10
  for: 1m
  annotations:
    summary: "Low disk space"
    description: "{{ $value }}GB free"
```

### Health Check Alert

**Condition**: Health endpoint returns 503  
**Action**: Page team immediately

```yaml
alert: ServiceUnhealthy
  expr: health_status == "unhealthy"
  for: 1m
  annotations:
    summary: "Service unhealthy"
    description: "Service is not operational"
```

### Error Rate Alert

**Condition**: Error rate > 5% for 5 minutes  
**Action**: Send notification

```yaml
alert: HighErrorRate
  expr: error_rate > 0.05
  for: 5m
  annotations:
    summary: "High error rate"
    description: "Error rate at {{ $value }}"
```

### Response Time Alert

**Condition**: p99 response time > 5 seconds  
**Action**: Send notification

```yaml
alert: SlowResponses
  expr: response_time_p99 > 5000
  for: 10m
  annotations:
    summary: "Slow API responses"
    description: "p99 at {{ $value }}ms"
```

---

## 6. Monitoring Dashboards

### Key Metrics Dashboard

```
┌────────────────────────────────────────────────────┐
│                   Service Status                    │
├────────────────────────────────────────────────────┤
│                                                     │
│  Health: ●●●● Healthy    Uptime: 45 days 12h      │
│                                                     │
│  ┌─────────────────┬─────────────────────────┐     │
│  │  CPU: 45%       │  Memory: 62%            │     │
│  │  [████░░░░░]    │  [██████░░░░░░]         │     │
│  └─────────────────┴─────────────────────────┘     │
│                                                     │
│  ┌─────────────────┬─────────────────────────┐     │
│  │  Disk: 65%      │  Response Time (p99)    │     │
│  │  [██████░░░░░]  │  ├─ 1.2s (last hour)   │     │
│  │  125GB free     │  └─ 1.5s (last day)    │     │
│  └─────────────────┴─────────────────────────┘     │
│                                                     │
│  ┌─────────────────┬─────────────────────────┐     │
│  │  Error Rate     │  Requests/min            │     │
│  │  0.2%           │  1,234                  │     │
│  │  ▁▁▁▂▁▁▂▁▃▁▂▁▁  │  ▂▃▂▂▃▅▄▃▂▂▃▄▂▃▂▄      │     │
│  └─────────────────┴─────────────────────────┘     │
│                                                     │
└────────────────────────────────────────────────────┘
```

### Training Dashboard

```
┌────────────────────────────────────────────────────┐
│              Model Training Status                  │
├────────────────────────────────────────────────────┤
│                                                     │
│  Active Trainings: 3                               │
│                                                     │
│  AAPL:  ████████░░ 80% (25/50 epochs)             │
│  MSFT:  ██░░░░░░░░ 20% (5/50 epochs)              │
│  NVDA:  ██████░░░░ 60% (15/50 epochs)             │
│                                                     │
│  Completed Today: 2                                │
│  Failed Today: 1                                   │
│                                                     │
│  Avg Training Time: 45 minutes                     │
│  Avg Validation RMSE: 2.34                         │
│                                                     │
└────────────────────────────────────────────────────┘
```

---

## 7. Incident Response

### On-Call Procedure

1. **Alert Fired** → Page on-call engineer
2. **Acknowledge** → Respond to alert within 5 minutes
3. **Investigate** → Check logs and metrics
4. **Assess** → Determine severity and impact
5. **Mitigate** → Apply quick fix or workaround
6. **Resolve** → Apply permanent fix
7. **Document** → Incident report and lessons learned

### Common Issues & Resolution

**Issue**: Service returns 503  
**Investigation**:

```bash
# Check health
curl https://api.stockgenie.com/health/detailed

# Check logs
tail -100 logs/stockgenie.log | grep ERROR

# Check resources
curl https://api.stockgenie.com/health/metrics
```

**Resolution**:

- If database down: Restart database
- If out of memory: Restart service or scale up
- If disk full: Archive logs and clean up

**Issue**: High error rate  
**Investigation**:

```bash
# Check error rate
grep "ERROR" logs/stockgenie.log | wc -l

# Pattern analysis
grep "ERROR" logs/stockgenie.log | grep -o "Error: [^:]+" | sort | uniq -c | sort -rn
```

**Resolution**:

- If recent deployment: Rollback
- If database issue: Check and repair
- If quota/rate limit: Adjust configuration

**Issue**: Slow responses  
**Investigation**:

```bash
# Check slow queries
grep "took" logs/stockgenie.log | awk '$NF > 1000 {print}' | tail -20

# Check database connections
curl https://api.stockgenie.com/health/detailed | grep -i database
```

**Resolution**:

- Analyze slow queries and optimize
- Add database indexes
- Scale database resources
- Implement caching

---

## 8. Performance Baselines

### Expected Metrics (Production)

| Metric              | Target | Warning | Critical |
| ------------------- | ------ | ------- | -------- |
| CPU                 | <50%   | >70%    | >85%     |
| Memory              | <60%   | >75%    | >90%     |
| Disk                | <70%   | >80%    | >95%     |
| Response Time (p99) | <1s    | >2s     | >5s      |
| Error Rate          | <0.1%  | >0.5%   | >1%      |
| Uptime              | >99.9% | >99.5%  | <99%     |
| Health Score        | 100%   | >95%    | <95%     |

### Benchmarking

Run initial benchmarks after deployment:

```bash
# Load test (100 concurrent users, 5 min duration)
ab -n 10000 -c 100 -t 300 https://api.stockgenie.com/health

# Expected: <20ms response time, 0% errors

# Training endpoint
ab -n 1000 -c 10 -t 300 -H "X-API-Key: test" \
  https://api.stockgenie.com/train_robust?symbol=AAPL

# Expected: <50ms response time (start only)
```

---

## 9. Logging Retention

### Log Archival Strategy

```
logs/stockgenie.log
  ↓ (100MB or daily)
logs/stockgenie.log.1 (7 days)
logs/stockgenie.log.2 (14 days)
logs/stockgenie.log.3 (30 days)
archive/stockgenie-2026-04.tar.gz (1 year)
```

### Search Logs Efficiently

```bash
# Most recent errors
grep ERROR logs/stockgenie.log | tail -20

# Errors in last hour
grep "$(date -d '1 hour ago' '+%H')" logs/stockgenie.log | grep ERROR

# Search across all logs
zgrep -h "pattern" logs/*.log.*.gz | head -100

# Count log entries per hour
cat logs/stockgenie.log | awk '{print $1}' | uniq -c

# Top errors
grep ERROR logs/stockgenie.log | awk -F': ' '{print $2}' | sort | uniq -c | sort -rn | head -10
```

---

## 10. Maintenance Windows

### Planned Maintenance

**Weekly (Tuesday 2am UTC)**:

- Log rotation
- Database maintenance
- Dependency updates (non-critical)

**Monthly (First Sunday 2am UTC)**:

- Full system health check
- Performance optimization review
- Security updates

**Quarterly (First week)**:

- Disaster recovery drill
- Capacity planning review
- Architecture review

---

## Monitoring Checklist

- [ ] Health endpoints tested and responding
- [ ] Load balancer health check configured
- [ ] Metrics collection enabled
- [ ] Monitoring dashboard created
- [ ] Alert rules defined and tested
- [ ] On-call rotation configured
- [ ] Incident response plan documented
- [ ] Log aggregation setup
- [ ] Performance baselines established
- [ ] Runbooks created for common issues

**Status**: Production monitoring **operational** ✓
