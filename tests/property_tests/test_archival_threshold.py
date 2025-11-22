"""
Property-based tests for database archival threshold.
Tests that archival maintains exactly the specified number of most recent transactions.
"""
import pytest
from hypothesis import given, strategies as st, settings
from datetime import datetime, timedelta
import tempfile
import os
import uuid

from repositories.transaction_repository import TransactionRepository
from models.transaction import Transaction


def create_test_transaction(created_at: datetime, transaction_id: str = None) -> Transaction:
    """Helper to create a test transaction with specified timestamp."""
    if transaction_id is None:
        transaction_id = str(uuid.uuid4())
    
    return Transaction(
        id=transaction_id,
        created_at=created_at,
        updated_at=created_at,
        status='completed',
        trigger_source='twitch_chat',
        trigger_user='test_user',
        trigger_message='test message',
        trigger_timestamp=created_at,
        trigger_metadata={},
        system_prompt='test prompt',
        user_input='test input',
        final_prompt='test final prompt',
        prompt_assembled_at=created_at,
        ai_response_raw='test response',
        ai_model='test_model',
        ai_response_received_at=created_at,
        ai_error=None,
        outbound_message='test outbound',
        outbound_destination='twitch',
        outbound_sent_at=created_at,
        outbound_confirmed=True,
        outbound_error=None,
        processing_duration_ms=100,
        stage_durations={}
    )


@given(
    total_transactions=st.integers(min_value=51, max_value=150),
    keep_count=st.integers(min_value=25, max_value=50)
)
@settings(max_examples=100, deadline=None)
def test_archival_threshold_property(total_transactions: int, keep_count: int):
    """
    Feature: live-transaction-inspector, Property 30: Archival threshold
    
    For any database state where the transaction count exceeds keep_count,
    the archival process should remove the oldest transactions until exactly
    keep_count remain.
    
    Validates: Requirements 13.4
    """
    # Create temporary database
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        repo = TransactionRepository(db_path)
        
        # Create transactions with incrementing timestamps
        base_time = datetime(2025, 1, 1, 0, 0, 0)
        
        for i in range(total_transactions):
            transaction = create_test_transaction(
                created_at=base_time + timedelta(seconds=i),
                transaction_id=f"txn_{i:06d}"
            )
            repo.create(transaction)
        
        # Verify we have the expected number of transactions
        count_before = repo.count()
        assert count_before == total_transactions, f"Expected {total_transactions} transactions, got {count_before}"
        
        # Run archival
        archived_count = repo.archive_old(keep_count=keep_count)
        
        # Verify the count after archival
        count_after = repo.count()
        
        # Property: After archival, exactly keep_count transactions should remain
        assert count_after == keep_count, \
            f"After archival with keep_count={keep_count}, expected {keep_count} transactions, got {count_after}"
        
        # Property: The number archived should equal total - keep_count
        expected_archived = total_transactions - keep_count
        assert archived_count == expected_archived, \
            f"Expected to archive {expected_archived} transactions, but archived {archived_count}"
        
        # Property: The remaining transactions should be the most recent ones
        remaining_transactions = repo.get_recent(limit=keep_count)
        
        # The oldest remaining transaction should have ID >= txn_XXXXXX where XXXXXX = total - keep_count
        oldest_remaining_index = total_transactions - keep_count
        oldest_remaining = remaining_transactions[-1]  # Last in list (oldest of the kept ones)
        
        # Verify it's one of the transactions we expect to keep
        expected_oldest_id = f"txn_{oldest_remaining_index:06d}"
        assert oldest_remaining.id == expected_oldest_id, \
            f"Expected oldest remaining transaction to be {expected_oldest_id}, got {oldest_remaining.id}"
        
        # The newest remaining transaction should be the last one created
        newest_remaining = remaining_transactions[0]  # First in list (newest)
        expected_newest_id = f"txn_{total_transactions - 1:06d}"
        assert newest_remaining.id == expected_newest_id, \
            f"Expected newest remaining transaction to be {expected_newest_id}, got {newest_remaining.id}"
        
    finally:
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_archival_threshold_no_archival_needed():
    """
    Test that archival does nothing when transaction count is below threshold.
    """
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        repo = TransactionRepository(db_path)
        
        # Create fewer transactions than keep_count
        base_time = datetime(2025, 1, 1, 0, 0, 0)
        transaction_count = 100
        keep_count = 10000
        
        for i in range(transaction_count):
            transaction = create_test_transaction(
                created_at=base_time + timedelta(seconds=i),
                transaction_id=f"txn_{i:06d}"
            )
            repo.create(transaction)
        
        # Run archival
        archived_count = repo.archive_old(keep_count=keep_count)
        
        # Should archive nothing
        assert archived_count == 0, f"Expected 0 archived, got {archived_count}"
        
        # Count should remain the same
        count_after = repo.count()
        assert count_after == transaction_count, \
            f"Expected {transaction_count} transactions after archival, got {count_after}"
        
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_archival_threshold_exact_count():
    """
    Test that archival does nothing when transaction count equals keep_count.
    """
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        repo = TransactionRepository(db_path)
        
        # Create exactly keep_count transactions
        base_time = datetime(2025, 1, 1, 0, 0, 0)
        keep_count = 1000
        
        for i in range(keep_count):
            transaction = create_test_transaction(
                created_at=base_time + timedelta(seconds=i),
                transaction_id=f"txn_{i:06d}"
            )
            repo.create(transaction)
        
        # Run archival
        archived_count = repo.archive_old(keep_count=keep_count)
        
        # Should archive nothing
        assert archived_count == 0, f"Expected 0 archived, got {archived_count}"
        
        # Count should remain the same
        count_after = repo.count()
        assert count_after == keep_count, \
            f"Expected {keep_count} transactions after archival, got {count_after}"
        
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)
