"""Circuit breaker manager module."""

from typing import Dict, Optional
from aiobreaker import CircuitBreaker
from shared.circuit_breaker_config import CircuitBreakerConfig


class CircuitBreakerManager:
    """Manages circuit breakers for all backend services.
    
    This class provides centralized management of circuit breaker instances,
    one per backend service. It supports lazy initialization, state monitoring,
    and manual reset operations.
    """
    
    def __init__(self, config: Optional[CircuitBreakerConfig] = None):
        """Initialize the circuit breaker manager.
        
        Args:
            config: Optional default configuration for circuit breakers.
                   If not provided, will use default values from CircuitBreakerConfig.
        """
        self._default_config = config or CircuitBreakerConfig()
        self._breakers: Dict[str, CircuitBreaker] = {}
        self._configs: Dict[str, CircuitBreakerConfig] = {}
    
    def get_breaker(self, service_name: str) -> CircuitBreaker:
        """Get or create a circuit breaker for a service.
        
        This method implements lazy initialization - circuit breakers are only
        created when first requested. Each service gets its own circuit breaker
        instance with service-specific configuration loaded from environment
        variables.
        
        Args:
            service_name: Name of the service (e.g., "resume", "agent", "matching", "job")
        
        Returns:
            CircuitBreaker instance for the specified service
        """
        # Normalize service name to lowercase for consistency
        service_name = service_name.lower()
        
        # Return existing breaker if already created
        if service_name in self._breakers:
            return self._breakers[service_name]
        
        # Load service-specific configuration
        config = CircuitBreakerConfig.from_env(service_name.upper())
        self._configs[service_name] = config
        
        # Create new circuit breaker with configuration
        breaker = CircuitBreaker(
            fail_max=config.failure_threshold,
            timeout_duration=config.recovery_timeout,
            exclude=[],  # We'll handle error classification separately
            name=service_name
        )
        
        self._breakers[service_name] = breaker
        return breaker
    
    def get_all_states(self) -> Dict[str, str]:
        """Get current state of all circuit breakers.
        
        This method is useful for monitoring and debugging. It returns the
        current state of all circuit breakers that have been created.
        
        Returns:
            Dictionary mapping service names to their circuit breaker states
            (e.g., {"resume": "closed", "agent": "open"})
        """
        states = {}
        for service_name, breaker in self._breakers.items():
            # Get the current state from the circuit breaker
            # aiobreaker states: closed, open, half_open
            states[service_name] = breaker.current_state
        return states
    
    def reset_breaker(self, service_name: str) -> None:
        """Manually reset a circuit breaker (admin operation).
        
        This method allows manual intervention to reset a circuit breaker,
        forcing it back to the closed state. This is useful for operations
        teams when they know a service has been fixed and want to immediately
        restore traffic.
        
        Args:
            service_name: Name of the service whose circuit breaker should be reset
        
        Raises:
            KeyError: If no circuit breaker exists for the specified service
        """
        # Normalize service name to lowercase for consistency
        service_name = service_name.lower()
        
        if service_name not in self._breakers:
            raise KeyError(f"No circuit breaker found for service: {service_name}")
        
        # Reset the circuit breaker to closed state
        breaker = self._breakers[service_name]
        breaker.close()
    
    def get_config(self, service_name: str) -> Optional[CircuitBreakerConfig]:
        """Get the configuration for a specific service's circuit breaker.
        
        Args:
            service_name: Name of the service
        
        Returns:
            CircuitBreakerConfig if the service has been initialized, None otherwise
        """
        service_name = service_name.lower()
        return self._configs.get(service_name)
