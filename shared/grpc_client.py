"""Resilient gRPC client wrapper with circuit breaker and retry logic.

This module provides a wrapper for gRPC clients that adds resilience patterns:
- Circuit breaker protection
- Automatic retries with exponential backoff
- Timeout enforcement
- Error classification
"""

import asyncio
import grpc
from typing import Any, Optional, Type
from aiobreaker import CircuitBreakerError

from shared.circuit_breaker import CircuitBreakerManager
from shared.circuit_breaker_config import CircuitBreakerConfig
from shared.error_classifier import GrpcErrorClassifier
from shared.error_types import ErrorType
from shared.retry_logic import RetryHandler


class ResilientGrpcClient:
    """Wraps gRPC clients with resilience patterns.
    
    This client provides:
    - Circuit breaker protection to prevent cascading failures
    - Automatic retries for transient errors
    - Timeout enforcement for all calls
    - Proper resource cleanup
    """
    
    def __init__(
        self,
        service_name: str,
        service_url: str,
        stub_class: Type,
        breaker_manager: CircuitBreakerManager,
        config: Optional[CircuitBreakerConfig] = None
    ):
        """Initialize resilient gRPC client.
        
        Args:
            service_name: Name of the service (e.g., "resume", "agent")
            service_url: gRPC service URL (e.g., "localhost:50051")
            stub_class: gRPC stub class for the service
            breaker_manager: Circuit breaker manager instance
            config: Optional configuration (will be loaded from env if not provided)
        """
        self.service_name = service_name.lower()
        self.service_url = service_url
        self.stub_class = stub_class
        self.breaker_manager = breaker_manager
        
        # Get or load configuration
        self.config = config or CircuitBreakerConfig.from_env(service_name.upper())
        
        # Get circuit breaker for this service
        self.circuit_breaker = breaker_manager.get_breaker(self.service_name)
        
        # Create retry handler
        self.retry_handler = RetryHandler(self.config)
        
        # gRPC channel and stub (lazy initialized)
        self._channel: Optional[grpc.aio.Channel] = None
        self._stub: Optional[Any] = None
    
    async def _get_stub(self) -> Any:
        """Get or create gRPC stub.
        
        Lazily initializes the gRPC channel and stub on first use.
        
        Returns:
            gRPC stub instance
        """
        if self._stub is None:
            self._channel = grpc.aio.insecure_channel(self.service_url)
            self._stub = self.stub_class(self._channel)
        return self._stub
    
    async def _close_channel(self) -> None:
        """Close the gRPC channel and clean up resources."""
        if self._channel is not None:
            await self._channel.close()
            self._channel = None
            self._stub = None
    
    async def call(
        self,
        method_name: str,
        request: Any,
        timeout: Optional[float] = None
    ) -> Any:
        """Make a resilient gRPC call with circuit breaker protection.
        
        This method wraps the gRPC call with:
        1. Circuit breaker protection
        2. Timeout enforcement
        3. Automatic retries for transient errors
        4. Proper error handling and resource cleanup
        
        Args:
            method_name: Name of the gRPC method to call
            request: gRPC request message
            timeout: Optional timeout in seconds (uses config default if not provided)
        
        Returns:
            gRPC response message
        
        Raises:
            CircuitBreakerError: If circuit breaker is open
            grpc.RpcError: If the call fails after all retries
            TimeoutError: If the call exceeds the timeout
        """
        # Use configured timeout if not provided
        if timeout is None:
            timeout = self.config.timeout_seconds
        
        # Define the actual call function
        async def _make_call() -> Any:
            """Internal function to make the gRPC call."""
            try:
                # Get stub
                stub = await self._get_stub()
                
                # Get the method from the stub
                method = getattr(stub, method_name)
                
                # Make the call with timeout
                response = await asyncio.wait_for(
                    method(request),
                    timeout=timeout
                )
                
                return response
                
            except asyncio.TimeoutError:
                # Convert asyncio timeout to TimeoutError
                raise TimeoutError(f"Call to {self.service_name}.{method_name} timed out after {timeout}s")
            
            except grpc.RpcError as e:
                # Re-raise gRPC errors for classification
                raise
            
            except Exception as e:
                # Clean up channel on unexpected errors
                await self._close_channel()
                raise
        
        # Wrap with circuit breaker
        try:
            # Use circuit breaker's call method
            response = await self.circuit_breaker.call_async(_make_call)
            return response
            
        except CircuitBreakerError:
            # Circuit is open, clean up and re-raise
            await self._close_channel()
            raise
        
        except Exception as e:
            # Check if error should count as failure
            if GrpcErrorClassifier.should_count_as_failure(e):
                # Let circuit breaker track this failure
                pass
            
            # Check if error is retriable
            if GrpcErrorClassifier.is_retriable_error(e):
                # Retry logic is handled by tenacity in retry_handler
                # For now, just re-raise and let caller handle retries
                raise
            else:
                # Non-retriable error, clean up and fail fast
                await self._close_channel()
                raise
    
    async def call_with_retry(
        self,
        method_name: str,
        request: Any,
        timeout: Optional[float] = None
    ) -> Any:
        """Make a resilient gRPC call with automatic retries.
        
        This method adds retry logic on top of the circuit breaker protection.
        
        Args:
            method_name: Name of the gRPC method to call
            request: gRPC request message
            timeout: Optional timeout in seconds
        
        Returns:
            gRPC response message
        
        Raises:
            CircuitBreakerError: If circuit breaker is open
            grpc.RpcError: If the call fails after all retries
            TimeoutError: If the call exceeds the timeout
        """
        # Create a wrapper function for retry
        async def _call_with_circuit_breaker():
            return await self.call(method_name, request, timeout)
        
        # Execute with retry logic
        return await self.retry_handler.execute_with_retry(_call_with_circuit_breaker)
    
    def _is_retriable_error(self, error: Exception) -> bool:
        """Determine if an error should trigger a retry.
        
        Args:
            error: The exception to check
        
        Returns:
            True if the error should trigger a retry
        """
        return GrpcErrorClassifier.is_retriable_error(error)
    
    def _classify_error(self, error: Exception) -> ErrorType:
        """Classify error for circuit breaker decision.
        
        Args:
            error: The exception to classify
        
        Returns:
            ErrorType classification
        """
        return GrpcErrorClassifier.classify_error(error)
    
    async def close(self) -> None:
        """Close the client and clean up resources.
        
        Should be called when the client is no longer needed.
        """
        await self._close_channel()
    
    async def __aenter__(self):
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()
