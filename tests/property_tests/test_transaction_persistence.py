"""
Property-based tests for transaction persistence.
Tests the round-trip property of storing and retrieving transactions.
"""
import tempfile
import os
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings
import uuid

from models.transaction import Transaction
from repositories.transaction_repository import TransactionRepository


# Custom strategies for generating test data
@st.composite
def transaction_strategy(draw):
    """
    Generate random Transaction objects for property testing.
    """
    transaction_id = str(uuid.uuid4())
    
    # Generate random timestamps within reasonable range
    created_at = draw(st.datetimes(
        min_value=datetime(2024, 1, 1),
        max_value=datetime(2025, 12, 31)
    ))
    
    trigger_timestamp = draw(st.datetimes(
        min_value=created_at - timedelta(seconds=1),
        max_value=created_at
    ))
    
    status = draw(st.sampled_from(['pending', 'processing', 'completed', 'failed']))
    trigger_source = draw(st.sampled_from(['twitch_chat', 'manual', 'discord', 'api']))
    
    # Generate optional fields
    has_prompt = draw(st.booleans())
    has_ai_response = draw(st.booleans())
    has_outbound = draw(st.booleans())
    
    prompt_assembled_at = None
    if has_prompt:
        prompt_assembled_at = draw(st.datetimes(
            min_value=created_at,
            max_value=created_at + timedelta(seconds=10)
        ))
    
    ai_response_received_at = None
    if has_ai_response and has_prompt and prompt_assembled_at:
        ai_response_received_at = draw(st.datetimes(
            min_value=prompt_assembled_at,
            max_value=prompt_assembled_at + timedelta(seconds=30)
        ))
    
    outbound_sent_at = None
    if has_outbound and has_ai_response and ai_response_received_at:
        outbound_sent_at = draw(st.datetimes(
            min_value=ai_response_received_at,
            max_value=ai_response_received_at + timedelta(seconds=5)
        ))
    
    transaction = Transaction(
        id=transaction_id,
        created_at=created_at,
        updated_at=draw(st.datetimes(
            min_value=created_at,
            max_value=created_at + timedelta(hours=1)
        )),
        status=status,
        trigger_source=trigger_source,
        trigger_user=draw(st.one_of(st.none(), st.text(min_size=1, max_size=50))),
        trigger_message=draw(st.text(min_size=1, max_size=500)),
        trigger_timestamp=trigger_timestamp,
        trigger_metadata=draw(st.dictionaries(
            st.text(min_size=1, max_size=20),
            st.one_of(st.text(max_size=100), st.integers(), st.booleans()),
            max_size=5
        )),
        system_prompt=draw(st.one_of(st.none(), st.text(max_size=500))) if has_prompt else None,
        user_input=draw(st.one_of(st.none(), st.text(max_size=500))) if has_prompt else None,
        final_prompt=draw(st.one_of(st.none(), st.text(max_size=1000))) if has_prompt else None,
        prompt_assembled_at=prompt_assembled_at,
        ai_response_raw=draw(st.one_of(st.none(), st.text(max_size=2000))) if has_ai_response else None,
        ai_model=draw(st.one_of(st.none(), st.sampled_from(['llama2', 'gpt-3.5', 'claude']))) if has_ai_response else None,
        ai_response_received_at=ai_response_received_at,
        ai_error=draw(st.one_of(st.none(), st.text(max_size=200))),
        outbound_message=draw(st.one_of(st.none(), st.text(max_size=500))) if has_outbound else None,
        outbound_destination=draw(st.one_of(st.none(), st.sampled_from(['twitch', 'discord']))) if has_outbound else None,
        outbound_sent_at=outbound_sent_at,
        outbound_confirmed=draw(st.booleans()) if has_outbound else False,
        outbound_error=draw(st.one_of(st.none(), st.text(max_size=200))),
        processing_duration_ms=draw(st.one_of(st.none(), st.integers(min_value=0, max_value=60000))),
        stage_durations=draw(st.dictionaries(
            st.sampled_from(['prompt', 'ai', 'outbound']),
            st.integers(min_value=0, max_value=30000),
            max_size=3
        ))
    )
    
    return transaction


# Feature: live-transaction-inspector, Property 3: Transaction persistence round-trip
@given(transaction=transaction_strategy())
@settings(max_examples=100)
def test_transaction_persistence_round_trip(transaction):
    """
    Property 3: Transaction persistence round-trip
    
    For any completed transaction, persisting it to storage and then retrieving it
    should return an equivalent transaction with all fields preserved.
    
    Validates: Requirements 1.5, 13.3
    """
    # Create a temporary database for this test
    with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Create repository and store transaction
        repo = TransactionRepository(db_path)
        repo.create(transaction)
        
        # Retrieve transaction
        retrieved = repo.get_by_id(transaction.id)
        
        # Verify transaction was retrieved
        assert retrieved is not None, "Transaction should be retrievable after creation"
        
        # Verify all fields are preserved
        assert retrieved.id == transaction.id
        assert retrieved.status == transaction.status
        assert retrieved.trigger_source == transaction.trigger_source
        assert retrieved.trigger_user == transaction.trigger_user
        assert retrieved.trigger_message == transaction.trigger_message
        assert retrieved.trigger_metadata == transaction.trigger_metadata
        
        # Verify datetime fields (allowing for minor precision differences)
        assert abs((retrieved.created_at - transaction.created_at).total_seconds()) < 1
        assert abs((retrieved.updated_at - transaction.updated_at).total_seconds()) < 1
        assert abs((retrieved.trigger_timestamp - transaction.trigger_timestamp).total_seconds()) < 1
        
        # Verify optional prompt fields
        assert retrieved.system_prompt == transaction.system_prompt
        assert retrieved.user_input == transaction.user_input
        assert retrieved.final_prompt == transaction.final_prompt
        
        if transaction.prompt_assembled_at:
            assert retrieved.prompt_assembled_at is not None
            assert abs((retrieved.prompt_assembled_at - transaction.prompt_assembled_at).total_seconds()) < 1
        else:
            assert retrieved.prompt_assembled_at is None
        
        # Verify optional AI response fields
        assert retrieved.ai_response_raw == transaction.ai_response_raw
        assert retrieved.ai_model == transaction.ai_model
        assert retrieved.ai_error == transaction.ai_error
        
        if transaction.ai_response_received_at:
            assert retrieved.ai_response_received_at is not None
            assert abs((retrieved.ai_response_received_at - transaction.ai_response_received_at).total_seconds()) < 1
        else:
            assert retrieved.ai_response_received_at is None
        
        # Verify optional outbound fields
        assert retrieved.outbound_message == transaction.outbound_message
        assert retrieved.outbound_destination == transaction.outbound_destination
        assert retrieved.outbound_confirmed == transaction.outbound_confirmed
        assert retrieved.outbound_error == transaction.outbound_error
        
        if transaction.outbound_sent_at:
            assert retrieved.outbound_sent_at is not None
            assert abs((retrieved.outbound_sent_at - transaction.outbound_sent_at).total_seconds()) < 1
        else:
            assert retrieved.outbound_sent_at is None
        
        # Verify metadata fields
        assert retrieved.processing_duration_ms == transaction.processing_duration_ms
        assert retrieved.stage_durations == transaction.stage_durations
        
    finally:
        # Clean up temporary database
        if os.path.exists(db_path):
            os.unlink(db_path)
