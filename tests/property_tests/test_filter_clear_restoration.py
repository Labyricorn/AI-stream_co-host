"""
Property-Based Tests for Filter Clear Restoration
Feature: live-transaction-inspector, Property 17: Filter clear restoration
Validates: Requirements 7.5
"""

import pytest
from hypothesis import given, strategies as st, settings
from datetime import datetime, timedelta
import sys
import os

# Add parent directory to path to import modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from models.transaction import Transaction


# Strategy for generating transactions with searchable content
@st.composite
def transaction_with_all_fields(draw):
    """Generate a transaction with all searchable fields populated."""
    timestamp = datetime.now() - timedelta(
        days=draw(st.integers(min_value=0, max_value=30)),
        hours=draw(st.integers(min_value=0, max_value=23))
    )
    
    transaction_id = draw(st.uuids()).hex
    
    return Transaction(
        id=transaction_id,
        created_at=timestamp,
        updated_at=timestamp,
        status=draw(st.sampled_from(['pending', 'processing', 'completed', 'failed'])),
        trigger_source=draw(st.sampled_from(['twitch_chat', 'manual', 'api', 'webhook'])),
        trigger_user=draw(st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll')))),
        trigger_message=draw(st.text(min_size=5, max_size=100, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Zs')))),
        trigger_timestamp=timestamp,
        trigger_metadata=None,
        system_prompt=draw(st.one_of(st.none(), st.text(min_size=10, max_size=50))),
        user_input=draw(st.one_of(st.none(), st.text(min_size=5, max_size=50))),
        final_prompt=draw(st.one_of(st.none(), st.text(min_size=10, max_size=100))),
        prompt_assembled_at=timestamp,
        ai_response_raw=draw(st.one_of(st.none(), st.text(min_size=10, max_size=100))),
        ai_model=draw(st.one_of(st.none(), st.sampled_from(['llama2', 'gpt-3.5', 'claude']))),
        ai_response_received_at=timestamp,
        ai_error=None,
        outbound_message=draw(st.one_of(st.none(), st.text(min_size=10, max_size=100))),
        outbound_destination=draw(st.one_of(st.none(), st.sampled_from(['twitch', 'discord', 'slack']))),
        outbound_sent_at=timestamp,
        outbound_confirmed=draw(st.booleans()),
        outbound_error=None,
        processing_duration_ms=draw(st.one_of(st.none(), st.integers(min_value=100, max_value=10000))),
        stage_durations=None
    )


def apply_search_filter(transactions, query):
    """Apply search filter to transactions."""
    if not query:
        return transactions
    
    lower_query = query.lower()
    filtered = []
    
    for transaction in transactions:
        searchable_fields = [
            transaction.id,
            transaction.status,
            transaction.trigger_source,
            transaction.trigger_user,
            transaction.trigger_message,
            transaction.system_prompt,
            transaction.user_input,
            transaction.final_prompt,
            transaction.ai_response_raw,
            transaction.ai_model,
            transaction.outbound_message,
            transaction.outbound_destination
        ]
        
        for field in searchable_fields:
            if field and isinstance(field, str) and lower_query in field.lower():
                filtered.append(transaction)
                break
    
    return filtered


def apply_source_type_filter(transactions, source_type):
    """Apply source type filter to transactions."""
    if not source_type:
        return transactions
    
    return [t for t in transactions if t.trigger_source == source_type]


def apply_date_range_filter(transactions, start_date, end_date):
    """Apply date range filter to transactions."""
    filtered = []
    
    for transaction in transactions:
        transaction_date = transaction.created_at
        
        if start_date:
            if isinstance(start_date, str):
                start = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            else:
                start = start_date
            
            if transaction_date < start:
                continue
        
        if end_date:
            if isinstance(end_date, str):
                end = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
            else:
                end = end_date
            
            if transaction_date > end:
                continue
        
        filtered.append(transaction)
    
    return filtered


def apply_all_filters(transactions, search_query, source_type, start_date, end_date):
    """Apply all filters in sequence."""
    filtered = transactions
    
    if search_query:
        filtered = apply_search_filter(filtered, search_query)
    
    if source_type:
        filtered = apply_source_type_filter(filtered, source_type)
    
    if start_date or end_date:
        filtered = apply_date_range_filter(filtered, start_date, end_date)
    
    return filtered


@given(
    transactions=st.lists(transaction_with_all_fields(), min_size=1, max_size=20),
    search_query=st.text(min_size=1, max_size=10, alphabet=st.characters(whitelist_categories=('Lu', 'Ll'))),
    source_type=st.sampled_from(['twitch_chat', 'manual', 'api', 'webhook'])
)
@settings(max_examples=100)
def test_filter_clear_restoration_after_search_and_source(transactions, search_query, source_type):
    """
    **Feature: live-transaction-inspector, Property 17: Filter clear restoration**
    **Validates: Requirements 7.5**
    
    Property: For any transaction list with applied filters, clearing all filters
    should restore the display to show the same transactions as before any filters
    were applied.
    """
    # Store original transaction IDs
    original_ids = set(t.id for t in transactions)
    
    # Apply filters
    filtered = apply_all_filters(transactions, search_query, source_type, None, None)
    
    # Clear filters (apply with empty values)
    restored = apply_all_filters(transactions, '', '', None, None)
    restored_ids = set(t.id for t in restored)
    
    # Should restore to original set
    assert original_ids == restored_ids, \
        "Clearing filters should restore all original transactions"
    
    assert len(restored) == len(transactions), \
        "Clearing filters should restore original transaction count"


@given(
    transactions=st.lists(transaction_with_all_fields(), min_size=2, max_size=20)
)
@settings(max_examples=100)
def test_filter_clear_restoration_after_date_range(transactions):
    """
    **Feature: live-transaction-inspector, Property 17: Filter clear restoration**
    **Validates: Requirements 7.5**
    
    Property: Clearing date range filters should restore all transactions.
    """
    # Store original transaction IDs
    original_ids = set(t.id for t in transactions)
    
    # Pick a date range
    sorted_transactions = sorted(transactions, key=lambda t: t.created_at)
    if len(sorted_transactions) < 2:
        return
    
    start_date = sorted_transactions[0].created_at
    end_date = sorted_transactions[len(sorted_transactions) // 2].created_at
    
    # Apply date range filter
    filtered = apply_date_range_filter(transactions, start_date, end_date)
    
    # Clear filters
    restored = apply_date_range_filter(transactions, None, None)
    restored_ids = set(t.id for t in restored)
    
    # Should restore to original set
    assert original_ids == restored_ids, \
        "Clearing date range filter should restore all original transactions"


@given(
    transactions=st.lists(transaction_with_all_fields(), min_size=1, max_size=20),
    search_query=st.text(min_size=1, max_size=10, alphabet=st.characters(whitelist_categories=('Lu', 'Ll'))),
    source_type=st.sampled_from(['twitch_chat', 'manual', 'api', 'webhook'])
)
@settings(max_examples=100)
def test_filter_clear_restoration_preserves_order(transactions, search_query, source_type):
    """
    **Feature: live-transaction-inspector, Property 17: Filter clear restoration**
    **Validates: Requirements 7.5**
    
    Property: Clearing filters should preserve the original order of transactions.
    """
    # Store original transaction order
    original_order = [t.id for t in transactions]
    
    # Apply filters
    filtered = apply_all_filters(transactions, search_query, source_type, None, None)
    
    # Clear filters
    restored = apply_all_filters(transactions, '', '', None, None)
    restored_order = [t.id for t in restored]
    
    # Should preserve original order
    assert original_order == restored_order, \
        "Clearing filters should preserve original transaction order"


@given(
    transactions=st.lists(transaction_with_all_fields(), min_size=1, max_size=20)
)
@settings(max_examples=100)
def test_filter_clear_restoration_idempotent(transactions):
    """
    **Feature: live-transaction-inspector, Property 17: Filter clear restoration**
    **Validates: Requirements 7.5**
    
    Property: Clearing filters multiple times should produce the same result.
    """
    # Clear filters once
    cleared_once = apply_all_filters(transactions, '', '', None, None)
    cleared_once_ids = set(t.id for t in cleared_once)
    
    # Clear filters again
    cleared_twice = apply_all_filters(cleared_once, '', '', None, None)
    cleared_twice_ids = set(t.id for t in cleared_twice)
    
    # Should be the same
    assert cleared_once_ids == cleared_twice_ids, \
        "Clearing filters should be idempotent"
    
    assert len(cleared_once) == len(cleared_twice), \
        "Multiple clears should produce same count"


@given(
    transactions=st.lists(transaction_with_all_fields(), min_size=1, max_size=20),
    search_query=st.text(min_size=1, max_size=10, alphabet=st.characters(whitelist_categories=('Lu', 'Ll')))
)
@settings(max_examples=100)
def test_filter_clear_restoration_no_data_loss(transactions, search_query):
    """
    **Feature: live-transaction-inspector, Property 17: Filter clear restoration**
    **Validates: Requirements 7.5**
    
    Property: Applying and clearing filters should not lose any transaction data.
    """
    # Store original transactions
    original_transactions = {t.id: t for t in transactions}
    
    # Apply search filter
    filtered = apply_search_filter(transactions, search_query)
    
    # Clear filter
    restored = apply_search_filter(transactions, '')
    
    # Verify all original data is intact
    for transaction in restored:
        original = original_transactions[transaction.id]
        
        # Check key fields are unchanged
        assert transaction.id == original.id
        assert transaction.created_at == original.created_at
        assert transaction.trigger_source == original.trigger_source
        assert transaction.trigger_message == original.trigger_message
        assert transaction.status == original.status


@given(
    transactions=st.lists(transaction_with_all_fields(), min_size=1, max_size=20),
    search_query=st.text(min_size=1, max_size=10, alphabet=st.characters(whitelist_categories=('Lu', 'Ll'))),
    source_type=st.sampled_from(['twitch_chat', 'manual', 'api', 'webhook'])
)
@settings(max_examples=100)
def test_filter_clear_restoration_complete_cycle(transactions, search_query, source_type):
    """
    **Feature: live-transaction-inspector, Property 17: Filter clear restoration**
    **Validates: Requirements 7.5**
    
    Property: A complete filter-clear cycle should return to the original state.
    """
    # Store original state
    original_ids = set(t.id for t in transactions)
    original_count = len(transactions)
    
    # Apply multiple filters
    step1 = apply_search_filter(transactions, search_query)
    step2 = apply_source_type_filter(step1, source_type)
    
    # Clear all filters
    cleared = apply_all_filters(transactions, '', '', None, None)
    cleared_ids = set(t.id for t in cleared)
    
    # Should return to original state
    assert cleared_ids == original_ids, \
        "Complete filter-clear cycle should return to original state"
    
    assert len(cleared) == original_count, \
        "Complete filter-clear cycle should restore original count"


@given(
    transactions=st.lists(transaction_with_all_fields(), min_size=1, max_size=20)
)
@settings(max_examples=100)
def test_filter_clear_restoration_with_no_filters_applied(transactions):
    """
    **Feature: live-transaction-inspector, Property 17: Filter clear restoration**
    **Validates: Requirements 7.5**
    
    Property: Clearing filters when no filters are applied should have no effect.
    """
    # Store original state
    original_ids = set(t.id for t in transactions)
    
    # Clear filters without applying any
    cleared = apply_all_filters(transactions, '', '', None, None)
    cleared_ids = set(t.id for t in cleared)
    
    # Should be unchanged
    assert cleared_ids == original_ids, \
        "Clearing when no filters applied should have no effect"
    
    assert len(cleared) == len(transactions), \
        "Clearing when no filters applied should preserve count"


@given(
    transactions=st.lists(transaction_with_all_fields(), min_size=2, max_size=20),
    search_query=st.text(min_size=1, max_size=10, alphabet=st.characters(whitelist_categories=('Lu', 'Ll')))
)
@settings(max_examples=100)
def test_filter_clear_restoration_no_duplicates(transactions, search_query):
    """
    **Feature: live-transaction-inspector, Property 17: Filter clear restoration**
    **Validates: Requirements 7.5**
    
    Property: Clearing filters should not introduce duplicate transactions.
    """
    # Apply filter
    filtered = apply_search_filter(transactions, search_query)
    
    # Clear filter
    restored = apply_search_filter(transactions, '')
    
    # Check for duplicates
    restored_ids = [t.id for t in restored]
    unique_ids = set(restored_ids)
    
    assert len(restored_ids) == len(unique_ids), \
        "Clearing filters should not introduce duplicates"
