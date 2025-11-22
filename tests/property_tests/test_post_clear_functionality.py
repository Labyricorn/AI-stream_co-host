"""
Property test for post-clear functionality.

Feature: ai-short-term-memory, Property 18: Post-clear functionality
Validates: Requirements 5.5

Property: For any cleared context buffer, adding new entries should work
normally and the buffer should accept and display the new data.
"""
import pytest
from hypothesis import given, strategies as st, settings
from datetime import datetime, timedelta
import uuid
import tempfile
import os

from models.context import ChatMessage, TranscriptSegment, ContextConfig
from repositories.context_repository import ContextRepository
from services.context_service import ContextService


@given(
    num_initial_messages=st.integers(min_value=1, max_value=20),
    num_initial_segments=st.integers(min_value=1, max_value=20),
    num_new_messages=st.integers(min_value=1, max_value=20),
    num_new_segments=st.integers(min_value=1, max_value=20)
)
@settings(max_examples=100, deadline=None)
def test_post_clear_functionality(
    num_initial_messages,
    num_initial_segments,
    num_new_messages,
    num_new_segments
):
    """
    Property: For any cleared context buffer, adding new entries should work
    normally and the buffer should accept and display the new data.
    
    Feature: ai-short-term-memory, Property 18: Post-clear functionality
    Validates: Requirements 5.5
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
        
        # Add initial messages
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
        
        # Add initial transcript segments
        for i in range(num_initial_segments):
            segment = TranscriptSegment(
                id=str(uuid.uuid4()),
                text=f"Initial segment {i}. ",
                timestamp=datetime.now() + timedelta(seconds=i),
                confidence=0.95,
                speaker='streamer',
                created_at=datetime.now() + timedelta(seconds=i)
            )
            service.add_transcript_segment(segment)
        
        # Verify initial state
        context_initial = service.get_current_context()
        assert len(context_initial.chat_messages) > 0, "Should have initial messages"
        assert len(context_initial.transcript_text) > 0, "Should have initial transcript"
        
        # Clear both contexts
        service.clear_chat_context()
        service.clear_transcript_context()
        
        # Verify cleared state
        context_cleared = service.get_current_context()
        assert len(context_cleared.chat_messages) == 0, "Chat should be cleared"
        assert len(context_cleared.transcript_text) == 0, "Transcript should be cleared"
        
        # Add new messages after clearing
        new_message_ids = []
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
            new_message_ids.append(msg.id)
        
        # Add new transcript segments after clearing
        new_segment_ids = []
        for i in range(num_new_segments):
            segment = TranscriptSegment(
                id=str(uuid.uuid4()),
                text=f"New segment {i}. ",
                timestamp=datetime.now() + timedelta(seconds=num_initial_segments + i),
                confidence=0.95,
                speaker='streamer',
                created_at=datetime.now() + timedelta(seconds=num_initial_segments + i)
            )
            service.add_transcript_segment(segment)
            new_segment_ids.append(segment.id)
        
        # Get context after adding new data
        context_after = service.get_current_context()
        
        # Property 1: New messages should be accepted and stored
        assert len(context_after.chat_messages) > 0, \
            "Buffer should accept new messages after clearing"
        
        assert len(context_after.chat_messages) == min(num_new_messages, config.chat_message_limit), \
            f"Buffer should contain expected number of new messages: {len(context_after.chat_messages)} != {min(num_new_messages, config.chat_message_limit)}"
        
        # Property 2: New transcript segments should be accepted and stored
        assert len(context_after.transcript_text) > 0, \
            "Buffer should accept new transcript after clearing"
        
        assert len(context_after.transcript_segments) > 0, \
            "Buffer should have new transcript segments after clearing"
        
        # Property 3: Only new data should be present (no old data)
        context_message_ids = {msg.id for msg in context_after.chat_messages}
        
        # All messages in context should be from the new messages
        for msg_id in context_message_ids:
            assert msg_id in new_message_ids, \
                "Found old message in buffer after clear and re-add"
        
        # Property 4: New messages should be retrievable
        for msg in context_after.chat_messages:
            assert msg.message.startswith("New message"), \
                "Message content should be from new messages, not old ones"
        
        # Property 5: New transcript should be retrievable
        for seg in context_after.transcript_segments:
            assert seg.text.startswith("New segment"), \
                "Transcript content should be from new segments, not old ones"
        
        # Property 6: Buffer should respect limits with new data
        assert len(context_after.chat_messages) <= config.chat_message_limit, \
            "Buffer should still respect chat message limit after clear"
        
        assert len(context_after.transcript_text) <= config.transcript_char_limit, \
            "Buffer should still respect transcript char limit after clear"
        
        # Property 7: Adding more data should continue to work normally
        extra_msg = ChatMessage(
            id=str(uuid.uuid4()),
            username="extrauser",
            message="Extra message",
            timestamp=datetime.now() + timedelta(seconds=1000),
            platform='twitch',
            metadata={},
            created_at=datetime.now() + timedelta(seconds=1000)
        )
        service.add_chat_message(extra_msg)
        
        context_final = service.get_current_context()
        
        # The extra message should be in the buffer
        extra_msg_ids = {msg.id for msg in context_final.chat_messages}
        assert extra_msg.id in extra_msg_ids, \
            "Should be able to continue adding messages after clear and re-add"
    
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
