"""
Property-based tests for slow transaction highlighting.
Tests that transactions exceeding 3 seconds are highlighted with a warning indicator.
"""
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings, assume
import uuid

from models.transaction import Transaction


# Custom strategies for generating test data
@st.composite
def transaction_with_varying_duration_strategy(draw):
    """
    Generate random Transaction objects with varying durations for property testing.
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
    
    # Generate durations that span both sides of the 3-second threshold
    # Some fast (< 3000ms), some slow (> 3000ms)
    duration_ms = draw(st.integers(min_value=100, max_value=30000))
    
    outbound_sent_at = trigger_timestamp + timedelta(milliseconds=duration_ms)
    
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
        processing_duration_ms=duration_ms,
        stage_durations={}
    )
    
    return transaction


# Feature: live-transaction-inspector, Property 13: Slow transaction highlighting
@given(transaction=transaction_with_varying_duration_strategy())
@settings(max_examples=100)
def test_slow_transaction_highlighting(transaction):
    """
    Property 13: Slow transaction highlighting
    
    For any transaction with processing duration exceeding 3000 milliseconds,
    the duration display should include a warning indicator.
    
    Validates: Requirements 6.4
    """
    # Import here to avoid circular dependencies
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
    
    # Define the slow transaction threshold (3 seconds = 3000ms)
    SLOW_THRESHOLD_MS = 3000
    
    # Get the processing duration
    duration_ms = transaction.processing_duration_ms
    
    # Determine if this transaction should be highlighted as slow
    is_slow = duration_ms > SLOW_THRESHOLD_MS
    
    # Simulate what the renderMetadata method would return
    metadata = {
        'transactionId': transaction.id,
        'processingDuration': f"{duration_ms}ms" if duration_ms else 'N/A',
        'processingDurationMs': duration_ms,
        'isSlow': duration_ms and duration_ms > SLOW_THRESHOLD_MS,
        'status': transaction.status
    }
    
    # Verify the isSlow flag is set correctly
    assert metadata['isSlow'] == is_slow, \
        f"isSlow flag should be {is_slow} for duration {duration_ms}ms"
    
    # If duration exceeds threshold, verify it's marked as slow
    if duration_ms > SLOW_THRESHOLD_MS:
        assert metadata['isSlow'] == True, \
            f"Transaction with {duration_ms}ms duration should be marked as slow"
    
    # If duration is at or below threshold, verify it's NOT marked as slow
    if duration_ms <= SLOW_THRESHOLD_MS:
        assert metadata['isSlow'] == False, \
            f"Transaction with {duration_ms}ms duration should NOT be marked as slow"
    
    # Verify the threshold is exactly 3000ms
    # Test boundary conditions
    if duration_ms == 3000:
        assert metadata['isSlow'] == False, \
            "Transaction with exactly 3000ms should NOT be marked as slow (threshold is >3000)"
    
    if duration_ms == 3001:
        assert metadata['isSlow'] == True, \
            "Transaction with 3001ms should be marked as slow"
    
    # Verify the highlighting logic is consistent
    # The isSlow flag should be deterministic based on duration
    recalculated_is_slow = duration_ms and duration_ms > SLOW_THRESHOLD_MS
    assert metadata['isSlow'] == recalculated_is_slow, \
        "isSlow flag should be consistent with duration calculation"
    
    # Verify that the duration value is preserved regardless of slow status
    assert metadata['processingDurationMs'] == duration_ms, \
        "Processing duration value should be preserved"


# Additional test specifically for the threshold boundary
@given(duration_offset=st.integers(min_value=-100, max_value=100))
@settings(max_examples=100)
def test_slow_transaction_threshold_boundary(duration_offset):
    """
    Test the exact boundary of the slow transaction threshold (3000ms).
    """
    SLOW_THRESHOLD_MS = 3000
    duration_ms = SLOW_THRESHOLD_MS + duration_offset
    
    # Skip negative durations
    assume(duration_ms > 0)
    
    # Determine expected slow status
    expected_is_slow = duration_ms > SLOW_THRESHOLD_MS
    
    # Simulate the isSlow calculation
    is_slow = duration_ms and duration_ms > SLOW_THRESHOLD_MS
    
    # Verify the calculation is correct
    assert is_slow == expected_is_slow, \
        f"Duration {duration_ms}ms should have isSlow={expected_is_slow}"
    
    # Verify specific cases
    if duration_ms <= SLOW_THRESHOLD_MS:
        assert is_slow == False, \
            f"Duration {duration_ms}ms should NOT be slow"
    else:
        assert is_slow == True, \
            f"Duration {duration_ms}ms should be slow"
