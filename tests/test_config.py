"""
Unit tests for configuration loading.
Tests environment variable parsing, default value fallback, and configuration validation.
"""
import os
import pytest
from config import Config


class TestConfigurationLoading:
    """Test configuration loading from environment variables."""
    
    def test_default_values(self, monkeypatch):
        """Test that default values are used when environment variables are not set."""
        # Clear all relevant environment variables
        env_vars = [
            'SECRET_KEY', 'PORT', 'DEBUG', 'DATABASE_PATH', 'MAX_TRANSACTIONS',
            'OLLAMA_API_URL', 'OLLAMA_MODEL', 'OLLAMA_TIMEOUT', 'OLLAMA_MAX_RETRIES',
            'STREAMERBOT_WEBHOOK_URL', 'STREAMERBOT_MAX_MESSAGE_LENGTH',
            'DEFAULT_SYSTEM_PROMPT', 'COMMAND_PREFIX'
        ]
        for var in env_vars:
            monkeypatch.delenv(var, raising=False)
        
        # Reload config to get defaults
        from importlib import reload
        import config as config_module
        reload(config_module)
        from config import Config as ReloadedConfig
        
        assert ReloadedConfig.SECRET_KEY == 'dev-secret-key-change-in-production'
        assert ReloadedConfig.PORT == 5000
        assert ReloadedConfig.DEBUG is False
        assert ReloadedConfig.DATABASE_PATH == './data/transactions.db'
        assert ReloadedConfig.MAX_TRANSACTIONS == 10000
        assert ReloadedConfig.OLLAMA_API_URL == 'http://localhost:11434'
        assert ReloadedConfig.OLLAMA_MODEL == 'llama2'
        assert ReloadedConfig.OLLAMA_TIMEOUT == 30
        assert ReloadedConfig.OLLAMA_MAX_RETRIES == 3
        assert ReloadedConfig.STREAMERBOT_WEBHOOK_URL == 'http://localhost:7474/webhook'
        assert ReloadedConfig.STREAMERBOT_MAX_MESSAGE_LENGTH == 500
        assert 'helpful AI assistant' in ReloadedConfig.DEFAULT_SYSTEM_PROMPT
        assert ReloadedConfig.COMMAND_PREFIX == '!askbot'
    
    def test_environment_variable_parsing(self, monkeypatch):
        """Test that environment variables are correctly parsed."""
        # Set environment variables
        monkeypatch.setenv('SECRET_KEY', 'test-secret-key')
        monkeypatch.setenv('PORT', '8080')
        monkeypatch.setenv('DEBUG', 'true')
        monkeypatch.setenv('DATABASE_PATH', '/custom/path/db.sqlite')
        monkeypatch.setenv('MAX_TRANSACTIONS', '5000')
        monkeypatch.setenv('OLLAMA_API_URL', 'http://custom-ollama:11434')
        monkeypatch.setenv('OLLAMA_MODEL', 'llama3')
        monkeypatch.setenv('OLLAMA_TIMEOUT', '60')
        monkeypatch.setenv('OLLAMA_MAX_RETRIES', '5')
        monkeypatch.setenv('STREAMERBOT_WEBHOOK_URL', 'http://custom-streamerbot:7474')
        monkeypatch.setenv('STREAMERBOT_MAX_MESSAGE_LENGTH', '300')
        monkeypatch.setenv('DEFAULT_SYSTEM_PROMPT', 'Custom prompt')
        monkeypatch.setenv('COMMAND_PREFIX', '!custom')
        
        # Reload config to pick up new environment variables
        from importlib import reload
        import config as config_module
        reload(config_module)
        from config import Config as ReloadedConfig
        
        assert ReloadedConfig.SECRET_KEY == 'test-secret-key'
        assert ReloadedConfig.PORT == 8080
        assert ReloadedConfig.DEBUG is True
        assert ReloadedConfig.DATABASE_PATH == '/custom/path/db.sqlite'
        assert ReloadedConfig.MAX_TRANSACTIONS == 5000
        assert ReloadedConfig.OLLAMA_API_URL == 'http://custom-ollama:11434'
        assert ReloadedConfig.OLLAMA_MODEL == 'llama3'
        assert ReloadedConfig.OLLAMA_TIMEOUT == 60
        assert ReloadedConfig.OLLAMA_MAX_RETRIES == 5
        assert ReloadedConfig.STREAMERBOT_WEBHOOK_URL == 'http://custom-streamerbot:7474'
        assert ReloadedConfig.STREAMERBOT_MAX_MESSAGE_LENGTH == 300
        assert ReloadedConfig.DEFAULT_SYSTEM_PROMPT == 'Custom prompt'
        assert ReloadedConfig.COMMAND_PREFIX == '!custom'
    
    def test_debug_flag_parsing(self, monkeypatch):
        """Test that DEBUG flag is correctly parsed from various string values."""
        test_cases = [
            ('true', True),
            ('True', True),
            ('TRUE', True),
            ('false', False),
            ('False', False),
            ('FALSE', False),
            ('yes', False),  # Only 'true' (case-insensitive) should be True
            ('1', False),
        ]
        
        for env_value, expected in test_cases:
            monkeypatch.setenv('DEBUG', env_value)
            
            from importlib import reload
            import config as config_module
            reload(config_module)
            from config import Config as ReloadedConfig
            
            assert ReloadedConfig.DEBUG is expected, f"DEBUG={env_value} should be {expected}"


class TestConfigurationValidation:
    """Test configuration validation."""
    
    def test_valid_configuration(self):
        """Test that valid configuration passes validation."""
        assert Config.validate() is True
    
    def test_invalid_port_too_low(self, monkeypatch):
        """Test that PORT below 1 raises ValueError."""
        monkeypatch.setenv('PORT', '0')
        
        from importlib import reload
        import config as config_module
        reload(config_module)
        from config import Config as ReloadedConfig
        
        with pytest.raises(ValueError, match="Invalid PORT"):
            ReloadedConfig.validate()
    
    def test_invalid_port_too_high(self, monkeypatch):
        """Test that PORT above 65535 raises ValueError."""
        monkeypatch.setenv('PORT', '65536')
        
        from importlib import reload
        import config as config_module
        reload(config_module)
        from config import Config as ReloadedConfig
        
        with pytest.raises(ValueError, match="Invalid PORT"):
            ReloadedConfig.validate()
    
    def test_invalid_ollama_timeout(self, monkeypatch):
        """Test that negative OLLAMA_TIMEOUT raises ValueError."""
        monkeypatch.setenv('OLLAMA_TIMEOUT', '0')
        
        from importlib import reload
        import config as config_module
        reload(config_module)
        from config import Config as ReloadedConfig
        
        with pytest.raises(ValueError, match="Invalid OLLAMA_TIMEOUT"):
            ReloadedConfig.validate()
    
    def test_invalid_ollama_max_retries(self, monkeypatch):
        """Test that negative OLLAMA_MAX_RETRIES raises ValueError."""
        monkeypatch.setenv('OLLAMA_MAX_RETRIES', '-1')
        
        from importlib import reload
        import config as config_module
        reload(config_module)
        from config import Config as ReloadedConfig
        
        with pytest.raises(ValueError, match="Invalid OLLAMA_MAX_RETRIES"):
            ReloadedConfig.validate()
    
    def test_invalid_max_transactions(self, monkeypatch):
        """Test that MAX_TRANSACTIONS below 1 raises ValueError."""
        monkeypatch.setenv('MAX_TRANSACTIONS', '0')
        
        from importlib import reload
        import config as config_module
        reload(config_module)
        from config import Config as ReloadedConfig
        
        with pytest.raises(ValueError, match="Invalid MAX_TRANSACTIONS"):
            ReloadedConfig.validate()
    
    def test_invalid_streamerbot_max_message_length(self, monkeypatch):
        """Test that STREAMERBOT_MAX_MESSAGE_LENGTH below 1 raises ValueError."""
        monkeypatch.setenv('STREAMERBOT_MAX_MESSAGE_LENGTH', '0')
        
        from importlib import reload
        import config as config_module
        reload(config_module)
        from config import Config as ReloadedConfig
        
        with pytest.raises(ValueError, match="Invalid STREAMERBOT_MAX_MESSAGE_LENGTH"):
            ReloadedConfig.validate()
