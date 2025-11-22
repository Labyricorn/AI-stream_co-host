"""
Unit tests for Context API endpoints.
Tests context retrieval, management, configuration, and export functionality.
"""
import pytest
import json
from unittest.mock import Mock, MagicMock
from flask import Flask
from datetime import datetime
from routes.context_api import context_api_bp, init_context_api
from services.context_service import ContextService
from models.context import (
    ChatMessage, TranscriptSegment, ContextData, 
    ContextSnapshot, ContextConfig
)


@pytest.fixture
def app():
    """Create Flask app for testing."""
    app = Flask(__name__)
    app.config['TESTING'] = True
    app.register_blueprint(context_api_bp)
    return app


@pytest.fixture
def client(app):
    """Create test client."""
    return app.test_client()


@pytest.fixture
def mock_context_service():
    """Create mock context service."""
    return Mock(spec=ContextService)


@pytest.fixture
def sample_chat_messages():
    """Create sample chat messages for testing."""
    now = datetime.now()
    return [
        ChatMessage(
            id='msg-1',
            username='viewer1',
            message='What is Python?',
            timestamp=now,
            platform='twitch',
            metadata={'event': 'chat'},
            created_at=now
        ),
        ChatMessage(
            id='msg-2',
            username='viewer2',
            message='Hello!',
            timestamp=now,
            platform='twitch',
            metadata={},
            created_at=now
        )
    ]


@pytest.fixture
def sample_transcript_segments():
    """Create sample transcript segments for testing."""
    now = datetime.now()
    return [
        TranscriptSegment(
            id='seg-1',
            text='So today we are going to build',
            timestamp=now,
            confidence=0.95,
            speaker='streamer',
            created_at=now
        ),
        TranscriptSegment(
            id='seg-2',
            text='a web scraper using Python',
            timestamp=now,
            confidence=0.92,
            speaker='streamer',
            created_at=now
        )
    ]


@pytest.fixture
def sample_context_data(sample_chat_messages, sample_transcript_segments):
    """Create sample context data for testing."""
    transcript_text = ' '.join(seg.text for seg in sample_transcript_segments)
    return ContextData(
        chat_messages=sample_chat_messages,
        transcript_text=transcript_text,
        transcript_segments=sample_transcript_segments,
        total_chat_messages=len(sample_chat_messages),
        total_transcript_chars=len(transcript_text),
        retrieved_at=datetime.now()
    )


@pytest.fixture
def sample_config():
    """Create sample context configuration."""
    return ContextConfig(
        chat_message_limit=15,
        transcript_char_limit=2000,
        updated_at=datetime.now(),
        updated_by='system'
    )


@pytest.fixture
def sample_snapshot(sample_chat_messages, sample_transcript_segments, sample_config):
    """Create sample context snapshot."""
    transcript_text = ' '.join(seg.text for seg in sample_transcript_segments)
    return ContextSnapshot(
        id='snapshot-1',
        transaction_id='txn-1',
        chat_messages=sample_chat_messages,
        transcript_text=transcript_text,
        transcript_segments=sample_transcript_segments,
        created_at=datetime.now(),
        config_at_snapshot=sample_config
    )


# Test GET /api/context/current

def test_get_current_context_success(client, mock_context_service, sample_context_data, sample_config):
    """
    Test retrieving current context successfully.
    Requirements: 1.1, 2.1
    """
    init_context_api(mock_context_service)
    mock_context_service.get_current_context.return_value = sample_context_data
    mock_context_service.get_config.return_value = sample_config
    
    response = client.get('/api/context/current')
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert 'context' in data
    assert len(data['context']['chat_messages']) == 2
    assert 'transcript' in data['context']
    assert data['context']['transcript']['total_chars'] > 0
    assert 'config' in data['context']
    assert data['context']['config']['chat_message_limit'] == 15


def test_get_current_context_error(client, mock_context_service):
    """
    Test error handling when retrieving current context fails.
    """
    init_context_api(mock_context_service)
    mock_context_service.get_current_context.side_effect = Exception("Database error")
    
    response = client.get('/api/context/current')
    
    assert response.status_code == 500
    data = json.loads(response.data)
    assert data['success'] is False
    assert 'error' in data


# Test GET /api/context/snapshot/<snapshot_id>

def test_get_snapshot_success(client, mock_context_service, sample_snapshot):
    """
    Test retrieving snapshot successfully.
    Requirements: 3.4
    """
    init_context_api(mock_context_service)
    mock_context_service.get_snapshot.return_value = sample_snapshot
    
    response = client.get('/api/context/snapshot/snapshot-1')
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['snapshot']['id'] == 'snapshot-1'
    assert data['snapshot']['transaction_id'] == 'txn-1'
    assert len(data['snapshot']['chat_messages']) == 2


def test_get_snapshot_not_found(client, mock_context_service):
    """
    Test retrieving non-existent snapshot returns 404.
    """
    init_context_api(mock_context_service)
    mock_context_service.get_snapshot.return_value = None
    
    response = client.get('/api/context/snapshot/nonexistent')
    
    assert response.status_code == 404
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'NOT_FOUND'


def test_get_snapshot_error(client, mock_context_service):
    """
    Test error handling when retrieving snapshot fails.
    """
    init_context_api(mock_context_service)
    mock_context_service.get_snapshot.side_effect = Exception("Database error")
    
    response = client.get('/api/context/snapshot/snapshot-1')
    
    assert response.status_code == 500
    data = json.loads(response.data)
    assert data['success'] is False


# Test POST /api/context/chat

def test_add_chat_message_success(client, mock_context_service):
    """
    Test adding chat message successfully.
    Requirements: 1.1
    """
    init_context_api(mock_context_service)
    
    payload = {
        'username': 'testuser',
        'message': 'Test message',
        'platform': 'twitch',
        'metadata': {'test': 'data'}
    }
    
    response = client.post(
        '/api/context/chat',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 201
    data = json.loads(response.data)
    assert data['success'] is True
    assert 'message_id' in data
    mock_context_service.add_chat_message.assert_called_once()


def test_add_chat_message_with_timestamp(client, mock_context_service):
    """
    Test adding chat message with custom timestamp.
    """
    init_context_api(mock_context_service)
    
    payload = {
        'username': 'testuser',
        'message': 'Test message',
        'platform': 'twitch',
        'timestamp': '2025-11-20T10:30:00Z'
    }
    
    response = client.post(
        '/api/context/chat',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 201
    data = json.loads(response.data)
    assert data['success'] is True


def test_add_chat_message_missing_username(client, mock_context_service):
    """
    Test adding chat message without username returns 400.
    """
    init_context_api(mock_context_service)
    
    payload = {
        'message': 'Test message',
        'platform': 'twitch'
    }
    
    response = client.post(
        '/api/context/chat',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert 'username' in data['error']['message']


def test_add_chat_message_missing_message(client, mock_context_service):
    """
    Test adding chat message without message text returns 400.
    """
    init_context_api(mock_context_service)
    
    payload = {
        'username': 'testuser',
        'platform': 'twitch'
    }
    
    response = client.post(
        '/api/context/chat',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert 'message' in data['error']['message']


def test_add_chat_message_missing_platform(client, mock_context_service):
    """
    Test adding chat message without platform returns 400.
    """
    init_context_api(mock_context_service)
    
    payload = {
        'username': 'testuser',
        'message': 'Test message'
    }
    
    response = client.post(
        '/api/context/chat',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert 'platform' in data['error']['message']


def test_add_chat_message_invalid_timestamp(client, mock_context_service):
    """
    Test adding chat message with invalid timestamp returns 400.
    """
    init_context_api(mock_context_service)
    
    payload = {
        'username': 'testuser',
        'message': 'Test message',
        'platform': 'twitch',
        'timestamp': 'invalid-timestamp'
    }
    
    response = client.post(
        '/api/context/chat',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert 'timestamp' in data['error']['message']


def test_add_chat_message_no_body(client, mock_context_service):
    """
    Test adding chat message without request body returns 400.
    """
    init_context_api(mock_context_service)
    
    response = client.post('/api/context/chat')
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False


# Test POST /api/context/transcript

def test_add_transcript_segment_success(client, mock_context_service):
    """
    Test adding transcript segment successfully.
    Requirements: 2.1
    """
    init_context_api(mock_context_service)
    
    payload = {
        'text': 'Test transcript text',
        'confidence': 0.95,
        'speaker': 'streamer'
    }
    
    response = client.post(
        '/api/context/transcript',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 201
    data = json.loads(response.data)
    assert data['success'] is True
    assert 'segment_id' in data
    mock_context_service.add_transcript_segment.assert_called_once()


def test_add_transcript_segment_with_timestamp(client, mock_context_service):
    """
    Test adding transcript segment with custom timestamp.
    """
    init_context_api(mock_context_service)
    
    payload = {
        'text': 'Test transcript text',
        'timestamp': '2025-11-20T10:30:00Z'
    }
    
    response = client.post(
        '/api/context/transcript',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 201
    data = json.loads(response.data)
    assert data['success'] is True


def test_add_transcript_segment_missing_text(client, mock_context_service):
    """
    Test adding transcript segment without text returns 400.
    """
    init_context_api(mock_context_service)
    
    payload = {
        'confidence': 0.95
    }
    
    response = client.post(
        '/api/context/transcript',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert 'text' in data['error']['message']


def test_add_transcript_segment_invalid_timestamp(client, mock_context_service):
    """
    Test adding transcript segment with invalid timestamp returns 400.
    """
    init_context_api(mock_context_service)
    
    payload = {
        'text': 'Test transcript text',
        'timestamp': 'invalid-timestamp'
    }
    
    response = client.post(
        '/api/context/transcript',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert 'timestamp' in data['error']['message']


# Test DELETE /api/context/chat

def test_clear_chat_context_success(client, mock_context_service):
    """
    Test clearing chat context successfully.
    Requirements: 5.1
    """
    init_context_api(mock_context_service)
    
    response = client.delete('/api/context/chat')
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    mock_context_service.clear_chat_context.assert_called_once()


def test_clear_chat_context_error(client, mock_context_service):
    """
    Test error handling when clearing chat context fails.
    """
    init_context_api(mock_context_service)
    mock_context_service.clear_chat_context.side_effect = Exception("Database error")
    
    response = client.delete('/api/context/chat')
    
    assert response.status_code == 500
    data = json.loads(response.data)
    assert data['success'] is False


# Test DELETE /api/context/transcript

def test_clear_transcript_context_success(client, mock_context_service):
    """
    Test clearing transcript context successfully.
    Requirements: 5.2
    """
    init_context_api(mock_context_service)
    
    response = client.delete('/api/context/transcript')
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    mock_context_service.clear_transcript_context.assert_called_once()


def test_clear_transcript_context_error(client, mock_context_service):
    """
    Test error handling when clearing transcript context fails.
    """
    init_context_api(mock_context_service)
    mock_context_service.clear_transcript_context.side_effect = Exception("Database error")
    
    response = client.delete('/api/context/transcript')
    
    assert response.status_code == 500
    data = json.loads(response.data)
    assert data['success'] is False


# Test POST /api/context/refresh

def test_refresh_context_success(client, mock_context_service, sample_context_data, sample_config):
    """
    Test refreshing context successfully.
    Requirements: 5.3
    """
    init_context_api(mock_context_service)
    mock_context_service.get_current_context.return_value = sample_context_data
    mock_context_service.get_config.return_value = sample_config
    
    response = client.post('/api/context/refresh')
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert len(data['chat_messages']) == 2
    assert 'transcript' in data
    assert 'config' in data


def test_refresh_context_error(client, mock_context_service):
    """
    Test error handling when refreshing context fails.
    """
    init_context_api(mock_context_service)
    mock_context_service.get_current_context.side_effect = Exception("Database error")
    
    response = client.post('/api/context/refresh')
    
    assert response.status_code == 500
    data = json.loads(response.data)
    assert data['success'] is False


# Test GET /api/context/config

def test_get_config_success(client, mock_context_service, sample_config):
    """
    Test retrieving configuration successfully.
    Requirements: 4.1
    """
    init_context_api(mock_context_service)
    mock_context_service.get_config.return_value = sample_config
    
    response = client.get('/api/context/config')
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['config']['chat_message_limit'] == 15
    assert data['config']['transcript_char_limit'] == 2000


def test_get_config_error(client, mock_context_service):
    """
    Test error handling when retrieving configuration fails.
    """
    init_context_api(mock_context_service)
    mock_context_service.get_config.side_effect = Exception("Database error")
    
    response = client.get('/api/context/config')
    
    assert response.status_code == 500
    data = json.loads(response.data)
    assert data['success'] is False


# Test PUT /api/context/config

def test_update_config_success(client, mock_context_service, sample_config):
    """
    Test updating configuration successfully.
    Requirements: 4.2
    """
    init_context_api(mock_context_service)
    mock_context_service.get_config.return_value = sample_config
    
    payload = {
        'chat_message_limit': 20,
        'transcript_char_limit': 3000
    }
    
    response = client.put(
        '/api/context/config',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['config']['chat_message_limit'] == 20
    assert data['config']['transcript_char_limit'] == 3000
    mock_context_service.update_config.assert_called_once()


def test_update_config_partial(client, mock_context_service, sample_config):
    """
    Test updating configuration with partial data.
    """
    init_context_api(mock_context_service)
    mock_context_service.get_config.return_value = sample_config
    
    payload = {
        'chat_message_limit': 25
    }
    
    response = client.put(
        '/api/context/config',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] is True
    assert data['config']['chat_message_limit'] == 25
    # transcript_char_limit should remain from current config
    assert data['config']['transcript_char_limit'] == 2000


def test_update_config_invalid_chat_limit_too_low(client, mock_context_service, sample_config):
    """
    Test updating configuration with chat limit below minimum returns 400.
    Requirements: 4.1
    """
    init_context_api(mock_context_service)
    mock_context_service.get_config.return_value = sample_config
    
    payload = {
        'chat_message_limit': 3  # Below minimum of 5
    }
    
    response = client.put(
        '/api/context/config',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'INVALID_CONFIGURATION'


def test_update_config_invalid_chat_limit_too_high(client, mock_context_service, sample_config):
    """
    Test updating configuration with chat limit above maximum returns 400.
    Requirements: 4.1
    """
    init_context_api(mock_context_service)
    mock_context_service.get_config.return_value = sample_config
    
    payload = {
        'chat_message_limit': 100  # Above maximum of 50
    }
    
    response = client.put(
        '/api/context/config',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'INVALID_CONFIGURATION'


def test_update_config_invalid_transcript_limit_too_low(client, mock_context_service, sample_config):
    """
    Test updating configuration with transcript limit below minimum returns 400.
    Requirements: 4.2
    """
    init_context_api(mock_context_service)
    mock_context_service.get_config.return_value = sample_config
    
    payload = {
        'transcript_char_limit': 100  # Below minimum of 500
    }
    
    response = client.put(
        '/api/context/config',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'INVALID_CONFIGURATION'


def test_update_config_invalid_transcript_limit_too_high(client, mock_context_service, sample_config):
    """
    Test updating configuration with transcript limit above maximum returns 400.
    Requirements: 4.2
    """
    init_context_api(mock_context_service)
    mock_context_service.get_config.return_value = sample_config
    
    payload = {
        'transcript_char_limit': 10000  # Above maximum of 5000
    }
    
    response = client.put(
        '/api/context/config',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False
    assert data['error']['code'] == 'INVALID_CONFIGURATION'


def test_update_config_no_body(client, mock_context_service):
    """
    Test updating configuration without request body returns 400.
    """
    init_context_api(mock_context_service)
    
    response = client.put('/api/context/config')
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data['success'] is False


# Test POST /api/context/export

def test_export_context_success(client, mock_context_service, sample_context_data, sample_config):
    """
    Test exporting context successfully.
    Requirements: 7.1
    """
    init_context_api(mock_context_service)
    mock_context_service.get_current_context.return_value = sample_context_data
    mock_context_service.get_config.return_value = sample_config
    
    response = client.post('/api/context/export')
    
    assert response.status_code == 200
    assert response.content_type == 'application/json'
    assert 'attachment' in response.headers.get('Content-Disposition', '')
    assert 'context_export_' in response.headers.get('Content-Disposition', '')
    
    # Verify export data structure
    data = json.loads(response.data)
    assert 'exported_at' in data
    assert 'chat_messages' in data
    assert 'transcript' in data
    assert 'config' in data
    assert 'metadata' in data
    assert data['metadata']['export_version'] == '1.0'


def test_export_context_filename_format(client, mock_context_service, sample_context_data, sample_config):
    """
    Test export filename contains timestamp in correct format.
    Requirements: 7.5
    """
    init_context_api(mock_context_service)
    mock_context_service.get_current_context.return_value = sample_context_data
    mock_context_service.get_config.return_value = sample_config
    
    response = client.post('/api/context/export')
    
    assert response.status_code == 200
    content_disposition = response.headers.get('Content-Disposition', '')
    # Filename should be in format: context_export_YYYYMMDD_HHMMSS.json
    assert 'context_export_' in content_disposition
    assert '.json' in content_disposition


def test_export_context_error(client, mock_context_service):
    """
    Test error handling when exporting context fails.
    """
    init_context_api(mock_context_service)
    mock_context_service.get_current_context.side_effect = Exception("Database error")
    
    response = client.post('/api/context/export')
    
    assert response.status_code == 500
    data = json.loads(response.data)
    assert data['success'] is False
