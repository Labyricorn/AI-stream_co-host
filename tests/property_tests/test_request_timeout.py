"""
Property-based tests for request timeout handling.

Feature: live-transaction-inspector, Property 26: Request timeout
Validates: Requirements 11.5
"""
import pytest
from hypothesis import given, strategies as st, settings
from unittest.mock import Mock, patch
import requests
from clients.ollama_client import OllamaClient


@given(
    prompt=st.text(min_size=1, max_size=1000).filter(lambda x: x.strip()),
    timeout_seconds=st.integers(min_value=1, max_value=60)
)
@settings(max_examples=100, deadline=None)
def test_request_timeout_property(prompt, timeout_seconds):
    """
    Feature: live-transaction-inspector, Property 26: Request timeout
    
    For any Ollama request that exceeds the configured timeout, 
    the system should cancel the request and return a timeout error.
    
    Validates: Requirements 11.5
    """
    # Create client with specific timeout
    client = OllamaClient(timeout=timeout_seconds, max_retries=1)
    
    # Mock requests.post to raise Timeout exception
    with patch('requests.post', side_effect=requests.exceptions.Timeout("Request timed out")) as mock_post:
        with patch('time.sleep'):
            # Should raise Timeout exception
            with pytest.raises(requests.exceptions.Timeout):
                client.generate(prompt)
            
            # Verify the timeout was passed to the request
            call_kwargs = mock_post.call_args[1]
            assert 'timeout' in call_kwargs, "Timeout should be passed to request"
            assert call_kwargs['timeout'] == timeout_seconds, \
                f"Timeout should be {timeout_seconds} seconds"


@given(prompt=st.text(min_size=1, max_size=1000).filter(lambda x: x.strip()))
@settings(max_examples=100, deadline=None)
def test_default_timeout_property(prompt):
    """
    Feature: live-transaction-inspector, Property 26: Request timeout
    
    For any Ollama request using default configuration, 
    the system should apply the 30-second timeout from config.
    
    Validates: Requirements 11.5
    """
    # Create client with default timeout (30 seconds from Config)
    client = OllamaClient()
    
    # Mock successful response
    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        'response': 'test response',
        'model': 'llama2',
        'total_duration': 1000000,
        'done': True
    }
    
    with patch('requests.post', return_value=mock_response) as mock_post:
        # Call generate
        client.generate(prompt)
        
        # Verify the default timeout (30 seconds) was passed
        call_kwargs = mock_post.call_args[1]
        assert 'timeout' in call_kwargs, "Timeout should be passed to request"
        assert call_kwargs['timeout'] == 30, \
            "Default timeout should be 30 seconds"
