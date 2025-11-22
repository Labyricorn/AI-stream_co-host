"""
Property-Based Test: Context Update Notification

**Feature: ai-short-term-memory, Property 25: Context update notification**
**Validates: Requirements 8.3**

Property: For any context update (new message or transcript segment), 
an event should be emitted that can be received by the prompt assembly system.
"""
import pytest
from hypothesis import given, strategies as st, settings
from unittest.mock import Mock, MagicMock, call
from datetime import datetime
import uuid

from services.context_service import ContextService
from repositories.context_repository import ContextRepository
from models.context import ChatMessage, TranscriptSegment


# Strategies for generating test data
@st.composite
def chat_message_strategy(draw):
    """Generate random ChatMessage objects."""
    return ChatMessage(
        id=str(uuid.uuid4()),
        username=draw(st.text(min_size=1, max_size=20, alphabet=st.characters(blacklist_characters='\x00\n\r'))),
        message=draw(st.text(min_size=1, max_size=200, alphabet=st.characters(blacklist_characters='\x00'))),
        timestamp=datetime.now(),
        platform=draw(st.sampled_from(['twitch', 'youtube', 'discord'])),
        metadata={},
        created_at=datetime.now()
    )


@st.composite
def transcript_segment_strategy(draw):
    """Generate random TranscriptSegment objects."""
    return TranscriptSegment(
        id=str(uuid.uuid4()),
        text=draw(st.text(min_size=1, max_size=200, alphabet=st.characters(blacklist_characters='\x00'))),
        timestamp=datetime.now(),
        confidence=draw(st.floats(min_value=0.0, max_value=1.0)),
        speaker=draw(st.one_of(st.none(), st.text(min_size=1, max_size=20))),
        created_at=datetime.now()
    )


@settings(max_examples=100)
@given(message=chat_message_strategy())
def test_chat_message_update_emits_event(message):
    """
    Property: For any chat message added to context, an event should be emitted.
    
    This ensures that the prompt assembly system and other components can be
    notified when new context data becomes available.
    """
    # Arrange: Create mock repository and socket server
    mock_repository = Mock(spec=ContextRepository)
    mock_socket_server = Mock()
    mock_socket_server.socketio = MagicMock()
    
    # Mock repository methods
    from models.context import ContextConfig
    mock_config = ContextConfig(
        chat_message_limit=15,
        transcript_char_limit=2000,
        updated_at=datetime.now(),
        updated_by='system'
    )
    mock_repository.get_config.return_value = mock_config
    mock_repository.get_recent_chat_messages.return_value = []
    
    # Create service with mocked dependencies
    service = ContextService(mock_repository, mock_socket_server)
    
    # Act: Add chat message
    service.add_chat_message(message)
    
    # Assert: Verify event was emitted
    assert mock_socket_server.socketio.emit.called, \
        "Expected context_updated event to be emitted when chat message is added"
    
    # Verify the event name and structure
    call_args = mock_socket_server.socketio.emit.call_args
    assert call_args is not None, "emit should have been called"
    
    event_name = call_args[0][0]
    assert event_name == 'context_updated', \
        f"Expected event name 'context_updated', got '{event_name}'"
    
    # Verify payload structure
    payload = call_args[0][1]
    assert 'event' in payload, "Payload should contain 'event' field"
    assert 'data' in payload, "Payload should contain 'data' field"
    assert payload['event'] == 'context_updated', "Event field should be 'context_updated'"
    assert 'type' in payload['data'], "Data should contain 'type' field"
    assert payload['data']['type'] == 'chat_message', "Type should be 'chat_message'"
    assert 'update' in payload['data'], "Data should contain 'update' field"
    assert 'timestamp' in payload['data'], "Data should contain 'timestamp' field"


@settings(max_examples=100)
@given(segment=transcript_segment_strategy())
def test_transcript_segment_update_emits_event(segment):
    """
    Property: For any transcript segment added to context, an event should be emitted.
    
    This ensures that the prompt assembly system and other components can be
    notified when new transcript data becomes available.
    """
    # Arrange: Create mock repository and socket server
    mock_repository = Mock(spec=ContextRepository)
    mock_socket_server = Mock()
    mock_socket_server.socketio = MagicMock()
    
    # Mock repository methods
    from models.context import ContextConfig
    mock_config = ContextConfig(
        chat_message_limit=15,
        transcript_char_limit=2000,
        updated_at=datetime.now(),
        updated_by='system'
    )
    mock_repository.get_config.return_value = mock_config
    mock_repository.get_recent_transcript.return_value = ('', [])
    
    # Create service with mocked dependencies
    service = ContextService(mock_repository, mock_socket_server)
    
    # Act: Add transcript segment
    service.add_transcript_segment(segment)
    
    # Assert: Verify event was emitted
    assert mock_socket_server.socketio.emit.called, \
        "Expected context_updated event to be emitted when transcript segment is added"
    
    # Verify the event name and structure
    call_args = mock_socket_server.socketio.emit.call_args
    assert call_args is not None, "emit should have been called"
    
    event_name = call_args[0][0]
    assert event_name == 'context_updated', \
        f"Expected event name 'context_updated', got '{event_name}'"
    
    # Verify payload structure
    payload = call_args[0][1]
    assert 'event' in payload, "Payload should contain 'event' field"
    assert 'data' in payload, "Payload should contain 'data' field"
    assert payload['event'] == 'context_updated', "Event field should be 'context_updated'"
    assert 'type' in payload['data'], "Data should contain 'type' field"
    assert payload['data']['type'] == 'transcript_segment', "Type should be 'transcript_segment'"
    assert 'update' in payload['data'], "Data should contain 'update' field"
    assert 'timestamp' in payload['data'], "Data should contain 'timestamp' field"


@settings(max_examples=50)
@given(
    messages=st.lists(chat_message_strategy(), min_size=1, max_size=10),
    segments=st.lists(transcript_segment_strategy(), min_size=1, max_size=10)
)
def test_multiple_updates_emit_multiple_events(messages, segments):
    """
    Property: For any sequence of context updates, each update should emit its own event.
    
    This ensures that all context changes are properly communicated to listening components.
    """
    # Arrange: Create mock repository and socket server
    mock_repository = Mock(spec=ContextRepository)
    mock_socket_server = Mock()
    mock_socket_server.socketio = MagicMock()
    
    # Mock repository methods
    from models.context import ContextConfig
    mock_config = ContextConfig(
        chat_message_limit=15,
        transcript_char_limit=2000,
        updated_at=datetime.now(),
        updated_by='system'
    )
    mock_repository.get_config.return_value = mock_config
    mock_repository.get_recent_chat_messages.return_value = []
    mock_repository.get_recent_transcript.return_value = ('', [])
    
    # Create service with mocked dependencies
    service = ContextService(mock_repository, mock_socket_server)
    
    # Act: Add multiple messages and segments
    for message in messages:
        service.add_chat_message(message)
    
    for segment in segments:
        service.add_transcript_segment(segment)
    
    # Assert: Verify correct number of events were emitted
    total_updates = len(messages) + len(segments)
    assert mock_socket_server.socketio.emit.call_count == total_updates, \
        f"Expected {total_updates} events to be emitted, got {mock_socket_server.socketio.emit.call_count}"
    
    # Verify all events are context_updated
    for call_item in mock_socket_server.socketio.emit.call_args_list:
        event_name = call_item[0][0]
        assert event_name == 'context_updated', \
            f"All events should be 'context_updated', got '{event_name}'"
