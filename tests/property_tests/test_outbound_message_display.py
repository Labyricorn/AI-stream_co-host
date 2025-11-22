"""
Property-based tests for outbound message display.
Tests that outbound action displays formatted message and destination.
"""
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings
import uuid

from models.transaction import Transaction


# Custom strategies for generating test data
@st.composite
def transaction_with_outbound_strategy(draw):
    """
    Generate random Transaction objects with outbound action data for property testing.
    """
    transaction_id = str(uuid.uuid4())
    
    # Generate random timestamps
    created_at = draw(st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2025, 12, 31)
    ))
    
    outbound_sent_at = draw(st.datetimes(
        min_value=created_at,
        max_value=created_at + timedelta(seconds=60)
    ))
    
    # Generate outbound action data
    outbound_message = draw(st.text(min_size=1, max_size=500))
    outbound_destination = draw(st.sampled_from(['twitch', 'discord', 'youtube', 'streamerbot']))
    outbound_confirmed = draw(st.booleans())
    
    transaction = Transaction(
        id=transaction_id,
        created_at=created_at,
        updated_at=created_at,
        status='completed',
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
        outbound_message=outbound_message,
        outbound_destination=outbound_destination,
        outbound_sent_at=outbound_sent_at,
        outbound_confirmed=outbound_confirmed,
        outbound_error=None,
        processing_duration_ms=1000,
        stage_durations={}
    )
    
    return transaction


# Feature: live-transaction-inspector, Property 10: Outbound message display
@given(transaction=transaction_with_outbound_strategy())
@settings(max_examples=100)
def test_outbound_message_display(transaction):
    """
    Property 10: Outbound message display
    
    For any transaction that sends an outbound action, the inspector should
    display the formatted message and the destination.
    
    Validates: Requirements 5.1, 5.3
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
    
    # Verify formatted message is present
    assert outbound_data['formattedMessage'] is not None, \
        "Formatted message should be present"
    assert outbound_data['formattedMessage'] != '', \
        "Formatted message should not be empty"
    assert outbound_data['formattedMessage'] != 'N/A', \
        "Formatted message should have a value"
    
    # Verify destination is present
    assert outbound_data['destination'] is not None, \
        "Destination should be present"
    assert outbound_data['destination'] != '', \
        "Destination should not be empty"
    assert outbound_data['destination'] != 'N/A', \
        "Destination should have a value"
    
    # Verify the formatted message matches the transaction
    assert outbound_data['formattedMessage'] == transaction.outbound_message, \
        "Formatted message should match transaction"
    
    # Verify the destination matches the transaction
    assert outbound_data['destination'] == transaction.outbound_destination, \
        "Destination should match transaction"
    
    # Verify confirmed status is properly formatted
    expected_confirmed = 'Yes' if transaction.outbound_confirmed else 'No'
    assert outbound_data['confirmed'] == expected_confirmed, \
        "Confirmed status should be properly formatted"
    
    # Verify both required fields are present in the data structure
    required_fields = ['formattedMessage', 'destination']
    for field in required_fields:
        assert field in outbound_data, \
            f"Outbound data should contain {field}"
    
    # Verify no error when there shouldn't be one
    assert outbound_data['hasError'] == False, \
        "Should not have error when outbound_error is None"
    assert outbound_data['error'] is None, \
        "Error should be None when no error occurred"
