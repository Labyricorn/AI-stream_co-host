"""
Property-based tests for configuration persistence round-trip.
Tests that configuration values persist correctly through save/load cycles.
"""
import tempfile
import os
from datetime import datetime
from hypothesis import given, strategies as st, settings
import uuid

from models.context import ContextConfig
from repositories.context_repository import ContextRepository


@st.composite
def config_strategy(draw):
    """
    Generate random ContextConfig objects for property testing.
    """
    config = ContextConfig(
        chat_message_limit=draw(st.integers(min_value=5, max_value=50)),
        transcript_char_limit=draw(st.integers(min_value=500, max_value=5000)),
        updated_at=draw(st.datetimes(
            min_value=datetime(2024, 1, 1),
            max_value=datetime(2025, 12, 31)
        )),
        updated_by=draw(st.sampled_from(['system', 'admin']))
    )
    
    return config


# Feature: ai-short-term-memory, Property 12: Configuration persistence round-trip
@given(config=config_strategy())
@settings(max_examples=100, deadline=500)
def test_configuration_persistence_roundtrip(config):
    """
    Property 12: Configuration persistence round-trip
    
    For any context configuration update, persisting the configuration and then
    retrieving it should return the same values.
    
    Validates: Requirements 4.4
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository
        repo = ContextRepository(db_path)
        
        # Save configuration
        repo.save_config(config)
        
        # Retrieve configuration
        retrieved_config = repo.get_config()
        
        # Property 1: Chat message limit should match
        assert retrieved_config.chat_message_limit == config.chat_message_limit, \
            f"Chat message limit mismatch: expected {config.chat_message_limit}, got {retrieved_config.chat_message_limit}"
        
        # Property 2: Transcript char limit should match
        assert retrieved_config.transcript_char_limit == config.transcript_char_limit, \
            f"Transcript char limit mismatch: expected {config.transcript_char_limit}, got {retrieved_config.transcript_char_limit}"
        
        # Property 3: Updated by should match
        assert retrieved_config.updated_by == config.updated_by, \
            f"Updated by mismatch: expected {config.updated_by}, got {retrieved_config.updated_by}"
        
        # Property 4: Updated at should be preserved (within reasonable tolerance)
        # Note: We compare timestamps as strings to avoid floating point precision issues
        assert retrieved_config.updated_at.isoformat() == config.updated_at.isoformat(), \
            f"Updated at mismatch: expected {config.updated_at.isoformat()}, got {retrieved_config.updated_at.isoformat()}"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 12: Configuration persistence round-trip (multiple updates)
@given(configs=st.lists(config_strategy(), min_size=2, max_size=10))
@settings(max_examples=100, deadline=500)
def test_configuration_persistence_multiple_updates(configs):
    """
    Property 12: Configuration persistence round-trip (multiple updates)
    
    For any sequence of configuration updates, the final retrieved configuration
    should match the last saved configuration.
    
    Validates: Requirements 4.4
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository
        repo = ContextRepository(db_path)
        
        # Save multiple configurations
        for config in configs:
            repo.save_config(config)
        
        # Retrieve configuration (should be the last one)
        retrieved_config = repo.get_config()
        last_config = configs[-1]
        
        # Property: Retrieved config should match the last saved config
        assert retrieved_config.chat_message_limit == last_config.chat_message_limit, \
            f"Chat message limit should match last saved: expected {last_config.chat_message_limit}, got {retrieved_config.chat_message_limit}"
        
        assert retrieved_config.transcript_char_limit == last_config.transcript_char_limit, \
            f"Transcript char limit should match last saved: expected {last_config.transcript_char_limit}, got {retrieved_config.transcript_char_limit}"
        
        assert retrieved_config.updated_by == last_config.updated_by, \
            f"Updated by should match last saved: expected {last_config.updated_by}, got {retrieved_config.updated_by}"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 12: Configuration persistence round-trip (boundary values)
@given(
    chat_limit=st.sampled_from([5, 50]),  # Min and max boundaries
    transcript_limit=st.sampled_from([500, 5000])  # Min and max boundaries
)
@settings(max_examples=100, deadline=500)
def test_configuration_persistence_boundary_values(chat_limit, transcript_limit):
    """
    Property 12: Configuration persistence round-trip (boundary values)
    
    Configuration persistence should work correctly at boundary values.
    
    Validates: Requirements 4.4
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository
        repo = ContextRepository(db_path)
        
        # Create config with boundary values
        config = ContextConfig(
            chat_message_limit=chat_limit,
            transcript_char_limit=transcript_limit,
            updated_at=datetime.now(),
            updated_by='admin'
        )
        
        # Save configuration
        repo.save_config(config)
        
        # Retrieve configuration
        retrieved_config = repo.get_config()
        
        # Property: Boundary values should persist correctly
        assert retrieved_config.chat_message_limit == chat_limit, \
            f"Chat message limit boundary value mismatch: expected {chat_limit}, got {retrieved_config.chat_message_limit}"
        
        assert retrieved_config.transcript_char_limit == transcript_limit, \
            f"Transcript char limit boundary value mismatch: expected {transcript_limit}, got {retrieved_config.transcript_char_limit}"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 12: Configuration persistence round-trip (default values)
def test_configuration_persistence_default_values():
    """
    Property 12: Configuration persistence round-trip (default values)
    
    When no configuration is explicitly saved, the system should return default values.
    
    Validates: Requirements 4.4
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository (migration creates default config)
        repo = ContextRepository(db_path)
        
        # Retrieve configuration without explicitly saving
        retrieved_config = repo.get_config()
        
        # Property: Default values should be returned
        assert retrieved_config.chat_message_limit == 15, \
            f"Default chat message limit should be 15, got {retrieved_config.chat_message_limit}"
        
        assert retrieved_config.transcript_char_limit == 2000, \
            f"Default transcript char limit should be 2000, got {retrieved_config.transcript_char_limit}"
        
        assert retrieved_config.updated_by == 'system', \
            f"Default updated_by should be 'system', got {retrieved_config.updated_by}"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
