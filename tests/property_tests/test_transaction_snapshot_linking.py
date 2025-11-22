"""
Property-based tests for transaction-snapshot linking.

**Feature: ai-short-term-memory, Property 10: Transaction-snapshot linking**
**Validates: Requirements 3.4**

Property: For any transaction that uses context, the transaction record should 
contain a non-null context_snapshot_id that references a valid snapshot.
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
from models.context import ContextSnapshot, ContextConfig


def get_temp_db():
    """Create a temporary database for testing."""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    return path


def create_test_transaction(transaction_id=None):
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
        context_snapshot_id=None
    )


def create_test_snapshot(transaction_id):
    """Create a test context snapshot."""
    config = ContextConfig(
        chat_message_limit=15,
        transcript_char_limit=2000
    )
    return ContextSnapshot(
        id=str(uuid.uuid4()),
        transaction_id=transaction_id,
        chat_messages=[],
        transcript_text="test transcript",
        transcript_segments=[],
        created_at=datetime.now(),
        config_at_snapshot=config
    )


@given(st.integers(min_value=1, max_value=10))
@settings(max_examples=50, deadline=None)
def test_transaction_with_context_has_snapshot_id(num_transactions):
    """
    Property: For any transaction that uses context (context_included=True),
    the transaction record should contain a non-null context_snapshot_id.
    """
    temp_db = get_temp_db()
    try:
        transaction_repo = TransactionRepository(temp_db)
        context_repo = ContextRepository(temp_db)
        
        for _ in range(num_transactions):
            transaction = create_test_transaction()
            snapshot = create_test_snapshot(transaction.id)
            snapshot_id = context_repo.create_snapshot(snapshot)
            
            transaction.context_snapshot_id = snapshot_id
            transaction_repo.create(transaction)
            
            retrieved = transaction_repo.get_by_id(transaction.id)
            
            assert retrieved is not None
            assert retrieved.context_included == True
            assert retrieved.context_snapshot_id is not None
            assert retrieved.context_snapshot_id == snapshot_id
    finally:
        try:
            os.unlink(temp_db)
        except:
            pass


@given(st.integers(min_value=1, max_value=10))
@settings(max_examples=50, deadline=None)
def test_snapshot_id_references_valid_snapshot(num_transactions):
    """
    Property: For any transaction with a context_snapshot_id, that ID should
    reference a valid snapshot that exists in the database.
    """
    temp_db = get_temp_db()
    try:
        transaction_repo = TransactionRepository(temp_db)
        context_repo = ContextRepository(temp_db)
        
        for _ in range(num_transactions):
            transaction = create_test_transaction()
            snapshot = create_test_snapshot(transaction.id)
            snapshot_id = context_repo.create_snapshot(snapshot)
            
            transaction.context_snapshot_id = snapshot_id
            transaction_repo.create(transaction)
            
            retrieved_transaction = transaction_repo.get_by_id(transaction.id)
            assert retrieved_transaction.context_snapshot_id is not None
            
            retrieved_snapshot = context_repo.get_snapshot(retrieved_transaction.context_snapshot_id)
            assert retrieved_snapshot is not None
            assert retrieved_snapshot.id == snapshot_id
            assert retrieved_snapshot.transaction_id == transaction.id
    finally:
        try:
            os.unlink(temp_db)
        except:
            pass


def test_transaction_without_context_has_no_snapshot():
    """
    Property: For any transaction that does NOT use context (context_included=False),
    the transaction should have context_snapshot_id as None.
    """
    temp_db = get_temp_db()
    try:
        transaction_repo = TransactionRepository(temp_db)
        
        transaction = create_test_transaction()
        transaction.context_included = False
        transaction.context_snapshot_id = None
        
        transaction_repo.create(transaction)
        retrieved = transaction_repo.get_by_id(transaction.id)
        
        assert retrieved is not None
        assert retrieved.context_included == False
        assert retrieved.context_snapshot_id is None
    finally:
        try:
            os.unlink(temp_db)
        except:
            pass
