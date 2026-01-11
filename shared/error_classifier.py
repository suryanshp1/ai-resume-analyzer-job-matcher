"""Error classification for gRPC errors.

This module provides utilities to classify gRPC errors and determine
whether they should trigger retries or circuit breaker state changes.
"""

import grpc
from typing import Union
from shared.error_types import ErrorType


class GrpcErrorClassifier:
    """Classifies gRPC errors for circuit breaker and retry decisions.
    
    This classifier maps gRPC status codes to ErrorType categories and
    determines whether errors are retriable.
    """
    
    # Mapping of gRPC status codes to error types
    _STATUS_CODE_MAPPING = {
        # Transient errors - temporary issues that may resolve
        grpc.StatusCode.UNAVAILABLE: ErrorType.UNAVAILABLE,
        grpc.StatusCode.DEADLINE_EXCEEDED: ErrorType.TIMEOUT,
        grpc.StatusCode.RESOURCE_EXHAUSTED: ErrorType.TRANSIENT,
        grpc.StatusCode.ABORTED: ErrorType.TRANSIENT,
        
        # Client errors - invalid requests, not retriable
        grpc.StatusCode.INVALID_ARGUMENT: ErrorType.CLIENT_ERROR,
        grpc.StatusCode.NOT_FOUND: ErrorType.CLIENT_ERROR,
        grpc.StatusCode.ALREADY_EXISTS: ErrorType.CLIENT_ERROR,
        grpc.StatusCode.PERMISSION_DENIED: ErrorType.CLIENT_ERROR,
        grpc.StatusCode.UNAUTHENTICATED: ErrorType.CLIENT_ERROR,
        grpc.StatusCode.FAILED_PRECONDITION: ErrorType.CLIENT_ERROR,
        grpc.StatusCode.OUT_OF_RANGE: ErrorType.CLIENT_ERROR,
        grpc.StatusCode.UNIMPLEMENTED: ErrorType.CLIENT_ERROR,
        
        # Server errors - internal issues, may be retriable
        grpc.StatusCode.INTERNAL: ErrorType.SERVER_ERROR,
        grpc.StatusCode.UNKNOWN: ErrorType.UNKNOWN,
        grpc.StatusCode.DATA_LOSS: ErrorType.SERVER_ERROR,
        
        # Other
        grpc.StatusCode.CANCELLED: ErrorType.TRANSIENT,
    }
    
    # Error types that should trigger retries
    _RETRIABLE_ERROR_TYPES = {
        ErrorType.TRANSIENT,
        ErrorType.TIMEOUT,
        ErrorType.UNAVAILABLE,
        ErrorType.SERVER_ERROR,
    }
    
    @classmethod
    def classify_error(cls, error: Exception) -> ErrorType:
        """Classify an error for circuit breaker decision.
        
        Maps exceptions to ErrorType categories. Handles gRPC-specific
        errors as well as general Python exceptions.
        
        Args:
            error: The exception to classify
        
        Returns:
            ErrorType classification of the error
        """
        # Handle gRPC errors
        if isinstance(error, grpc.RpcError):
            status_code = error.code()
            return cls._STATUS_CODE_MAPPING.get(status_code, ErrorType.UNKNOWN)
        
        # Handle timeout errors
        if isinstance(error, TimeoutError):
            return ErrorType.TIMEOUT
        
        # Handle connection errors
        if isinstance(error, (ConnectionError, ConnectionRefusedError, ConnectionResetError)):
            return ErrorType.UNAVAILABLE
        
        # Default to unknown for other exceptions
        return ErrorType.UNKNOWN
    
    @classmethod
    def is_retriable_error(cls, error: Exception) -> bool:
        """Determine if an error should trigger a retry.
        
        Only transient errors (temporary failures) should be retried.
        Client errors (invalid requests) should not be retried.
        
        Args:
            error: The exception to check
        
        Returns:
            True if the error should trigger a retry, False otherwise
        """
        error_type = cls.classify_error(error)
        return error_type in cls._RETRIABLE_ERROR_TYPES
    
    @classmethod
    def should_count_as_failure(cls, error: Exception) -> bool:
        """Determine if an error should count toward circuit breaker failure threshold.
        
        Client errors (4xx-style) typically shouldn't count as failures since
        they indicate problems with the request, not the service health.
        
        Args:
            error: The exception to check
        
        Returns:
            True if the error should count as a failure, False otherwise
        """
        error_type = cls.classify_error(error)
        # Client errors don't indicate service health issues
        return error_type != ErrorType.CLIENT_ERROR
