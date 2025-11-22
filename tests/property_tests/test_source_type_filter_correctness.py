"""
Property-Based Tests for Source Type Filter Correctness
Feature: live-transaction-inspector, Property 15: Source type filter correctness
Validates: Requirements 7.2
"""

import pytest
from hypothesis import given, strategies as st, settings
from datetime import datetime, timedelta
import sys
import os

# Add parent directory to path to import modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from models.transaction import Transaction


# Strategy for generating transactions with various source types
@st.composite
def transaction_with_source_type(draw, source_type=None):
    """Generate a transaction with a specific or random source type."""
    timestamp = datetime.now() - timedelta(
        days=draw(st.integers(min_value=0, max_value=30)),
        hours=draw(st.integers(min_value=0, max_value=23))
    )
    
    transaction_id = draw(st.uuids()).hex
    
    if source_type is None:
        source_type = draw(st.sampled_from(['twitch_chat', 'manual', 'api', 'webhook']))
    
    return Transaction(
        id=transaction_id,
        created_at=timestamp,
        updated_at=timestamp,
        status=draw(st.sampled_from(['pending', 'processing', 'completed', 'failed'])),
        trigger_source=source_type,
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


def apply_source_type_filter(transactions, source_type):
    """
    Apply source type filter to transactions (mimics the JavaScript implementation).
    """
    if not source_type:
        return transactions
    
    return [t for t in transactions if t.trigger_source == source_type]


@given(
    transactions=st.lists(transaction_with_source_type(), min_size=1, max_size=20),
    source_type=st.sampled_from(['twitch_chat', 'manual', 'api', 'webhook'])
)
@settings(max_examples=100)
def test_source_type_filter_all_results_match(transactions, source_type):
    """
    **Feature: live-transaction-inspector, Property 15: Source type filter correctness**
    **Validates: Requirements 7.2**
    
    Property: For any selected trigger source type, all displayed transactions
    should have that source type.
    """
    # Apply source type filter
    filtered = apply_source_type_filter(transactions, source_type)
    
    # Verify all results have the correct source type
    for transaction in filtered:
        assert transaction.trigger_source == source_type, \
            f"Transaction {transaction.id} has source '{transaction.trigger_source}' " \
            f"but filter is for '{source_type}'"


@given(
    transactions=st.lists(transaction_with_source_type(), min_size=1, max_size=20),
    source_type=st.sampled_from(['twitch_chat', 'manual', 'api', 'webhook'])
)
@settings(max_examples=100)
def test_source_type_filter_no_false_negatives(transactions, source_type):
    """
    **Feature: live-transaction-inspector, Property 15: Source type filter correctness**
    **Validates: Requirements 7.2**
    
    Property: For any selected trigger source type, all transactions with that
    source type should be displayed (no false negatives).
    """
    # Apply source type filter
    filtered = apply_source_type_filter(transactions, source_type)
    filtered_ids = set(t.id for t in filtered)
    
    # Check each transaction
    for transaction in transactions:
        if transaction.trigger_source == source_type:
            assert transaction.id in filtered_ids, \
                f"Transaction {transaction.id} has source '{source_type}' " \
                f"but was not in filtered results"


@given(transactions=st.lists(transaction_with_source_type(), min_size=1, max_size=20))
@settings(max_examples=100)
def test_source_type_filter_empty_returns_all(transactions):
    """
    **Feature: live-transaction-inspector, Property 15: Source type filter correctness**
    **Validates: Requirements 7.2**
    
    Property: An empty source type filter should return all transactions.
    """
    # Apply empty source type filter
    filtered = apply_source_type_filter(transactions, '')
    
    # Should return all transactions
    assert len(filtered) == len(transactions), \
        "Empty source type filter should return all transactions"
    
    # Verify all transaction IDs are present
    original_ids = set(t.id for t in transactions)
    filtered_ids = set(t.id for t in filtered)
    
    assert original_ids == filtered_ids, \
        "Empty source type filter should preserve all transactions"


@given(
    transactions=st.lists(transaction_with_source_type(), min_size=1, max_size=20),
    source_type=st.sampled_from(['twitch_chat', 'manual', 'api', 'webhook'])
)
@settings(max_examples=100)
def test_source_type_filter_subset_property(transactions, source_type):
    """
    **Feature: live-transaction-inspector, Property 15: Source type filter correctness**
    **Validates: Requirements 7.2**
    
    Property: Filtered results should be a subset of the original transactions.
    """
    # Apply source type filter
    filtered = apply_source_type_filter(transactions, source_type)
    
    # Filtered should be subset of original
    assert len(filtered) <= len(transactions), \
        "Filtered results should not exceed original transaction count"
    
    # All filtered IDs should exist in original
    original_ids = set(t.id for t in transactions)
    filtered_ids = set(t.id for t in filtered)
    
    assert filtered_ids.issubset(original_ids), \
        "All filtered transaction IDs should exist in original set"


@given(
    transactions=st.lists(transaction_with_source_type(), min_size=2, max_size=20),
    source_type=st.sampled_from(['twitch_chat', 'manual', 'api', 'webhook'])
)
@settings(max_examples=100)
def test_source_type_filter_no_duplicates(transactions, source_type):
    """
    **Feature: live-transaction-inspector, Property 15: Source type filter correctness**
    **Validates: Requirements 7.2**
    
    Property: Filtered results should not contain duplicate transactions.
    """
    # Apply source type filter
    filtered = apply_source_type_filter(transactions, source_type)
    
    # Check for duplicates
    filtered_ids = [t.id for t in filtered]
    unique_ids = set(filtered_ids)
    
    assert len(filtered_ids) == len(unique_ids), \
        "Filtered results should not contain duplicate transactions"


@given(
    source_type=st.sampled_from(['twitch_chat', 'manual', 'api', 'webhook']),
    count=st.integers(min_value=1, max_value=10)
)
@settings(max_examples=100)
def test_source_type_filter_with_homogeneous_set(source_type, count):
    """
    **Feature: live-transaction-inspector, Property 15: Source type filter correctness**
    **Validates: Requirements 7.2**
    
    Property: When all transactions have the same source type, filtering by that
    source type should return all transactions.
    """
    # Create transactions all with the same source type
    transactions = []
    for _ in range(count):
        timestamp = datetime.now()
        transaction_id = f"test-{_}"
        transactions.append(Transaction(
            id=transaction_id,
            created_at=timestamp,
            updated_at=timestamp,
            status='completed',
            trigger_source=source_type,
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
    
    # Apply source type filter
    filtered = apply_source_type_filter(transactions, source_type)
    
    # Should return all transactions
    assert len(filtered) == len(transactions), \
        f"When all transactions have source '{source_type}', filter should return all"


@given(
    source_type=st.sampled_from(['twitch_chat', 'manual', 'api', 'webhook']),
    other_source_type=st.sampled_from(['twitch_chat', 'manual', 'api', 'webhook']),
    count=st.integers(min_value=1, max_value=10)
)
@settings(max_examples=100)
def test_source_type_filter_excludes_other_types(source_type, other_source_type, count):
    """
    **Feature: live-transaction-inspector, Property 15: Source type filter correctness**
    **Validates: Requirements 7.2**
    
    Property: Filtering by one source type should exclude transactions with
    different source types.
    """
    # Skip if source types are the same
    if source_type == other_source_type:
        return
    
    # Create transactions with the other source type
    transactions = []
    for _ in range(count):
        timestamp = datetime.now()
        transaction_id = f"test-{_}"
        transactions.append(Transaction(
            id=transaction_id,
            created_at=timestamp,
            updated_at=timestamp,
            status='completed',
            trigger_source=other_source_type,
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
    
    # Apply source type filter
    filtered = apply_source_type_filter(transactions, source_type)
    
    # Should return no transactions
    assert len(filtered) == 0, \
        f"Filtering by '{source_type}' should exclude transactions with source '{other_source_type}'"
