"""
Unit tests for Ollama client.
Tests specific examples and edge cases for Ollama API communication.
"""
import pytest
from unittest.mock import Mock, patch
import requests
from clients.ollama_client import OllamaClient


class TestOllamaClient:
    """Unit tests for OllamaClient class."""
    
    def test_successful_api_call(self):
        """Test successful API call with mock response."""
        client = OllamaClient()
        
        # Mock successful response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'response': 'This is a test response from Ollama',
            'model': 'llama2',
            'total_duration': 5000000000,
            'done': True
        }
        
        with patch('requests.post', return_value=mock_response) as mock_post:
            result = client.generate("What is Python?")
            
            # Verify result
            assert result['response'] == 'This is a test response from Ollama'
            assert result['model'] == 'llama2'
            assert result['done'] is True
            
            # Verify request was made correctly
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            assert 'json' in call_args[1]
            assert call_args[1]['json']['prompt'] == "What is Python?"
            assert call_args[1]['json']['model'] == 'llama2'
            assert call_args[1]['json']['stream'] is False
    
    def test_retry_behavior_on_failure(self):
        """Test retry behavior when API call fails initially."""
        client = OllamaClient(max_retries=3)
        
        # Mock to fail twice, then succeed
        mock_response_success = Mock()
        mock_response_success.status_code = 200
        mock_response_success.json.return_value = {
            'response': 'Success after retries',
            'model': 'llama2',
            'total_duration': 1000000,
            'done': True
        }
        
        call_count = [0]
        def side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] <= 2:
                raise requests.exceptions.RequestException("Connection error")
            return mock_response_success
        
        with patch('requests.post', side_effect=side_effect) as mock_post:
            with patch('time.sleep'):
                result = client.generate("Test prompt")
                
                # Should succeed after retries
                assert result['response'] == 'Success after retries'
                
                # Should have made 3 attempts (2 failures + 1 success)
                assert mock_post.call_count == 3
    
    def test_timeout_handling(self):
        """Test timeout handling when request takes too long."""
        client = OllamaClient(timeout=5, max_retries=1)
        
        with patch('requests.post', side_effect=requests.exceptions.Timeout("Request timed out")):
            with patch('time.sleep'):
                with pytest.raises(requests.exceptions.Timeout):
                    client.generate("Test prompt")
    
    def test_health_check_success(self):
        """Test health check when Ollama is available."""
        client = OllamaClient()
        
        mock_response = Mock()
        mock_response.status_code = 200
        
        with patch('requests.get', return_value=mock_response) as mock_get:
            result = client.health_check()
            
            assert result is True
            mock_get.assert_called_once()
            # Verify it called the /api/tags endpoint
            assert '/api/tags' in mock_get.call_args[0][0]
    
    def test_health_check_failure(self):
        """Test health check when Ollama is unavailable."""
        client = OllamaClient()
        
        with patch('requests.get', side_effect=requests.exceptions.RequestException("Connection refused")):
            result = client.health_check()
            
            assert result is False
    
    def test_empty_prompt_validation(self):
        """Test that empty prompts are rejected."""
        client = OllamaClient()
        
        with pytest.raises(ValueError, match="Prompt cannot be empty"):
            client.generate("")
        
        with pytest.raises(ValueError, match="Prompt cannot be empty"):
            client.generate("   ")
    
    def test_invalid_response_structure(self):
        """Test handling of invalid response from Ollama."""
        client = OllamaClient(max_retries=1)
        
        # Mock response missing 'response' field
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'model': 'llama2',
            'done': True
            # Missing 'response' field
        }
        
        with patch('requests.post', return_value=mock_response):
            with patch('time.sleep'):
                with pytest.raises(ValueError, match="Invalid response from Ollama"):
                    client.generate("Test prompt")
    
    def test_custom_model_override(self):
        """Test using a custom model override."""
        client = OllamaClient(model='llama2')
        
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'response': 'Response from custom model',
            'model': 'mistral',
            'total_duration': 1000000,
            'done': True
        }
        
        with patch('requests.post', return_value=mock_response) as mock_post:
            result = client.generate("Test prompt", model='mistral')
            
            # Verify custom model was used
            call_args = mock_post.call_args
            assert call_args[1]['json']['model'] == 'mistral'
            assert result['model'] == 'mistral'
    
    def test_http_error_handling(self):
        """Test handling of HTTP errors (4xx, 5xx)."""
        client = OllamaClient(max_retries=2)
        
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("500 Server Error")
        
        with patch('requests.post', return_value=mock_response):
            with patch('time.sleep'):
                with pytest.raises(requests.exceptions.HTTPError):
                    client.generate("Test prompt")
    
    def test_configuration_from_constructor(self):
        """Test that client respects constructor parameters."""
        client = OllamaClient(
            api_url='http://custom:11434',
            model='custom-model',
            timeout=60,
            max_retries=5
        )
        
        assert client.api_url == 'http://custom:11434'
        assert client.model == 'custom-model'
        assert client.timeout == 60
        assert client.max_retries == 5
