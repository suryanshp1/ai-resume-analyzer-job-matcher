"""Unit tests for CircuitBreakerManager.

Tests cover:
- Circuit breaker instance creation per service
- Lazy initialization via get_breaker()
- State monitoring via get_all_states()
- Manual reset via reset_breaker()

Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from shared.circuit_breaker import CircuitBreakerManager
from shared.circuit_breaker_config import CircuitBreakerConfig


class TestCircuitBreakerManagerInitialization:
    """Test CircuitBreakerManager initialization."""
    
    def test_init_with_default_config(self):
        """Test initialization with default configuration."""
        manager = CircuitBreakerManager()
        assert manager._default_config is not None
        assert isinstance(manager._default_config, CircuitBreakerConfig)
        assert manager._breakers == {}
        assert manager._configs == {}
    
    def test_init_with_custom_config(self):
        """Test initialization with custom configuration."""
        custom_config = CircuitBreakerConfig(
            failure_threshold=10,
            timeout_seconds=10.0
        )
        manager = CircuitBreakerManager(config=custom_config)
        assert manager._default_config == custom_config
        assert manager._default_config.failure_threshold == 10
        assert manager._default_config.timeout_seconds == 10.0


class TestGetBreaker:
    """Test get_breaker() method for lazy initialization."""
    
    @patch('shared.circuit_breaker.CircuitBreaker')
    @patch('shared.circuit_breaker_config.CircuitBreakerConfig.from_env')
    def test_get_breaker_creates_new_instance(self, mock_from_env, mock_breaker_class):
        """Test that get_breaker creates a new circuit breaker on first call."""
        # Setup mocks
        mock_config = CircuitBreakerConfig(
            failure_threshold=5,
            recovery_timeout=30
        )
        mock_from_env.return_value = mock_config
        mock_breaker_instance = MagicMock()
        mock_breaker_class.return_value = mock_breaker_instance
        
        manager = CircuitBreakerManager()
        breaker = manager.get_breaker("resume")
        
        # Verify circuit breaker was created with correct config
        mock_from_env.assert_called_once_with("RESUME")
        mock_breaker_class.assert_called_once_with(
            fail_max=5,
            timeout_duration=30,
            exclude=[],
            name="resume"
        )
        assert breaker == mock_breaker_instance
        assert "resume" in manager._breakers
        assert "resume" in manager._configs
    
    @patch('shared.circuit_breaker.CircuitBreaker')
    @patch('shared.circuit_breaker_config.CircuitBreakerConfig.from_env')
    def test_get_breaker_returns_existing_instance(self, mock_from_env, mock_breaker_class):
        """Test that get_breaker returns existing circuit breaker on subsequent calls."""
        # Setup mocks
        mock_config = CircuitBreakerConfig()
        mock_from_env.return_value = mock_config
        mock_breaker_instance = MagicMock()
        mock_breaker_class.return_value = mock_breaker_instance
        
        manager = CircuitBreakerManager()
        
        # First call creates the breaker
        breaker1 = manager.get_breaker("agent")
        
        # Second call should return the same instance
        breaker2 = manager.get_breaker("agent")
        
        # Verify only one circuit breaker was created
        assert mock_breaker_class.call_count == 1
        assert breaker1 == breaker2
        assert breaker1 is breaker2
    
    @patch('shared.circuit_breaker.CircuitBreaker')
    @patch('shared.circuit_breaker_config.CircuitBreakerConfig.from_env')
    def test_get_breaker_normalizes_service_name(self, mock_from_env, mock_breaker_class):
        """Test that service names are normalized to lowercase."""
        mock_config = CircuitBreakerConfig()
        mock_from_env.return_value = mock_config
        mock_breaker_instance = MagicMock()
        mock_breaker_class.return_value = mock_breaker_instance
        
        manager = CircuitBreakerManager()
        
        # Get breaker with uppercase name
        breaker1 = manager.get_breaker("MATCHING")
        
        # Get breaker with lowercase name
        breaker2 = manager.get_breaker("matching")
        
        # Get breaker with mixed case
        breaker3 = manager.get_breaker("Matching")
        
        # All should return the same instance
        assert breaker1 == breaker2 == breaker3
        assert mock_breaker_class.call_count == 1
        assert "matching" in manager._breakers
    
    @patch('shared.circuit_breaker.CircuitBreaker')
    @patch('shared.circuit_breaker_config.CircuitBreakerConfig.from_env')
    def test_get_breaker_creates_separate_instances_per_service(self, mock_from_env, mock_breaker_class):
        """Test that different services get separate circuit breaker instances."""
        mock_config = CircuitBreakerConfig()
        mock_from_env.return_value = mock_config
        
        # Create different mock instances for each service
        mock_breaker1 = MagicMock()
        mock_breaker2 = MagicMock()
        mock_breaker3 = MagicMock()
        mock_breaker_class.side_effect = [mock_breaker1, mock_breaker2, mock_breaker3]
        
        manager = CircuitBreakerManager()
        
        breaker_resume = manager.get_breaker("resume")
        breaker_agent = manager.get_breaker("agent")
        breaker_job = manager.get_breaker("job")
        
        # Verify separate instances
        assert breaker_resume != breaker_agent
        assert breaker_agent != breaker_job
        assert breaker_resume != breaker_job
        
        # Verify all are stored
        assert len(manager._breakers) == 3
        assert "resume" in manager._breakers
        assert "agent" in manager._breakers
        assert "job" in manager._breakers


class TestGetAllStates:
    """Test get_all_states() method for monitoring."""
    
    @patch('shared.circuit_breaker.CircuitBreaker')
    @patch('shared.circuit_breaker_config.CircuitBreakerConfig.from_env')
    def test_get_all_states_empty_when_no_breakers(self, mock_from_env, mock_breaker_class):
        """Test that get_all_states returns empty dict when no breakers exist."""
        manager = CircuitBreakerManager()
        states = manager.get_all_states()
        assert states == {}
    
    @patch('shared.circuit_breaker.CircuitBreaker')
    @patch('shared.circuit_breaker_config.CircuitBreakerConfig.from_env')
    def test_get_all_states_returns_current_states(self, mock_from_env, mock_breaker_class):
        """Test that get_all_states returns current state of all breakers."""
        mock_config = CircuitBreakerConfig()
        mock_from_env.return_value = mock_config
        
        # Create mock breakers with different states
        mock_breaker1 = MagicMock()
        mock_breaker1.current_state = "closed"
        
        mock_breaker2 = MagicMock()
        mock_breaker2.current_state = "open"
        
        mock_breaker3 = MagicMock()
        mock_breaker3.current_state = "half_open"
        
        mock_breaker_class.side_effect = [mock_breaker1, mock_breaker2, mock_breaker3]
        
        manager = CircuitBreakerManager()
        
        # Create breakers for different services
        manager.get_breaker("resume")
        manager.get_breaker("agent")
        manager.get_breaker("matching")
        
        # Get all states
        states = manager.get_all_states()
        
        assert len(states) == 3
        assert states["resume"] == "closed"
        assert states["agent"] == "open"
        assert states["matching"] == "half_open"
    
    @patch('shared.circuit_breaker.CircuitBreaker')
    @patch('shared.circuit_breaker_config.CircuitBreakerConfig.from_env')
    def test_get_all_states_reflects_state_changes(self, mock_from_env, mock_breaker_class):
        """Test that get_all_states reflects state changes in breakers."""
        mock_config = CircuitBreakerConfig()
        mock_from_env.return_value = mock_config
        
        mock_breaker = MagicMock()
        mock_breaker.current_state = "closed"
        mock_breaker_class.return_value = mock_breaker
        
        manager = CircuitBreakerManager()
        manager.get_breaker("resume")
        
        # Initial state
        states = manager.get_all_states()
        assert states["resume"] == "closed"
        
        # Simulate state change
        mock_breaker.current_state = "open"
        
        # Get states again
        states = manager.get_all_states()
        assert states["resume"] == "open"


class TestResetBreaker:
    """Test reset_breaker() method for manual intervention."""
    
    @patch('shared.circuit_breaker.CircuitBreaker')
    @patch('shared.circuit_breaker_config.CircuitBreakerConfig.from_env')
    def test_reset_breaker_calls_close(self, mock_from_env, mock_breaker_class):
        """Test that reset_breaker calls close() on the circuit breaker."""
        mock_config = CircuitBreakerConfig()
        mock_from_env.return_value = mock_config
        
        mock_breaker = MagicMock()
        mock_breaker_class.return_value = mock_breaker
        
        manager = CircuitBreakerManager()
        manager.get_breaker("resume")
        
        # Reset the breaker
        manager.reset_breaker("resume")
        
        # Verify close was called
        mock_breaker.close.assert_called_once()
    
    @patch('shared.circuit_breaker.CircuitBreaker')
    @patch('shared.circuit_breaker_config.CircuitBreakerConfig.from_env')
    def test_reset_breaker_normalizes_service_name(self, mock_from_env, mock_breaker_class):
        """Test that reset_breaker normalizes service names."""
        mock_config = CircuitBreakerConfig()
        mock_from_env.return_value = mock_config
        
        mock_breaker = MagicMock()
        mock_breaker_class.return_value = mock_breaker
        
        manager = CircuitBreakerManager()
        manager.get_breaker("agent")
        
        # Reset with uppercase name
        manager.reset_breaker("AGENT")
        
        # Verify close was called
        mock_breaker.close.assert_called_once()
    
    def test_reset_breaker_raises_error_for_nonexistent_service(self):
        """Test that reset_breaker raises KeyError for non-existent service."""
        manager = CircuitBreakerManager()
        
        with pytest.raises(KeyError) as exc_info:
            manager.reset_breaker("nonexistent")
        
        assert "No circuit breaker found for service: nonexistent" in str(exc_info.value)
    
    @patch('shared.circuit_breaker.CircuitBreaker')
    @patch('shared.circuit_breaker_config.CircuitBreakerConfig.from_env')
    def test_reset_breaker_only_affects_target_service(self, mock_from_env, mock_breaker_class):
        """Test that reset_breaker only resets the specified service."""
        mock_config = CircuitBreakerConfig()
        mock_from_env.return_value = mock_config
        
        mock_breaker1 = MagicMock()
        mock_breaker2 = MagicMock()
        mock_breaker_class.side_effect = [mock_breaker1, mock_breaker2]
        
        manager = CircuitBreakerManager()
        manager.get_breaker("resume")
        manager.get_breaker("agent")
        
        # Reset only resume
        manager.reset_breaker("resume")
        
        # Verify only resume was reset
        mock_breaker1.close.assert_called_once()
        mock_breaker2.close.assert_not_called()


class TestGetConfig:
    """Test get_config() helper method."""
    
    @patch('shared.circuit_breaker.CircuitBreaker')
    @patch('shared.circuit_breaker_config.CircuitBreakerConfig.from_env')
    def test_get_config_returns_service_config(self, mock_from_env, mock_breaker_class):
        """Test that get_config returns the configuration for a service."""
        mock_config = CircuitBreakerConfig(failure_threshold=10)
        mock_from_env.return_value = mock_config
        mock_breaker_class.return_value = MagicMock()
        
        manager = CircuitBreakerManager()
        manager.get_breaker("resume")
        
        config = manager.get_config("resume")
        assert config == mock_config
        assert config.failure_threshold == 10
    
    def test_get_config_returns_none_for_nonexistent_service(self):
        """Test that get_config returns None for non-existent service."""
        manager = CircuitBreakerManager()
        config = manager.get_config("nonexistent")
        assert config is None
    
    @patch('shared.circuit_breaker.CircuitBreaker')
    @patch('shared.circuit_breaker_config.CircuitBreakerConfig.from_env')
    def test_get_config_normalizes_service_name(self, mock_from_env, mock_breaker_class):
        """Test that get_config normalizes service names."""
        mock_config = CircuitBreakerConfig()
        mock_from_env.return_value = mock_config
        mock_breaker_class.return_value = MagicMock()
        
        manager = CircuitBreakerManager()
        manager.get_breaker("matching")
        
        # Get config with different cases
        config1 = manager.get_config("MATCHING")
        config2 = manager.get_config("matching")
        config3 = manager.get_config("Matching")
        
        assert config1 == config2 == config3
        assert config1 is not None
