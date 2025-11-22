"""
Unit tests for STT status display functionality.
Tests connected state display, disconnected state display, and reconnection UI.
Validates: Requirements 2.5
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from flask import Flask
from routes.context_api import context_api_bp, init_context_api
from services.context_service import ContextService
from clients.stt_client import STTClient


@pytest.fixture
def app():
    """Create Flask app for testing."""
    app = Flask(__name__)
    app.config['TESTING'] = True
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
def mock_stt_client():
    """Create mock STT client."""
    return Mock(spec=STTClient)


class TestSTTStatusDisplay:
    """Unit tests for STT status display functionality."""
    
    def test_connected_state_display(self, app, client, mock_context_service, mock_stt_client):
        """
        Test that connected state is displayed correctly.
        Validates: Requirements 2.5
        """
        # Configure mock STT client to return connected status
        mock_stt_client.get_status.return_value = {
            'is_configured': True,
            'is_listening': True,
            'is_healthy': True,
            'service_url': 'http://stt-service:8080',
            'last_connection_time': '2025-11-20T10:30:00',
            'reconnect_count': 0,
            'last_error': None,
            'max_reconnect_attempts': 10
        }
        
        # Initialize API with mocks
        app.register_blueprint(context_api_bp)
        init_context_api(mock_context_service, mock_stt_client)
        
        # Make request to STT status endpoint
        response = client.get('/api/context/stt/status')
        
        # Verify response
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['success'] is True
        assert data['status']['is_configured'] is True
        assert data['status']['is_listening'] is True
        assert data['status']['is_healthy'] is True
        assert data['status']['service_url'] == 'http://stt-service:8080'
        assert 'connected and healthy' in data['status']['message'].lower()
        
        # Verify STT client was called
        mock_stt_client.get_status.assert_called_once()
    
    def test_disconnected_state_display(self, app, client, mock_context_service, mock_stt_client):
        """
        Test that disconnected state is displayed correctly.
        Validates: Requirements 2.5
        """
        # Configure mock STT client to return disconnected status
        mock_stt_client.get_status.return_value = {
            'is_configured': True,
            'is_listening': False,
            'is_healthy': False,
            'service_url': 'http://stt-service:8080',
            'last_connection_time': None,
            'reconnect_count': 3,
            'last_error': 'Connection refused',
            'max_reconnect_attempts': 10
        }
        
        # Initialize API with mocks
        app.register_blueprint(context_api_bp)
        init_context_api(mock_context_service, mock_stt_client)
        
        # Make request to STT status endpoint
        response = client.get('/api/context/stt/status')
        
        # Verify response
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['success'] is True
        assert data['status']['is_configured'] is True
        assert data['status']['is_listening'] is False
        assert data['status']['is_healthy'] is False
        assert data['status']['last_error'] == 'Connection refused'
        assert data['status']['reconnect_count'] == 3
        assert 'reconnection attempt' in data['status']['message'].lower()
        
        # Verify STT client was called
        mock_stt_client.get_status.assert_called_once()
    
    def test_not_configured_state_display(self, app, client, mock_context_service):
        """
        Test that not configured state is displayed correctly.
        Validates: Requirements 2.5
        """
        # Initialize API without STT client (None)
        app.register_blueprint(context_api_bp)
        init_context_api(mock_context_service, None)
        
        # Make request to STT status endpoint
        response = client.get('/api/context/stt/status')
        
        # Verify response
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['success'] is True
        assert data['status']['is_configured'] is False
        assert data['status']['is_listening'] is False
        assert data['status']['is_healthy'] is False
        assert data['status']['service_url'] is None
        assert 'not configured' in data['status']['message'].lower()
    
    def test_degraded_state_display(self, app, client, mock_context_service, mock_stt_client):
        """
        Test that degraded state (listening but unhealthy) is displayed correctly.
        Validates: Requirements 2.5
        """
        # Configure mock STT client to return degraded status
        mock_stt_client.get_status.return_value = {
            'is_configured': True,
            'is_listening': True,
            'is_healthy': False,
            'service_url': 'http://stt-service:8080',
            'last_connection_time': '2025-11-20T10:30:00',
            'reconnect_count': 0,
            'last_error': 'Health check returned status 503',
            'max_reconnect_attempts': 10
        }
        
        # Initialize API with mocks
        app.register_blueprint(context_api_bp)
        init_context_api(mock_context_service, mock_stt_client)
        
        # Make request to STT status endpoint
        response = client.get('/api/context/stt/status')
        
        # Verify response
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['success'] is True
        assert data['status']['is_configured'] is True
        assert data['status']['is_listening'] is True
        assert data['status']['is_healthy'] is False
        assert 'health check failed' in data['status']['message'].lower()
        
        # Verify STT client was called
        mock_stt_client.get_status.assert_called_once()
    
    def test_reconnection_ui_success(self, app, client, mock_context_service, mock_stt_client):
        """
        Test that reconnection UI works correctly on success.
        Validates: Requirements 2.5
        """
        # Configure mock STT client for successful reconnection
        mock_stt_client._is_listening = False
        mock_stt_client.stop_listening = Mock()
        mock_stt_client.start_listening = Mock()
        mock_stt_client.get_status.return_value = {
            'is_configured': True,
            'is_listening': True,
            'is_healthy': True,
            'service_url': 'http://stt-service:8080',
            'last_connection_time': '2025-11-20T10:35:00',
            'reconnect_count': 0,
            'last_error': None,
            'max_reconnect_attempts': 10
        }
        
        # Initialize API with mocks
        app.register_blueprint(context_api_bp)
        init_context_api(mock_context_service, mock_stt_client)
        
        # Make request to reconnect endpoint
        response = client.post('/api/context/stt/reconnect')
        
        # Verify response
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['success'] is True
        assert 'reconnected successfully' in data['message'].lower()
        assert data['status']['is_listening'] is True
        assert data['status']['is_healthy'] is True
        
        # Verify STT client methods were called
        mock_stt_client.start_listening.assert_called_once()
        mock_stt_client.get_status.assert_called_once()
    
    def test_reconnection_ui_failure(self, app, client, mock_context_service, mock_stt_client):
        """
        Test that reconnection UI handles failure correctly.
        Validates: Requirements 2.5
        """
        # Configure mock STT client for failed reconnection
        mock_stt_client._is_listening = False
        mock_stt_client.stop_listening = Mock()
        mock_stt_client.start_listening = Mock()
        mock_stt_client.get_status.return_value = {
            'is_configured': True,
            'is_listening': False,
            'is_healthy': False,
            'service_url': 'http://stt-service:8080',
            'last_connection_time': None,
            'reconnect_count': 5,
            'last_error': 'Connection timeout',
            'max_reconnect_attempts': 10
        }
        
        # Initialize API with mocks
        app.register_blueprint(context_api_bp)
        init_context_api(mock_context_service, mock_stt_client)
        
        # Make request to reconnect endpoint
        response = client.post('/api/context/stt/reconnect')
        
        # Verify response
        assert response.status_code == 503
        data = response.get_json()
        
        assert data['success'] is False
        assert 'failed to reconnect' in data['error']['message'].lower()
        assert data['status']['is_listening'] is False
        assert data['status']['is_healthy'] is False
        
        # Verify STT client methods were called
        mock_stt_client.start_listening.assert_called_once()
        mock_stt_client.get_status.assert_called_once()
    
    def test_reconnection_ui_not_configured(self, app, client, mock_context_service):
        """
        Test that reconnection UI handles not configured state correctly.
        Validates: Requirements 2.5
        """
        # Initialize API without STT client (None)
        app.register_blueprint(context_api_bp)
        init_context_api(mock_context_service, None)
        
        # Make request to reconnect endpoint
        response = client.post('/api/context/stt/reconnect')
        
        # Verify response
        assert response.status_code == 400
        data = response.get_json()
        
        assert data['success'] is False
        assert 'not configured' in data['error']['message'].lower()
    
    def test_reconnection_stops_existing_connection(self, app, client, mock_context_service, mock_stt_client):
        """
        Test that reconnection stops existing connection before reconnecting.
        Validates: Requirements 2.5
        """
        # Configure mock STT client with active connection
        mock_stt_client._is_listening = True
        mock_stt_client.stop_listening = Mock()
        mock_stt_client.start_listening = Mock()
        mock_stt_client.get_status.return_value = {
            'is_configured': True,
            'is_listening': True,
            'is_healthy': True,
            'service_url': 'http://stt-service:8080',
            'last_connection_time': '2025-11-20T10:35:00',
            'reconnect_count': 0,
            'last_error': None,
            'max_reconnect_attempts': 10
        }
        
        # Initialize API with mocks
        app.register_blueprint(context_api_bp)
        init_context_api(mock_context_service, mock_stt_client)
        
        # Make request to reconnect endpoint
        response = client.post('/api/context/stt/reconnect')
        
        # Verify response
        assert response.status_code == 200
        
        # Verify stop was called before start
        mock_stt_client.stop_listening.assert_called_once()
        mock_stt_client.start_listening.assert_called_once()
    
    def test_status_includes_last_connection_time(self, app, client, mock_context_service, mock_stt_client):
        """
        Test that status display includes last successful connection timestamp.
        Validates: Requirements 2.5
        """
        # Configure mock STT client with connection time
        last_connection = '2025-11-20T10:30:00'
        mock_stt_client.get_status.return_value = {
            'is_configured': True,
            'is_listening': True,
            'is_healthy': True,
            'service_url': 'http://stt-service:8080',
            'last_connection_time': last_connection,
            'reconnect_count': 0,
            'last_error': None,
            'max_reconnect_attempts': 10
        }
        
        # Initialize API with mocks
        app.register_blueprint(context_api_bp)
        init_context_api(mock_context_service, mock_stt_client)
        
        # Make request to STT status endpoint
        response = client.get('/api/context/stt/status')
        
        # Verify response includes last connection time
        assert response.status_code == 200
        data = response.get_json()
        
        assert data['status']['last_connection_time'] == last_connection
    
    def test_status_includes_health_metrics(self, app, client, mock_context_service, mock_stt_client):
        """
        Test that status display includes connection health metrics.
        Validates: Requirements 2.5
        """
        # Configure mock STT client with health metrics
        mock_stt_client.get_status.return_value = {
            'is_configured': True,
            'is_listening': True,
            'is_healthy': True,
            'service_url': 'http://stt-service:8080',
            'last_connection_time': '2025-11-20T10:30:00',
            'reconnect_count': 2,
            'last_error': None,
            'max_reconnect_attempts': 10
        }
        
        # Initialize API with mocks
        app.register_blueprint(context_api_bp)
        init_context_api(mock_context_service, mock_stt_client)
        
        # Make request to STT status endpoint
        response = client.get('/api/context/stt/status')
        
        # Verify response includes health metrics
        assert response.status_code == 200
        data = response.get_json()
        
        assert 'reconnect_count' in data['status']
        assert 'max_reconnect_attempts' in data['status']
        assert 'is_healthy' in data['status']
        assert data['status']['reconnect_count'] == 2
        assert data['status']['max_reconnect_attempts'] == 10
    
    def test_status_error_handling(self, app, client, mock_context_service, mock_stt_client):
        """
        Test that status endpoint handles errors gracefully.
        Validates: Requirements 2.5
        """
        # Configure mock STT client to raise exception
        mock_stt_client.get_status.side_effect = Exception("Database error")
        
        # Initialize API with mocks
        app.register_blueprint(context_api_bp)
        init_context_api(mock_context_service, mock_stt_client)
        
        # Make request to STT status endpoint
        response = client.get('/api/context/stt/status')
        
        # Verify error response
        assert response.status_code == 500
        data = response.get_json()
        
        assert data['success'] is False
        assert 'error' in data
        assert 'failed to retrieve stt status' in data['error']['message'].lower()
    
    def test_reconnection_error_handling(self, app, client, mock_context_service, mock_stt_client):
        """
        Test that reconnection endpoint handles errors gracefully.
        Validates: Requirements 2.5
        """
        # Configure mock STT client to raise exception
        mock_stt_client._is_listening = False
        mock_stt_client.start_listening.side_effect = Exception("Network error")
        
        # Initialize API with mocks
        app.register_blueprint(context_api_bp)
        init_context_api(mock_context_service, mock_stt_client)
        
        # Make request to reconnect endpoint
        response = client.post('/api/context/stt/reconnect')
        
        # Verify error response
        assert response.status_code == 500
        data = response.get_json()
        
        assert data['success'] is False
        assert 'error' in data
        assert 'failed to reconnect' in data['error']['message'].lower()
