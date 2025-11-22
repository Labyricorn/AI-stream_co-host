"""
Property-based tests for retry with exponential backoff.

Feature: live-transaction-inspector, Property 25: Retry with exponential backoff
Validates: Requirements 11.3
"""
import pytest
from hypothesis import given, strategies as st, settings
from unittest.mock import Mock, patch, call
import requests
from clients.ollama_client import OllamaClient


@given(
    prompt=st.text(min_size=1, max_size=1000).filter(lambda x: x.strip()),
    failure_count=st.integers(min_value=1, max_value=2)  # Fail 1-2 times, then succeed
)
@settings(max_examples=100, deadline=None)
def test_retry_exponential_backoff_property(prompt, failure_count):
    """
    Feature: live-transaction-inspector, Property 25: Retry with exponential backoff
    
    For any failed Ollama request, the system should retry up to 3 times 
    with exponentially increasing delays between attempts.
    
    Validates: Requirements 11.3
    """
    # Create client with 3 max retries
    client = OllamaClient(max_retries=3)
    
    # Create mock responses - fail N times, then succeed
    mock_response_success = Mock()
    mock_response_success.status_code = 200
    mock_response_success.json.return_value = {
        'response': 'test response',
        'model': 'llama2',
        'total_duration': 1000000,
        'done': True
    }
    
    # Create a side effect that fails N times then succeeds
    call_count = [0]
    
    def side_effect(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] <= failure_count:
            raise requests.exceptions.RequestException("Connection error")
        return mock_response_success
    
    with patch('requests.post', side_effect=side_effect) as mock_post:
        with patch('time.sleep') as mock_sleep:
            # Call generate - should succeed after retries
            result = client.generate(prompt)
            
            # Verify it eventually succeeded
            assert result['response'] == 'test response'
            
            # Verify the number of attempts (initial + retries)
            assert mock_post.call_count == failure_count + 1, \
                f"Should have made {failure_count + 1} attempts"
            
            # Verify exponential backoff was applied
            # For N failures, we should have N sleep calls
            assert mock_sleep.call_count == failure_count, \
                f"Should have slept {failure_count} times"
            
            # Verify exponential backoff pattern: 2^0, 2^1, 2^2, ...
            if failure_count > 0:
                sleep_calls = [call_args[0][0] for call_args in mock_sleep.call_args_list]
                expected_delays = [2 ** i for i in range(failure_count)]
                assert sleep_calls == expected_delays, \
                    f"Sleep delays should follow exponential backoff: {expected_delays}, got {sleep_calls}"


@given(prompt=st.text(min_size=1, max_size=1000))
@settings(max_examples=100, deadline=None)
def test_retry_exhaustion_property(prompt):
    """
    Feature: live-transaction-inspector, Property 25: Retry with exponential backoff
    
    For any Ollama request that fails all retry attempts, the system should 
    raise an exception after exactly max_retries attempts.
    
    Validates: Requirements 11.3
    """
    from hypothesis import assume
    
    # Skip empty prompts
    assume(prompt.strip())
    
    # Create client with 3 max retries
    client = OllamaClient(max_retries=3)
    
    # Mock to always fail
    with patch('requests.post', side_effect=requests.exceptions.RequestException("Connection error")) as mock_post:
        with patch('time.sleep') as mock_sleep:
            # Should raise exception after all retries exhausted
            with pytest.raises(requests.exceptions.RequestException):
                client.generate(prompt)
            
            # Verify it tried exactly max_retries times
            assert mock_post.call_count == 3, \
                "Should have made exactly 3 attempts (max_retries)"
            
            # Verify exponential backoff was applied for all but the last attempt
            # With 3 attempts, we sleep after attempt 1 and 2 (not after the final failure)
            assert mock_sleep.call_count == 2, \
                "Should have slept 2 times (between 3 attempts)"
            
            # Verify exponential backoff pattern
            sleep_calls = [call_args[0][0] for call_args in mock_sleep.call_args_list]
            expected_delays = [1, 2]  # 2^0, 2^1
            assert sleep_calls == expected_delays, \
                f"Sleep delays should be {expected_delays}, got {sleep_calls}"
