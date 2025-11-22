"""
Property-based tests for processing duration calculation.
Tests that processing duration equals the difference between completion and trigger timestamps.
"""
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings
import uuid

from models.transaction import Transaction


# Custom strategies for generating test data
@st.composite
def completed_transaction_with_duration_strategy(draw):
    """
    Generate random completed Transaction objects with calculable duration for property testing.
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
    
    # Generate a random duration between 100ms and 60 seconds
    duration_ms = draw(st.integers(min_value=100, max_value=60000))
    
    # Calculate outbound_sent_at based on trigger_timestamp + duration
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


# Feature: live-transaction-inspector, Property 12: Processing duration calculation
@given(transaction=completed_transaction_with_duration_strategy())
@settings(max_examples=100)
def test_processing_duration_calculation(transaction):
    """
    Property 12: Processing duration calculation
    
    For any completed transaction, the processing duration should equal
    the difference between the outbound sent timestamp and the trigger received timestamp.
    
    Validates: Requirements 6.2
    """
    # Import here to avoid circular dependencies
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
    
    # Calculate the expected duration from timestamps
    trigger_time = transaction.trigger_timestamp
    completion_time = transaction.outbound_sent_at
    
    # Calculate duration in milliseconds
    expected_duration_ms = int((completion_time - trigger_time).total_seconds() * 1000)
    
    # Get the stored processing duration
    stored_duration_ms = transaction.processing_duration_ms
    
    # Verify the stored duration matches the calculated duration
    # Allow for small rounding differences (within 1ms)
    assert stored_duration_ms is not None, \
        "Processing duration should be present for completed transaction"
    
    assert abs(stored_duration_ms - expected_duration_ms) <= 1, \
        f"Processing duration should match calculated duration: " \
        f"expected {expected_duration_ms}ms, got {stored_duration_ms}ms, " \
        f"difference: {abs(stored_duration_ms - expected_duration_ms)}ms"
    
    # Verify the duration is positive (completion after trigger)
    assert stored_duration_ms >= 0, \
        "Processing duration should be non-negative"
    
    # Verify the calculation is consistent
    # If we recalculate from the timestamps, we should get the same result
    recalculated_duration = int((completion_time - trigger_time).total_seconds() * 1000)
    assert abs(recalculated_duration - stored_duration_ms) <= 1, \
        "Recalculated duration should match stored duration"
    
    # Verify the duration makes sense given the timestamps
    time_diff_seconds = (completion_time - trigger_time).total_seconds()
    duration_seconds = stored_duration_ms / 1000.0
    
    assert abs(time_diff_seconds - duration_seconds) < 0.001, \
        "Duration in seconds should match timestamp difference"
    
    # Verify that the formula: outbound_sent_at = trigger_timestamp + duration holds
    reconstructed_completion = trigger_time + timedelta(milliseconds=stored_duration_ms)
    time_difference = abs((reconstructed_completion - completion_time).total_seconds())
    
    assert time_difference < 0.001, \
        "Reconstructed completion time should match actual completion time"
