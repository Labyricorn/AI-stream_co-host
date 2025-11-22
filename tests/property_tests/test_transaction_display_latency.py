"""
Property-based tests for transaction display latency in the admin dashboard.

Feature: live-transaction-inspector, Property 1: Transaction display latency
Validates: Requirements 1.1
"""
import pytest
from hypothesis import given, strategies as st, settings
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime
import time
from services.transaction_service import TransactionService
from repositories.transaction_repository import TransactionRepository
from models.transaction import Transaction


@st.composite
def transaction_data(draw):
    """Generate random transaction data."""
    sources = ['twitch_chat', 'manual', 'discord', 'webhook', 'api']
    statuses = ['pending', 'processing', 'completed', 'failed']
    users = st.one_of(
        st.none(),
        st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd')))
    )
    
    return {
        'id': draw(st.uuids()).hex,
        'created_at': datetime.now(),
        'updated_at': datetime.now(),
        'status': draw(st.sampled_from(statuses)),
        'trigger_source': draw(st.sampled_from(sources)),
        'trigger_user': draw(users),
        'trigger_message': draw(st.text(min_size=10, max_size=200)),
        'trigger_timestamp': datetime.now(),
        'trigger_metadata': {},
        'system_prompt': draw(st.text(min_size=10, max_size=100)),
        'user_input': draw(st.text(min_size=5, max_size=100)),
        'final_prompt': draw(st.text(min_size=20, max_size=200)),
        'prompt_assembled_at': datetime.now(),
        'ai_response_raw': draw(st.text(min_size=10, max_size=500)),
        'ai_model': 'llama2',
        'ai_response_received_at': datetime.now(),
        'ai_error': None,
        'outbound_message': draw(st.text(min_size=10, max_size=500)),
        'outbound_destination': 'twitch_chat',
        'outbound_sent_at': datetime.now(),
        'outbound_confirmed': True,
        'outbound_error': None,
        'processing_duration_ms': draw(st.integers(min_value=100, max_value=5000)),
        'stage_durations': {}
    }


@given(trans_data=transaction_data())
@settings(max_examples=100, deadline=None)
def test_websocket_broadcast_latency(trans_data):
    """
    Property 1: Transaction display latency - WebSocket broadcast
    
    For any AI interaction transaction, when it is created, the WebSocket
    broadcast should occur within 500 milliseconds to ensure the transaction
    appears in the Live Transaction Inspector within the required time.
    
    This test verifies that the server-side broadcast mechanism is fast enough
    to meet the 500ms requirement.
    
    Feature: live-transaction-inspector, Property 1: Transaction display latency
    Validates: Requirements 1.1
    """
    # Arrange: Create mock socket server that tracks timing
    mock_socket_server = Mock()
    broadcast_times = []
    
    def track_broadcast_time(*args, **kwargs):
        broadcast_times.append(time.time())
    
    mock_socket_server.emit_transaction_created = Mock(side_effect=track_broadcast_time)
    
    # Create mock repository
    mock_repository = Mock(spec=TransactionRepository)
    mock_repository.create = Mock()
    
    # Create transaction service
    service = TransactionService(
        repository=mock_repository,
        socket_server=mock_socket_server
    )
    
    # Act: Create transaction and measure time
    start_time = time.time()
    
    trigger_data = {
        'source': trans_data['trigger_source'],
        'user': trans_data['trigger_user'],
        'message': trans_data['trigger_message'],
        'timestamp': trans_data['trigger_timestamp'].isoformat(),
        'metadata': trans_data['trigger_metadata']
    }
    
    transaction = service.create_transaction(trigger_data)
    
    end_time = time.time()
    
    # Assert: Verify broadcast occurred
    assert mock_socket_server.emit_transaction_created.called, \
        "WebSocket broadcast should occur when transaction is created"
    
    # Verify timing - broadcast should happen within 500ms
    if broadcast_times:
        broadcast_latency_ms = (broadcast_times[0] - start_time) * 1000
        
        assert broadcast_latency_ms < 500, \
            f"WebSocket broadcast latency ({broadcast_latency_ms:.2f}ms) should be less than 500ms"


@given(trans_data=transaction_data())
@settings(max_examples=100, deadline=None)
def test_transaction_creation_performance(trans_data):
    """
    Property 1: Transaction display latency - Creation performance
    
    For any transaction, the creation process (including database write and
    WebSocket broadcast) should complete quickly enough to support the 500ms
    display latency requirement.
    
    Feature: live-transaction-inspector, Property 1: Transaction display latency
    Validates: Requirements 1.1
    """
    # Arrange: Create mock components
    mock_socket_server = Mock()
    mock_socket_server.emit_transaction_created = Mock()
    
    mock_repository = Mock(spec=TransactionRepository)
    mock_repository.create = Mock()
    
    # Create service
    service = TransactionService(
        repository=mock_repository,
        socket_server=mock_socket_server
    )
    
    # Act: Measure transaction creation time
    start_time = time.perf_counter()
    
    trigger_data = {
        'source': trans_data['trigger_source'],
        'user': trans_data['trigger_user'],
        'message': trans_data['trigger_message'],
        'timestamp': trans_data['trigger_timestamp'].isoformat(),
        'metadata': trans_data['trigger_metadata']
    }
    
    transaction = service.create_transaction(trigger_data)
    
    end_time = time.perf_counter()
    creation_time_ms = (end_time - start_time) * 1000
    
    # Assert: Creation should be fast (well under 500ms to allow for network latency)
    # We use 100ms as a reasonable threshold for server-side processing
    assert creation_time_ms < 100, \
        f"Transaction creation time ({creation_time_ms:.2f}ms) should be less than 100ms to support 500ms display latency"
    
    # Verify transaction was created
    assert transaction is not None, "Transaction should be created"
    assert transaction.id is not None, "Transaction should have an ID"
    
    # Verify broadcast occurred
    assert mock_socket_server.emit_transaction_created.called, \
        "WebSocket broadcast should occur"


@given(trans_data=transaction_data())
@settings(max_examples=100, deadline=None)
def test_transaction_update_broadcast_latency(trans_data):
    """
    Property 1: Transaction display latency - Update broadcast
    
    For any transaction update during pipeline processing, the WebSocket
    broadcast should occur quickly to ensure real-time updates appear
    within the 500ms requirement.
    
    Feature: live-transaction-inspector, Property 1: Transaction display latency
    Validates: Requirements 1.1
    """
    # Arrange: Create mock socket server
    mock_socket_server = Mock()
    broadcast_times = []
    
    def track_update_time(*args, **kwargs):
        broadcast_times.append(time.time())
    
    mock_socket_server.emit_transaction_updated = Mock(side_effect=track_update_time)
    
    # Create mock repository
    mock_repository = Mock(spec=TransactionRepository)
    
    # Create a transaction
    transaction = Transaction(
        id=trans_data['id'],
        created_at=trans_data['created_at'],
        updated_at=trans_data['updated_at'],
        status='processing',
        trigger_source=trans_data['trigger_source'],
        trigger_user=trans_data['trigger_user'],
        trigger_message=trans_data['trigger_message'],
        trigger_timestamp=trans_data['trigger_timestamp']
    )
    
    mock_repository.get_by_id = Mock(return_value=transaction)
    mock_repository.update = Mock()
    
    # Create service
    service = TransactionService(
        repository=mock_repository,
        socket_server=mock_socket_server
    )
    
    # Act: Update transaction via repository and measure time
    start_time = time.time()
    
    # Simulate what happens during pipeline processing
    mock_repository.update(
        transaction.id,
        {
            'system_prompt': trans_data['system_prompt'],
            'user_input': trans_data['user_input'],
            'final_prompt': trans_data['final_prompt']
        }
    )
    
    # Call the internal emit method that would be called during processing
    service._emit_transaction_update(transaction.id)
    
    end_time = time.time()
    
    # Assert: Verify broadcast occurred
    assert mock_socket_server.emit_transaction_updated.called, \
        "WebSocket broadcast should occur when transaction is updated"
    
    # Verify timing
    if broadcast_times:
        broadcast_latency_ms = (broadcast_times[0] - start_time) * 1000
        
        assert broadcast_latency_ms < 500, \
            f"Update broadcast latency ({broadcast_latency_ms:.2f}ms) should be less than 500ms"


@given(
    num_transactions=st.integers(min_value=1, max_value=10),
    trans_data=transaction_data()
)
@settings(max_examples=50, deadline=None)
def test_concurrent_transaction_broadcast_performance(num_transactions, trans_data):
    """
    Property 1: Transaction display latency - Concurrent transactions
    
    For any set of concurrent transactions, each should be broadcast within
    500ms to ensure the dashboard can display multiple simultaneous AI
    interactions in real-time.
    
    Feature: live-transaction-inspector, Property 1: Transaction display latency
    Validates: Requirements 1.1
    """
    # Arrange: Create mock components
    mock_socket_server = Mock()
    broadcast_times = []
    
    def track_broadcast(*args, **kwargs):
        broadcast_times.append(time.time())
    
    mock_socket_server.emit_transaction_created = Mock(side_effect=track_broadcast)
    
    mock_repository = Mock(spec=TransactionRepository)
    mock_repository.create = Mock()
    
    # Create service
    service = TransactionService(
        repository=mock_repository,
        socket_server=mock_socket_server
    )
    
    # Act: Create multiple transactions
    start_time = time.time()
    transactions = []
    
    for i in range(num_transactions):
        trigger_data = {
            'source': trans_data['trigger_source'],
            'user': trans_data['trigger_user'],
            'message': f"{trans_data['trigger_message']} {i}",
            'timestamp': datetime.now().isoformat(),
            'metadata': {}
        }
        
        transaction = service.create_transaction(trigger_data)
        transactions.append(transaction)
    
    end_time = time.time()
    
    # Assert: All transactions should be created
    assert len(transactions) == num_transactions, \
        f"Should create {num_transactions} transactions"
    
    # All broadcasts should have occurred
    assert mock_socket_server.emit_transaction_created.call_count == num_transactions, \
        f"Should broadcast {num_transactions} times"
    
    # Each broadcast should be within 500ms of its creation
    # (In practice, they should all be much faster)
    total_time_ms = (end_time - start_time) * 1000
    avg_time_per_transaction = total_time_ms / num_transactions
    
    assert avg_time_per_transaction < 500, \
        f"Average time per transaction ({avg_time_per_transaction:.2f}ms) should be less than 500ms"
