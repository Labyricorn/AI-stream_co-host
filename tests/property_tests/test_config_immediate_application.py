"""
Property test for configuration immediate application.

Feature: ai-short-term-memory, Property 11: Configuration immediate application
Validates: Requirements 4.3

Property: For any context configuration change, the displayed buffer should
immediately reflect the new limits by adjusting the number of messages or
transcript length shown.
"""
import pytest
from hypothesis import given, strategies as st, settings, assume
from datetime import datetime, timedelta
import uuid
import tempfile
import os

from models.context import ChatMessage, TranscriptSegment, ContextConfig
from repositories.context_repository import ContextRepository
from services.context_service import ContextService


@given(
    initial_chat_limit=st.integers(min_value=10, max_value=50),
    new_chat_limit=st.integers(min_value=5, max_value=50),
    initial_transcript_limit=st.integers(min_value=1000, max_value=5000),
    new_transcript_limit=st.integers(min_value=500, max_value=5000),
    num_messages=st.integers(min_value=20, max_value=60)
)
@settings(max_examples=100, deadline=None)
def test_configuration_immediate_application(
    initial_chat_limit,
    new_chat_limit,
    initial_transcript_limit,
    new_transcript_limit,
    num_messages
):
    """
    Property: For any context configuration change, the displayed buffer should
    immediately reflect the new limits by adjusting the number of messages or
    transcript length shown.
    
    Feature: ai-short-term-memory, Property 11: Configuration immediate application
    Validates: Requirements 4.3
    """
    # Make test interesting - ensure limits are different
    assume(initial_chat_limit != new_chat_limit or 
           initial_transcript_limit != new_transcript_limit)
    
    # Create temporary database
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Initialize repository and service
        repository = ContextRepository(db_path)
        service = ContextService(repository, socket_server=None)
        
        # Set initial configuration
        initial_config = ContextConfig(
            chat_message_limit=initial_chat_limit,
            transcript_char_limit=initial_transcript_limit,
            updated_by='test'
        )
        service.update_config(initial_config)
        
        # Add many messages (more than both limits)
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
        
        # Add many transcript segments
        for i in range(num_messages):
            segment = TranscriptSegment(
                id=str(uuid.uuid4()),
                text=f"Transcript segment {i}. ",
                timestamp=datetime.now() + timedelta(seconds=i),
                confidence=0.95,
                speaker='streamer',
                created_at=datetime.now() + timedelta(seconds=i)
            )
            service.add_transcript_segment(segment)
        
        # Get context with initial configuration
        context_before = service.get_current_context()
        
        # Property 1: Context should respect initial limits
        assert len(context_before.chat_messages) <= initial_chat_limit, \
            f"Initial context exceeds chat limit: {len(context_before.chat_messages)} > {initial_chat_limit}"
        
        assert len(context_before.transcript_text) <= initial_transcript_limit, \
            f"Initial context exceeds transcript limit: {len(context_before.transcript_text)} > {initial_transcript_limit}"
        
        # Change configuration
        new_config = ContextConfig(
            chat_message_limit=new_chat_limit,
            transcript_char_limit=new_transcript_limit,
            updated_by='test'
        )
        service.update_config(new_config)
        
        # Get context immediately after configuration change
        context_after = service.get_current_context()
        
        # Property 2: Context should immediately reflect new chat message limit
        assert len(context_after.chat_messages) <= new_chat_limit, \
            f"Context exceeds new chat limit: {len(context_after.chat_messages)} > {new_chat_limit}"
        
        # Property 3: Context should immediately reflect new transcript limit
        assert len(context_after.transcript_text) <= new_transcript_limit, \
            f"Context exceeds new transcript limit: {len(context_after.transcript_text)} > {new_transcript_limit}"
        
        # Property 4: If new limit is smaller, buffer should shrink
        if new_chat_limit < initial_chat_limit:
            if len(context_before.chat_messages) > new_chat_limit:
                assert len(context_after.chat_messages) <= new_chat_limit, \
                    "Buffer did not shrink to new chat limit"
                assert len(context_after.chat_messages) < len(context_before.chat_messages), \
                    "Buffer size did not decrease when limit decreased"
        
        # Property 5: If new limit is larger, buffer can grow (but won't exceed available data)
        if new_chat_limit > initial_chat_limit:
            # Buffer should not exceed new limit
            assert len(context_after.chat_messages) <= new_chat_limit, \
                "Buffer exceeds new larger chat limit"
            
            # Buffer should not shrink when limit increases
            if num_messages > new_chat_limit:
                # We have enough messages to fill the new limit
                assert len(context_after.chat_messages) >= len(context_before.chat_messages), \
                    "Buffer shrank when limit increased"
        
        # Property 6: Configuration should be persisted
        retrieved_config = service.get_config()
        assert retrieved_config.chat_message_limit == new_chat_limit, \
            "Configuration not persisted correctly (chat limit)"
        assert retrieved_config.transcript_char_limit == new_transcript_limit, \
            "Configuration not persisted correctly (transcript limit)"
        
        # Property 7: Subsequent context retrievals should use new limits
        context_again = service.get_current_context()
        assert len(context_again.chat_messages) <= new_chat_limit, \
            "Subsequent context retrieval does not respect new chat limit"
        assert len(context_again.transcript_text) <= new_transcript_limit, \
            "Subsequent context retrieval does not respect new transcript limit"
    
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
