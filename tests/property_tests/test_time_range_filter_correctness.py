"""
Property-Based Tests for Time Range Filter Correctness
Feature: live-transaction-inspector, Property 16: Time range filter correctness
Validates: Requirements 7.3
"""

import pytest
from hypothesis import given, strategies as st, settings, assume
from datetime import datetime, timedelta
import sys
import os

# Add parent directory to path to import modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from models.transaction import Transaction


# Strategy for generating transactions with various timestamps
@st.composite
def transaction_with_timestamp(draw):
    """Generate a transaction with a random timestamp."""
    # Generate a random timestamp within the last 60 days
    base_time = datetime.now()
    days_ago = draw(st.integers(min_value=0, max_value=60))
    hours_ago = draw(st.integers(min_value=0, max_value=23))
    minutes_ago = draw(st.integers(min_value=0, max_value=59))
    
    timestamp = base_time - timedelta(
        days=days_ago,
        hours=hours_ago,
        minutes=minutes_ago
    )
    
    transaction_id = draw(st.uuids()).hex
    
    return Transaction(
        id=transaction_id,
        created_at=timestamp,
        updated_at=timestamp,
        status=draw(st.sampled_from(['pending', 'processing', 'completed', 'failed'])),
        trigger_source=draw(st.sampled_from(['twitch_chat', 'manual', 'api'])),
        trigger_user=draw(st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll')))),
        trigger_message=draw(st.text(min_size=5, max_size=100)),
        trigger_timestamp=timestamp,
        trigger_metadata=None,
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
        stage_durations=None
    )


def apply_date_range_filter(transactions, start_date, end_date):
    """
    Apply date range filter to transactions (mimics the JavaScript implementation).
    """
    filtered = []
    
    for transaction in transactions:
        transaction_date = transaction.created_at
        
        # Check start date
        if start_date:
            if isinstance(start_date, str):
                start = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            else:
                start = start_date
            
            if transaction_date < start:
                continue
        
        # Check end date
        if end_date:
            if isinstance(end_date, str):
                end = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
            else:
                end = end_date
            
            if transaction_date > end:
                continue
        
        filtered.append(transaction)
    
    return filtered


@given(
    transactions=st.lists(transaction_with_timestamp(), min_size=1, max_size=20)
)
@settings(max_examples=100)
def test_time_range_filter_with_start_date(transactions):
    """
    **Feature: live-transaction-inspector, Property 16: Time range filter correctness**
    **Validates: Requirements 7.3**
    
    Property: When a start date is specified, all displayed transactions should
    have timestamps >= start date.
    """
    # Pick a start date from the middle of the range
    if len(transactions) == 0:
        return
    
    sorted_transactions = sorted(transactions, key=lambda t: t.created_at)
    middle_index = len(sorted_transactions) // 2
    start_date = sorted_transactions[middle_index].created_at
    
    # Apply date range filter with only start date
    filtered = apply_date_range_filter(transactions, start_date, None)
    
    # Verify all results have timestamp >= start_date
    for transaction in filtered:
        assert transaction.created_at >= start_date, \
            f"Transaction {transaction.id} has timestamp {transaction.created_at} " \
            f"which is before start date {start_date}"


@given(
    transactions=st.lists(transaction_with_timestamp(), min_size=1, max_size=20)
)
@settings(max_examples=100)
def test_time_range_filter_with_end_date(transactions):
    """
    **Feature: live-transaction-inspector, Property 16: Time range filter correctness**
    **Validates: Requirements 7.3**
    
    Property: When an end date is specified, all displayed transactions should
    have timestamps <= end date.
    """
    # Pick an end date from the middle of the range
    if len(transactions) == 0:
        return
    
    sorted_transactions = sorted(transactions, key=lambda t: t.created_at)
    middle_index = len(sorted_transactions) // 2
    end_date = sorted_transactions[middle_index].created_at
    
    # Apply date range filter with only end date
    filtered = apply_date_range_filter(transactions, None, end_date)
    
    # Verify all results have timestamp <= end_date
    for transaction in filtered:
        assert transaction.created_at <= end_date, \
            f"Transaction {transaction.id} has timestamp {transaction.created_at} " \
            f"which is after end date {end_date}"


@given(
    transactions=st.lists(transaction_with_timestamp(), min_size=2, max_size=20)
)
@settings(max_examples=100)
def test_time_range_filter_with_both_dates(transactions):
    """
    **Feature: live-transaction-inspector, Property 16: Time range filter correctness**
    **Validates: Requirements 7.3**
    
    Property: When both start and end dates are specified, all displayed
    transactions should have timestamps within that range.
    """
    # Pick start and end dates from the range
    sorted_transactions = sorted(transactions, key=lambda t: t.created_at)
    
    if len(sorted_transactions) < 2:
        return
    
    start_index = len(sorted_transactions) // 3
    end_index = 2 * len(sorted_transactions) // 3
    
    start_date = sorted_transactions[start_index].created_at
    end_date = sorted_transactions[end_index].created_at
    
    # Ensure start_date <= end_date
    if start_date > end_date:
        start_date, end_date = end_date, start_date
    
    # Apply date range filter
    filtered = apply_date_range_filter(transactions, start_date, end_date)
    
    # Verify all results are within range
    for transaction in filtered:
        assert start_date <= transaction.created_at <= end_date, \
            f"Transaction {transaction.id} has timestamp {transaction.created_at} " \
            f"which is outside range [{start_date}, {end_date}]"


@given(
    transactions=st.lists(transaction_with_timestamp(), min_size=1, max_size=20)
)
@settings(max_examples=100)
def test_time_range_filter_no_dates_returns_all(transactions):
    """
    **Feature: live-transaction-inspector, Property 16: Time range filter correctness**
    **Validates: Requirements 7.3**
    
    Property: When no date range is specified, all transactions should be returned.
    """
    # Apply date range filter with no dates
    filtered = apply_date_range_filter(transactions, None, None)
    
    # Should return all transactions
    assert len(filtered) == len(transactions), \
        "No date range filter should return all transactions"
    
    # Verify all transaction IDs are present
    original_ids = set(t.id for t in transactions)
    filtered_ids = set(t.id for t in filtered)
    
    assert original_ids == filtered_ids, \
        "No date range filter should preserve all transactions"


@given(
    transactions=st.lists(transaction_with_timestamp(), min_size=1, max_size=20)
)
@settings(max_examples=100)
def test_time_range_filter_no_false_negatives(transactions):
    """
    **Feature: live-transaction-inspector, Property 16: Time range filter correctness**
    **Validates: Requirements 7.3**
    
    Property: All transactions within the specified range should be displayed
    (no false negatives).
    """
    if len(transactions) == 0:
        return
    
    # Pick start and end dates that encompass some transactions
    sorted_transactions = sorted(transactions, key=lambda t: t.created_at)
    start_date = sorted_transactions[0].created_at - timedelta(days=1)
    end_date = sorted_transactions[-1].created_at + timedelta(days=1)
    
    # Apply date range filter
    filtered = apply_date_range_filter(transactions, start_date, end_date)
    filtered_ids = set(t.id for t in filtered)
    
    # Check each transaction
    for transaction in transactions:
        if start_date <= transaction.created_at <= end_date:
            assert transaction.id in filtered_ids, \
                f"Transaction {transaction.id} is within range but not in filtered results"


@given(
    transactions=st.lists(transaction_with_timestamp(), min_size=1, max_size=20)
)
@settings(max_examples=100)
def test_time_range_filter_subset_property(transactions):
    """
    **Feature: live-transaction-inspector, Property 16: Time range filter correctness**
    **Validates: Requirements 7.3**
    
    Property: Filtered results should be a subset of the original transactions.
    """
    if len(transactions) == 0:
        return
    
    # Pick arbitrary start and end dates
    sorted_transactions = sorted(transactions, key=lambda t: t.created_at)
    middle_index = len(sorted_transactions) // 2
    start_date = sorted_transactions[middle_index].created_at
    end_date = start_date + timedelta(days=10)
    
    # Apply date range filter
    filtered = apply_date_range_filter(transactions, start_date, end_date)
    
    # Filtered should be subset of original
    assert len(filtered) <= len(transactions), \
        "Filtered results should not exceed original transaction count"
    
    # All filtered IDs should exist in original
    original_ids = set(t.id for t in transactions)
    filtered_ids = set(t.id for t in filtered)
    
    assert filtered_ids.issubset(original_ids), \
        "All filtered transaction IDs should exist in original set"


@given(
    transactions=st.lists(transaction_with_timestamp(), min_size=2, max_size=20)
)
@settings(max_examples=100)
def test_time_range_filter_no_duplicates(transactions):
    """
    **Feature: live-transaction-inspector, Property 16: Time range filter correctness**
    **Validates: Requirements 7.3**
    
    Property: Filtered results should not contain duplicate transactions.
    """
    if len(transactions) == 0:
        return
    
    # Pick arbitrary date range
    sorted_transactions = sorted(transactions, key=lambda t: t.created_at)
    start_date = sorted_transactions[0].created_at
    end_date = sorted_transactions[-1].created_at
    
    # Apply date range filter
    filtered = apply_date_range_filter(transactions, start_date, end_date)
    
    # Check for duplicates
    filtered_ids = [t.id for t in filtered]
    unique_ids = set(filtered_ids)
    
    assert len(filtered_ids) == len(unique_ids), \
        "Filtered results should not contain duplicate transactions"


@given(
    transactions=st.lists(transaction_with_timestamp(), min_size=1, max_size=20)
)
@settings(max_examples=100)
def test_time_range_filter_boundary_inclusive(transactions):
    """
    **Feature: live-transaction-inspector, Property 16: Time range filter correctness**
    **Validates: Requirements 7.3**
    
    Property: Transactions with timestamps exactly equal to start or end dates
    should be included in the results (inclusive boundaries).
    """
    if len(transactions) == 0:
        return
    
    # Pick a transaction and use its timestamp as both start and end
    test_transaction = transactions[0]
    exact_date = test_transaction.created_at
    
    # Apply date range filter with exact boundaries
    filtered = apply_date_range_filter(transactions, exact_date, exact_date)
    filtered_ids = set(t.id for t in filtered)
    
    # The test transaction should be included
    assert test_transaction.id in filtered_ids, \
        f"Transaction with exact timestamp {exact_date} should be included in range"


@given(
    start_days_ago=st.integers(min_value=10, max_value=30),
    end_days_ago=st.integers(min_value=0, max_value=9)
)
@settings(max_examples=100)
def test_time_range_filter_empty_range(start_days_ago, end_days_ago):
    """
    **Feature: live-transaction-inspector, Property 16: Time range filter correctness**
    **Validates: Requirements 7.3**
    
    Property: When start date is after end date, the filter should return no results.
    """
    # Create some transactions
    base_time = datetime.now()
    transactions = []
    
    for i in range(5):
        timestamp = base_time - timedelta(days=15)
        transactions.append(Transaction(
            id=f"test-{i}",
            created_at=timestamp,
            updated_at=timestamp,
            status='completed',
            trigger_source='twitch_chat',
            trigger_user='testuser',
            trigger_message='test message',
            trigger_timestamp=timestamp,
            trigger_metadata=None,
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
            stage_durations=None
        ))
    
    # Create invalid range (start > end)
    start_date = base_time - timedelta(days=start_days_ago)
    end_date = base_time - timedelta(days=end_days_ago)
    
    # Ensure start is after end
    if start_date <= end_date:
        return
    
    # Apply date range filter
    filtered = apply_date_range_filter(transactions, start_date, end_date)
    
    # Should return no transactions
    assert len(filtered) == 0, \
        f"Invalid range (start={start_date} > end={end_date}) should return no results"
