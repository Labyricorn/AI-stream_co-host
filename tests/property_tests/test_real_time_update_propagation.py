"""
Property-based tests for real-time update propagation via WebSocket.

Feature: live-transaction-inspector, Property 4: Real-time update propagation
Validates: Requirements 1.4
"""
import pytest
from hypothesis import given, strategies as st, settings
from unittest.mock import Mock, MagicMock, call
from datetime import datetime
from services.transaction_service import TransactionService
from repositories.transaction_repository import TransactionRepository
from services.prompt_service import PromptService
from clients.ollama_client import OllamaClient
from clients.streamerbot_client import StreamerbotClient
from models.transaction import Transaction


@st.composite
def transaction_trigger_data(draw):
    """Generate random transaction trigger data."""
    sources = ['twitch_chat', 'manual', 'discord', 'webhook']
    users = st.one_of(
        st.none(),
        st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd')))
    )
    
    return {
        'source': draw(st.sampled_from(sources)),
        'user': draw(users),
        'message': draw(st.text(min_size=10, max_size=200)),
        'timestamp': datetime.now().isoformat(),
        'metadata': {}
    }


@given(trigger_data=transaction_trigger_data())
@settings(max_examples=100, deadline=None)
def test_transaction_created_event_emitted(trigger_data):
    """
    Property 4: Real-time update propagation - transaction_created event
    
    For any new transaction created, the transaction_created event should be
    emitted via WebSocket without requiring a page refresh.
    
    Feature: live-transaction-inspector, Property 4: Real-time update propagation
    Validates: Requirements 1.4
    """
    # Arrange: Create mock socket server
    mock_socket_server = Mock()
    mock_socket_server.emit_transaction_created = Mock()
    
    # Create mock repository
    mock_repository = Mock(spec=TransactionRepository)
    mock_repository.create = Mock()
    
    # Create transaction service with mock socket server
    service = TransactionService(
        repository=mock_repository,
        socket_server=mock_socket_server
    )
    
    # Act: Create a transaction
    transaction = service.create_transaction(trigger_data)
    
    # Assert: Verify transaction_created event was emitted
    assert mock_socket_server.emit_transaction_created.called, \
        "transaction_created event should be emitted when transaction is created"
    
    # Verify the emitted data contains the transaction
    call_args = mock_socket_server.emit_transaction_created.call_args
    assert call_args is not None, "emit_transaction_created should be called with arguments"
    
    emitted_data = call_args[0][0]  # First positional argument
    assert emitted_data['id'] == transaction.id, \
        "Emitted transaction ID should match created transaction ID"
    assert emitted_data['status'] == 'pending', \
        "Emitted transaction should have pending status"


@given(
    trigger_data=transaction_trigger_data(),
    command_message=st.text(min_size=10, max_size=100)
)
@settings(max_examples=100, deadline=None)
def test_transaction_updated_events_during_pipeline(trigger_data, command_message):
    """
    Property 4: Real-time update propagation - transaction_updated events
    
    For any transaction progressing through the pipeline, transaction_updated
    events should be emitted at each stage completion.
    
    Feature: live-transaction-inspector, Property 4: Real-time update propagation
    Validates: Requirements 1.4
    """
    # Arrange: Create mock socket server
    mock_socket_server = Mock()
    mock_socket_server.emit_transaction_updated = Mock()
    
    # Create mock repository that returns a transaction
    mock_repository = Mock(spec=TransactionRepository)
    
    # Create a transaction object
    transaction = Transaction(
        id='test-id',
        created_at=datetime.now(),
        updated_at=datetime.now(),
        status='processing',
        trigger_source='twitch_chat',
        trigger_user='testuser',
        trigger_message=f'!askbot {command_message}',
        trigger_timestamp=datetime.now()
    )
    
    mock_repository.get_by_id = Mock(return_value=transaction)
    mock_repository.update = Mock()
    
    # Create mock clients
    mock_prompt_service = Mock(spec=PromptService)
    mock_prompt_service.assemble_prompt = Mock(return_value={
        'system_prompt': 'You are a helpful assistant',
        'user_input': command_message,
        'final_prompt': f'You are a helpful assistant\n\n{command_message}'
    })
    
    mock_ollama_client = Mock(spec=OllamaClient)
    mock_ollama_client.generate = Mock(return_value={
        'response': 'AI response here',
        'model': 'llama2'
    })
    
    mock_streamerbot_client = Mock(spec=StreamerbotClient)
    mock_streamerbot_client.format_message = Mock(return_value='AI response here')
    mock_streamerbot_client.send_message = Mock(return_value=True)
    
    # Create transaction service with mocks
    service = TransactionService(
        repository=mock_repository,
        prompt_service=mock_prompt_service,
        ollama_client=mock_ollama_client,
        streamerbot_client=mock_streamerbot_client,
        socket_server=mock_socket_server
    )
    
    # Act: Process the transaction
    service.process_transaction('test-id')
    
    # Assert: Verify transaction_updated was called multiple times (once per stage)
    assert mock_socket_server.emit_transaction_updated.call_count >= 3, \
        "transaction_updated should be emitted at least 3 times (prompt, AI response, format)"


@given(trigger_data=transaction_trigger_data())
@settings(max_examples=100, deadline=None)
def test_transaction_completed_event_emitted(trigger_data):
    """
    Property 4: Real-time update propagation - transaction_completed event
    
    For any transaction that completes successfully, the transaction_completed
    event should be emitted via WebSocket.
    
    Feature: live-transaction-inspector, Property 4: Real-time update propagation
    Validates: Requirements 1.4
    """
    # Arrange: Create mock socket server
    mock_socket_server = Mock()
    mock_socket_server.emit_transaction_completed = Mock()
    mock_socket_server.emit_transaction_updated = Mock()
    
    # Create mock repository
    mock_repository = Mock(spec=TransactionRepository)
    
    transaction = Transaction(
        id='test-id',
        created_at=datetime.now(),
        updated_at=datetime.now(),
        status='processing',
        trigger_source='twitch_chat',
        trigger_user='testuser',
        trigger_message='!askbot test query',
        trigger_timestamp=datetime.now()
    )
    
    mock_repository.get_by_id = Mock(return_value=transaction)
    mock_repository.update = Mock()
    
    # Create mock clients that succeed
    mock_prompt_service = Mock(spec=PromptService)
    mock_prompt_service.assemble_prompt = Mock(return_value={
        'system_prompt': 'System prompt',
        'user_input': 'test query',
        'final_prompt': 'System prompt\n\ntest query'
    })
    
    mock_ollama_client = Mock(spec=OllamaClient)
    mock_ollama_client.generate = Mock(return_value={
        'response': 'AI response',
        'model': 'llama2'
    })
    
    mock_streamerbot_client = Mock(spec=StreamerbotClient)
    mock_streamerbot_client.format_message = Mock(return_value='AI response')
    mock_streamerbot_client.send_message = Mock(return_value=True)
    
    # Create service
    service = TransactionService(
        repository=mock_repository,
        prompt_service=mock_prompt_service,
        ollama_client=mock_ollama_client,
        streamerbot_client=mock_streamerbot_client,
        socket_server=mock_socket_server
    )
    
    # Act: Process transaction
    service.process_transaction('test-id')
    
    # Assert: Verify transaction_completed was emitted
    assert mock_socket_server.emit_transaction_completed.called, \
        "transaction_completed event should be emitted when transaction completes successfully"


@given(trigger_data=transaction_trigger_data())
@settings(max_examples=100, deadline=None)
def test_transaction_failed_event_emitted_on_error(trigger_data):
    """
    Property 4: Real-time update propagation - transaction_failed event
    
    For any transaction that fails during processing, the transaction_failed
    event should be emitted via WebSocket.
    
    Feature: live-transaction-inspector, Property 4: Real-time update propagation
    Validates: Requirements 1.4
    """
    # Arrange: Create mock socket server
    mock_socket_server = Mock()
    mock_socket_server.emit_transaction_failed = Mock()
    mock_socket_server.emit_transaction_updated = Mock()
    
    # Create mock repository
    mock_repository = Mock(spec=TransactionRepository)
    
    transaction = Transaction(
        id='test-id',
        created_at=datetime.now(),
        updated_at=datetime.now(),
        status='processing',
        trigger_source='twitch_chat',
        trigger_user='testuser',
        trigger_message='!askbot test query',
        trigger_timestamp=datetime.now()
    )
    
    mock_repository.get_by_id = Mock(return_value=transaction)
    mock_repository.update = Mock()
    
    # Create mock clients where Ollama fails
    mock_prompt_service = Mock(spec=PromptService)
    mock_prompt_service.assemble_prompt = Mock(return_value={
        'system_prompt': 'System prompt',
        'user_input': 'test query',
        'final_prompt': 'System prompt\n\ntest query'
    })
    
    mock_ollama_client = Mock(spec=OllamaClient)
    mock_ollama_client.generate = Mock(side_effect=Exception("Ollama connection failed"))
    
    mock_streamerbot_client = Mock(spec=StreamerbotClient)
    
    # Create service
    service = TransactionService(
        repository=mock_repository,
        prompt_service=mock_prompt_service,
        ollama_client=mock_ollama_client,
        streamerbot_client=mock_streamerbot_client,
        socket_server=mock_socket_server
    )
    
    # Act: Process transaction (should fail)
    service.process_transaction('test-id')
    
    # Assert: Verify transaction_failed was emitted
    assert mock_socket_server.emit_transaction_failed.called, \
        "transaction_failed event should be emitted when transaction fails"
