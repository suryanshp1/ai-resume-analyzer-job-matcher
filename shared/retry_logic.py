"""Retry logic with exponential backoff using tenacity.

This module provides retry decorators and utilities for handling
transient failures with exponential backoff.
"""

from typing import Callable, Any
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception,
    RetryCallState,
)
from shared.error_classifier import GrpcErrorClassifier
from shared.circuit_breaker_config import CircuitBreakerConfig


class RetryHandler:
    """Handles retry logic with exponential backoff for service calls.
    
    Uses the tenacity library to implement configurable retry behavior
    with exponential backoff for transient errors.
    """
    
    def __init__(self, config: CircuitBreakerConfig):
        """Initialize retry handler with configuration.
        
        Args:
            config: Circuit breaker configuration containing retry parameters
        """
        self.config = config
    
    def should_retry(self, exception: Exception) -> bool:
        """Determine if an exception should trigger a retry.
        
        Only transient errors should be retried. Client errors and
        non-retriable errors should fail immediately.
        
        Args:
            exception: The exception to check
        
        Returns:
            True if the exception should trigger a retry
        """
        return GrpcErrorClassifier.is_retriable_error(exception)
    
    def create_retry_decorator(self) -> Callable:
        """Create a tenacity retry decorator with configured parameters.
        
        Returns:
            A tenacity retry decorator configured with exponential backoff
        """
        return retry(
            # Stop after max retry attempts
            stop=stop_after_attempt(self.config.max_retries),
            
            # Exponential backoff with configured parameters
            wait=wait_exponential(
                multiplier=self.config.backoff_multiplier,
                min=self.config.retry_delay,
                max=self.config.max_retry_delay,
            ),
            
            # Only retry on retriable errors
            retry=retry_if_exception(self.should_retry),
            
            # Re-raise the last exception if all retries fail
            reraise=True,
        )
    
    async def execute_with_retry(
        self,
        func: Callable,
        *args,
        **kwargs
    ) -> Any:
        """Execute a function with retry logic.
        
        Wraps the function call with retry logic using the configured
        exponential backoff parameters.
        
        Args:
            func: The async function to execute
            *args: Positional arguments for the function
            **kwargs: Keyword arguments for the function
        
        Returns:
            The result of the function call
        
        Raises:
            The last exception if all retries are exhausted
        """
        # Create a retry decorator
        retry_decorator = self.create_retry_decorator()
        
        # Wrap the function with retry logic
        retryable_func = retry_decorator(func)
        
        # Execute with retries
        return await retryable_func(*args, **kwargs)
    
    def calculate_backoff_delay(self, attempt: int) -> float:
        """Calculate the backoff delay for a given retry attempt.
        
        Uses exponential backoff: delay = min(max_delay, initial_delay * multiplier^attempt)
        
        Args:
            attempt: The retry attempt number (0-indexed)
        
        Returns:
            The delay in seconds before the next retry
        """
        # Calculate exponential delay
        delay = self.config.retry_delay * (self.config.backoff_multiplier ** attempt)
        
        # Cap at maximum delay
        return min(delay, self.config.max_retry_delay)


def create_retry_decorator_for_config(config: CircuitBreakerConfig) -> Callable:
    """Create a retry decorator for a given configuration.
    
    This is a convenience function for creating retry decorators that can
    be used as function decorators.
    
    Args:
        config: Circuit breaker configuration
    
    Returns:
        A tenacity retry decorator
    
    Example:
        @create_retry_decorator_for_config(config)
        async def my_function():
            # This function will be retried on transient errors
            pass
    """
    handler = RetryHandler(config)
    return handler.create_retry_decorator()
