"""
Property test for chat context clearing.

Feature: ai-short-term-memory, Property 14: Chat context clearing
Validates: Requirements 5.1

Property: For any chat message buffer state, executing a clear operation
should result in zero messages in the buffer.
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


@given(
    num_messages=st.integers(min_value=1, max_value=50)
)
@settings(max_examples=100, deadline=None)
def test_chat_context_clearing(num_messages):
    """
    Property: For any chat message buffer state, executing a clear operation
    should result in zero messages in the buffer.
    
    Feature: ai-short-term-memory, Property 14: Chat context clearing
    Validates: Requirements 5.1
    """
    # Create temporary database
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Initialize repository and service
        repository = ContextRepository(db_path)
        service = ContextService(repository, socket_server=None)
        
        # Set configuration
        config = ContextConfig(
            chat_message_limit=50,
            transcript_char_limit=5000,
            updated_by='test'
        )
        service.update_config(config)
        
        # Add messages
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
            service.add_chat_message(msg)
        
        # Get context before clearing
        context_before = service.get_current_context()
        
        # Property 1: Buffer should have messages before clearing
        assert len(context_before.chat_messages) > 0, \
            "Buffer should have messages before clearing"
        
        assert len(context_before.chat_messages) == min(num_messages, config.chat_message_limit), \
            "Buffer should contain expected number of messages"
        
        # Clear chat context
        service.clear_chat_context()
        
        # Get context after clearing
        context_after = service.get_current_context()
        
        # Property 2: Buffer should have zero messages after clearing
        assert len(context_after.chat_messages) == 0, \
            f"Buffer should be empty after clearing, but has {len(context_after.chat_messages)} messages"
        
        # Property 3: Total message count should be zero
        assert context_after.total_chat_messages == 0, \
            "Total chat message count should be zero after clearing"
        
        # Property 4: Clearing should be idempotent - clearing again should still result in zero messages
        service.clear_chat_context()
        context_after_second_clear = service.get_current_context()
        
        assert len(context_after_second_clear.chat_messages) == 0, \
            "Buffer should still be empty after second clear"
        
        # Property 5: Transcript should not be affected by chat clearing
        # (This verifies we're only clearing chat, not everything)
        assert context_after.transcript_text == context_before.transcript_text, \
            "Transcript should not be affected by chat clearing"
    
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
