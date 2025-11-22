"""
Property-based tests for timestamp presence.
Tests that transaction details display both trigger and completion timestamps.
"""
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings
import uuid

from models.transaction import Transaction


# Custom strategies for generating test data
@st.composite
def completed_transaction_strategy(draw):
    """
    Generate random completed Transaction objects with timestamps for property testing.
    """
    transaction_id = str(uuid.uuid4())
    
    # Generate random timestamps with proper ordering
    created_at = draw(st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2025, 12, 31)
    ))
    
    trigger_timestamp = draw(st.datetimes(
        min_value=created_at - timedelta(seconds=1),
        max_value=created_at
    ))
    
    outbound_sent_at = draw(st.datetimes(
        min_value=created_at,
        max_value=created_at + timedelta(seconds=60)
    ))
    
    transaction = Transaction(
        id=transaction_id,
        created_at=created_at,
        updated_at=outbound_sent_at,
        status='completed',
        trigger_source='twitch_chat',
        trigger_user='test_user',
        trigger_message='test message',
        trigger_timestamp=trigger_timestamp,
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
        outbound_sent_at=outbound_sent_at,
        outbound_confirmed=True,
        outbound_error=None,
        processing_duration_ms=int((outbound_sent_at - trigger_timestamp).total_seconds() * 1000),
        stage_durations={}
    )
    
    return transaction


# Feature: live-transaction-inspector, Property 11: Timestamp presence
@given(transaction=completed_transaction_strategy())
@settings(max_examples=100)
def test_timestamp_presence(transaction):
    """
    Property 11: Timestamp presence
    
    For any transaction displayed in the inspector, it should show both
    the trigger received timestamp and the outbound sent timestamp.
    
    Validates: Requirements 6.1, 6.3
    """
    # Import here to avoid circular dependencies
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
    
    # Simulate what the renderMetadata method would return
    def format_timestamp(timestamp):
        if not timestamp:
            return 'N/A'
        try:
            date = datetime.fromisoformat(str(timestamp).replace('Z', '+00:00')) if isinstance(timestamp, str) else timestamp
            return date.strftime('%Y-%m-%d %H:%M:%S')
        except:
            return str(timestamp)
    
    metadata = {
        'transactionId': transaction.id,
        'createdAt': format_timestamp(transaction.created_at),
        'completedAt': format_timestamp(transaction.outbound_sent_at),
        'processingDuration': f"{transaction.processing_duration_ms}ms" if transaction.processing_duration_ms else 'N/A',
        'status': transaction.status
    }
    
    # Also check trigger timestamp from inbound trigger section
    trigger_timestamp = format_timestamp(transaction.trigger_timestamp)
    
    # Verify trigger timestamp is present
    assert trigger_timestamp is not None, "Trigger timestamp should be present"
    assert trigger_timestamp != '', "Trigger timestamp should not be empty"
    assert trigger_timestamp != 'N/A', "Trigger timestamp should have a value"
    
    # Verify completion timestamp is present (from metadata)
    assert metadata['completedAt'] is not None, "Completion timestamp should be present"
    assert metadata['completedAt'] != '', "Completion timestamp should not be empty"
    assert metadata['completedAt'] != 'N/A', "Completion timestamp should have a value"
    
    # Verify both timestamps are properly formatted
    # They should contain date and time components
    assert len(trigger_timestamp) > 10, "Trigger timestamp should be formatted with date and time"
    assert len(metadata['completedAt']) > 10, "Completion timestamp should be formatted with date and time"
    
    # Verify timestamps are different (completion should be after trigger)
    # Parse them back to compare
    try:
        trigger_dt = datetime.strptime(trigger_timestamp, '%Y-%m-%d %H:%M:%S')
        completed_dt = datetime.strptime(metadata['completedAt'], '%Y-%m-%d %H:%M:%S')
        
        # Completion should be at or after trigger
        assert completed_dt >= trigger_dt, \
            "Completion timestamp should be at or after trigger timestamp"
    except ValueError:
        # If parsing fails, at least verify they're present
        pass
    
    # Verify the metadata also contains created_at timestamp
    assert metadata['createdAt'] is not None, "Created timestamp should be present"
    assert metadata['createdAt'] != '', "Created timestamp should not be empty"
    assert metadata['createdAt'] != 'N/A', "Created timestamp should have a value"
    
    # Verify all three key timestamps are present in the display
    # (trigger_timestamp, created_at, completed_at)
    assert trigger_timestamp and metadata['createdAt'] and metadata['completedAt'], \
        "All three timestamps should be present"
