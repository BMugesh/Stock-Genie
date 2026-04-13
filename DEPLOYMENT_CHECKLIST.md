# 📋 Production Deployment Checklist

Complete this checklist before deploying to production.

**Estimated Time**: 2-3 hours  
**Risk Level**: Medium (requires careful execution)

---

## Phase 1: Pre-Deployment Validation

### Code Quality

- [ ] Run all tests: `pytest tests/ -v`
- [ ] Code review completed (2+ approvals)
- [ ] No merge conflicts
- [ ] No debug statements or console.logs left
- [ ] Linting passed: `pylint api/` and `black --check .`
- [ ] Type checking: `mypy api/`
- [ ] Frontend build succeeds: `npm run build`

### Configuration

- [ ] Environment variables defined in `.env.prod`
- [ ] All required variables present (check against `.env.example`)
- [ ] Sensitive values not committed to git
- [ ] `.env.prod` has correct permissions: `chmod 600 .env.prod`
- [ ] Configuration validated: `python config/environment.py`

### Dependencies

- [ ] All dependencies listed in `requirements.txt`
- [ ] No circular dependencies
- [ ] No deprecated packages
- [ ] Dependency scan passed: `pip check`
- [ ] Frontend dependencies: `npm audit` shows no critical issues

---

## Phase 2: Security Setup

### HTTPS/Certificate

- [ ] SSL certificate obtained and valid
- [ ] Certificate not self-signed (unless staging)
- [ ] Certificate expiry date known and reminder set
- [ ] Private key stored securely
- [ ] HTTPS enforced in configuration
- [ ] HSTS headers configured
- [ ] Mix-content blocked (no HTTP resources on HTTPS)

### API Security

- [ ] API keys generated: `python -c "import secrets; print(secrets.token_urlsafe(32))"`
- [ ] API keys stored in `STOCKGENIE_API_KEYS` env variable
- [ ] API key required in production: `STOCKGENIE_API_KEY_REQUIRED=true`
- [ ] API key rotation policy defined
- [ ] Rate limiting configured: `STOCKGENIE_RATE_LIMIT_ENABLED=true`
- [ ] Rate limit appropriately set (recommend 30/min for prod)

### CORS Configuration

- [ ] CORS origins restricted to known domains
- [ ] Wildcard origins removed (no `*` in production)
- [ ] Example: `STOCKGENIE_CORS_ORIGINS=https://stockgenie.com,https://app.stockgenie.com`
- [ ] Credentials CORS enabled if needed
- [ ] CORS preflight tested

### Authentication

- [ ] User authentication implemented (if applicable)
- [ ] Passwords hashed (bcrypt/argon2)
- [ ] Session management secure
- [ ] JWT tokens expire appropriately
- [ ] Password reset flow tested
- [ ] MFA enabled for admin accounts

### Data Protection

- [ ] Sensitive data encrypted at rest
- [ ] Sensitive data encrypted in transit (TLS)
- [ ] Database passwords not in code
- [ ] API keys not exposed in logs
- [ ] PII handling compliant with regulations
- [ ] User data deletion procedure defined

---

## Phase 3: Logging & Monitoring Setup

### Backend Logging

- [ ] Logging configured: `STOCKGENIE_LOG_LEVEL=WARNING` (prod should be INFO or WARNING)
- [ ] File logging enabled: `STOCKGENIE_LOG_TO_FILE=true`
- [ ] Log rotation configured (100MB max size)
- [ ] Log format includes timestamp and context
- [ ] Error logging to file: `STOCKGENIE_LOG_ERRORS_TO_FILE=true`
- [ ] Logs directory writable and persisted
- [ ] Log files not included in git (check .gitignore)

### Frontend Error Logging

- [ ] Error logger initialized in app startup
- [ ] Error logging endpoint: `POST /logs/errors` working
- [ ] Frontend captures unhandled exceptions
- [ ] Frontend captures unhandled promise rejections
- [ ] Error logging doesn't block user interactions
- [ ] Sensitive data excluded from error logs
- [ ] Error batching configured (default: 10 errors or 30 seconds)

### Health Monitoring

- [ ] GET `/health` endpoint responding (200 or 503)
- [ ] GET `/health/ready` for kubernetes
- [ ] GET `/health/live` for kubernetes
- [ ] GET `/health/detailed` for diagnostics
- [ ] GET `/health/metrics` for system metrics
- [ ] GET `/health/info` for service information
- [ ] Health check interval reasonable (30-60 seconds)
- [ ] Health checks exempted from rate limiting

### Monitoring Integration

- [ ] Prometheus metrics endpoint configured (if using Prometheus)
- [ ] Monitoring dashboard created
- [ ] Alert rules defined (CPU, memory, disk, error rate)
- [ ] Notification channels configured (email, Slack, PagerDuty)
- [ ] Alert thresholds tested
- [ ] Alert fatigue minimized (no too-frequent alerts)

### Error Tracking (if using Sentry)

- [ ] Sentry project created
- [ ] SENTRY_DSN configured
- [ ] Backend error tracking working: `STOCKGENIE_MONITORING_TRACK_ERRORS=true`
- [ ] Frontend error tracking working
- [ ] Sensitive data filters applied (to avoid logging PII)
- [ ] Performance monitoring enabled (if desired)
- [ ] Team notified of critical errors

---

## Phase 4: Database Setup

### Database Selection

- [ ] Database type selected (PostgreSQL recommended for prod)
- [ ] Database server provisioned and secured
- [ ] Database user created with limited permissions
- [ ] Database connection string secure (not in code)
- [ ] STOCKGENIE_DB_URL configured

### Database Configuration

- [ ] Connection pooling configured (pool_size=20 recommended)
- [ ] Connection timeout appropriate
- [ ] SSL required for database connections
- [ ] Database version compatible
- [ ] Timezone set to UTC

### Database Migration

- [ ] Migration scripts tested in staging
- [ ] Backup taken before migration
- [ ] Migration dry-run successful
- [ ] Rollback plan documented
- [ ] Database schema valid: `python -c "from api.services.health_monitor import DatabaseHealthChecker; print(DatabaseHealthChecker.check())"`

### Database Backup

- [ ] Backup strategy defined
- [ ] Full backup created before deployment
- [ ] Incremental backup configured
- [ ] Backup retention policy set (30 days minimum)
- [ ] Backup location tested and accessible
- [ ] Restore procedure documented and tested
- [ ] Backup monitoring configured

---

## Phase 5: Infrastructure Setup

### Server Configuration

- [ ] Server provisioned (EC2, VPS, K8s, etc.)
- [ ] OS hardened (security patches applied)
- [ ] Firewall configured (only necessary ports open)
- [ ] SSH access restricted to known IPs
- [ ] SSH key-based auth (no passwords)
- [ ] SSH key rotation policy defined
- [ ] Server resources adequate (CPU, RAM, disk)

### Load Balancer / Reverse Proxy

- [ ] Load balancer/reverse proxy configured (nginx, HAProxy, etc.)
- [ ] SSL termination configured
- [ ] Health check path configured: `/health`
- [ ] Health check interval appropriate (30 seconds)
- [ ] Unhealthy instance removal configured
- [ ] Load balancing algorithm chosen (round-robin, least connections)
- [ ] Connection timeout appropriate

### Network Security

- [ ] VPC/network configured (if cloud)
- [ ] Security groups configured (AWS)
- [ ] Network ACLs configured
- [ ] DDoS protection enabled (if available)
- [ ] WAF rules configured (Web Application Firewall)
- [ ] Internal communication encrypted
- [ ] Database not exposed to internet

### DNS

- [ ] DNS records created (`A`, `CNAME`, `MX` as needed)
- [ ] DNS propagated globally (test with `dig` or `nslookup`)
- [ ] DNSSEC enabled (if supported)
- [ ] DNS failover configured (if applicable)

---

## Phase 6: Container/Deployment Configuration

### Docker

- [ ] Dockerfile created and tested
- [ ] Multi-stage build for smaller image
- [ ] Non-root user in container
- [ ] Secrets not baked into image
- [ ] Image scanned for vulnerabilities: `trivy image stockgenie:latest`
- [ ] Image tagged with version: `stockgenie:1.0.0`
- [ ] Image published to registry

### Kubernetes (if using)

- [ ] Namespace created
- [ ] Deployment YAML configured
- [ ] Service YAML configured (LoadBalancer or ClusterIP)
- [ ] Ingress YAML configured (with TLS)
- [ ] ConfigMap created for configuration
- [ ] Secrets created for sensitive data
- [ ] Resource requests/limits set
- [ ] Replica count set appropriately (3+ for HA)
- [ ] Rolling update strategy configured
- [ ] Health checks configured (livenessProbe, readinessProbe)
- [ ] Persistence Volumes configured (if needed)

### Environment Management

- [ ] Dev/staging/prod clusters separate (if using K8s)
- [ ] Resource quotas configured
- [ ] Network policies configured
- [ ] Service mesh (if using)

---

## Phase 7: Frontend Deployment

### Build Optimization

- [ ] Production build created: `npm run build`
- [ ] Build size analyzed
- [ ] No source maps in production build
- [ ] Minification and compression enabled
- [ ] Code splitting configured
- [ ] Lazy loading implemented for routes
- [ ] Environment variables set correctly: `VITE_ENV=production`

### CDN/Static Hosting

- [ ] CDN configured (CloudFront, Cloudflare, etc.)
- [ ] Cache headers configured
- [ ] Cache invalidation plan documented
- [ ] Static assets cached (images, JS, CSS)
- [ ] HTML not cached (or no-cache, must-revalidate)
- [ ] Gzip compression enabled
- [ ] Brotli compression enabled (if supported)

### API Integration

- [ ] API base URL points to production: `VITE_API_URL=https://api.stockgenie.com`
- [ ] API calls use proper error handling
- [ ] API timeout appropriate (30 seconds)
- [ ] API retry logic implemented
- [ ] API key sent in headers (if required)
- [ ] CORS working with production API

---

## Phase 8: Testing

### Smoke Tests

- [ ] Service health check passes: `curl https://api.stockgenie.com/health`
- [ ] API responds to requests
- [ ] Database queries working
- [ ] Frontend loads and renders
- [ ] Basic functionality works (no 500 errors)

### Security Tests

- [ ] SSL certificate valid: `openssl s_client -connect api.stockgenie.com:443`
- [ ] HTTPS enforced (HTTP redirects to HTTPS)
- [ ] HSTS header present: `curl -I https://api.stockgenie.com | grep Strict-Transport`
- [ ] Security headers present (X-Frame-Options, X-Content-Type-Options)
- [ ] XSS protection enabled
- [ ] CSRF protection enabled
- [ ] Rate limiting working: `for i in {1..100}; do curl -I https://api.stockgenie.com; done`
- [ ] API key validation working
- [ ] Invalid API key rejected: `curl -H "X-API-Key: invalid" https://api.stockgenie.com/train_robust`

### Load Tests

- [ ] Load test with 100 concurrent users
- [ ] Load test with 1000 requests/second
- [ ] Response times acceptable (<2 seconds p99)
- [ ] No memory leaks detected
- [ ] Database connections pooled efficiently

### Error Handling

- [ ] Error responses have proper HTTP status codes
- [ ] Error messages don't leak sensitive information
- [ ] 404 errors for unknown endpoints
- [ ] 500 errors logged and traceable
- [ ] Frontend gracefully handles errors (no blank pages)

### Logging and Monitoring

- [ ] Logs being written: `tail logs/stockgenie.log`
- [ ] Error logs captured: `grep ERROR logs/stockgenie.log`
- [ ] Health metrics being collected
- [ ] Monitoring dashboard populated
- [ ] Alerts configured and tested

---

## Phase 9: Deployment Execution

### Pre-Deployment

- [ ] Team notified of deployment window
- [ ] Deployment window planned (low-traffic time)
- [ ] Rollback plan documented
- [ ] Backup created
- [ ] On-call engineer available
- [ ] Deployment runbook reviewed

### Deployment

- [ ] Backend deployed
- [ ] Database migrations run: `alembic upgrade head`
- [ ] Health check passes
- [ ] Frontend deployed
- [ ] DNS/routing updated (if needed)
- [ ] Cache cleared (CDN, browser cache)
- [ ] Service fully operational

### Post-Deployment

- [ ] Monitor error logs for issues
- [ ] Monitor performance metrics
- [ ] Test critical user flows
- [ ] Check monitoring dashboards
- [ ] Verify all alerts functioning
- [ ] Team confirms deployment successful
- [ ] Deployment documented in change log

---

## Phase 10: Post-Deployment

### Immediate (Hour 1)

- [ ] Monitor error rate (should be <0.1%)
- [ ] Monitor response times (should be <2s p99)
- [ ] Monitor resource usage (CPU <50%, Memory <70%)
- [ ] Check user-reported issues
- [ ] Verify health endpoints functional
- [ ] Check log volume (normal?)

### Short-term (Day 1)

- [ ] Review and analyze logs for warnings
- [ ] Check for any alerts triggered
- [ ] Verify backup/restore process works
- [ ] Test key user flows end-to-end
- [ ] Get user feedback
- [ ] Document any issues

### Follow-up (Week 1)

- [ ] Performance analysis
- [ ] Security audit results
- [ ] User feedback review
- [ ] Metrics trending analysis
- [ ] Retrospective (what went well, what to improve)
- [ ] Update deployment procedures if needed

---

## Phase 11: Ongoing Maintenance

### Daily

- [ ] Check health status: `GET /health`
- [ ] Review error logs
- [ ] Monitor resource usage
- [ ] Check alerts (none should be firing regularly)

### Weekly

- [ ] Review performance metrics
- [ ] Check backup integrity
- [ ] Update dependencies (if critical)
- [ ] Security scan

### Monthly

- [ ] Full system test
- [ ] Capacity planning review
- [ ] Cost analysis
- [ ] Security updates
- [ ] Documentation updates

### Quarterly

- [ ] Disaster recovery drill
- [ ] Performance optimization
- [ ] Architecture review
- [ ] Security audit

---

## Rollback Plan

If critical issues occur:

1. **Identify** the issue in logs
2. **Assess** impact (data loss? users affected?)
3. **Decide** to rollback or fix forward
4. **Execute** rollback:

   ```bash
   # Revert code
   git revert <commit>

   # Rebuild and redeploy
   docker build -t stockgenie:latest .
   docker push stockgenie:latest

   # Update deployment
   kubectl rollout undo deployment/stockgenie

   # Verify
   curl https://api.stockgenie.com/health/detailed
   ```

5. **Communicate** status to team and users
6. **Investigate** root cause
7. **Fix** and redeploy

---

## Sign-Off

**Deployment Lead**: ******\_\_\_\_****** Date: **\_\_\_\_**

**Infrastructure**: ******\_\_\_\_****** Date: **\_\_\_\_**

**Security**: ******\_\_\_\_****** Date: **\_\_\_\_**

**QA**: ******\_\_\_\_****** Date: **\_\_\_\_**

---

## Resources

- [PRODUCTION_DEPLOYMENT_GUIDE.md](PRODUCTION_DEPLOYMENT_GUIDE.md) - Detailed guide
- [Environment Configuration](config/environment.py) - Configuration system
- [Security Middleware](api/middleware/security.py) - Security implementation
- [Health Monitoring](api/services/health_monitor.py) - Health checks
- [Logging Setup](config/logging.py) - Logging configuration

**🎉 Deployment Complete!**
