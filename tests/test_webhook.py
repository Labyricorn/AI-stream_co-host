"""
Unit tests for webhook endpoint.
Tests webhook request handling, validation, and async processing.
"""
import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from flask import Flask
from routes.webhook import webhook_bp, init_webhook
from services.transaction_service import TransactionService
from models.transaction import Transaction
from datetime import datetime


@pytest.fixture
def app():
    """Create Flask app for testing."""
    app = Flask(__name__)
    app.config['TESTING'] = True
    app.register_blueprint(webhook_bp)
    return app


@pytest.fixture
def client(app):
    """Create test client."""
    return app.test_client()


@pytest.fixture
def mock_transaction_service():
    """Create mock transaction service."""
    service = Mock(spec=TransactionService)
    return service


@pytest.fixture
def sample_transaction():
    """Create sample transaction for testing."""
    return Transaction(
        id='test-transaction-id-123',
        created_at=datetime.now(),
        updated_at=datetime.now(),
        status='pending',
        trigger_source='twitch_chat',
        trigger_user='testuser',
        trigger_message='!askbot what is python?',
        trigger_timestamp=datetime.now(),
        trigger_metadata={'event': 'chat_command', 'platform': 'twitch'}
    )


def test_valid_webhook_request_handling(client, mock_transaction_service, sample_transaction):
    """
    Test that valid webhook requests are handled correctly.
    Requirements: 9.4
    """
    # Initialize webhook with mock service
    init_webhook(mock_transaction_service)
    mock_transaction_service.create_transaction.return_value = sample_transaction
    
    # Prepare valid webhook payload
    payload = {
        'event': 'chat_command',
        'user': 'testuser',
        'message': '!askbot what is python?',
        'timestamp': '2025-11-20T10:30:00Z',
        'platform': 'twitch'
    }
    
    # Send request
    with patch('threading.Thread') as mock_thread:
        response = client.post(
            '/webhook/streamerbot',
            data=json.dumps(payload),
            content_type='application/json'
        )
    
    # Verify response
    assert response.status_code == 202  # Accepted for async processing
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['transaction_id'] == 'test-transaction-id-123'
    assert data['message'] == 'Processing request'
    
    # Verify transaction was created with correct data
    mock_transaction_service.create_transaction.assert_called_once()
    call_args = mock_transaction_service.create_transaction.call_args[0][0]
    assert call_args['source'] == 'twitch'  # Uses platform field as source
    assert call_args['user'] == 'testuser'
    assert call_args['message'] == '!askbot what is python?'
    assert call_args['timestamp'] == '2025-11-20T10:30:00Z'
    assert call_args['metadata']['event'] == 'chat_command'
    
    # Verify async processing was initiated
    mock_thread.assert_called_once()


def test_invalid_content_type_rejection(client, mock_transaction_service):
    """
    Test that requests without JSON content type are rejected.
    Requirements: 9.4
    """
    init_webhook(mock_transaction_service)
    
    # Send request with wrong content type
    response = client.post(
        '/webhook/streamerbot',
        data='not json',
        content_type='text/plain'
    )
    
    # Verify error response
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'INVALID_CONTENT_TYPE'
    assert 'application/json' in data['error']['message']
    
    # Verify no transaction was created
    mock_transaction_service.create_transaction.assert_not_called()


def test_empty_request_rejection(client, mock_transaction_service):
    """
    Test that empty requests are rejected.
    Requirements: 9.4
    """
    init_webhook(mock_transaction_service)
    
    # Send empty request
    response = client.post(
        '/webhook/streamerbot',
        data=json.dumps(None),
        content_type='application/json'
    )
    
    # Verify error response
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'EMPTY_REQUEST'
    
    # Verify no transaction was created
    mock_transaction_service.create_transaction.assert_not_called()


def test_missing_required_field_rejection(client, mock_transaction_service):
    """
    Test that requests missing required fields are rejected.
    Requirements: 9.4
    """
    init_webhook(mock_transaction_service)
    
    # Send request without 'message' field
    payload = {
        'event': 'chat_command',
        'user': 'testuser',
        'platform': 'twitch'
    }
    
    response = client.post(
        '/webhook/streamerbot',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    # Verify error response
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'MISSING_FIELD'
    assert 'message' in data['error']['message']
    
    # Verify no transaction was created
    mock_transaction_service.create_transaction.assert_not_called()


def test_minimal_valid_request(client, mock_transaction_service, sample_transaction):
    """
    Test that minimal valid requests (only message field) are accepted.
    Requirements: 9.4
    """
    init_webhook(mock_transaction_service)
    mock_transaction_service.create_transaction.return_value = sample_transaction
    
    # Send minimal payload with only required field
    payload = {
        'message': '!askbot hello'
    }
    
    with patch('threading.Thread'):
        response = client.post(
            '/webhook/streamerbot',
            data=json.dumps(payload),
            content_type='application/json'
        )
    
    # Verify response
    assert response.status_code == 202
    data = json.loads(response.data)
    assert data['success'] is True
    
    # Verify transaction was created with defaults
    mock_transaction_service.create_transaction.assert_called_once()
    call_args = mock_transaction_service.create_transaction.call_args[0][0]
    assert call_args['message'] == '!askbot hello'
    assert call_args['source'] == 'twitch_chat'  # Default value
    assert call_args['user'] is None
    assert call_args['metadata']['platform'] == 'twitch'  # Default value


def test_async_transaction_processing(client, mock_transaction_service, sample_transaction):
    """
    Test that transaction processing happens asynchronously.
    Requirements: 9.4
    """
    init_webhook(mock_transaction_service)
    mock_transaction_service.create_transaction.return_value = sample_transaction
    
    payload = {
        'message': '!askbot test',
        'user': 'testuser'
    }
    
    # Mock threading to verify async behavior
    with patch('threading.Thread') as mock_thread_class:
        mock_thread = MagicMock()
        mock_thread_class.return_value = mock_thread
        
        response = client.post(
            '/webhook/streamerbot',
            data=json.dumps(payload),
            content_type='application/json'
        )
        
        # Verify thread was created and started
        mock_thread_class.assert_called_once()
        thread_call_kwargs = mock_thread_class.call_args[1]
        assert thread_call_kwargs['target'] == mock_transaction_service.process_transaction
        assert thread_call_kwargs['args'] == (sample_transaction.id,)
        
        # Verify thread was set as daemon and started
        assert mock_thread.daemon is True
        mock_thread.start.assert_called_once()
        
        # Verify response was returned immediately (before processing completes)
        assert response.status_code == 202


def test_internal_error_handling(client, mock_transaction_service):
    """
    Test that internal errors are handled gracefully.
    Requirements: 9.4
    """
    init_webhook(mock_transaction_service)
    
    # Make create_transaction raise an exception
    mock_transaction_service.create_transaction.side_effect = Exception('Database connection failed')
    
    payload = {
        'message': '!askbot test'
    }
    
    response = client.post(
        '/webhook/streamerbot',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    # Verify error response
    assert response.status_code == 500
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'INTERNAL_ERROR'
    assert 'Database connection failed' in data['error']['message']


def test_webhook_with_all_optional_fields(client, mock_transaction_service, sample_transaction):
    """
    Test webhook with all optional fields populated.
    Requirements: 9.4
    """
    init_webhook(mock_transaction_service)
    mock_transaction_service.create_transaction.return_value = sample_transaction
    
    # Send request with all fields
    payload = {
        'event': 'chat_command',
        'user': 'testuser',
        'message': '!askbot what is python?',
        'timestamp': '2025-11-20T10:30:00Z',
        'platform': 'twitch'
    }
    
    with patch('threading.Thread'):
        response = client.post(
            '/webhook/streamerbot',
            data=json.dumps(payload),
            content_type='application/json'
        )
    
    # Verify all fields were passed correctly
    assert response.status_code == 202
    call_args = mock_transaction_service.create_transaction.call_args[0][0]
    assert call_args['source'] == 'twitch'
    assert call_args['user'] == 'testuser'
    assert call_args['message'] == '!askbot what is python?'
    assert call_args['timestamp'] == '2025-11-20T10:30:00Z'
    assert call_args['metadata']['event'] == 'chat_command'
    assert call_args['metadata']['platform'] == 'twitch'


def test_webhook_response_format(client, mock_transaction_service, sample_transaction):
    """
    Test that webhook response follows the expected format.
    Requirements: 9.4
    """
    init_webhook(mock_transaction_service)
    mock_transaction_service.create_transaction.return_value = sample_transaction
    
    payload = {'message': '!askbot test'}
    
    with patch('threading.Thread'):
        response = client.post(
            '/webhook/streamerbot',
            data=json.dumps(payload),
            content_type='application/json'
        )
    
    # Verify response structure
    data = json.loads(response.data)
    assert 'success' in data
    assert 'transaction_id' in data
    assert 'message' in data
    assert isinstance(data['success'], bool)
    assert isinstance(data['transaction_id'], str)
    assert isinstance(data['message'], str)
