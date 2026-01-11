"""Prometheus metrics for circuit breakers.

This module provides metrics collection and exposition for circuit breaker
behavior, integrating with the existing Prometheus monitoring stack.
"""

from prometheus_client import Counter, Histogram, Gauge
from typing import Optional


class CircuitBreakerMetrics:
    """Prometheus metrics for circuit breakers.
    
    Collects and exposes metrics for:
    - Total calls per service
    - Success/failure counts
    - Call duration
    - Circuit breaker state
    - State transitions
    """
    
    def __init__(self, namespace: str = "circuit_breaker"):
        """Initialize circuit breaker metrics.
        
        Args:
            namespace: Prometheus namespace for metrics
        """
        self.namespace = namespace
        
        # Counter for total calls
        self.calls_total = Counter(
            f"{namespace}_calls_total",
            "Total number of calls through circuit breaker",
            ["service", "status"]  # status: success, failure, rejected
        )
        
        # Counter for failures
        self.failures_total = Counter(
            f"{namespace}_failures_total",
            "Total number of failed calls",
            ["service", "error_type"]
        )
        
        # Histogram for call duration
        self.call_duration = Histogram(
            f"{namespace}_call_duration_seconds",
            "Duration of calls through circuit breaker",
            ["service", "status"],
            buckets=(0.01, 0.05, 0.1, 0.5, 1.0, 2.5, 5.0, 10.0)
        )
        
        # Gauge for circuit breaker state
        # Values: 0 = closed, 1 = open, 2 = half_open
        self.circuit_state = Gauge(
            f"{namespace}_state",
            "Current state of circuit breaker (0=closed, 1=open, 2=half_open)",
            ["service"]
        )
        
        # Counter for state transitions
        self.state_transitions = Counter(
            f"{namespace}_state_transitions_total",
            "Total number of circuit breaker state transitions",
            ["service", "from_state", "to_state"]
        )
        
        # Counter for timeouts
        self.timeouts_total = Counter(
            f"{namespace}_timeouts_total",
            "Total number of timeout errors",
            ["service"]
        )
        
        # Counter for retries
        self.retries_total = Counter(
            f"{namespace}_retries_total",
            "Total number of retry attempts",
            ["service"]
        )
        
        # Gauge for open circuit breakers
        self.open_circuits = Gauge(
            f"{namespace}_open_circuits",
            "Number of currently open circuit breakers"
        )
    
    def record_call(
        self,
        service_name: str,
        success: bool,
        duration: float,
        error_type: Optional[str] = None
    ) -> None:
        """Record a service call.
        
        Args:
            service_name: Name of the service
            success: Whether the call succeeded
            duration: Call duration in seconds
            error_type: Optional error type if call failed
        """
        # Record call count
        status = "success" if success else "failure"
        self.calls_total.labels(service=service_name, status=status).inc()
        
        # Record duration
        self.call_duration.labels(service=service_name, status=status).observe(duration)
        
        # Record failure details if applicable
        if not success and error_type:
            self.failures_total.labels(service=service_name, error_type=error_type).inc()
    
    def record_state_change(
        self,
        service_name: str,
        from_state: str,
        to_state: str
    ) -> None:
        """Record a circuit breaker state transition.
        
        Args:
            service_name: Name of the service
            from_state: Previous state (closed, open, half_open)
            to_state: New state (closed, open, half_open)
        """
        # Record state transition
        self.state_transitions.labels(
            service=service_name,
            from_state=from_state,
            to_state=to_state
        ).inc()
        
        # Update current state gauge
        state_value = self._state_to_value(to_state)
        self.circuit_state.labels(service=service_name).set(state_value)
        
        # Update open circuits count if transitioning to/from open
        if to_state == "open" and from_state != "open":
            self.open_circuits.inc()
        elif from_state == "open" and to_state != "open":
            self.open_circuits.dec()
    
    def record_timeout(self, service_name: str) -> None:
        """Record a timeout error.
        
        Args:
            service_name: Name of the service
        """
        self.timeouts_total.labels(service=service_name).inc()
    
    def record_retry(self, service_name: str) -> None:
        """Record a retry attempt.
        
        Args:
            service_name: Name of the service
        """
        self.retries_total.labels(service=service_name).inc()
    
    def record_rejected_call(self, service_name: str) -> None:
        """Record a call rejected by open circuit breaker.
        
        Args:
            service_name: Name of the service
        """
        self.calls_total.labels(service=service_name, status="rejected").inc()
    
    def set_circuit_state(self, service_name: str, state: str) -> None:
        """Set the current circuit breaker state.
        
        Args:
            service_name: Name of the service
            state: Current state (closed, open, half_open)
        """
        state_value = self._state_to_value(state)
        self.circuit_state.labels(service=service_name).set(state_value)
    
    def _state_to_value(self, state: str) -> int:
        """Convert state string to numeric value for gauge.
        
        Args:
            state: State string (closed, open, half_open)
        
        Returns:
            Numeric value (0, 1, or 2)
        """
        state_map = {
            "closed": 0,
            "open": 1,
            "half_open": 2,
            "half-open": 2,  # Support both formats
        }
        return state_map.get(state.lower(), 0)
    
    def get_service_metrics(self, service_name: str) -> dict:
        """Get current metrics for a service.
        
        This is a helper method for debugging and monitoring.
        Note: This doesn't query Prometheus, it just provides
        a summary of what metrics are being tracked.
        
        Args:
            service_name: Name of the service
        
        Returns:
            Dictionary with metric information
        """
        return {
            "service": service_name,
            "metrics_tracked": [
                "calls_total",
                "failures_total",
                "call_duration_seconds",
                "circuit_state",
                "state_transitions_total",
                "timeouts_total",
                "retries_total"
            ]
        }


# Global metrics instance
_metrics_instance: Optional[CircuitBreakerMetrics] = None


def get_metrics() -> CircuitBreakerMetrics:
    """Get the global circuit breaker metrics instance.
    
    Creates the instance on first call (singleton pattern).
    
    Returns:
        CircuitBreakerMetrics instance
    """
    global _metrics_instance
    if _metrics_instance is None:
        _metrics_instance = CircuitBreakerMetrics()
    return _metrics_instance


def initialize_metrics(namespace: str = "circuit_breaker") -> CircuitBreakerMetrics:
    """Initialize the global metrics instance with custom namespace.
    
    Args:
        namespace: Prometheus namespace for metrics
    
    Returns:
        CircuitBreakerMetrics instance
    """
    global _metrics_instance
    _metrics_instance = CircuitBreakerMetrics(namespace=namespace)
    return _metrics_instance
