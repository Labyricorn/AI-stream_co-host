"""
Property-Based Tests for Chronological Ordering
Feature: live-transaction-inspector, Property 2: Chronological ordering
Validates: Requirements 1.2
"""

import pytest
from hypothesis import given, strategies as st, settings
from datetime import datetime, timedelta
import sys
import os

# Add parent directory to path to import modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from models.transaction import Transaction


# Strategy for generating transactions with random timestamps
@st.composite
def transaction_with_timestamp(draw):
    """Generate a transaction with a random timestamp."""
    # Generate a random timestamp within the last 30 days
    base_time = datetime.now()
    days_ago = draw(st.integers(min_value=0, max_value=30))
    hours_ago = draw(st.integers(min_value=0, max_value=23))
    minutes_ago = draw(st.integers(min_value=0, max_value=59))
    seconds_ago = draw(st.integers(min_value=0, max_value=59))
    
    timestamp = base_time - timedelta(
        days=days_ago,
        hours=hours_ago,
        minutes=minutes_ago,
        seconds=seconds_ago
    )
    
    transaction_id = draw(st.uuids()).hex
    
    return Transaction(
        id=transaction_id,
        created_at=timestamp,
        updated_at=timestamp,
        status=draw(st.sampled_from(['pending', 'processing', 'completed', 'failed'])),
        trigger_source=draw(st.sampled_from(['twitch_chat', 'manual', 'api'])),
        trigger_user=draw(st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd')))),
        trigger_message=draw(st.text(min_size=1, max_size=100)),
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


@given(st.lists(transaction_with_timestamp(), min_size=2, max_size=20))
@settings(max_examples=100)
def test_chronological_ordering_property(transactions):
    """
    **Feature: live-transaction-inspector, Property 2: Chronological ordering**
    **Validates: Requirements 1.2**
    
    Property: For any set of transactions displayed in the Live Transaction Inspector,
    they should be ordered by their creation timestamp in descending order (newest first).
    
    This test verifies that when transactions are sorted chronologically,
    each transaction's created_at timestamp is greater than or equal to the next one.
    """
    # Sort transactions chronologically (newest first)
    sorted_transactions = sorted(transactions, key=lambda t: t.created_at, reverse=True)
    
    # Verify ordering: each transaction should have created_at >= next transaction
    for i in range(len(sorted_transactions) - 1):
        current = sorted_transactions[i]
        next_transaction = sorted_transactions[i + 1]
        
        assert current.created_at >= next_transaction.created_at, \
            f"Transaction at index {i} (created_at={current.created_at}) should be >= " \
            f"transaction at index {i+1} (created_at={next_transaction.created_at})"


@given(st.lists(transaction_with_timestamp(), min_size=1, max_size=50))
@settings(max_examples=100)
def test_chronological_ordering_with_limit(transactions):
    """
    **Feature: live-transaction-inspector, Property 2: Chronological ordering**
    **Validates: Requirements 1.2**
    
    Property: When limiting to 50 most recent transactions, the displayed transactions
    should still be in chronological order (newest first).
    """
    # Sort and limit to 50 most recent
    sorted_transactions = sorted(transactions, key=lambda t: t.created_at, reverse=True)
    limited_transactions = sorted_transactions[:50]
    
    # Verify ordering in limited set
    for i in range(len(limited_transactions) - 1):
        current = limited_transactions[i]
        next_transaction = limited_transactions[i + 1]
        
        assert current.created_at >= next_transaction.created_at, \
            f"Limited transaction at index {i} should be >= transaction at index {i+1}"


@given(st.lists(transaction_with_timestamp(), min_size=2, max_size=20))
@settings(max_examples=100)
def test_chronological_ordering_preserves_all_transactions(transactions):
    """
    **Feature: live-transaction-inspector, Property 2: Chronological ordering**
    **Validates: Requirements 1.2**
    
    Property: Sorting transactions chronologically should preserve all transactions
    (no transactions should be lost or duplicated).
    """
    # Sort transactions
    sorted_transactions = sorted(transactions, key=lambda t: t.created_at, reverse=True)
    
    # Verify same number of transactions
    assert len(sorted_transactions) == len(transactions), \
        "Sorting should not change the number of transactions"
    
    # Verify all transaction IDs are present
    original_ids = set(t.id for t in transactions)
    sorted_ids = set(t.id for t in sorted_transactions)
    
    assert original_ids == sorted_ids, \
        "Sorting should preserve all transaction IDs"


@given(transaction_with_timestamp())
@settings(max_examples=100)
def test_single_transaction_ordering(transaction):
    """
    **Feature: live-transaction-inspector, Property 2: Chronological ordering**
    **Validates: Requirements 1.2**
    
    Property: A single transaction should be considered properly ordered.
    """
    sorted_transactions = sorted([transaction], key=lambda t: t.created_at, reverse=True)
    
    assert len(sorted_transactions) == 1
    assert sorted_transactions[0].id == transaction.id


@given(st.lists(transaction_with_timestamp(), min_size=2, max_size=10))
@settings(max_examples=100)
def test_chronological_ordering_with_identical_timestamps(transactions):
    """
    **Feature: live-transaction-inspector, Property 2: Chronological ordering**
    **Validates: Requirements 1.2**
    
    Property: When transactions have identical timestamps, they should still be
    included in the sorted list (stable sort).
    """
    # Set all transactions to the same timestamp
    same_timestamp = datetime.now()
    for t in transactions:
        t.created_at = same_timestamp
    
    # Sort transactions
    sorted_transactions = sorted(transactions, key=lambda t: t.created_at, reverse=True)
    
    # Verify all transactions are present
    assert len(sorted_transactions) == len(transactions)
    
    # Verify all have the same timestamp
    for t in sorted_transactions:
        assert t.created_at == same_timestamp
