"""
Property-based tests for context export completeness.
Tests that exported context contains all required data with full metadata.
"""
import tempfile
import os
import json
from datetime import datetime
from hypothesis import given, strategies as st, settings
import uuid

from models.context import ChatMessage, TranscriptSegment, ContextConfig
from repositories.context_repository import ContextRepository
from services.context_service import ContextService


@st.composite
def chat_message_strategy(draw):
    """Generate random ChatMessage objects for property testing."""
    return ChatMessage(
        id=str(uuid.uuid4()),
        username=draw(st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_categories=('Cs',)))),
        message=draw(st.text(min_size=1, max_size=500, alphabet=st.characters(blacklist_categories=('Cs',)))),
        timestamp=draw(st.datetimes(min_value=datetime(2024, 1, 1), max_value=datetime(2025, 12, 31))),
        platform=draw(st.sampled_from(['twitch', 'youtube', 'discord'])),
        metadata=draw(st.dictionaries(
            st.text(min_size=1, max_size=20, alphabet=st.characters(min_codepoint=97, max_codepoint=122)),
            st.text(min_size=0, max_size=50, alphabet=st.characters(blacklist_categories=('Cs',))),
            max_size=5
        )),
        created_at=datetime.now()
    )


@st.composite
def transcript_segment_strategy(draw):
    """Generate random TranscriptSegment objects for property testing."""
    return TranscriptSegment(
        id=str(uuid.uuid4()),
        text=draw(st.text(min_size=1, max_size=200, alphabet=st.characters(blacklist_categories=('Cs',)))),
        timestamp=draw(st.datetimes(min_value=datetime(2024, 1, 1), max_value=datetime(2025, 12, 31))),
        confidence=draw(st.floats(min_value=0.0, max_value=1.0)),
        speaker=draw(st.one_of(st.none(), st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_categories=('Cs',))))),
        created_at=datetime.now()
    )


@st.composite
def config_strategy(draw):
    """Generate random ContextConfig objects for property testing."""
    return ContextConfig(
        chat_message_limit=draw(st.integers(min_value=5, max_value=50)),
        transcript_char_limit=draw(st.integers(min_value=500, max_value=5000)),
        updated_at=draw(st.datetimes(min_value=datetime(2024, 1, 1), max_value=datetime(2025, 12, 31))),
        updated_by=draw(st.sampled_from(['system', 'admin']))
    )


# Feature: ai-short-term-memory, Property 22: Context export completeness
@given(
    messages=st.lists(chat_message_strategy(), min_size=1, max_size=20),
    segments=st.lists(transcript_segment_strategy(), min_size=1, max_size=10),
    config=config_strategy()
)
@settings(max_examples=100, deadline=1000)
def test_context_export_completeness(messages, segments, config):
    """
    Property 22: Context export completeness
    
    For any current context state, exporting should produce valid JSON containing
    all chat messages with metadata, all transcript segments with timestamps,
    and the current configuration.
    
    Validates: Requirements 7.1, 7.2, 7.3, 7.4
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository and service
        repo = ContextRepository(db_path)
        service = ContextService(repo)
        
        # Save configuration
        repo.save_config(config)
        
        # Add chat messages
        for message in messages:
            service.add_chat_message(message)
        
        # Add transcript segments
        for segment in segments:
            service.add_transcript_segment(segment)
        
        # Get current context (simulating export)
        context = service.get_current_context()
        current_config = service.get_config()
        
        # Build export data (same as API does)
        export_data = {
            'exported_at': datetime.now().isoformat(),
            'chat_messages': [msg.to_dict() for msg in context.chat_messages],
            'transcript': {
                'text': context.transcript_text,
                'segments': [seg.to_dict() for seg in context.transcript_segments],
                'total_chars': context.total_transcript_chars
            },
            'config': current_config.to_dict(),
            'metadata': {
                'total_chat_messages': context.total_chat_messages,
                'total_transcript_chars': context.total_transcript_chars,
                'export_version': '1.0'
            }
        }
        
        # Property 1: Export data should be valid JSON
        json_str = json.dumps(export_data)
        parsed_data = json.loads(json_str)
        assert parsed_data is not None, "Export data should be valid JSON"
        
        # Property 2: All chat messages should be included with full metadata
        assert 'chat_messages' in parsed_data, "Export should contain chat_messages"
        exported_messages = parsed_data['chat_messages']
        
        # Check that we have messages (limited by config)
        expected_message_count = min(len(messages), config.chat_message_limit)
        assert len(exported_messages) == expected_message_count, \
            f"Export should contain {expected_message_count} messages, got {len(exported_messages)}"
        
        # Property 3: Each chat message should have required fields
        for msg in exported_messages:
            assert 'id' in msg, "Chat message should have id"
            assert 'username' in msg, "Chat message should have username"
            assert 'message' in msg, "Chat message should have message text"
            assert 'timestamp' in msg, "Chat message should have timestamp"
            assert 'platform' in msg, "Chat message should have platform"
            assert 'metadata' in msg, "Chat message should have metadata"
            assert 'created_at' in msg, "Chat message should have created_at"
        
        # Property 4: All transcript segments should be included with timestamps
        assert 'transcript' in parsed_data, "Export should contain transcript"
        assert 'segments' in parsed_data['transcript'], "Transcript should contain segments"
        exported_segments = parsed_data['transcript']['segments']
        
        # Check that we have segments (may be trimmed by char limit)
        assert len(exported_segments) > 0, "Export should contain transcript segments"
        
        # Property 5: Each transcript segment should have required fields
        for seg in exported_segments:
            assert 'id' in seg, "Transcript segment should have id"
            assert 'text' in seg, "Transcript segment should have text"
            assert 'timestamp' in seg, "Transcript segment should have timestamp"
            assert 'confidence' in seg, "Transcript segment should have confidence"
            assert 'created_at' in seg, "Transcript segment should have created_at"
        
        # Property 6: Transcript text should be included
        assert 'text' in parsed_data['transcript'], "Transcript should contain text"
        assert isinstance(parsed_data['transcript']['text'], str), "Transcript text should be a string"
        
        # Property 7: Transcript total_chars should be included
        assert 'total_chars' in parsed_data['transcript'], "Transcript should contain total_chars"
        assert isinstance(parsed_data['transcript']['total_chars'], int), "Total chars should be an integer"
        
        # Property 8: Current configuration should be included
        assert 'config' in parsed_data, "Export should contain config"
        exported_config = parsed_data['config']
        assert 'chat_message_limit' in exported_config, "Config should have chat_message_limit"
        assert 'transcript_char_limit' in exported_config, "Config should have transcript_char_limit"
        assert 'updated_at' in exported_config, "Config should have updated_at"
        assert 'updated_by' in exported_config, "Config should have updated_by"
        
        # Property 9: Metadata should be included
        assert 'metadata' in parsed_data, "Export should contain metadata"
        assert 'total_chat_messages' in parsed_data['metadata'], "Metadata should have total_chat_messages"
        assert 'total_transcript_chars' in parsed_data['metadata'], "Metadata should have total_transcript_chars"
        assert 'export_version' in parsed_data['metadata'], "Metadata should have export_version"
        
        # Property 10: exported_at timestamp should be included
        assert 'exported_at' in parsed_data, "Export should contain exported_at timestamp"
        # Verify it's a valid ISO format timestamp
        datetime.fromisoformat(parsed_data['exported_at'])
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)


# Feature: ai-short-term-memory, Property 22: Context export completeness (empty context)
@given(config=config_strategy())
@settings(max_examples=100, deadline=500)
def test_context_export_completeness_empty_context(config):
    """
    Property 22: Context export completeness (empty context)
    
    Export should work correctly even when context is empty.
    
    Validates: Requirements 7.1, 7.2, 7.3, 7.4
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository and service
        repo = ContextRepository(db_path)
        service = ContextService(repo)
        
        # Save configuration
        repo.save_config(config)
        
        # Get current context (empty)
        context = service.get_current_context()
        current_config = service.get_config()
        
        # Build export data
        export_data = {
            'exported_at': datetime.now().isoformat(),
            'chat_messages': [msg.to_dict() for msg in context.chat_messages],
            'transcript': {
                'text': context.transcript_text,
                'segments': [seg.to_dict() for seg in context.transcript_segments],
                'total_chars': context.total_transcript_chars
            },
            'config': current_config.to_dict(),
            'metadata': {
                'total_chat_messages': context.total_chat_messages,
                'total_transcript_chars': context.total_transcript_chars,
                'export_version': '1.0'
            }
        }
        
        # Property: Export should be valid JSON even with empty context
        json_str = json.dumps(export_data)
        parsed_data = json.loads(json_str)
        
        assert parsed_data is not None, "Export data should be valid JSON"
        assert len(parsed_data['chat_messages']) == 0, "Empty context should have 0 messages"
        assert len(parsed_data['transcript']['segments']) == 0, "Empty context should have 0 segments"
        assert parsed_data['transcript']['text'] == '', "Empty context should have empty transcript text"
        assert parsed_data['config'] is not None, "Config should still be included"
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
