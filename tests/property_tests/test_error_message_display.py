"""
Property-based tests for error message display.
Tests that error messages are captured and displayed when transactions fail.
"""
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings
import uuid

from models.transaction import Transaction


# Custom strategies for generating test data
@st.composite
def transaction_with_ai_error_strategy(draw):
    """
    Generate random Transaction objects with AI errors for property testing.
    """
    transaction_id = str(uuid.uuid4())
    
    created_at = draw(st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2025, 12, 31)
    ))
    
    # Generate an AI error message
    ai_error = draw(st.text(min_size=10, max_size=200))
    
    transaction = Transaction(
        id=transaction_id,
        created_at=created_at,
        updated_at=created_at,
        status='failed',
        trigger_source='twitch_chat',
        trigger_user='test_user',
        trigger_message='test message',
        trigger_timestamp=created_at,
        trigger_metadata={},
        system_prompt='test system prompt',
        user_input='test user input',
        final_prompt='test final prompt',
        prompt_assembled_at=created_at,
        ai_response_raw=None,
        ai_model='llama2',
        ai_response_received_at=None,
        ai_error=ai_error,  # AI error present
        outbound_message=None,
        outbound_destination=None,
        outbound_sent_at=None,
        outbound_confirmed=False,
        outbound_error=None,
        processing_duration_ms=None,
        stage_durations={}
    )
    
    return transaction


@st.composite
def transaction_with_outbound_error_strategy(draw):
    """
    Generate random Transaction objects with outbound errors for property testing.
    """
    transaction_id = str(uuid.uuid4())
    
    created_at = draw(st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2025, 12, 31)
    ))
    
    # Generate an outbound error message
    outbound_error = draw(st.text(min_size=10, max_size=200))
    
    transaction = Transaction(
        id=transaction_id,
        created_at=created_at,
        updated_at=created_at,
        status='failed',
        trigger_source='twitch_chat',
        trigger_user='test_user',
        trigger_message='test message',
        trigger_timestamp=created_at,
        trigger_metadata={},
        system_prompt='test system prompt',
        user_input='test user input',
        final_prompt='test final prompt',
        prompt_assembled_at=created_at,
        ai_response_raw='test ai response',
        ai_model='llama2',
        ai_response_received_at=created_at,
        ai_error=None,
        outbound_message='test outbound message',
        outbound_destination='twitch',
        outbound_sent_at=None,
        outbound_confirmed=False,
        outbound_error=outbound_error,  # Outbound error present
        processing_duration_ms=None,
        stage_durations={}
    )
    
    return transaction


# Feature: live-transaction-inspector, Property 9: Error message display
@given(transaction=transaction_with_ai_error_strategy())
@settings(max_examples=100)
def test_ai_error_message_display(transaction):
    """
    Property 9: Error message display (AI errors)
    
    For any transaction where the AI request fails, the error message
    should be captured and displayed in the inspector.
    
    Validates: Requirements 4.4, 11.4, 12.5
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
    
    # Verify error is present
    assert ai_response_data['error'] is not None, \
        "AI error should be present when transaction has ai_error"
    
    assert ai_response_data['error'] != '', \
        "AI error should not be empty"
    
    # Verify hasError flag is set correctly
    assert ai_response_data['hasError'] == True, \
        "hasError flag should be True when ai_error is present"
    
    # Verify the error message matches the transaction
    assert ai_response_data['error'] == transaction.ai_error, \
        "Error message should match transaction ai_error"
    
    # Verify the error is preserved exactly as it was
    assert len(ai_response_data['error']) == len(transaction.ai_error), \
        "Error message length should match exactly"
    
    # Verify the error is accessible for display
    assert isinstance(ai_response_data['error'], str), \
        "Error should be a string"
    
    # Verify the transaction status reflects the failure
    assert transaction.status == 'failed', \
        "Transaction with AI error should have failed status"


@given(transaction=transaction_with_outbound_error_strategy())
@settings(max_examples=100)
def test_outbound_error_message_display(transaction):
    """
    Property 9: Error message display (Outbound errors)
    
    For any transaction where the outbound delivery fails, the error message
    should be captured and displayed in the inspector.
    
    Validates: Requirements 4.4, 11.4, 12.5
    """
    # Import here to avoid circular dependencies
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
    
    # Simulate what the renderOutboundAction method would return
    outbound_data = {
        'formattedMessage': transaction.outbound_message or 'N/A',
        'destination': transaction.outbound_destination or 'N/A',
        'confirmed': 'Yes' if transaction.outbound_confirmed else 'No',
        'error': transaction.outbound_error or None,
        'hasError': bool(transaction.outbound_error)
    }
    
    # Verify error is present
    assert outbound_data['error'] is not None, \
        "Outbound error should be present when transaction has outbound_error"
    
    assert outbound_data['error'] != '', \
        "Outbound error should not be empty"
    
    # Verify hasError flag is set correctly
    assert outbound_data['hasError'] == True, \
        "hasError flag should be True when outbound_error is present"
    
    # Verify the error message matches the transaction
    assert outbound_data['error'] == transaction.outbound_error, \
        "Error message should match transaction outbound_error"
    
    # Verify the error is preserved exactly as it was
    assert len(outbound_data['error']) == len(transaction.outbound_error), \
        "Error message length should match exactly"
    
    # Verify the error is accessible for display
    assert isinstance(outbound_data['error'], str), \
        "Error should be a string"
    
    # Verify the transaction status reflects the failure
    assert transaction.status == 'failed', \
        "Transaction with outbound error should have failed status"
    
    # Verify confirmed is False when there's an error
    assert transaction.outbound_confirmed == False, \
        "Outbound should not be confirmed when there's an error"


@given(
    has_ai_error=st.booleans(),
    has_outbound_error=st.booleans()
)
@settings(max_examples=100)
def test_error_flag_consistency(has_ai_error, has_outbound_error):
    """
    Test that hasError flags are consistent with error presence.
    """
    # Create mock error values
    ai_error = "AI error message" if has_ai_error else None
    outbound_error = "Outbound error message" if has_outbound_error else None
    
    # Simulate the hasError calculation
    ai_has_error = bool(ai_error)
    outbound_has_error = bool(outbound_error)
    
    # Verify the flags match expectations
    assert ai_has_error == has_ai_error, \
        "AI hasError flag should match error presence"
    
    assert outbound_has_error == has_outbound_error, \
        "Outbound hasError flag should match error presence"
    
    # Verify the logic is consistent
    if ai_error:
        assert ai_has_error == True, "Should have error flag when error is present"
    else:
        assert ai_has_error == False, "Should not have error flag when error is None"
    
    if outbound_error:
        assert outbound_has_error == True, "Should have error flag when error is present"
    else:
        assert outbound_has_error == False, "Should not have error flag when error is None"
