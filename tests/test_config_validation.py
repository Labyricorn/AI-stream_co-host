"""
Unit tests for context configuration validation.
Tests valid configuration ranges, invalid configuration rejection, and boundary values.
Requirements: 4.1, 4.2
"""
import pytest
from datetime import datetime
from models.context import ContextConfig


class TestConfigurationValidation:
    """Test configuration validation logic."""
    
    def test_valid_configuration_within_range(self):
        """Test that valid configurations within allowed ranges are accepted."""
        # Test middle values
        config = ContextConfig(
            chat_message_limit=25,
            transcript_char_limit=2500,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is True
        assert error_message is None
    
    def test_valid_configuration_minimum_values(self):
        """Test that minimum boundary values are accepted."""
        config = ContextConfig(
            chat_message_limit=5,  # Minimum
            transcript_char_limit=500,  # Minimum
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is True
        assert error_message is None
    
    def test_valid_configuration_maximum_values(self):
        """Test that maximum boundary values are accepted."""
        config = ContextConfig(
            chat_message_limit=50,  # Maximum
            transcript_char_limit=5000,  # Maximum
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is True
        assert error_message is None
    
    def test_invalid_chat_limit_below_minimum(self):
        """Test that chat message limit below minimum is rejected."""
        config = ContextConfig(
            chat_message_limit=4,  # Below minimum
            transcript_char_limit=2000,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is False
        assert error_message == "chat_message_limit must be between 5 and 50"
    
    def test_invalid_chat_limit_above_maximum(self):
        """Test that chat message limit above maximum is rejected."""
        config = ContextConfig(
            chat_message_limit=51,  # Above maximum
            transcript_char_limit=2000,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is False
        assert error_message == "chat_message_limit must be between 5 and 50"
    
    def test_invalid_chat_limit_zero(self):
        """Test that zero chat message limit is rejected."""
        config = ContextConfig(
            chat_message_limit=0,
            transcript_char_limit=2000,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is False
        assert error_message == "chat_message_limit must be between 5 and 50"
    
    def test_invalid_chat_limit_negative(self):
        """Test that negative chat message limit is rejected."""
        config = ContextConfig(
            chat_message_limit=-10,
            transcript_char_limit=2000,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is False
        assert error_message == "chat_message_limit must be between 5 and 50"
    
    def test_invalid_transcript_limit_below_minimum(self):
        """Test that transcript char limit below minimum is rejected."""
        config = ContextConfig(
            chat_message_limit=15,
            transcript_char_limit=499,  # Below minimum
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is False
        assert error_message == "transcript_char_limit must be between 500 and 5000"
    
    def test_invalid_transcript_limit_above_maximum(self):
        """Test that transcript char limit above maximum is rejected."""
        config = ContextConfig(
            chat_message_limit=15,
            transcript_char_limit=5001,  # Above maximum
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is False
        assert error_message == "transcript_char_limit must be between 500 and 5000"
    
    def test_invalid_transcript_limit_zero(self):
        """Test that zero transcript char limit is rejected."""
        config = ContextConfig(
            chat_message_limit=15,
            transcript_char_limit=0,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is False
        assert error_message == "transcript_char_limit must be between 500 and 5000"
    
    def test_invalid_transcript_limit_negative(self):
        """Test that negative transcript char limit is rejected."""
        config = ContextConfig(
            chat_message_limit=15,
            transcript_char_limit=-1000,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is False
        assert error_message == "transcript_char_limit must be between 500 and 5000"
    
    def test_invalid_both_limits_out_of_range(self):
        """Test that when both limits are invalid, chat limit error is returned first."""
        config = ContextConfig(
            chat_message_limit=100,  # Above maximum
            transcript_char_limit=10000,  # Above maximum
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is False
        # Should return chat limit error first (validation order)
        assert error_message == "chat_message_limit must be between 5 and 50"
    
    def test_boundary_value_just_below_minimum_chat(self):
        """Test boundary value just below minimum for chat limit."""
        config = ContextConfig(
            chat_message_limit=4,
            transcript_char_limit=2000,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is False
    
    def test_boundary_value_just_above_maximum_chat(self):
        """Test boundary value just above maximum for chat limit."""
        config = ContextConfig(
            chat_message_limit=51,
            transcript_char_limit=2000,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is False
    
    def test_boundary_value_just_below_minimum_transcript(self):
        """Test boundary value just below minimum for transcript limit."""
        config = ContextConfig(
            chat_message_limit=15,
            transcript_char_limit=499,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is False
    
    def test_boundary_value_just_above_maximum_transcript(self):
        """Test boundary value just above maximum for transcript limit."""
        config = ContextConfig(
            chat_message_limit=15,
            transcript_char_limit=5001,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        is_valid, error_message = config.validate()
        assert is_valid is False
    
    def test_config_to_dict_serialization(self):
        """Test that configuration can be serialized to dictionary."""
        config = ContextConfig(
            chat_message_limit=20,
            transcript_char_limit=3000,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        config_dict = config.to_dict()
        
        assert config_dict['chat_message_limit'] == 20
        assert config_dict['transcript_char_limit'] == 3000
        assert config_dict['updated_by'] == 'admin'
        assert 'updated_at' in config_dict
    
    def test_config_from_dict_deserialization(self):
        """Test that configuration can be deserialized from dictionary."""
        config_dict = {
            'chat_message_limit': 30,
            'transcript_char_limit': 4000,
            'updated_at': datetime.now().isoformat(),
            'updated_by': 'system'
        }
        
        config = ContextConfig.from_dict(config_dict)
        
        assert config.chat_message_limit == 30
        assert config.transcript_char_limit == 4000
        assert config.updated_by == 'system'
        assert isinstance(config.updated_at, datetime)
    
    def test_config_round_trip_serialization(self):
        """Test that configuration survives round-trip serialization."""
        original_config = ContextConfig(
            chat_message_limit=25,
            transcript_char_limit=2500,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        # Serialize to dict
        config_dict = original_config.to_dict()
        
        # Deserialize back
        restored_config = ContextConfig.from_dict(config_dict)
        
        assert restored_config.chat_message_limit == original_config.chat_message_limit
        assert restored_config.transcript_char_limit == original_config.transcript_char_limit
        assert restored_config.updated_by == original_config.updated_by
