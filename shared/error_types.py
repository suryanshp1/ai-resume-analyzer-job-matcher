"""Error classification types for circuit breaker decisions.

This module defines error categories used to determine whether errors
should trigger circuit breaker state changes and whether operations
should be retried.
"""

from enum import Enum


class ErrorType(Enum):
    """Classification of errors for circuit breaker decisions.
    
    These error types help the circuit breaker and retry logic determine
    how to handle different failure scenarios:
    
    - TRANSIENT: Temporary failures that may succeed on retry
    - TIMEOUT: Request exceeded time limit
    - UNAVAILABLE: Service is not reachable or not ready
    - CLIENT_ERROR: Invalid request from client (4xx-style errors)
    - SERVER_ERROR: Internal server error (5xx-style errors)
    - UNKNOWN: Unclassified error type
    """
    
    TRANSIENT = "transient"      # Temporary, retriable errors
    TIMEOUT = "timeout"          # Request timeout
    UNAVAILABLE = "unavailable"  # Service unavailable
    CLIENT_ERROR = "client_error"  # 4xx errors, not retriable
    SERVER_ERROR = "server_error"  # 5xx errors, retriable
    UNKNOWN = "unknown"          # Unknown error type
