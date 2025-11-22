"""
Property-based tests for bidirectional context navigation.

**Feature: ai-short-term-memory, Property 26: Bidirectional context navigation**
**Validates: Requirements 8.5**

Property: For any transaction with a context snapshot, following the snapshot 
reference should return the context data, and the snapshot should reference 
back to the transaction.
"""
import pytest
from hypothesis import given, strategies as st, settings
from datetime import datetime
import uuid
import tempfile
import os

from repositories.transaction_repository import TransactionRepository
from repositories.context_repository import ContextRepository
from models.transaction import Transaction
from models.context import ContextSnapshot, ContextConfig, ChatMessage, TranscriptSegment


def get_temp_db():
    """Create a temporary database for testing."""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    return path


def create_test_transaction(transaction_id=None, snapshot_id=None):
    """Create a test transaction with context enabled."""
    if transaction_id is None:
        transaction_id = str(uuid.uuid4())
    
    return Transaction(
        id=transaction_id,
        created_at=datetime.now(),
        updated_at=datetime.now(),
        status='completed',
        trigger_source='twitch_chat',
        trigger_user='testuser',
        trigger_message='test message',
        trigger_timestamp=datetime.now(),
        trigger_metadata={},
        system_prompt="You are a helpful assistant.",
        user_input='test input',
        final_prompt="System: You are a helpful assistant.\nUser: test",
        prompt_assembled_at=datetime.now(),
        ai_response_raw='test response',
        ai_model="llama2",
        ai_response_received_at=datetime.now(),
        outbound_message='test outbound',
        outbound_destination="twitch",
        outbound_sent_at=datetime.now(),
        outbound_confirmed=True,
        processing_duration_ms=1000,
        context_included=True,
        context_snapshot_id=snapshot_id
    )


def create_test_snapshot(transaction_id, num_messages=3, transcript_length=100):
    """Create a test context snapshot with sample data."""
    config = ContextConfig(
        chat_message_limit=15,
        transcript_char_limit=2000
    )
    
    # Create sample chat messages
    chat_messages = []
    for i in range(num_messages):
        msg = ChatMessage(
            id=str(uuid.uuid4()),
            username=f"user{i}",
            message=f"Test message {i}",
            timestamp=datetime.now(),
            platform="twitch",
            metadata={},
            created_at=datetime.now()
        )
        chat_messages.append(msg)
    
    # Create sample transcript segments
    transcript_segments = []
    transcript_text = "Sample transcript text " * (transcript_length // 23)
    segment = TranscriptSegment(
        id=str(uuid.uuid4()),
        text=transcript_text[:transcript_length],
        timestamp=datetime.now(),
        confidence=0.95,
        speaker="streamer",
        created_at=datetime.now()
    )
    transcript_segments.append(segment)
    
    return ContextSnapshot(
        id=str(uuid.uuid4()),
        transaction_id=transaction_id,
        chat_messages=chat_messages,
        transcript_text=transcript_text[:transcript_length],
        transcript_segments=transcript_segments,
        created_at=datetime.now(),
        config_at_snapshot=config
    )


@given(
    st.integers(min_value=1, max_value=10),
    st.integers(min_value=0, max_value=10),
    st.integers(min_value=50, max_value=500)
)
@settings(max_examples=100, deadline=None)
def test_transaction_to_snapshot_navigation(num_transactions, num_messages, transcript_length):
    """
    Property: For any transaction with a context_snapshot_id, following that
    reference should return a valid snapshot that contains the context data.
    """
    temp_db = get_temp_db()
    try:
        transaction_repo = TransactionRepository(temp_db)
        context_repo = ContextRepository(temp_db)
        
        for _ in range(num_transactions):
            # Create transaction
            transaction = create_test_transaction()
            
            # Create snapshot for this transaction
            snapshot = create_test_snapshot(
                transaction.id, 
                num_messages=num_messages,
                transcript_length=transcript_length
            )
            snapshot_id = context_repo.create_snapshot(snapshot)
            
            # Link transaction to snapshot
            transaction.context_snapshot_id = snapshot_id
            transaction_repo.create(transaction)
            
            # Navigate from transaction to snapshot
            retrieved_transaction = transaction_repo.get_by_id(transaction.id)
            assert retrieved_transaction is not None
            assert retrieved_transaction.context_snapshot_id is not None
            
            # Follow the snapshot reference
            retrieved_snapshot = context_repo.get_snapshot(retrieved_transaction.context_snapshot_id)
            
            # Verify snapshot exists and contains data
            assert retrieved_snapshot is not None
            assert retrieved_snapshot.id == snapshot_id
            assert len(retrieved_snapshot.chat_messages) == num_messages
            assert len(retrieved_snapshot.transcript_text) <= transcript_length
            
    finally:
        try:
            os.unlink(temp_db)
        except:
            pass


@given(
    st.integers(min_value=1, max_value=10),
    st.integers(min_value=0, max_value=10)
)
@settings(max_examples=100, deadline=None)
def test_snapshot_to_transaction_navigation(num_transactions, num_messages):
    """
    Property: For any snapshot, the snapshot should reference back to its
    transaction via transaction_id, and that transaction should exist.
    """
    temp_db = get_temp_db()
    try:
        transaction_repo = TransactionRepository(temp_db)
        context_repo = ContextRepository(temp_db)
        
        for _ in range(num_transactions):
            # Create transaction
            transaction = create_test_transaction()
            
            # Create snapshot for this transaction
            snapshot = create_test_snapshot(transaction.id, num_messages=num_messages)
            snapshot_id = context_repo.create_snapshot(snapshot)
            
            # Link transaction to snapshot
            transaction.context_snapshot_id = snapshot_id
            transaction_repo.create(transaction)
            
            # Navigate from snapshot to transaction
            retrieved_snapshot = context_repo.get_snapshot(snapshot_id)
            assert retrieved_snapshot is not None
            assert retrieved_snapshot.transaction_id is not None
            
            # Follow the transaction reference
            retrieved_transaction = transaction_repo.get_by_id(retrieved_snapshot.transaction_id)
            
            # Verify transaction exists and references this snapshot
            assert retrieved_transaction is not None
            assert retrieved_transaction.id == transaction.id
            assert retrieved_transaction.context_snapshot_id == snapshot_id
            
    finally:
        try:
            os.unlink(temp_db)
        except:
            pass


@given(st.integers(min_value=1, max_value=10))
@settings(max_examples=100, deadline=None)
def test_bidirectional_navigation_consistency(num_transactions):
    """
    Property: For any transaction-snapshot pair, navigating from transaction
    to snapshot and back should return the original transaction, and vice versa.
    This tests the complete bidirectional relationship.
    """
    temp_db = get_temp_db()
    try:
        transaction_repo = TransactionRepository(temp_db)
        context_repo = ContextRepository(temp_db)
        
        for _ in range(num_transactions):
            # Create transaction and snapshot
            transaction = create_test_transaction()
            snapshot = create_test_snapshot(transaction.id)
            snapshot_id = context_repo.create_snapshot(snapshot)
            
            transaction.context_snapshot_id = snapshot_id
            transaction_repo.create(transaction)
            
            # Test round-trip: transaction -> snapshot -> transaction
            txn1 = transaction_repo.get_by_id(transaction.id)
            snap1 = context_repo.get_snapshot(txn1.context_snapshot_id)
            txn2 = transaction_repo.get_by_id(snap1.transaction_id)
            
            assert txn1.id == txn2.id
            assert txn1.context_snapshot_id == txn2.context_snapshot_id
            
            # Test round-trip: snapshot -> transaction -> snapshot
            snap2 = context_repo.get_snapshot(snapshot_id)
            txn3 = transaction_repo.get_by_id(snap2.transaction_id)
            snap3 = context_repo.get_snapshot(txn3.context_snapshot_id)
            
            assert snap2.id == snap3.id
            assert snap2.transaction_id == snap3.transaction_id
            
    finally:
        try:
            os.unlink(temp_db)
        except:
            pass


@given(st.integers(min_value=1, max_value=5))
@settings(max_examples=50, deadline=None)
def test_multiple_transactions_unique_snapshots(num_transactions):
    """
    Property: For any set of transactions, each transaction should have its
    own unique snapshot, and navigating from each transaction should return
    the correct snapshot (not another transaction's snapshot).
    """
    temp_db = get_temp_db()
    try:
        transaction_repo = TransactionRepository(temp_db)
        context_repo = ContextRepository(temp_db)
        
        transaction_snapshot_pairs = []
        
        # Create multiple transaction-snapshot pairs
        for i in range(num_transactions):
            transaction = create_test_transaction()
            snapshot = create_test_snapshot(transaction.id, num_messages=i+1)  # Different data per snapshot
            snapshot_id = context_repo.create_snapshot(snapshot)
            
            transaction.context_snapshot_id = snapshot_id
            transaction_repo.create(transaction)
            
            transaction_snapshot_pairs.append((transaction.id, snapshot_id, i+1))
        
        # Verify each transaction navigates to its correct snapshot
        for txn_id, expected_snap_id, expected_msg_count in transaction_snapshot_pairs:
            retrieved_txn = transaction_repo.get_by_id(txn_id)
            assert retrieved_txn.context_snapshot_id == expected_snap_id
            
            retrieved_snap = context_repo.get_snapshot(retrieved_txn.context_snapshot_id)
            assert retrieved_snap.id == expected_snap_id
            assert retrieved_snap.transaction_id == txn_id
            assert len(retrieved_snap.chat_messages) == expected_msg_count
            
    finally:
        try:
            os.unlink(temp_db)
        except:
            pass


def test_navigation_with_missing_snapshot():
    """
    Property: If a transaction references a snapshot_id that doesn't exist,
    attempting to retrieve the snapshot should return None (graceful handling).
    """
    temp_db = get_temp_db()
    try:
        transaction_repo = TransactionRepository(temp_db)
        context_repo = ContextRepository(temp_db)
        
        # Create transaction with non-existent snapshot ID
        transaction = create_test_transaction()
        fake_snapshot_id = str(uuid.uuid4())
        transaction.context_snapshot_id = fake_snapshot_id
        transaction_repo.create(transaction)
        
        # Try to navigate to non-existent snapshot
        retrieved_txn = transaction_repo.get_by_id(transaction.id)
        assert retrieved_txn.context_snapshot_id == fake_snapshot_id
        
        retrieved_snap = context_repo.get_snapshot(fake_snapshot_id)
        assert retrieved_snap is None  # Should handle gracefully
        
    finally:
        try:
            os.unlink(temp_db)
        except:
            pass


def test_navigation_with_missing_transaction():
    """
    Property: If a snapshot references a transaction_id that doesn't exist,
    attempting to retrieve the transaction should return None (graceful handling).
    """
    temp_db = get_temp_db()
    try:
        transaction_repo = TransactionRepository(temp_db)
        context_repo = ContextRepository(temp_db)
        
        # Create snapshot with non-existent transaction ID
        fake_transaction_id = str(uuid.uuid4())
        snapshot = create_test_snapshot(fake_transaction_id)
        snapshot_id = context_repo.create_snapshot(snapshot)
        
        # Try to navigate to non-existent transaction
        retrieved_snap = context_repo.get_snapshot(snapshot_id)
        assert retrieved_snap.transaction_id == fake_transaction_id
        
        retrieved_txn = transaction_repo.get_by_id(fake_transaction_id)
        assert retrieved_txn is None  # Should handle gracefully
        
    finally:
        try:
            os.unlink(temp_db)
        except:
            pass
