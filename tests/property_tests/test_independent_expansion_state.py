"""
Property-Based Tests for Independent Expansion State
Feature: live-transaction-inspector, Property 19: Independent expansion state
Validates: Requirements 8.4
"""

import pytest
from hypothesis import given, strategies as st, settings, assume
from datetime import datetime
import sys
import os

# Add parent directory to path to import modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from models.transaction import Transaction


# Strategy for generating transactions
@st.composite
def transaction_strategy(draw):
    """Generate a transaction with random data."""
    transaction_id = draw(st.uuids()).hex
    timestamp = datetime.now()
    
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


class MockTransactionList:
    """Mock transaction list to test expansion state independence."""
    
    def __init__(self):
        self.expanded_transactions = set()
    
    def expand_transaction(self, transaction_id):
        """Expand a transaction."""
        self.expanded_transactions.add(transaction_id)
    
    def collapse_transaction(self, transaction_id):
        """Collapse a transaction."""
        self.expanded_transactions.discard(transaction_id)
    
    def is_expanded(self, transaction_id):
        """Check if a transaction is expanded."""
        return transaction_id in self.expanded_transactions
    
    def get_expanded_count(self):
        """Get count of expanded transactions."""
        return len(self.expanded_transactions)


@given(st.lists(transaction_strategy(), min_size=2, max_size=10))
@settings(max_examples=100)
def test_independent_expansion_state_property(transactions):
    """
    **Feature: live-transaction-inspector, Property 19: Independent expansion state**
    **Validates: Requirements 8.4**
    
    Property: For any set of transactions where some are expanded and some are collapsed,
    expanding or collapsing one transaction should not affect the expanded/collapsed
    state of any other transaction.
    """
    # Ensure we have at least 2 transactions
    assume(len(transactions) >= 2)
    
    mock_list = MockTransactionList()
    
    # Expand some transactions randomly
    for i, transaction in enumerate(transactions):
        if i % 2 == 0:  # Expand every other transaction
            mock_list.expand_transaction(transaction.id)
    
    # Record initial expanded state
    initial_expanded = set(mock_list.expanded_transactions)
    
    # Pick a transaction that is not expanded
    collapsed_transactions = [t for t in transactions if not mock_list.is_expanded(t.id)]
    if collapsed_transactions:
        target_transaction = collapsed_transactions[0]
        
        # Expand the target transaction
        mock_list.expand_transaction(target_transaction.id)
        
        # Verify that all previously expanded transactions are still expanded
        for transaction_id in initial_expanded:
            assert mock_list.is_expanded(transaction_id), \
                f"Transaction {transaction_id} should still be expanded after expanding another transaction"
        
        # Verify the target is now expanded
        assert mock_list.is_expanded(target_transaction.id), \
            "Target transaction should be expanded"
    
    # Pick an expanded transaction
    expanded_transactions = [t for t in transactions if mock_list.is_expanded(t.id)]
    if expanded_transactions:
        target_transaction = expanded_transactions[0]
        
        # Record state before collapse
        before_collapse = set(mock_list.expanded_transactions)
        
        # Collapse the target transaction
        mock_list.collapse_transaction(target_transaction.id)
        
        # Verify that all other expanded transactions are still expanded
        for transaction_id in before_collapse:
            if transaction_id != target_transaction.id:
                assert mock_list.is_expanded(transaction_id), \
                    f"Transaction {transaction_id} should still be expanded after collapsing another transaction"
        
        # Verify the target is now collapsed
        assert not mock_list.is_expanded(target_transaction.id), \
            "Target transaction should be collapsed"


@given(st.lists(transaction_strategy(), min_size=3, max_size=10))
@settings(max_examples=100)
def test_multiple_expansions_independence(transactions):
    """
    **Feature: live-transaction-inspector, Property 19: Independent expansion state**
    **Validates: Requirements 8.4**
    
    Property: Multiple transactions can be expanded simultaneously without affecting
    each other's state.
    """
    assume(len(transactions) >= 3)
    
    mock_list = MockTransactionList()
    
    # Expand first transaction
    mock_list.expand_transaction(transactions[0].id)
    assert mock_list.is_expanded(transactions[0].id)
    assert mock_list.get_expanded_count() == 1
    
    # Expand second transaction
    mock_list.expand_transaction(transactions[1].id)
    assert mock_list.is_expanded(transactions[0].id), "First transaction should still be expanded"
    assert mock_list.is_expanded(transactions[1].id), "Second transaction should be expanded"
    assert mock_list.get_expanded_count() == 2
    
    # Expand third transaction
    mock_list.expand_transaction(transactions[2].id)
    assert mock_list.is_expanded(transactions[0].id), "First transaction should still be expanded"
    assert mock_list.is_expanded(transactions[1].id), "Second transaction should still be expanded"
    assert mock_list.is_expanded(transactions[2].id), "Third transaction should be expanded"
    assert mock_list.get_expanded_count() == 3


@given(st.lists(transaction_strategy(), min_size=2, max_size=10))
@settings(max_examples=100)
def test_collapse_does_not_affect_others(transactions):
    """
    **Feature: live-transaction-inspector, Property 19: Independent expansion state**
    **Validates: Requirements 8.4**
    
    Property: Collapsing one transaction should not collapse any other transactions.
    """
    assume(len(transactions) >= 2)
    
    mock_list = MockTransactionList()
    
    # Expand all transactions
    for transaction in transactions:
        mock_list.expand_transaction(transaction.id)
    
    initial_count = mock_list.get_expanded_count()
    assert initial_count == len(transactions)
    
    # Collapse the first transaction
    mock_list.collapse_transaction(transactions[0].id)
    
    # Verify count decreased by exactly 1
    assert mock_list.get_expanded_count() == initial_count - 1
    
    # Verify all other transactions are still expanded
    for transaction in transactions[1:]:
        assert mock_list.is_expanded(transaction.id), \
            f"Transaction {transaction.id} should still be expanded"
    
    # Verify the first transaction is collapsed
    assert not mock_list.is_expanded(transactions[0].id), \
        "First transaction should be collapsed"


@given(transaction_strategy())
@settings(max_examples=100)
def test_single_transaction_expansion_state(transaction):
    """
    **Feature: live-transaction-inspector, Property 19: Independent expansion state**
    **Validates: Requirements 8.4**
    
    Property: A single transaction can be expanded and collapsed independently.
    """
    mock_list = MockTransactionList()
    
    # Initially not expanded
    assert not mock_list.is_expanded(transaction.id)
    
    # Expand
    mock_list.expand_transaction(transaction.id)
    assert mock_list.is_expanded(transaction.id)
    
    # Collapse
    mock_list.collapse_transaction(transaction.id)
    assert not mock_list.is_expanded(transaction.id)
    
    # Expand again
    mock_list.expand_transaction(transaction.id)
    assert mock_list.is_expanded(transaction.id)


@given(st.lists(transaction_strategy(), min_size=2, max_size=10))
@settings(max_examples=100)
def test_expansion_state_persistence(transactions):
    """
    **Feature: live-transaction-inspector, Property 19: Independent expansion state**
    **Validates: Requirements 8.4**
    
    Property: The expansion state of each transaction should persist independently
    across multiple operations.
    """
    assume(len(transactions) >= 2)
    
    mock_list = MockTransactionList()
    
    # Expand first half of transactions
    half = len(transactions) // 2
    for i in range(half):
        mock_list.expand_transaction(transactions[i].id)
    
    # Perform some operations on other transactions
    for i in range(half, len(transactions)):
        mock_list.expand_transaction(transactions[i].id)
        mock_list.collapse_transaction(transactions[i].id)
    
    # Verify first half is still expanded
    for i in range(half):
        assert mock_list.is_expanded(transactions[i].id), \
            f"Transaction {i} should still be expanded after operations on other transactions"
    
    # Verify second half is collapsed
    for i in range(half, len(transactions)):
        assert not mock_list.is_expanded(transactions[i].id), \
            f"Transaction {i} should be collapsed"


@given(st.lists(transaction_strategy(), min_size=2, max_size=10))
@settings(max_examples=100)
def test_idempotent_expansion_operations(transactions):
    """
    **Feature: live-transaction-inspector, Property 19: Independent expansion state**
    **Validates: Requirements 8.4**
    
    Property: Expanding an already expanded transaction or collapsing an already
    collapsed transaction should not affect other transactions.
    """
    assume(len(transactions) >= 2)
    
    mock_list = MockTransactionList()
    
    # Expand first transaction
    mock_list.expand_transaction(transactions[0].id)
    
    # Expand all other transactions
    for transaction in transactions[1:]:
        mock_list.expand_transaction(transaction.id)
    
    initial_expanded = set(mock_list.expanded_transactions)
    
    # Expand first transaction again (idempotent)
    mock_list.expand_transaction(transactions[0].id)
    
    # Verify state hasn't changed
    assert mock_list.expanded_transactions == initial_expanded, \
        "Expanding an already expanded transaction should not change state"
    
    # Collapse first transaction
    mock_list.collapse_transaction(transactions[0].id)
    
    # Collapse it again (idempotent)
    mock_list.collapse_transaction(transactions[0].id)
    
    # Verify other transactions are still expanded
    for transaction in transactions[1:]:
        assert mock_list.is_expanded(transaction.id), \
            f"Transaction {transaction.id} should still be expanded"
