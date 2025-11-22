"""
Property test for transcript context clearing.

Feature: ai-short-term-memory, Property 15: Transcript context clearing
Validates: Requirements 5.2

Property: For any transcript buffer state, executing a clear operation
should result in empty transcript text.
"""
import pytest
from hypothesis import given, strategies as st, settings
from datetime import datetime, timedelta
import uuid
import tempfile
import os

from models.context import TranscriptSegment, ContextConfig
from repositories.context_repository import ContextRepository
from services.context_service import ContextService


@given(
    num_segments=st.integers(min_value=1, max_value=50)
)
@settings(max_examples=100, deadline=None)
def test_transcript_context_clearing(num_segments):
    """
    Property: For any transcript buffer state, executing a clear operation
    should result in empty transcript text.
    
    Feature: ai-short-term-memory, Property 15: Transcript context clearing
    Validates: Requirements 5.2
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
        
        # Add transcript segments
        for i in range(num_segments):
            segment = TranscriptSegment(
                id=str(uuid.uuid4()),
                text=f"Transcript segment {i}. ",
                timestamp=datetime.now() + timedelta(seconds=i),
                confidence=0.95,
                speaker='streamer',
                created_at=datetime.now() + timedelta(seconds=i)
            )
            service.add_transcript_segment(segment)
        
        # Get context before clearing
        context_before = service.get_current_context()
        
        # Property 1: Buffer should have transcript text before clearing
        assert len(context_before.transcript_text) > 0, \
            "Buffer should have transcript text before clearing"
        
        assert len(context_before.transcript_segments) > 0, \
            "Buffer should have transcript segments before clearing"
        
        # Clear transcript context
        service.clear_transcript_context()
        
        # Get context after clearing
        context_after = service.get_current_context()
        
        # Property 2: Transcript text should be empty after clearing
        assert len(context_after.transcript_text) == 0, \
            f"Transcript text should be empty after clearing, but has {len(context_after.transcript_text)} chars"
        
        # Property 3: Transcript segments should be empty after clearing
        assert len(context_after.transcript_segments) == 0, \
            f"Transcript segments should be empty after clearing, but has {len(context_after.transcript_segments)} segments"
        
        # Property 4: Total transcript char count should be zero
        assert context_after.total_transcript_chars == 0, \
            "Total transcript char count should be zero after clearing"
        
        # Property 5: Clearing should be idempotent - clearing again should still result in empty transcript
        service.clear_transcript_context()
        context_after_second_clear = service.get_current_context()
        
        assert len(context_after_second_clear.transcript_text) == 0, \
            "Transcript should still be empty after second clear"
        
        assert len(context_after_second_clear.transcript_segments) == 0, \
            "Transcript segments should still be empty after second clear"
        
        # Property 6: Chat messages should not be affected by transcript clearing
        # (This verifies we're only clearing transcript, not everything)
        assert len(context_after.chat_messages) == len(context_before.chat_messages), \
            "Chat messages should not be affected by transcript clearing"
    
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
