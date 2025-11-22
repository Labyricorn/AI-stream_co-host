"""
Property-based tests for buffer size constraint enforcement.
Tests that context buffers respect configured size limits.
"""
import tempfile
import os
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings, assume
import uuid

from models.context import ChatMessage, ContextConfig
from repositories.context_repository import ContextRepository


# Custom strategies for generating test data
@st.composite
def chat_message_strategy(draw):
    """
    Generate random ChatMessage objects for property testing.
    """
    message_id = str(uuid.uuid4())
    
    timestamp = draw(st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2025, 12, 31)
    ))
    
    created_at = draw(st.datetimes(
        min_value=timestamp,
        max_value=timestamp + timedelta(seconds=1)
    ))
    
    message = ChatMessage(
        id=message_id,
        username=draw(st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_categories=('Cs',)))),
        message=draw(st.text(min_size=1, max_size=500, alphabet=st.characters(blacklist_categories=('Cs',)))),
        timestamp=timestamp,
        platform=draw(st.sampled_from(['twitch', 'youtube', 'discord'])),
        metadata=draw(st.dictionaries(
            st.text(min_size=1, max_size=20, alphabet=st.characters(blacklist_categories=('Cs',))),
            st.one_of(
                st.text(max_size=100, alphabet=st.characters(blacklist_categories=('Cs',))),
                st.integers(),
                st.booleans()
            ),
            max_size=5
        )),
        created_at=created_at
    )
    
    return message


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


# Feature: ai-short-term-memory, Property 3: Buffer size constraint enforcement
@given(
    config=config_strategy(),
    num_messages=st.integers(min_value=1, max_value=100)
)
@settings(max_examples=100, deadline=1000)
def test_buffer_size_constraint_enforcement(config, num_messages):
    """
    Property 3: Buffer size constraint enforcement
    
    For any context configuration with a chat message limit, the displayed buffer
    should never exceed that limit and should contain exactly that many messages
    when sufficient messages exist.
    
    Validates: Requirements 1.1, 1.4
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository
        repo = ContextRepository(db_path)
        
        # Save configuration
        repo.save_config(config)
        
        # Generate and save messages
        messages = []
        for i in range(num_messages):
            msg = ChatMessage(
                id=str(uuid.uuid4()),
                username=f"user{i}",
                message=f"Message {i}",
                timestamp=datetime.now() + timedelta(seconds=i),
                platform='twitch',
                metadata={},
                created_at=datetime.now() + timedelta(seconds=i)
            )
            messages.append(msg)
            repo.save_chat_message(msg)
        
        # Retrieve messages with the configured limit
        retrieved_messages = repo.get_recent_chat_messages(config.chat_message_limit)
        
        # Property 1: Buffer should never exceed the configured limit
        assert len(retrieved_messages) <= config.chat_message_limit, \
            f"Buffer size {len(retrieved_messages)} exceeds limit {config.chat_message_limit}"
        
        # Property 2: When sufficient messages exist, buffer should contain exactly the limit
        expected_count = min(num_messages, config.chat_message_limit)
        assert len(retrieved_messages) == expected_count, \
            f"Expected {expected_count} messages, got {len(retrieved_messages)}"
        
        # Property 3: Retrieved messages should be the most recent ones
        if num_messages > config.chat_message_limit:
            # Should get the last N messages
            expected_messages = messages[-config.chat_message_limit:]
            retrieved_ids = [msg.id for msg in retrieved_messages]
            expected_ids = [msg.id for msg in expected_messages]
            assert retrieved_ids == expected_ids, \
                "Retrieved messages should be the most recent ones"
        
        # Property 4: Messages should be in chronological order (oldest first in buffer)
        for i in range(len(retrieved_messages) - 1):
            assert retrieved_messages[i].created_at <= retrieved_messages[i + 1].created_at, \
                "Messages should be in chronological order"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 3: Buffer size constraint enforcement (edge case)
@given(config=config_strategy())
@settings(max_examples=100)
def test_buffer_size_with_no_messages(config):
    """
    Property 3: Buffer size constraint enforcement (edge case)
    
    When no messages exist, the buffer should be empty regardless of the configured limit.
    
    Validates: Requirements 1.1, 1.4
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository
        repo = ContextRepository(db_path)
        
        # Save configuration
        repo.save_config(config)
        
        # Retrieve messages (should be empty)
        retrieved_messages = repo.get_recent_chat_messages(config.chat_message_limit)
        
        # Property: Buffer should be empty when no messages exist
        assert len(retrieved_messages) == 0, \
            f"Expected empty buffer, got {len(retrieved_messages)} messages"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 3: Buffer size constraint enforcement (boundary test)
@given(
    messages_list=st.lists(chat_message_strategy(), min_size=1, max_size=100)
)
@settings(max_examples=100, deadline=500)
def test_buffer_size_at_boundaries(messages_list):
    """
    Property 3: Buffer size constraint enforcement (boundary test)
    
    Test buffer behavior at minimum and maximum configured limits.
    
    Validates: Requirements 1.1, 1.4
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository
        repo = ContextRepository(db_path)
        
        # Save all messages
        for msg in messages_list:
            repo.save_chat_message(msg)
        
        # Test minimum limit (5)
        min_config = ContextConfig(
            chat_message_limit=5,
            transcript_char_limit=500
        )
        repo.save_config(min_config)
        
        retrieved_min = repo.get_recent_chat_messages(5)
        assert len(retrieved_min) <= 5, "Buffer should not exceed minimum limit"
        assert len(retrieved_min) == min(len(messages_list), 5), \
            "Buffer should contain exactly min(messages, limit) messages"
        
        # Test maximum limit (50)
        max_config = ContextConfig(
            chat_message_limit=50,
            transcript_char_limit=500
        )
        repo.save_config(max_config)
        
        retrieved_max = repo.get_recent_chat_messages(50)
        assert len(retrieved_max) <= 50, "Buffer should not exceed maximum limit"
        assert len(retrieved_max) == min(len(messages_list), 50), \
            "Buffer should contain exactly min(messages, limit) messages"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
