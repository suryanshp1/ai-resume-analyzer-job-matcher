"""Unit tests for circuit breaker configuration loading.

Tests cover:
- Environment variable parsing
- Default value fallback
- Per-service configuration override
- Invalid value handling

Requirements: 5.6
"""

import os
import pytest
from unittest.mock import patch
from shared.circuit_breaker_config import CircuitBreakerConfig


class TestCircuitBreakerConfigDefaults:
    """Test default configuration values."""
    
    def test_default_values(self):
        """Test that default values are used when no environment variables are set."""
        with patch.dict(os.environ, {}, clear=True):
            config = CircuitBreakerConfig.from_env()
            
            assert config.failure_threshold == 5
            assert config.failure_window == 60
            assert config.timeout_seconds == 5.0
            assert config.recovery_timeout == 30
            assert config.success_threshold == 3
            assert config.max_retries == 3
            assert config.retry_delay == 0.1
            assert config.max_retry_delay == 2.0
            assert config.backoff_multiplier == 2.0
    
    def test_validate_default_config(self):
        """Test that default configuration is valid."""
        config = CircuitBreakerConfig()
        assert config.validate() is True


class TestEnvironmentVariableParsing:
    """Test parsing of environment variables."""
    
    def test_parse_global_integer_values(self):
        """Test parsing global integer configuration from environment."""
        env_vars = {
            "CB_FAILURE_THRESHOLD": "10",
            "CB_FAILURE_WINDOW": "120",
            "CB_RECOVERY_TIMEOUT": "60",
            "CB_SUCCESS_THRESHOLD": "5",
            "CB_MAX_RETRIES": "5",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = CircuitBreakerConfig.from_env()
            
            assert config.failure_threshold == 10
            assert config.failure_window == 120
            assert config.recovery_timeout == 60
            assert config.success_threshold == 5
            assert config.max_retries == 5
    
    def test_parse_global_float_values(self):
        """Test parsing global float configuration from environment."""
        env_vars = {
            "CB_TIMEOUT_SECONDS": "10.5",
            "CB_RETRY_DELAY": "0.5",
            "CB_MAX_RETRY_DELAY": "5.0",
            "CB_BACKOFF_MULTIPLIER": "3.0",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = CircuitBreakerConfig.from_env()
            
            assert config.timeout_seconds == 10.5
            assert config.retry_delay == 0.5
            assert config.max_retry_delay == 5.0
            assert config.backoff_multiplier == 3.0
    
    def test_parse_mixed_values(self):
        """Test parsing mixed integer and float values."""
        env_vars = {
            "CB_FAILURE_THRESHOLD": "8",
            "CB_TIMEOUT_SECONDS": "7.5",
            "CB_MAX_RETRIES": "4",
            "CB_BACKOFF_MULTIPLIER": "2.5",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = CircuitBreakerConfig.from_env()
            
            assert config.failure_threshold == 8
            assert config.timeout_seconds == 7.5
            assert config.max_retries == 4
            assert config.backoff_multiplier == 2.5


class TestPerServiceConfiguration:
    """Test per-service configuration overrides."""
    
    def test_service_specific_override(self):
        """Test that service-specific configuration overrides global configuration."""
        env_vars = {
            "CB_FAILURE_THRESHOLD": "5",
            "CB_TIMEOUT_SECONDS": "5.0",
            "CB_RESUME_FAILURE_THRESHOLD": "10",
            "CB_RESUME_TIMEOUT_SECONDS": "8.0",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            # Global config
            global_config = CircuitBreakerConfig.from_env()
            assert global_config.failure_threshold == 5
            assert global_config.timeout_seconds == 5.0
            
            # Service-specific config
            resume_config = CircuitBreakerConfig.from_env("RESUME")
            assert resume_config.failure_threshold == 10
            assert resume_config.timeout_seconds == 8.0
    
    def test_partial_service_override(self):
        """Test that service-specific config only overrides specified values."""
        env_vars = {
            "CB_FAILURE_THRESHOLD": "5",
            "CB_TIMEOUT_SECONDS": "5.0",
            "CB_MAX_RETRIES": "3",
            "CB_AGENT_TIMEOUT_SECONDS": "10.0",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            agent_config = CircuitBreakerConfig.from_env("AGENT")
            
            # Overridden value
            assert agent_config.timeout_seconds == 10.0
            
            # Values from global config
            assert agent_config.failure_threshold == 5
            assert agent_config.max_retries == 3
    
    def test_multiple_service_configs(self):
        """Test that different services can have different configurations."""
        env_vars = {
            "CB_FAILURE_THRESHOLD": "5",
            "CB_RESUME_FAILURE_THRESHOLD": "10",
            "CB_AGENT_FAILURE_THRESHOLD": "8",
            "CB_MATCHING_FAILURE_THRESHOLD": "12",
            "CB_JOB_FAILURE_THRESHOLD": "6",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            resume_config = CircuitBreakerConfig.from_env("RESUME")
            agent_config = CircuitBreakerConfig.from_env("AGENT")
            matching_config = CircuitBreakerConfig.from_env("MATCHING")
            job_config = CircuitBreakerConfig.from_env("JOB")
            
            assert resume_config.failure_threshold == 10
            assert agent_config.failure_threshold == 8
            assert matching_config.failure_threshold == 12
            assert job_config.failure_threshold == 6
    
    def test_service_name_case_insensitive(self):
        """Test that service names are case-insensitive."""
        env_vars = {
            "CB_RESUME_FAILURE_THRESHOLD": "10",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            # Test with lowercase
            config_lower = CircuitBreakerConfig.from_env("resume")
            assert config_lower.failure_threshold == 10
            
            # Test with uppercase
            config_upper = CircuitBreakerConfig.from_env("RESUME")
            assert config_upper.failure_threshold == 10
            
            # Test with mixed case
            config_mixed = CircuitBreakerConfig.from_env("Resume")
            assert config_mixed.failure_threshold == 10


class TestInvalidValueHandling:
    """Test handling of invalid environment variable values."""
    
    def test_invalid_integer_falls_back_to_default(self, capsys):
        """Test that invalid integer values fall back to defaults."""
        env_vars = {
            "CB_FAILURE_THRESHOLD": "not_a_number",
            "CB_MAX_RETRIES": "invalid",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = CircuitBreakerConfig.from_env()
            
            # Should use defaults
            assert config.failure_threshold == 5
            assert config.max_retries == 3
            
            # Check warning was printed
            captured = capsys.readouterr()
            assert "Warning" in captured.out
            assert "not a valid integer" in captured.out
    
    def test_invalid_float_falls_back_to_default(self, capsys):
        """Test that invalid float values fall back to defaults."""
        env_vars = {
            "CB_TIMEOUT_SECONDS": "not_a_float",
            "CB_BACKOFF_MULTIPLIER": "invalid",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = CircuitBreakerConfig.from_env()
            
            # Should use defaults
            assert config.timeout_seconds == 5.0
            assert config.backoff_multiplier == 2.0
            
            # Check warning was printed
            captured = capsys.readouterr()
            assert "Warning" in captured.out
            assert "not a valid float" in captured.out
    
    def test_negative_integer_falls_back_to_default(self, capsys):
        """Test that negative integer values fall back to defaults."""
        env_vars = {
            "CB_FAILURE_THRESHOLD": "-5",
            "CB_MAX_RETRIES": "-1",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = CircuitBreakerConfig.from_env()
            
            # Should use defaults
            assert config.failure_threshold == 5
            assert config.max_retries == 3
            
            # Check warning was printed
            captured = capsys.readouterr()
            assert "Warning" in captured.out
            assert "is invalid (must be > 0)" in captured.out
    
    def test_zero_value_falls_back_to_default(self, capsys):
        """Test that zero values fall back to defaults."""
        env_vars = {
            "CB_FAILURE_THRESHOLD": "0",
            "CB_TIMEOUT_SECONDS": "0.0",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = CircuitBreakerConfig.from_env()
            
            # Should use defaults
            assert config.failure_threshold == 5
            assert config.timeout_seconds == 5.0
            
            # Check warning was printed
            captured = capsys.readouterr()
            assert "Warning" in captured.out
    
    def test_negative_float_falls_back_to_default(self, capsys):
        """Test that negative float values fall back to defaults."""
        env_vars = {
            "CB_TIMEOUT_SECONDS": "-5.0",
            "CB_RETRY_DELAY": "-0.5",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = CircuitBreakerConfig.from_env()
            
            # Should use defaults
            assert config.timeout_seconds == 5.0
            assert config.retry_delay == 0.1
    
    def test_empty_string_falls_back_to_default(self):
        """Test that empty string values fall back to defaults."""
        env_vars = {
            "CB_FAILURE_THRESHOLD": "",
            "CB_TIMEOUT_SECONDS": "",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = CircuitBreakerConfig.from_env()
            
            # Empty strings are treated as missing, so defaults are used
            assert config.failure_threshold == 5
            assert config.timeout_seconds == 5.0


class TestConfigurationValidation:
    """Test configuration validation logic."""
    
    def test_valid_configuration(self):
        """Test that valid configuration passes validation."""
        config = CircuitBreakerConfig(
            failure_threshold=10,
            failure_window=120,
            timeout_seconds=10.0,
            recovery_timeout=60,
            success_threshold=5,
            max_retries=5,
            retry_delay=0.5,
            max_retry_delay=5.0,
            backoff_multiplier=2.5,
        )
        assert config.validate() is True
    
    def test_invalid_failure_threshold(self):
        """Test that invalid failure threshold fails validation."""
        config = CircuitBreakerConfig(failure_threshold=0)
        assert config.validate() is False
        
        config = CircuitBreakerConfig(failure_threshold=-1)
        assert config.validate() is False
    
    def test_invalid_timeout(self):
        """Test that invalid timeout fails validation."""
        config = CircuitBreakerConfig(timeout_seconds=0.0)
        assert config.validate() is False
        
        config = CircuitBreakerConfig(timeout_seconds=-1.0)
        assert config.validate() is False
    
    def test_invalid_backoff_multiplier(self):
        """Test that invalid backoff multiplier fails validation."""
        config = CircuitBreakerConfig(backoff_multiplier=1.0)
        assert config.validate() is False
        
        config = CircuitBreakerConfig(backoff_multiplier=0.5)
        assert config.validate() is False
    
    def test_invalid_retry_delay_range(self):
        """Test that retry_delay > max_retry_delay fails validation."""
        config = CircuitBreakerConfig(
            retry_delay=5.0,
            max_retry_delay=2.0,
        )
        assert config.validate() is False
    
    def test_negative_max_retries_allowed(self):
        """Test that negative max_retries fails validation."""
        config = CircuitBreakerConfig(max_retries=-1)
        assert config.validate() is False
    
    def test_zero_max_retries_allowed(self):
        """Test that zero max_retries is valid (no retries)."""
        config = CircuitBreakerConfig(max_retries=0)
        assert config.validate() is True


class TestFallbackChain:
    """Test the fallback chain: service-specific -> global -> default."""
    
    def test_fallback_chain_all_levels(self):
        """Test complete fallback chain with all three levels."""
        env_vars = {
            "CB_FAILURE_THRESHOLD": "7",
            "CB_TIMEOUT_SECONDS": "6.0",
            "CB_RESUME_FAILURE_THRESHOLD": "12",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            resume_config = CircuitBreakerConfig.from_env("RESUME")
            
            # Service-specific override
            assert resume_config.failure_threshold == 12
            
            # Global config
            assert resume_config.timeout_seconds == 6.0
            
            # Default value (not in env)
            assert resume_config.max_retries == 3
    
    def test_fallback_skips_service_when_no_service_name(self):
        """Test that service-specific config is skipped when no service name provided."""
        env_vars = {
            "CB_FAILURE_THRESHOLD": "7",
            "CB_RESUME_FAILURE_THRESHOLD": "12",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            # Without service name, should use global
            config = CircuitBreakerConfig.from_env()
            assert config.failure_threshold == 7
            
            # With empty service name, should use global
            config_empty = CircuitBreakerConfig.from_env("")
            assert config_empty.failure_threshold == 7
    
    def test_fallback_chain_with_invalid_service_value(self, capsys):
        """Test fallback when service-specific value is invalid."""
        env_vars = {
            "CB_FAILURE_THRESHOLD": "7",
            "CB_RESUME_FAILURE_THRESHOLD": "invalid",
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            resume_config = CircuitBreakerConfig.from_env("RESUME")
            
            # Invalid service-specific value should fall back to default
            # (not global, because the service key exists but is invalid)
            assert resume_config.failure_threshold == 5
            
            captured = capsys.readouterr()
            assert "Warning" in captured.out
