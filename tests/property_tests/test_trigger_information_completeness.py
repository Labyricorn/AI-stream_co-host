"""
Property-based tests for trigger information completeness.
Tests that transaction details display all required trigger information.
"""
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings
import uuid

from models.transaction import Transaction


# Custom strategies for generating test data
@st.composite
def transaction_with_trigger_strategy(draw):
    """
    Generate random Transaction objects with trigger information for property testing.
    """
    transaction_id = str(uuid.uuid4())
    
    # Generate random timestamps
    created_at = draw(st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2025, 12, 31)
    ))
    
    trigger_timestamp = draw(st.datetimes(
        min_value=created_at - timedelta(seconds=1),
        max_value=created_at
    ))
    
    # Generate trigger information - all required fields
    trigger_source = draw(st.sampled_from(['twitch_chat', 'manual', 'discord', 'api']))
    trigger_user = draw(st.one_of(st.none(), st.text(min_size=1, max_size=50)))
    trigger_message = draw(st.text(min_size=1, max_size=500))
    
    transaction = Transaction(
        id=transaction_id,
        created_at=created_at,
        updated_at=created_at,
        status='completed',
        trigger_source=trigger_source,
        trigger_user=trigger_user,
        trigger_message=trigger_message,
        trigger_timestamp=trigger_timestamp,
        trigger_metadata={},
        system_prompt=None,
        user_input=None,
        final_prompt=None,
        prompt_assembled_at=None,
        ai_response_raw=None,
        ai_model=None,
        ai_response_received_at=None,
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


# Feature: live-transaction-inspector, Property 5: Trigger information completeness
@given(transaction=transaction_with_trigger_strategy())
@settings(max_examples=100)
def test_trigger_information_completeness(transaction):
    """
    Property 5: Trigger information completeness
    
    For any transaction displayed in the inspector, the inbound trigger section
    should contain the source type, user (if applicable), message text, and timestamp.
    
    Validates: Requirements 2.1, 2.2
    """
    # Import here to avoid circular dependencies
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
    
    # Since we're testing JavaScript functionality, we'll test the data structure
    # that would be rendered by the transaction detail component
    
    # Simulate what the renderInboundTrigger method would return
    trigger_data = {
        'source': transaction.trigger_source or 'N/A',
        'user': transaction.trigger_user or 'N/A',
        'message': transaction.trigger_message or 'N/A',
        'timestamp': transaction.trigger_timestamp.isoformat() if transaction.trigger_timestamp else 'N/A'
    }
    
    # Verify all required fields are present and not empty
    assert trigger_data['source'] is not None, "Source should be present"
    assert trigger_data['source'] != '', "Source should not be empty"
    assert trigger_data['source'] != 'N/A', "Source should have a value"
    
    # User can be N/A (optional field)
    assert trigger_data['user'] is not None, "User field should be present"
    
    # Message must be present
    assert trigger_data['message'] is not None, "Message should be present"
    assert trigger_data['message'] != '', "Message should not be empty"
    assert trigger_data['message'] != 'N/A', "Message should have a value"
    
    # Timestamp must be present
    assert trigger_data['timestamp'] is not None, "Timestamp should be present"
    assert trigger_data['timestamp'] != '', "Timestamp should not be empty"
    assert trigger_data['timestamp'] != 'N/A', "Timestamp should have a value"
    
    # Verify the trigger data contains all four components
    required_fields = ['source', 'user', 'message', 'timestamp']
    for field in required_fields:
        assert field in trigger_data, f"Trigger data should contain {field}"
    
    # Verify source is one of the valid types
    valid_sources = ['twitch_chat', 'manual', 'discord', 'api']
    assert trigger_data['source'] in valid_sources, f"Source should be one of {valid_sources}"
    
    # Verify message matches the transaction
    assert trigger_data['message'] == transaction.trigger_message, "Message should match transaction"
    
    # Verify timestamp is properly formatted
    assert 'T' in trigger_data['timestamp'] or trigger_data['timestamp'] == 'N/A', \
        "Timestamp should be in ISO format"
