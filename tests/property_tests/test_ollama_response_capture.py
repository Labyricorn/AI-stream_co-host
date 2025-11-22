"""
Property-based tests for Ollama response capture.

Feature: live-transaction-inspector, Property 24: Ollama response capture
Validates: Requirements 11.2
"""
import pytest
from hypothesis import given, strategies as st, settings
from unittest.mock import Mock, patch
from clients.ollama_client import OllamaClient


@given(
    prompt=st.text(min_size=1, max_size=1000).filter(lambda x: x.strip()),
    response_text=st.text(min_size=0, max_size=5000),
    model_name=st.text(min_size=1, max_size=50),
    duration=st.integers(min_value=1, max_value=1000000000)
)
@settings(max_examples=100)
def test_ollama_response_capture_property(prompt, response_text, model_name, duration):
    """
    Feature: live-transaction-inspector, Property 24: Ollama response capture
    
    For any successful Ollama API call, the system should capture and store 
    the complete response text without truncation or modification.
    
    Validates: Requirements 11.2
    """
    # Create client
    client = OllamaClient()
    
    # Mock the requests.post to return a controlled response
    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        'response': response_text,
        'model': model_name,
        'total_duration': duration,
        'done': True
    }
    
    with patch('requests.post', return_value=mock_response) as mock_post:
        # Call generate
        result = client.generate(prompt)
        
        # Verify the response text is captured exactly as returned
        assert result['response'] == response_text, \
            "Response text should be captured without modification"
        
        # Verify other fields are also captured
        assert result['model'] == model_name
        assert result['total_duration'] == duration
        assert result['done'] is True
        
        # Verify the request was made
        mock_post.assert_called_once()
