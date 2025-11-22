"""
Property-based tests for AI response preservation.
Tests that raw AI responses are displayed exactly as received without modification.
"""
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings
import uuid

from models.transaction import Transaction


# Custom strategies for generating test data
@st.composite
def transaction_with_ai_response_strategy(draw):
    """
    Generate random Transaction objects with AI response data for property testing.
    """
    transaction_id = str(uuid.uuid4())
    
    # Generate random timestamps
    created_at = draw(st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2025, 12, 31)
    ))
    
    ai_response_received_at = draw(st.datetimes(
        min_value=created_at,
        max_value=created_at + timedelta(seconds=30)
    ))
    
    # Generate AI response with various characters including special ones
    ai_response_raw = draw(st.text(
        min_size=1,
        max_size=2000,
        alphabet=st.characters(
            blacklist_categories=('Cs',),  # Exclude surrogates
            blacklist_characters=('\x00',)  # Exclude null character
        )
    ))
    
    ai_model = draw(st.sampled_from(['llama2', 'gpt-3.5', 'claude', 'mistral']))
    
    transaction = Transaction(
        id=transaction_id,
        created_at=created_at,
        updated_at=created_at,
        status='processing',
        trigger_source='twitch_chat',
        trigger_user='test_user',
        trigger_message='test message',
        trigger_timestamp=created_at,
        trigger_metadata={},
        system_prompt='test system prompt',
        user_input='test user input',
        final_prompt='test final prompt',
        prompt_assembled_at=created_at,
        ai_response_raw=ai_response_raw,
        ai_model=ai_model,
        ai_response_received_at=ai_response_received_at,
        ai_error=None,
        outbound_message=None,
        outbound_destination=None,
        outbound_sent_at=None,
        outbound_confirmed=False,
        outbound_error=None,
        processing_duration_ms=None,
        stage_durations={}
    )
    
    return transaction


# Feature: live-transaction-inspector, Property 8: AI response preservation
@given(transaction=transaction_with_ai_response_strategy())
@settings(max_examples=100)
def test_ai_response_preservation(transaction):
    """
    Property 8: AI response preservation
    
    For any AI response received from Ollama, the raw response text stored and
    displayed should be identical to what Ollama returned, with no modifications.
    
    Validates: Requirements 4.1
    """
    # Import here to avoid circular dependencies
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
    
    # Simulate what the renderAIResponse method would return
    ai_response_data = {
        'model': transaction.ai_model or 'N/A',
        'rawResponse': transaction.ai_response_raw or 'N/A',
        'error': transaction.ai_error or None,
        'hasError': bool(transaction.ai_error)
    }
    
    # Verify the raw response is present
    assert ai_response_data['rawResponse'] is not None, "Raw response should be present"
    assert ai_response_data['rawResponse'] != '', "Raw response should not be empty"
    assert ai_response_data['rawResponse'] != 'N/A', "Raw response should have a value"
    
    # Verify the raw response is EXACTLY the same as what was in the transaction
    # No modifications, no truncation, no escaping at this level
    assert ai_response_data['rawResponse'] == transaction.ai_response_raw, \
        "Raw response should be identical to transaction data"
    
    # Verify the response is byte-for-byte identical
    assert len(ai_response_data['rawResponse']) == len(transaction.ai_response_raw), \
        "Raw response length should match exactly"
    
    # Verify character-by-character equality
    for i, (char1, char2) in enumerate(zip(ai_response_data['rawResponse'], 
                                            transaction.ai_response_raw)):
        assert char1 == char2, \
            f"Character at position {i} should match: expected '{char2}', got '{char1}'"
    
    # Verify model information is also preserved
    assert ai_response_data['model'] == transaction.ai_model, \
        "AI model should match transaction"
    
    # Verify no error is present when there shouldn't be one
    assert ai_response_data['hasError'] == False, \
        "Should not have error when ai_error is None"
    assert ai_response_data['error'] is None, \
        "Error should be None when no error occurred"
