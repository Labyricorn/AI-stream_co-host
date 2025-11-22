"""
Property test for chat buffer FIFO behavior.

Feature: ai-short-term-memory, Property 1: Chat buffer FIFO behavior
Validates: Requirements 1.2

Property: For any chat message buffer at or near capacity and any new message,
adding the message should result in the buffer containing the new message and,
if at capacity, the oldest message should be removed.
"""
import pytest
from hypothesis import given, strategies as st, settings
from datetime import datetime, timedelta
import uuid
import tempfile
import os

from models.context import ChatMessage, ContextConfig
from repositories.context_repository import ContextRepository
from services.context_service import ContextService


# Strategy for generating chat messages
@st.composite
def chat_message_strategy(draw):
    """Generate a random ChatMessage."""
    return ChatMessage(
        id=str(uuid.uuid4()),
        username=draw(st.text(min_size=1, max_size=20, alphabet=st.characters(blacklist_characters='\x00'))),
        message=draw(st.text(min_size=1, max_size=200, alphabet=st.characters(blacklist_characters='\x00'))),
        timestamp=datetime.now() + timedelta(seconds=draw(st.integers(min_value=0, max_value=1000))),
        platform=draw(st.sampled_from(['twitch', 'youtube', 'discord'])),
        metadata={},
        created_at=datetime.now() + timedelta(seconds=draw(st.integers(min_value=0, max_value=1000)))
    )


@given(
    buffer_limit=st.integers(min_value=5, max_value=50),
    num_initial_messages=st.integers(min_value=0, max_value=50),
    num_new_messages=st.integers(min_value=1, max_value=10)
)
@settings(max_examples=100, deadline=None)
def test_chat_buffer_fifo_behavior(buffer_limit, num_initial_messages, num_new_messages):
    """
    Property: For any chat message buffer at or near capacity and any new message,
    adding the message should result in the buffer containing the new message and,
    if at capacity, the oldest message should be removed.
    
    Feature: ai-short-term-memory, Property 1: Chat buffer FIFO behavior
    Validates: Requirements 1.2
    """
    # Create temporary database
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Initialize repository and service
        repository = ContextRepository(db_path)
        service = ContextService(repository, socket_server=None)
        
        # Set buffer limit
        config = ContextConfig(
            chat_message_limit=buffer_limit,
            transcript_char_limit=2000,
            updated_by='test'
        )
        service.update_config(config)
        
        # Add initial messages
        initial_messages = []
        for i in range(num_initial_messages):
            msg = ChatMessage(
                id=str(uuid.uuid4()),
                username=f"user{i}",
                message=f"Initial message {i}",
                timestamp=datetime.now() + timedelta(seconds=i),
                platform='twitch',
                metadata={},
                created_at=datetime.now() + timedelta(seconds=i)
            )
            service.add_chat_message(msg)
            initial_messages.append(msg)
        
        # Get buffer state before adding new messages
        context_before = service.get_current_context()
        messages_before = context_before.chat_messages
        
        # Add new messages
        new_messages = []
        for i in range(num_new_messages):
            msg = ChatMessage(
                id=str(uuid.uuid4()),
                username=f"newuser{i}",
                message=f"New message {i}",
                timestamp=datetime.now() + timedelta(seconds=num_initial_messages + i),
                platform='twitch',
                metadata={},
                created_at=datetime.now() + timedelta(seconds=num_initial_messages + i)
            )
            service.add_chat_message(msg)
            new_messages.append(msg)
        
        # Get buffer state after adding new messages
        context_after = service.get_current_context()
        messages_after = context_after.chat_messages
        
        # Property 1: Buffer should never exceed limit
        assert len(messages_after) <= buffer_limit, \
            f"Buffer exceeded limit: {len(messages_after)} > {buffer_limit}"
        
        # Property 2: All new messages should be in the buffer (if buffer has room)
        new_message_ids = {msg.id for msg in new_messages}
        after_message_ids = {msg.id for msg in messages_after}
        
        # The most recent new messages should be present
        expected_new_messages = min(num_new_messages, buffer_limit)
        recent_new_message_ids = {msg.id for msg in new_messages[-expected_new_messages:]}
        
        for msg_id in recent_new_message_ids:
            assert msg_id in after_message_ids, \
                f"New message {msg_id} not found in buffer after addition"
        
        # Property 3: If buffer was at capacity, oldest messages should be removed
        total_messages = num_initial_messages + num_new_messages
        if total_messages > buffer_limit:
            # The buffer should contain the most recent buffer_limit messages
            # Oldest messages should be removed
            expected_message_count = buffer_limit
            assert len(messages_after) == expected_message_count, \
                f"Buffer size incorrect: {len(messages_after)} != {expected_message_count}"
            
            # Check that the oldest messages are NOT in the buffer
            all_messages = initial_messages + new_messages
            expected_messages = all_messages[-buffer_limit:]
            expected_ids = {msg.id for msg in expected_messages}
            
            assert after_message_ids == expected_ids, \
                "Buffer does not contain the most recent messages (FIFO not working)"
        
        # Property 4: Messages should be in chronological order
        for i in range(len(messages_after) - 1):
            assert messages_after[i].created_at <= messages_after[i + 1].created_at, \
                "Messages are not in chronological order"
    
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
