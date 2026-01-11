"""Circuit breaker configuration module."""

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class CircuitBreakerConfig:
    """Configuration for circuit breakers.
    
    This configuration can be loaded from environment variables with
    per-service overrides or use safe default values.
    """
    
    # Failure threshold before opening circuit
    failure_threshold: int = 5
    
    # Time window for counting failures (seconds)
    failure_window: int = 60
    
    # Timeout for service calls (seconds)
    timeout_seconds: float = 5.0
    
    # Recovery timeout before half-open (seconds)
    recovery_timeout: int = 30
    
    # Number of successful calls needed to close from half-open
    success_threshold: int = 3
    
    # Maximum retry attempts
    max_retries: int = 3
    
    # Initial retry delay (seconds)
    retry_delay: float = 0.1
    
    # Maximum retry delay (seconds)
    max_retry_delay: float = 2.0
    
    # Exponential backoff multiplier
    backoff_multiplier: float = 2.0
    
    @classmethod
    def from_env(cls, service_name: str = "") -> 'CircuitBreakerConfig':
        """Load configuration from environment variables.
        
        Environment variables follow the pattern:
        - CB_{SERVICE}_FAILURE_THRESHOLD
        - CB_{SERVICE}_TIMEOUT_SECONDS
        - CB_{SERVICE}_RECOVERY_TIMEOUT
        - CB_{SERVICE}_MAX_RETRIES
        
        If service_name is provided, it will look for service-specific
        configuration first, then fall back to global CB_* variables,
        and finally to default values.
        
        Args:
            service_name: Optional service name for per-service configuration
                         (e.g., "RESUME", "AGENT", "MATCHING", "JOB")
        
        Returns:
            CircuitBreakerConfig instance with loaded or default values
        """
        # Helper function to get env var with fallback
        def get_env_int(key: str, default: int) -> int:
            """Get integer from environment with validation."""
            value = os.environ.get(key)
            if value is None:
                return default
            try:
                parsed = int(value)
                # Validate positive values
                if parsed <= 0:
                    print(f"Warning: {key}={value} is invalid (must be > 0), using default: {default}")
                    return default
                return parsed
            except ValueError:
                print(f"Warning: {key}={value} is not a valid integer, using default: {default}")
                return default
        
        def get_env_float(key: str, default: float) -> float:
            """Get float from environment with validation."""
            value = os.environ.get(key)
            if value is None:
                return default
            try:
                parsed = float(value)
                # Validate positive values
                if parsed <= 0:
                    print(f"Warning: {key}={value} is invalid (must be > 0), using default: {default}")
                    return default
                return parsed
            except ValueError:
                print(f"Warning: {key}={value} is not a valid float, using default: {default}")
                return default
        
        # Build key prefixes
        service_prefix = f"CB_{service_name.upper()}_" if service_name else ""
        global_prefix = "CB_"
        
        # Load configuration with fallback chain: service-specific -> global -> default
        def get_config_value(param_name: str, default, parser):
            """Get config value with service-specific and global fallback."""
            if service_name:
                service_key = f"{service_prefix}{param_name}"
                if service_key in os.environ:
                    return parser(service_key, default)
            
            global_key = f"{global_prefix}{param_name}"
            return parser(global_key, default)
        
        return cls(
            failure_threshold=get_config_value("FAILURE_THRESHOLD", 5, get_env_int),
            failure_window=get_config_value("FAILURE_WINDOW", 60, get_env_int),
            timeout_seconds=get_config_value("TIMEOUT_SECONDS", 5.0, get_env_float),
            recovery_timeout=get_config_value("RECOVERY_TIMEOUT", 30, get_env_int),
            success_threshold=get_config_value("SUCCESS_THRESHOLD", 3, get_env_int),
            max_retries=get_config_value("MAX_RETRIES", 3, get_env_int),
            retry_delay=get_config_value("RETRY_DELAY", 0.1, get_env_float),
            max_retry_delay=get_config_value("MAX_RETRY_DELAY", 2.0, get_env_float),
            backoff_multiplier=get_config_value("BACKOFF_MULTIPLIER", 2.0, get_env_float),
        )
    
    def validate(self) -> bool:
        """Validate configuration values.
        
        Returns:
            True if configuration is valid, False otherwise
        """
        if self.failure_threshold <= 0:
            return False
        if self.failure_window <= 0:
            return False
        if self.timeout_seconds <= 0:
            return False
        if self.recovery_timeout <= 0:
            return False
        if self.success_threshold <= 0:
            return False
        if self.max_retries < 0:
            return False
        if self.retry_delay <= 0:
            return False
        if self.max_retry_delay <= 0:
            return False
        if self.backoff_multiplier <= 1.0:
            return False
        if self.retry_delay > self.max_retry_delay:
            return False
        return True
