"""
Unit tests for STT client.
Tests connection management, health checks, and reconnection logic.
"""
import pytest
from unittest.mock import Mock, patch, call
from datetime import datetime
import requests
from clients.stt_client import STTClient


class TestSTTClient:
    """Unit tests for STTClient class."""
    
    def test_initialization_with_defaults(self):
        """Test client initialization with default configuration."""
        client = STTClient()
        
        assert client.service_url is None  # Default when not configured
        assert client.reconnect_delay_ms == 5000
        assert client.max_reconnect_attempts == 10
        assert client._is_listening is False
        assert client._reconnect_count == 0
    
    def test_initialization_with_custom_config(self):
        """Test client initialization with custom configuration."""
        callback = Mock()
        client = STTClient(
            service_url='http://stt-service:8080',
            reconnect_delay_ms=3000,
            max_reconnect_attempts=5,
            on_transcript_callback=callback
        )
        
        assert client.service_url == 'http://stt-service:8080'
        assert client.reconnect_delay_ms == 3000
        assert client.max_reconnect_attempts == 5
        assert client.on_transcript_callback == callback
    
    def test_start_listening_without_url(self):
        """Test that start_listening handles missing service URL gracefully."""
        client = STTClient(service_url=None)
        
        client.start_listening()
        
        assert client._is_listening is False
    
    def test_start_listening_success(self):
        """Test successful connection establishment."""
        client = STTClient(service_url='http://stt-service:8080')
        
        mock_response = Mock()
        mock_response.status_code = 200
        
        with patch('requests.get', return_value=mock_response) as mock_get:
            client.start_listening()
            
            assert client._is_listening is True
            assert client._reconnect_count == 0
            assert client._last_connection_time is not None
            assert client._last_error is None
            
            # Verify health check was called
            mock_get.assert_called_once()
            assert 'health' in mock_get.call_args[0][0]
    
    def test_start_listening_health_check_failure(self):
        """Test start_listening when health check fails."""
        client = STTClient(
            service_url='http://stt-service:8080',
            max_reconnect_attempts=2
        )
        
        # Mock health check to always fail
        with patch('requests.get', side_effect=requests.exceptions.ConnectionError("Connection refused")):
            with patch('time.sleep'):  # Speed up test by mocking sleep
                client.start_listening()
                
                # Should have attempted reconnection
                assert client._is_listening is False
                assert client._reconnect_count == 2  # Max attempts reached
    
    def test_stop_listening(self):
        """Test stopping the client."""
        client = STTClient(service_url='http://stt-service:8080')
        client._is_listening = True
        client._reconnect_count = 3
        
        client.stop_listening()
        
        assert client._is_listening is False
        assert client._reconnect_count == 0
    
    def test_health_check_success(self):
        """Test health check when service is available."""
        client = STTClient(service_url='http://stt-service:8080')
        
        mock_response = Mock()
        mock_response.status_code = 200
        
        with patch('requests.get', return_value=mock_response) as mock_get:
            result = client.health_check()
            
            assert result is True
            assert client._last_error is None
            mock_get.assert_called_once()
            assert 'health' in mock_get.call_args[0][0]
    
    def test_health_check_failure_status_code(self):
        """Test health check when service returns non-200 status."""
        client = STTClient(service_url='http://stt-service:8080')
        
        mock_response = Mock()
        mock_response.status_code = 503
        
        with patch('requests.get', return_value=mock_response):
            result = client.health_check()
            
            assert result is False
            assert client._last_error is not None
            assert '503' in client._last_error
    
    def test_health_check_timeout(self):
        """Test health check when request times out."""
        client = STTClient(service_url='http://stt-service:8080')
        
        with patch('requests.get', side_effect=requests.exceptions.Timeout("Request timed out")):
            result = client.health_check()
            
            assert result is False
            assert 'timeout' in client._last_error.lower()
    
    def test_health_check_connection_error(self):
        """Test health check when connection fails."""
        client = STTClient(service_url='http://stt-service:8080')
        
        with patch('requests.get', side_effect=requests.exceptions.ConnectionError("Connection refused")):
            result = client.health_check()
            
            assert result is False
            assert 'connection' in client._last_error.lower()
    
    def test_health_check_without_url(self):
        """Test health check when service URL is not configured."""
        client = STTClient(service_url=None)
        
        result = client.health_check()
        
        assert result is False
    
    def test_get_status_when_listening(self):
        """Test get_status when client is active."""
        client = STTClient(service_url='http://stt-service:8080')
        client._is_listening = True
        client._last_connection_time = datetime(2025, 11, 20, 10, 30, 0)
        client._reconnect_count = 2
        
        mock_response = Mock()
        mock_response.status_code = 200
        
        with patch('requests.get', return_value=mock_response):
            status = client.get_status()
            
            assert status['is_listening'] is True
            assert status['service_url'] == 'http://stt-service:8080'
            assert status['last_connection_time'] == '2025-11-20T10:30:00'
            assert status['reconnect_count'] == 2
            assert status['is_healthy'] is True
            assert status['max_reconnect_attempts'] == 10
    
    def test_get_status_when_not_listening(self):
        """Test get_status when client is inactive."""
        client = STTClient(service_url='http://stt-service:8080')
        client._is_listening = False
        client._last_error = "Connection failed"
        
        status = client.get_status()
        
        assert status['is_listening'] is False
        assert status['is_healthy'] is False
        assert status['last_error'] == "Connection failed"
        assert status['last_connection_time'] is None
    
    def test_process_transcript_segment_success(self):
        """Test processing valid transcript segment."""
        callback = Mock()
        client = STTClient(
            service_url='http://stt-service:8080',
            on_transcript_callback=callback
        )
        client._is_listening = True
        
        segment_data = {
            'text': 'This is a test transcript',
            'timestamp': '2025-11-20T10:30:00Z',
            'confidence': 0.95,
            'speaker': 'streamer'
        }
        
        client.process_transcript_segment(segment_data)
        
        # Verify callback was called with segment data
        callback.assert_called_once_with(segment_data)
    
    def test_process_transcript_segment_missing_text(self):
        """Test processing segment with missing text field."""
        callback = Mock()
        client = STTClient(
            service_url='http://stt-service:8080',
            on_transcript_callback=callback
        )
        client._is_listening = True
        
        segment_data = {
            'timestamp': '2025-11-20T10:30:00Z'
            # Missing 'text' field
        }
        
        with pytest.raises(ValueError, match="missing required 'text' field"):
            client.process_transcript_segment(segment_data)
        
        # Callback should not have been called
        callback.assert_not_called()
    
    def test_process_transcript_segment_missing_timestamp(self):
        """Test processing segment with missing timestamp field."""
        callback = Mock()
        client = STTClient(
            service_url='http://stt-service:8080',
            on_transcript_callback=callback
        )
        client._is_listening = True
        
        segment_data = {
            'text': 'This is a test transcript'
            # Missing 'timestamp' field
        }
        
        with pytest.raises(ValueError, match="missing required 'timestamp' field"):
            client.process_transcript_segment(segment_data)
        
        # Callback should not have been called
        callback.assert_not_called()
    
    def test_process_transcript_segment_when_not_listening(self):
        """Test that segments are ignored when client is not listening."""
        callback = Mock()
        client = STTClient(
            service_url='http://stt-service:8080',
            on_transcript_callback=callback
        )
        client._is_listening = False
        
        segment_data = {
            'text': 'This is a test transcript',
            'timestamp': '2025-11-20T10:30:00Z'
        }
        
        # Should not raise error, just ignore
        client.process_transcript_segment(segment_data)
        
        # Callback should not have been called
        callback.assert_not_called()
    
    def test_process_transcript_segment_without_callback(self):
        """Test processing segment when no callback is registered."""
        client = STTClient(service_url='http://stt-service:8080')
        client._is_listening = True
        
        segment_data = {
            'text': 'This is a test transcript',
            'timestamp': '2025-11-20T10:30:00Z'
        }
        
        # Should not raise error, just log warning
        client.process_transcript_segment(segment_data)
    
    def test_reconnection_exponential_backoff(self):
        """Test that reconnection uses exponential backoff."""
        client = STTClient(
            service_url='http://stt-service:8080',
            reconnect_delay_ms=1000,
            max_reconnect_attempts=3
        )
        
        # Mock health check to fail multiple times then succeed
        health_check_results = [False, False, True]
        health_check_call_count = [0]
        
        def mock_health_check():
            result = health_check_results[health_check_call_count[0]]
            health_check_call_count[0] += 1
            return result
        
        with patch.object(client, 'health_check', side_effect=mock_health_check):
            with patch('time.sleep') as mock_sleep:
                client._attempt_reconnection()
                
                # Should have called sleep with exponential backoff
                # First attempt: 1000ms * 2^0 = 1.0s
                # Second attempt: 1000ms * 2^1 = 2.0s
                # Third attempt: 1000ms * 2^2 = 4.0s
                assert mock_sleep.call_count == 3
                assert mock_sleep.call_args_list[0] == call(1.0)
                assert mock_sleep.call_args_list[1] == call(2.0)
                assert mock_sleep.call_args_list[2] == call(4.0)
                
                # Should have succeeded after 3 attempts
                assert client._is_listening is True
                assert client._reconnect_count == 0  # Reset after success
    
    def test_reconnection_max_attempts_reached(self):
        """Test that reconnection stops after max attempts."""
        client = STTClient(
            service_url='http://stt-service:8080',
            reconnect_delay_ms=1000,
            max_reconnect_attempts=3
        )
        
        # Mock health check to always fail
        with patch.object(client, 'health_check', return_value=False):
            with patch('time.sleep'):
                client._attempt_reconnection()
                
                # Should have stopped after max attempts
                assert client._is_listening is False
                assert client._reconnect_count == 3
    
    def test_handle_connection_error(self):
        """Test handling of connection errors with automatic reconnection."""
        client = STTClient(
            service_url='http://stt-service:8080',
            max_reconnect_attempts=2
        )
        client._is_listening = True
        
        error = requests.exceptions.ConnectionError("Connection lost")
        
        with patch.object(client, '_attempt_reconnection') as mock_reconnect:
            client.handle_connection_error(error)
            
            # Should have marked as not listening
            assert client._is_listening is False
            
            # Should have stored error
            assert client._last_error == "Connection lost"
            
            # Should have attempted reconnection
            mock_reconnect.assert_called_once()
    
    def test_callback_error_handling(self):
        """Test that callback errors are handled gracefully."""
        callback = Mock(side_effect=Exception("Callback error"))
        client = STTClient(
            service_url='http://stt-service:8080',
            on_transcript_callback=callback
        )
        client._is_listening = True
        
        segment_data = {
            'text': 'This is a test transcript',
            'timestamp': '2025-11-20T10:30:00Z'
        }
        
        # Should raise the callback exception
        with pytest.raises(Exception, match="Callback error"):
            client.process_transcript_segment(segment_data)
        
        # Callback should have been called
        callback.assert_called_once()
