"""
Unit tests for REST API endpoints.
Tests transaction retrieval, search, health check, and error handling.
"""
import pytest
import json
from unittest.mock import Mock, MagicMock
from flask import Flask
from routes.api import api_bp, init_api
from services.transaction_service import TransactionService
from clients.ollama_client import OllamaClient
from models.transaction import Transaction
from datetime import datetime


@pytest.fixture
def app():
    """Create Flask app for testing."""
    app = Flask(__name__)
    app.config['TESTING'] = True
    app.register_blueprint(api_bp)
    return app


@pytest.fixture
def client(app):
    """Create test client."""
    return app.test_client()


@pytest.fixture
def mock_transaction_service():
    """Create mock transaction service."""
    service = Mock(spec=TransactionService)
    service.repository = Mock()
    return service


@pytest.fixture
def mock_ollama_client():
    """Create mock Ollama client."""
    return Mock(spec=OllamaClient)


@pytest.fixture
def sample_transactions():
    """Create sample transactions for testing."""
    now = datetime.now()
    return [
        Transaction(
            id='transaction-1',
            created_at=now,
            updated_at=now,
            status='completed',
            trigger_source='twitch_chat',
            trigger_user='user1',
            trigger_message='!askbot what is python?',
            trigger_timestamp=now,
            trigger_metadata={'event': 'chat_command'},
            system_prompt='You are helpful',
            user_input='what is python?',
            final_prompt='You are helpful\n\nwhat is python?',
            ai_response_raw='Python is a programming language',
            ai_model='llama2',
            outbound_message='Python is a programming language',
            outbound_destination='twitch_chat',
            outbound_confirmed=True,
            processing_duration_ms=1500
        ),
        Transaction(
            id='transaction-2',
            created_at=now,
            updated_at=now,
            status='pending',
            trigger_source='twitch_chat',
            trigger_user='user2',
            trigger_message='!askbot hello',
            trigger_timestamp=now,
            trigger_metadata={}
        )
    ]


def test_get_transactions_default_limit(client, mock_transaction_service, mock_ollama_client, sample_transactions):
    """
    Test retrieving transactions with default limit.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.get_recent_transactions.return_value = sample_transactions
    
    response = client.get('/api/transactions')
    
    # Verify response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['count'] == 2
    assert len(data['transactions']) == 2
    
    # Verify service was called with default limit
    mock_transaction_service.get_recent_transactions.assert_called_once_with(50)
    
    # Verify transaction data structure
    assert data['transactions'][0]['id'] == 'transaction-1'
    assert data['transactions'][0]['status'] == 'completed'
    assert data['transactions'][1]['id'] == 'transaction-2'


def test_get_transactions_custom_limit(client, mock_transaction_service, mock_ollama_client, sample_transactions):
    """
    Test retrieving transactions with custom limit.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.get_recent_transactions.return_value = [sample_transactions[0]]
    
    response = client.get('/api/transactions?limit=10')
    
    # Verify response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['count'] == 1
    
    # Verify service was called with custom limit
    mock_transaction_service.get_recent_transactions.assert_called_once_with(10)


def test_get_transactions_invalid_limit_negative(client, mock_transaction_service, mock_ollama_client):
    """
    Test that negative limit values are rejected.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    
    response = client.get('/api/transactions?limit=-1')
    
    # Verify error response
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'INVALID_PARAMETER'
    assert 'positive integer' in data['error']['message']
    
    # Verify service was not called
    mock_transaction_service.get_recent_transactions.assert_not_called()


def test_get_transactions_invalid_limit_too_large(client, mock_transaction_service, mock_ollama_client):
    """
    Test that limit values exceeding maximum are rejected.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    
    response = client.get('/api/transactions?limit=2000')
    
    # Verify error response
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'INVALID_PARAMETER'
    assert 'cannot exceed 1000' in data['error']['message']


def test_get_transactions_empty_result(client, mock_transaction_service, mock_ollama_client):
    """
    Test retrieving transactions when database is empty.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.get_recent_transactions.return_value = []
    
    response = client.get('/api/transactions')
    
    # Verify response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['count'] == 0
    assert data['transactions'] == []


def test_get_transactions_internal_error(client, mock_transaction_service, mock_ollama_client):
    """
    Test error handling when service fails.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.get_recent_transactions.side_effect = Exception('Database error')
    
    response = client.get('/api/transactions')
    
    # Verify error response
    assert response.status_code == 500
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'INTERNAL_ERROR'
    assert 'Database error' in data['error']['message']


def test_get_transaction_by_id_found(client, mock_transaction_service, mock_ollama_client, sample_transactions):
    """
    Test retrieving a specific transaction by ID.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.get_transaction.return_value = sample_transactions[0]
    
    response = client.get('/api/transactions/transaction-1')
    
    # Verify response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['transaction']['id'] == 'transaction-1'
    assert data['transaction']['status'] == 'completed'
    assert data['transaction']['trigger_user'] == 'user1'
    
    # Verify service was called with correct ID
    mock_transaction_service.get_transaction.assert_called_once_with('transaction-1')


def test_get_transaction_by_id_not_found(client, mock_transaction_service, mock_ollama_client):
    """
    Test retrieving a non-existent transaction.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.get_transaction.return_value = None
    
    response = client.get('/api/transactions/nonexistent-id')
    
    # Verify 404 response
    assert response.status_code == 404
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'NOT_FOUND'
    assert 'nonexistent-id' in data['error']['message']


def test_get_transaction_internal_error(client, mock_transaction_service, mock_ollama_client):
    """
    Test error handling when retrieving transaction fails.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.get_transaction.side_effect = Exception('Database connection lost')
    
    response = client.get('/api/transactions/transaction-1')
    
    # Verify error response
    assert response.status_code == 500
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'INTERNAL_ERROR'


def test_search_transactions_with_text_filter(client, mock_transaction_service, mock_ollama_client, sample_transactions):
    """
    Test searching transactions with text filter.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.search_transactions.return_value = [sample_transactions[0]]
    
    response = client.get('/api/transactions/search?text=python')
    
    # Verify response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['count'] == 1
    assert data['filters']['text'] == 'python'
    
    # Verify service was called with correct filters
    mock_transaction_service.search_transactions.assert_called_once()
    call_args = mock_transaction_service.search_transactions.call_args[0][0]
    assert call_args['text'] == 'python'
    assert call_args['limit'] == 100  # Default limit


def test_search_transactions_with_source_filter(client, mock_transaction_service, mock_ollama_client, sample_transactions):
    """
    Test searching transactions with trigger source filter.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.search_transactions.return_value = sample_transactions
    
    response = client.get('/api/transactions/search?trigger_source=twitch_chat')
    
    # Verify response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['filters']['trigger_source'] == 'twitch_chat'
    
    # Verify service was called with correct filters
    call_args = mock_transaction_service.search_transactions.call_args[0][0]
    assert call_args['trigger_source'] == 'twitch_chat'


def test_search_transactions_with_user_filter(client, mock_transaction_service, mock_ollama_client, sample_transactions):
    """
    Test searching transactions with user filter.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.search_transactions.return_value = [sample_transactions[0]]
    
    response = client.get('/api/transactions/search?trigger_user=user1')
    
    # Verify response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['filters']['trigger_user'] == 'user1'
    
    call_args = mock_transaction_service.search_transactions.call_args[0][0]
    assert call_args['trigger_user'] == 'user1'


def test_search_transactions_with_status_filter(client, mock_transaction_service, mock_ollama_client, sample_transactions):
    """
    Test searching transactions with status filter.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.search_transactions.return_value = [sample_transactions[0]]
    
    response = client.get('/api/transactions/search?status=completed')
    
    # Verify response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['filters']['status'] == 'completed'
    
    call_args = mock_transaction_service.search_transactions.call_args[0][0]
    assert call_args['status'] == 'completed'


def test_search_transactions_with_date_range(client, mock_transaction_service, mock_ollama_client, sample_transactions):
    """
    Test searching transactions with date range filters.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.search_transactions.return_value = sample_transactions
    
    response = client.get('/api/transactions/search?start_date=2025-11-01T00:00:00Z&end_date=2025-11-30T23:59:59Z')
    
    # Verify response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['filters']['start_date'] == '2025-11-01T00:00:00Z'
    assert data['filters']['end_date'] == '2025-11-30T23:59:59Z'
    
    call_args = mock_transaction_service.search_transactions.call_args[0][0]
    assert call_args['start_date'] == '2025-11-01T00:00:00Z'
    assert call_args['end_date'] == '2025-11-30T23:59:59Z'


def test_search_transactions_with_multiple_filters(client, mock_transaction_service, mock_ollama_client, sample_transactions):
    """
    Test searching with multiple filters combined.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.search_transactions.return_value = [sample_transactions[0]]
    
    response = client.get('/api/transactions/search?text=python&trigger_source=twitch_chat&status=completed&limit=25')
    
    # Verify response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['filters']['text'] == 'python'
    assert data['filters']['trigger_source'] == 'twitch_chat'
    assert data['filters']['status'] == 'completed'
    
    # Verify all filters were passed
    call_args = mock_transaction_service.search_transactions.call_args[0][0]
    assert call_args['text'] == 'python'
    assert call_args['trigger_source'] == 'twitch_chat'
    assert call_args['status'] == 'completed'
    assert call_args['limit'] == 25


def test_search_transactions_invalid_limit(client, mock_transaction_service, mock_ollama_client):
    """
    Test that invalid limit values are rejected in search.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    
    # Test negative limit
    response = client.get('/api/transactions/search?limit=-5')
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['error']['code'] == 'INVALID_PARAMETER'
    
    # Test limit too large
    response = client.get('/api/transactions/search?limit=5000')
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['error']['code'] == 'INVALID_PARAMETER'


def test_search_transactions_no_filters(client, mock_transaction_service, mock_ollama_client, sample_transactions):
    """
    Test searching without any filters returns all transactions.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.search_transactions.return_value = sample_transactions
    
    response = client.get('/api/transactions/search')
    
    # Verify response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['count'] == 2
    assert data['filters'] == {}  # No filters applied
    
    # Verify service was called with only limit
    call_args = mock_transaction_service.search_transactions.call_args[0][0]
    assert call_args['limit'] == 100
    assert len(call_args) == 1  # Only limit key


def test_search_transactions_empty_result(client, mock_transaction_service, mock_ollama_client):
    """
    Test search with no matching results.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.search_transactions.return_value = []
    
    response = client.get('/api/transactions/search?text=nonexistent')
    
    # Verify response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['count'] == 0
    assert data['transactions'] == []


def test_search_transactions_internal_error(client, mock_transaction_service, mock_ollama_client):
    """
    Test error handling in search endpoint.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.search_transactions.side_effect = Exception('Search index corrupted')
    
    response = client.get('/api/transactions/search?text=test')
    
    # Verify error response
    assert response.status_code == 500
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'INTERNAL_ERROR'


def test_health_check_all_healthy(client, mock_transaction_service, mock_ollama_client):
    """
    Test health check when all components are healthy.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.repository.count.return_value = 42
    mock_ollama_client.health_check.return_value = True
    
    response = client.get('/api/health')
    
    # Verify response
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['status'] == 'healthy'
    assert data['components']['api'] is True
    assert data['components']['database'] is True
    assert data['components']['ollama'] is True
    assert data['components']['transaction_count'] == 42


def test_health_check_database_unhealthy(client, mock_transaction_service, mock_ollama_client):
    """
    Test health check when database is unavailable.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.repository.count.side_effect = Exception('Connection refused')
    mock_ollama_client.health_check.return_value = True
    
    response = client.get('/api/health')
    
    # Verify degraded status
    assert response.status_code == 503
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['status'] == 'degraded'
    assert data['components']['api'] is True
    assert data['components']['database'] is False
    assert 'database_error' in data['components']
    assert data['components']['ollama'] is True


def test_health_check_ollama_unhealthy(client, mock_transaction_service, mock_ollama_client):
    """
    Test health check when Ollama service is unavailable.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.repository.count.return_value = 10
    mock_ollama_client.health_check.return_value = False
    
    response = client.get('/api/health')
    
    # Verify degraded status
    assert response.status_code == 503
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['status'] == 'degraded'
    assert data['components']['database'] is True
    assert data['components']['ollama'] is False


def test_health_check_multiple_components_unhealthy(client, mock_transaction_service, mock_ollama_client):
    """
    Test health check when multiple components are unhealthy.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.repository.count.side_effect = Exception('DB error')
    mock_ollama_client.health_check.side_effect = Exception('Ollama error')
    
    response = client.get('/api/health')
    
    # Verify degraded status
    assert response.status_code == 503
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['status'] == 'degraded'
    assert data['components']['database'] is False
    assert data['components']['ollama'] is False
    assert 'database_error' in data['components']
    assert 'ollama_error' in data['components']


def test_health_check_exception_handling(client, mock_transaction_service, mock_ollama_client):
    """
    Test health check handles unexpected exceptions gracefully.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    # Simulate unexpected error in health check logic
    mock_transaction_service.repository = None  # This will cause AttributeError
    
    response = client.get('/api/health')
    
    # Verify error response
    assert response.status_code == 500
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['status'] == 'unhealthy'
    assert data['error']['code'] == 'HEALTH_CHECK_FAILED'


def test_api_response_format_consistency(client, mock_transaction_service, mock_ollama_client, sample_transactions):
    """
    Test that all API responses follow consistent format.
    Requirements: 13.5
    """
    init_api(mock_transaction_service, mock_ollama_client)
    mock_transaction_service.get_recent_transactions.return_value = sample_transactions
    
    # Test successful response format
    response = client.get('/api/transactions')
    data = json.loads(response.data)
    assert 'success' in data
    assert isinstance(data['success'], bool)
    
    # Test error response format
    response = client.get('/api/transactions?limit=-1')
    data = json.loads(response.data)
    assert 'success' in data
    assert 'error' in data
    assert 'code' in data['error']
    assert 'message' in data['error']
