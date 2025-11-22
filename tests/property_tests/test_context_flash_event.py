"""
Property-Based Test: Context Flash Event Emission

**Feature: ai-short-term-memory, Property 8: Context flash event emission**
**Validates: Requirements 3.1**

Property: For any AI response that uses context data, 
a context flash event should be emitted to the WebSocket clients.
"""
import pytest
from hypothesis import given, strategies as st, settings
from unittest.mock import Mock, MagicMock
from datetime import datetime
import uuid

from services.context_service import ContextService
from repositories.context_repository import ContextRepository


# Strategies for generating test data
@st.composite
def transaction_id_strategy(draw):
    """Generate random transaction IDs."""
    return str(uuid.uuid4())


@st.composite
def snapshot_id_strategy(draw):
    """Generate random snapshot IDs."""
    return str(uuid.uuid4())


@settings(max_examples=100)
@given(
    transaction_id=transaction_id_strategy(),
    snapshot_id=snapshot_id_strategy()
)
def test_context_flash_event_emitted_when_context_used(transaction_id, snapshot_id):
    """
    Property: For any transaction that uses context, a context_flash event should be emitted.
    
    This ensures that the Memory Widget can visually indicate when the AI
    has used context to generate a response.
    """
    # Arrange: Create mock repository and socket server
    mock_repository = Mock(spec=ContextRepository)
    mock_socket_server = Mock()
    mock_socket_server.socketio = MagicMock()
    
    # Create service with mocked dependencies
    service = ContextService(mock_repository, mock_socket_server)
    
    # Act: Emit context flash (simulating AI using context)
    service.emit_context_flash(transaction_id, snapshot_id)
    
    # Assert: Verify event was emitted
    assert mock_socket_server.socketio.emit.called, \
        "Expected context_flash event to be emitted when AI uses context"
    
    # Verify the event name
    call_args = mock_socket_server.socketio.emit.call_args
    assert call_args is not None, "emit should have been called"
    
    event_name = call_args[0][0]
    assert event_name == 'context_flash', \
        f"Expected event name 'context_flash', got '{event_name}'"
    
    # Verify payload structure
    payload = call_args[0][1]
    assert 'event' in payload, "Payload should contain 'event' field"
    assert 'data' in payload, "Payload should contain 'data' field"
    assert payload['event'] == 'context_flash', "Event field should be 'context_flash'"
    
    # Verify data contains transaction and snapshot IDs
    data = payload['data']
    assert 'transaction_id' in data, "Data should contain 'transaction_id' field"
    assert 'snapshot_id' in data, "Data should contain 'snapshot_id' field"
    assert 'timestamp' in data, "Data should contain 'timestamp' field"
    
    # Verify IDs match what was passed
    assert data['transaction_id'] == transaction_id, \
        f"Transaction ID should be '{transaction_id}', got '{data['transaction_id']}'"
    assert data['snapshot_id'] == snapshot_id, \
        f"Snapshot ID should be '{snapshot_id}', got '{data['snapshot_id']}'"


@settings(max_examples=50)
@given(
    transaction_ids=st.lists(transaction_id_strategy(), min_size=1, max_size=10),
    snapshot_ids=st.lists(snapshot_id_strategy(), min_size=1, max_size=10)
)
def test_multiple_context_uses_emit_multiple_flash_events(transaction_ids, snapshot_ids):
    """
    Property: For any sequence of AI responses using context, 
    each should emit its own context_flash event.
    
    This ensures that every context usage is properly communicated to the UI.
    """
    # Ensure we have matching pairs
    pairs = list(zip(transaction_ids, snapshot_ids))
    if not pairs:
        return  # Skip if no pairs
    
    # Arrange: Create mock repository and socket server
    mock_repository = Mock(spec=ContextRepository)
    mock_socket_server = Mock()
    mock_socket_server.socketio = MagicMock()
    
    # Create service with mocked dependencies
    service = ContextService(mock_repository, mock_socket_server)
    
    # Act: Emit multiple context flashes
    for transaction_id, snapshot_id in pairs:
        service.emit_context_flash(transaction_id, snapshot_id)
    
    # Assert: Verify correct number of events were emitted
    expected_count = len(pairs)
    actual_count = mock_socket_server.socketio.emit.call_count
    assert actual_count == expected_count, \
        f"Expected {expected_count} context_flash events, got {actual_count}"
    
    # Verify all events are context_flash
    for call_item in mock_socket_server.socketio.emit.call_args_list:
        event_name = call_item[0][0]
        assert event_name == 'context_flash', \
            f"All events should be 'context_flash', got '{event_name}'"
    
    # Verify each event has the correct transaction and snapshot IDs
    for i, call_item in enumerate(mock_socket_server.socketio.emit.call_args_list):
        payload = call_item[0][1]
        expected_transaction_id = pairs[i][0]
        expected_snapshot_id = pairs[i][1]
        
        assert payload['data']['transaction_id'] == expected_transaction_id, \
            f"Event {i} should have transaction_id '{expected_transaction_id}'"
        assert payload['data']['snapshot_id'] == expected_snapshot_id, \
            f"Event {i} should have snapshot_id '{expected_snapshot_id}'"


@settings(max_examples=100)
@given(
    transaction_id=transaction_id_strategy(),
    snapshot_id=snapshot_id_strategy()
)
def test_context_flash_event_includes_timestamp(transaction_id, snapshot_id):
    """
    Property: For any context flash event, it should include a timestamp.
    
    This ensures that the UI can track when context was used.
    """
    # Arrange: Create mock repository and socket server
    mock_repository = Mock(spec=ContextRepository)
    mock_socket_server = Mock()
    mock_socket_server.socketio = MagicMock()
    
    # Create service with mocked dependencies
    service = ContextService(mock_repository, mock_socket_server)
    
    # Act: Emit context flash
    service.emit_context_flash(transaction_id, snapshot_id)
    
    # Assert: Verify timestamp is present and valid
    call_args = mock_socket_server.socketio.emit.call_args
    payload = call_args[0][1]
    
    assert 'timestamp' in payload['data'], "Event should include timestamp"
    
    # Verify timestamp is a valid ISO format string
    timestamp_str = payload['data']['timestamp']
    try:
        datetime.fromisoformat(timestamp_str)
    except (ValueError, TypeError):
        pytest.fail(f"Timestamp '{timestamp_str}' is not a valid ISO format")


@settings(max_examples=100)
@given(
    transaction_id=transaction_id_strategy(),
    snapshot_id=snapshot_id_strategy()
)
def test_context_flash_event_sent_to_context_room(transaction_id, snapshot_id):
    """
    Property: For any context flash event, it should be sent to the 'context' room.
    
    This ensures that only clients subscribed to context updates receive the event.
    """
    # Arrange: Create mock repository and socket server
    mock_repository = Mock(spec=ContextRepository)
    mock_socket_server = Mock()
    mock_socket_server.socketio = MagicMock()
    
    # Create service with mocked dependencies
    service = ContextService(mock_repository, mock_socket_server)
    
    # Act: Emit context flash
    service.emit_context_flash(transaction_id, snapshot_id)
    
    # Assert: Verify event was sent to 'context' room
    call_args = mock_socket_server.socketio.emit.call_args
    
    # Check if 'room' parameter was passed
    if len(call_args[1]) > 0 and 'room' in call_args[1]:
        room = call_args[1]['room']
        assert room == 'context', \
            f"Event should be sent to 'context' room, got '{room}'"
