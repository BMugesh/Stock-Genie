"""
FastAPI Security Middleware

Implements HTTPS enforcement, rate limiting, CORS, and API key validation.
"""

import time
import hashlib
from typing import Callable, Dict, Optional
from fastapi import FastAPI, Request, Response, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from config.environment import get_config, SecurityConfig
from config.logging import LoggerSetup, RequestLogger, ErrorLogger


logger = LoggerSetup.get_logger("stockgenie.middleware")


class HTTPSRedirectMiddleware:
    """Redirect HTTP to HTTPS in production"""
    
    def __init__(self, app: FastAPI, https_only: bool = False):
        self.app = app
        self.https_only = https_only
    
    async def __call__(self, request: Request, call_next: Callable) -> Response:
        if self.https_only and request.url.scheme == "http":
            # Redirect to HTTPS
            https_url = request.url.replace(scheme="https")
            return JSONResponse(
                status_code=status.HTTP_308_PERMANENT_REDIRECT,
                content={"detail": f"Redirect to {https_url}"}
            )
        
        response = await call_next(request)
        
        # Add security headers
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        
        return response


class APIKeyMiddleware:
    """Validate API key for protected endpoints"""
    
    def __init__(self, app: FastAPI, require_api_key: bool = False, header_name: str = "X-API-Key"):
        self.app = app
        self.require_api_key = require_api_key
        self.header_name = header_name
        self.valid_keys = self._load_api_keys()
    
    @staticmethod
    def _load_api_keys() -> set:
        """Load valid API keys from environment (comma-separated)"""
        import os
        keys_str = os.getenv("STOCKGENIE_API_KEYS", "")
        return {k.strip() for k in keys_str.split(",") if k.strip()}
    
    async def __call__(self, request: Request, call_next: Callable) -> Response:
        # Skip key validation for health/public endpoints
        if request.url.path in ["/health", "/docs", "/openapi.json", "/redoc"]:
            return await call_next(request)
        
        if self.require_api_key:
            api_key = request.headers.get(self.header_name)
            
            if not api_key:
                logger.warning(f"Request without API key: {request.method} {request.url.path}")
                return JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={"detail": "Missing API key"}
                )
            
            if api_key not in self.valid_keys:
                logger.warning(f"Invalid API key attempt: {request.method} {request.url.path}")
                return JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={"detail": "Invalid API key"}
                )
        
        return await call_next(request)


class RequestLoggingMiddleware:
    """Log all requests and responses"""
    
    def __init__(self, app: FastAPI):
        self.app = app
    
    async def __call__(self, request: Request, call_next: Callable) -> Response:
        # Skip logging for health checks
        if request.url.path == "/health":
            return await call_next(request)
        
        # Record start time
        start_time = time.time()
        
        try:
            response = await call_next(request)
            duration_ms = (time.time() - start_time) * 1000
            
            # Log request
            RequestLogger.log_request(
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_ms=duration_ms
            )
            
            # Add performance header
            response.headers["X-Process-Time"] = str(duration_ms)
            
            return response
        
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            ErrorLogger.log_error(
                error=e,
                context=f"Request {request.method} {request.url.path}"
            )
            raise


class RateLimitingSetup:
    """Configure rate limiting"""
    
    @staticmethod
    def setup(app: FastAPI, config: SecurityConfig) -> Limiter:
        """
        Setup rate limiting on FastAPI app
        
        Args:
            app: FastAPI application
            config: Security configuration
        
        Returns:
            Limiter: Configured rate limiter
        """
        if not config.rate_limit_enabled:
            logger.info("Rate limiting disabled")
            # Return a no-op limiter
            return Limiter(key_func=get_remote_address)
        
        limiter = Limiter(key_func=get_remote_address)
        app.state.limiter = limiter
        
        # Add exception handler
        @app.exception_handler(RateLimitExceeded)
        async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded):
            logger.warning(f"Rate limit exceeded: {request.client.host} {request.url.path}")
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded. Too many requests."}
            )
        
        logger.info(
            f"Rate limiting enabled: {config.rate_limit_per_minute}/min, "
            f"burst: {config.rate_limit_burst}"
        )
        
        return limiter


class CORSSetup:
    """Configure CORS"""
    
    @staticmethod
    def setup(app: FastAPI, config: SecurityConfig):
        """
        Setup CORS middleware
        
        Args:
            app: FastAPI application
            config: Security configuration
        """
        app.add_middleware(
            CORSMiddleware,
            allow_origins=config.cors_origins,
            allow_credentials=config.allow_credentials,
            allow_methods=config.allow_methods,
            allow_headers=config.allow_headers,
            max_age=3600,
        )
        
        logger.info(f"CORS configured: origins={config.cors_origins}")


class TrustedHostSetup:
    """Configure trusted hosts (CSRF protection)"""
    
    @staticmethod
    def setup(app: FastAPI):
        """
        Setup trusted host middleware
        
        Args:
            app: FastAPI application
        """
        allowed_hosts = [
            "localhost",
            "127.0.0.1",
            "*.stockgenie.local",
            "*.stockgenie.com",
        ]
        
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=allowed_hosts
        )
        
        logger.info(f"Trusted hosts configured: {allowed_hosts}")


def setup_security_middleware(app: FastAPI):
    """
    Setup all security middleware for FastAPI
    
    Args:
        app: FastAPI application
    """
    config = get_config()
    
    logger.info(f"Setting up security middleware for {config.env.value} environment")
    
    # 1. CORS
    CORSSetup.setup(app, config.security)
    
    # 2. Trusted hosts
    TrustedHostSetup.setup(app)
    
    # 3. HTTPS redirect (applied in reverse order due to middleware stack)
    app.add_middleware(
        HTTPSRedirectMiddleware.__call__,
        https_only=config.security.https_only
    )
    
    # 4. API key validation
    app.add_middleware(
        APIKeyMiddleware.__call__,
        require_api_key=config.security.require_api_key,
        header_name=config.security.api_key_header
    )
    
    # 5. Request logging
    app.add_middleware(RequestLoggingMiddleware)
    
    # 6. Rate limiting
    rate_limiter = RateLimitingSetup.setup(app, config.security)
    
    logger.info("Security middleware setup complete")
    
    return rate_limiter
